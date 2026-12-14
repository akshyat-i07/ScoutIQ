import numpy as np
import pytest
from sklearn.preprocessing import StandardScaler
from types import SimpleNamespace

from scoutiq_api.analysis_roles import assess_compatibility, compatible_role, resolve_role
from scoutiq_api.similarity import FeatureSpace, InsufficientData, RANKING_WEIGHTS, context_scores, fit_space, rank_neighbors
from scoutiq_api.similarity_routes import explain
from scoutiq_api.similarity_dimensions import feature_ids, group_space, observed_vector


def test_common_space_excludes_unobserved_and_constant_features():
    cohort = [[i, i * 2, i * 3, i * 4, 1] for i in range(1, 8)]
    cohort[0][2] = np.nan
    target = [0, 4, 6, 8, 1]
    space = fit_space(target, cohort)
    assert space.columns.tolist() == [0, 1, 2, 3]
    assert space.reference_size == 6
    assert space.target[0] < 0  # observed zero contributes to the vector
    assert fit_space(target, cohort, scaling="robust").reference_size == 6
    with pytest.raises(InsufficientData, match="too few observed"):
        fit_space([np.nan, np.nan, 6, 8, 1], cohort)


def test_deterministic_cosine_euclidean_and_identity_exclusion():
    scaler = StandardScaler().fit([[-1, -1, -1], [1, 1, 1]])
    space = FeatureSpace(np.array([0, 1, 2]), scaler, 5, np.array([1, 0, 0]))
    candidates = [(pid, ident, np.array(vector)) for pid, ident, vector in [
        (10, 1, [1, 0, 0]), (11, 1, [1, 0, 0]), (20, 2, [2, 0, 0]), (19, 2, [2, 0, 0]),
        (30, 3, [0, 1, 0]), (40, 4, [-1, 0, 0]), (41, 5, [0, 0, 0]), (42, 6, [np.nan, 0, 1]),
    ]]
    ranked = rank_neighbors(space, candidates, 1, 10)
    assert [row.profile_id for row in ranked] == [19, 30, 40]
    assert [row.score for row in ranked] == pytest.approx([1, 0, -1])
    euclidean = rank_neighbors(space, candidates, 1, 2, distance="euclidean")
    assert [row.score for row in euclidean] == pytest.approx([1, np.sqrt(2)])
    similar, different = explain(["shots", "assists", "npg"], space, np.array([1, 0, 0]),
                                 np.array([0, 1, 0]), np.array([0, 1, 0]))
    assert similar[0].scaled_gap == 0
    assert different[0].scaled_gap == 1


def test_role_inference_preserves_recorded_groups_and_handles_low_minutes():
    def profile(position, fields, minutes=900):
        return SimpleNamespace(position=position, metric_observations=fields, minutes=minutes)

    wide = resolve_role(profile("midfielder", {"_recorded_positions": ["midfielder", "forward"], "PrgC": 30, "Succ": 10}))
    striker = resolve_role(profile("forward", {"PrgC": 10, "npxG": 4, "Att Pen": 25}))
    uncertain = resolve_role(profile("forward", {"PrgC": 30, "Succ": 10}, 60))
    defender = resolve_role(profile("defender", {"Clr": 50, "Won%": 66, "CrsPA": 0, "PrgC": 8}))
    gk = resolve_role(profile("goalkeeper", {}))
    assert (wide.template, wide.basis, wide.recorded_positions) == ("wing", "inferred", ["midfielder", "forward"])
    assert (striker.template, defender.template, gk.template) == ("st", "cb", "gk")
    assert uncertain.basis == "broad_fallback"
    assert not compatible_role(wide, uncertain)
    assert assess_compatibility("wing", uncertain).status == "insufficient_evidence"
    assert not compatible_role(wide, striker)
    assert not compatible_role(wide, gk)
    assert not compatible_role(striker, defender)


def test_secondary_role_evidence_can_qualify_without_a_ranking_penalty():
    def defender(fields):
        return resolve_role(SimpleNamespace(position="defender", metric_observations=fields, minutes=900))

    central = defender({"Clr": 31, "Won%": 55, "CrsPA": 0, "PrgC": 8})
    hybrid = defender({"Clr": 32, "Won%": 55, "CrsPA": 2, "PrgC": 18, "PrgP": 45})
    wide = defender({"Clr": 13, "Won%": 55, "CrsPA": 1, "PrgC": 45, "Succ": 12})
    missing = defender({"Clr": 41, "Won%": 55, "PrgC": 9})
    assert [item.template for item in hybrid.roles] == ["fb", "cb"]
    assert compatible_role(central, hybrid)
    assert not compatible_role(central, wide)
    assert not compatible_role(central, missing)
    assert assess_compatibility("cb", wide).status == "insufficient_evidence"
    assert assess_compatibility("gk", hybrid).status == "incompatible"


def test_context_separates_angle_and_radius_and_does_not_exclude_cross_league():
    scaler = StandardScaler().fit([[-1, -1], [1, 1]])
    target = np.array([1., 0])
    space = FeatureSpace(np.array([0, 1]), scaler, 5, target)
    candidates = [(1, 2, np.array([4., 0])), (2, 3, target), (3, 4, np.array([-1., 0]))]
    pure = rank_neighbors(space, candidates, 99, 3)
    balanced = rank_neighbors(space, candidates, 99, 3,
                               weights=RANKING_WEIGHTS["balanced"], same_league_ids={1, 3})
    assert [item.profile_id for item in pure] == [1, 2, 3]
    assert [item.profile_id for item in balanced] == [2, 1, 3]
    assert balanced[0].score == balanced[1].score == 1
    assert balanced[0].ranking_score == pytest.approx(.9)
    assert balanced[0].league_compatibility == 0
    assert context_scores(-1, target, -target, False, RANKING_WEIGHTS["balanced"]) == pytest.approx((0, 1, 0, .2))
    assert rank_neighbors(space, candidates, 99, 1, weights=RANKING_WEIGHTS["same_league"],
                          same_league_ids={1, 3})[0].profile_id == 1


def test_group_gate_rejects_a_single_large_gap_before_same_league_preference():
    ids = feature_ids("wing")
    width = len(ids)
    scaler = StandardScaler().fit([[-1] * width, [1] * width])
    target = np.ones(width)
    space = FeatureSpace(np.arange(width), scaler, 10, target)
    groups = group_space("wing", space)
    stretched = target.copy()
    stretched[groups.columns[2]] += 3
    ranked = rank_neighbors(space, [(1, 2, stretched), (2, 3, target)], 99, 10,
                            weights=RANKING_WEIGHTS["same_league"], same_league_ids={1}, groups=groups)
    assert [row.profile_id for row in ranked] == [2]
    assert dict(ranked[0].group_agreement)["Directness"] == 1
    assert groups.axis_weights[groups.columns[2]].sum() == pytest.approx(groups.weights[2])


def test_group_features_preserve_zero_and_require_ratio_exposure():
    fields = {"Succ": 0, "Att_stats_possession": 19}
    player = SimpleNamespace(metric_observations=fields, minutes=900)
    ids = feature_ids("wing")
    before = observed_vector(player, "wing")
    assert before[ids.index("takeons")] == 0
    assert np.isnan(before[ids.index("takeon_pct")])
    fields["Att_stats_possession"] = 20
    assert observed_vector(player, "wing")[ids.index("takeon_pct")] == 0


def test_adaptive_retrieval_appends_bounded_matches_without_changing_scores():
    ids = feature_ids("wing")
    width = len(ids)
    scaler = StandardScaler().fit([[-1] * width, [1] * width])
    target = np.ones(width)
    space = FeatureSpace(np.arange(width), scaler, 10, target)
    groups = group_space("wing", space)
    near, far = target.copy(), target.copy()
    near[groups.columns[2]] += 2.25
    far[groups.columns[2]] += 3
    candidates = [(1, 2, near), (2, 3, target), (3, 4, far)]
    strict = rank_neighbors(space, candidates, 99, 10, groups=groups)
    adaptive = rank_neighbors(space, candidates, 99, 10, groups=groups, adaptive=True)
    assert [row.profile_id for row in strict] == [2]
    assert [row.profile_id for row in adaptive] == [2, 1]
    assert strict[0].ranking_score == adaptive[0].ranking_score
    assert adaptive[1].exploratory


def test_functional_overlap_uses_secondary_source_group_and_independent_evidence():
    fields = {"_recorded_positions": ["midfielder", "defender"], "TklW": 13, "Int": 8,
              "PrgP": 40, "Att Pen": 17, "Won%": 38, "Cmp": 340, "Att": 400, "Recov": 49}
    profile = SimpleNamespace(position="midfielder", metric_observations=fields, minutes=900)
    role = resolve_role(profile)
    assert role.template == "cm"
    assert assess_compatibility("fb", role).status == "inferred"
    fields["_recorded_positions"] = ["midfielder"]
    assert not assess_compatibility("fb", resolve_role(profile)).eligible
