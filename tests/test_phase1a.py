import io
import unittest
from datetime import date

from scoutiq_ingest import synthetic
from scoutiq_ingest.__main__ import demo_score
from scoutiq_ingest.audit import describe
from scoutiq_ingest.matching import Player, resolve
from scoutiq_ingest.pipeline import integrate, read_rows
from scoutiq_ingest.valuation import Observation, snapshot


class IntegrationTests(unittest.TestCase):
    def test_end_to_end_preserves_transfers_and_unknown_valuations(self):
        tables = {
            name: read_rows(io.StringIO(getattr(synthetic, name.upper())))
            for name in ("stats", "players", "clubs", "games", "appearances", "valuations")
        }
        profiles, review = integrate(tables, demo_score)
        self.assertEqual(len(profiles), 7)
        self.assertEqual([row["transfermarkt_id"] for row in profiles[:2]], ["1", "1"])
        self.assertEqual([row["valuation_eur"] for row in profiles[:2]], [17_000_000] * 2)
        self.assertEqual(
            [row["identity_status"] for row in profiles],
            ["exact", "exact", "review", "unmatched", "review", "exact", "exact"],
        )
        self.assertEqual([row["valuation_status"] for row in profiles[-2:]], ["stale", "missing"])
        self.assertTrue(all(row["valuation_eur"] is None for row in profiles[2:]))
        self.assertEqual([row["candidate_id"] for row in review], ["2", "3", "4"])

    def test_exact_name_with_conflicting_nation_requires_review(self):
        subject = Player("", ("Same Name",), 2000, frozenset({"eng"}), frozenset({"a"}))
        other = Player("1", ("Same Name",), 2000, frozenset({"fra"}), frozenset({"a"}))
        self.assertEqual(resolve(subject, [other], demo_score).status, "review")

    def test_exact_name_without_historical_club_is_not_joined(self):
        subject = Player("", ("Same Name",), 2000, frozenset(), frozenset({"a"}))
        other = Player("1", ("Same Name",), 2000, frozenset(), frozenset({"b"}))
        self.assertEqual(resolve(subject, [other], demo_score).status, "unmatched")

    def test_same_day_conflict_does_not_choose_arbitrarily(self):
        day = date(2025, 5, 30)
        self.assertEqual(snapshot([Observation(day, 1), Observation(day, 2)], day, 180),
                         ("conflict", None))
        self.assertEqual(snapshot([Observation(day, 1)] * 2, day, 180),
                         ("available", Observation(day, 1)))

    def test_audit_preserves_blanks_and_distinguishes_key_duplicates(self):
        rows = read_rows(io.StringIO("id,value\n1,\n1,0\n1,0\n"))
        audit = describe(rows, ("id",))
        self.assertEqual(audit["columns"]["value"], {"missing": 1, "integer": 2})
        self.assertEqual(audit["duplicate_keys"], 2)
        self.assertEqual(audit["duplicate_rows"], 1)


if __name__ == "__main__":
    unittest.main()
