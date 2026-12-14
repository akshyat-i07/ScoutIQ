"""Read-only evaluation of production recruitment and isolated metric alternatives."""
import argparse
import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from gzip import open as gzip_open
from itertools import combinations
import json
from pathlib import Path
import re
from time import perf_counter

import numpy as np
from scipy.stats import spearmanr
from sqlalchemy import select, text, true
from sqlalchemy.orm import Session

from scoutiq_api.analysis_roles import assess_compatibility, resolve_role
from scoutiq_api.position_evidence import start_counts
from scoutiq_api.queries import eligible_observation, filtered_performances, performance_query, valuation_provider_code
from scoutiq_api.recruitment import ATTRIBUTES, MIN_COHORT, metric_percentile, normalized_weights, observed_values
from scoutiq_api.schemas import SearchFilters
from scoutiq_api.similarity_dimensions import MIN_DENOMINATORS
from scoutiq_db.config import database_engine
from scoutiq_db.models import Competition, DatasetProvider, ExternalPlayerIdentity, Player, PlayerSeasonStats, Season
from scoutiq_db.seed import performance_stint_id
from scoutiq_ingest.backfill_metrics import position_observations
from scoutiq_ingest.csv_source import LEAGUES, load_mappings
from scoutiq_ingest.matching import normalize
from scoutiq_ingest.metrics import METRICS
from scoutiq_ingest.preprocess import POSITIONS
from scripts.similarity_experiment import fingerprint

OUT = Path(".phase2/recruitment-audit")
SEASON = "2024-25"
CUTOFF = date(2025, 5, 30)
BRIEFS = {
    "Creative central midfielder": ("cm", 24, 35, {"Ball progression":4,"Possession retention":4,"Creativity":3}),
    "Goalscoring striker": ("st", 26, 30, {"Finishing":4,"Goal threat":4,"Aerial ability":3}),
    "Defensive midfielder": ("cdm", 27, 40, {"Ball recovery":4,"Interceptions":4,"Distribution":3}),
    "Ball-playing centre-back": ("cb", 25, 45, {"Ball progression":4,"Passing quality":4,"Aerial ability":3,"Defensive contribution":3}),
    "Attacking full-back": ("fb", 25, 30, {"Crossing":4,"Ball progression":4,"Chance creation":3}),
    "Goalkeeper": ("gk", 28, 25, {"Shot stopping":4,"Distribution":3}),
    "Progressive winger": ("wing", 25, 35, {"Dribbling":4,"Ball progression":4,"Chance creation":3}),
    "Creative attacking midfielder": ("cam", 25, 40, {"Creativity":4,"Through passing":3,"Goal threat":3}),
}


def source_rows(db, rows):
    by_scope = {(r[3].code, normalize(r[2].name), r[1].id):r[0] for r in rows}
    ids = dict(db.execute(select(ExternalPlayerIdentity.external_id, ExternalPlayerIdentity.player_id)
              .join(DatasetProvider).where(DatasetProvider.code=="fbref-kaggle")).all())
    with open("data/raw/transfermarket/clubs.csv",encoding="utf-8-sig",newline="") as stream:
        clubs = {r["club_id"]:normalize(r["name"]) for r in csv.DictReader(stream)}
    aliases = {c:{normalize(k):v for k,v in load_mappings(Path(f"data/review/{c}-mappings.json"))[0].items()} for c in LEAGUES}
    codes = {normalize(name):code for code,names in LEAGUES.items() for name in names[:2]}
    matched, counts = {}, Counter()
    with open("data/raw/fbref/players_data-2024_2025.csv",encoding="utf-8-sig",newline="") as stream:
        for r in csv.DictReader(stream):
            league, club = codes.get(normalize(r["Comp"])), normalize(r["Squad"])
            if not league or re.fullmatch(r"\d+ (?:squads?|clubs?|teams?)",club):
                counts["outside_stint_scope"] += 1
                continue
            club = clubs.get(aliases[league].get(club),club)
            year = int(float(r["Born"])) if r["Born"] else None
            stats = by_scope.get((league,club,ids.get(performance_stint_id(r["Player"],year,club))))
            if stats is None:
                counts["unmapped_rows"] += 1
                continue
            counts["duplicate_stints"] += stats.id in matched
            matched[stats.id] = r
            stored = stats.metric_observations or {}
            positions = [POSITIONS[p] for p in r["Pos"].split(",") if p in POSITIONS]
            counts["raw_mismatch"] += position_observations(r) != {k:v for k,v in stored.items() if not k.startswith("_")}
            counts["minutes_mismatch"] += int(r["Min"]) != stats.minutes
            counts["position_mismatch"] += positions != (stored.get("_recorded_positions") or [])
    return matched, counts


def distribution(values, total):
    frequencies = Counter(values)
    q = np.percentile(values,[5,25,50,75,95])
    iqr = q[3]-q[1]
    return dict(observed=len(values),missing_pct=100*(total-len(values))/total,
                min=min(values), max=max(values), mean=float(np.mean(values)), median=float(q[2]),
                sd=float(np.std(values)),p05=float(q[0]),p25=float(q[1]),p75=float(q[3]),p95=float(q[4]),
                tied_values=sum(n for n in frequencies.values() if n>1),
                tied_groups=sum(n>1 for n in frequencies.values()),zero=frequencies.get(0,0),
                iqr_flags=sum(bool(v<q[1]-1.5*iqr or v>q[3]+1.5*iqr) for v in values))


def correlation(x,y):
    if len(x)<3 or len(set(x))<2 or len(set(y))<2:
        return None
    return float(spearmanr(x,y).statistic)


def prepare(attrs, data):
    keys=sorted({k for metric in attrs.values() for k in metric})
    references={key:sorted(values[key] for values in data.values() if values.get(key) is not None) for key in keys}
    metrics={}
    for key,series in references.items():
        direction=METRICS[key].direction if key in METRICS else "lower" if key=="loss_rate" else "higher"
        metrics[key]={v:metric_percentile(v,series,direction) for v in set(series)}
    minimum = max(MIN_COHORT, (len(data)+1)//2)
    by_profile={pid:{name:sum(metrics[key][values[key]] for key in keys)/len(keys)
                     for name,keys in attrs.items()
                     if all(values.get(key) is not None and len(references[key]) >= minimum for key in keys)}
                for pid,values in data.items()}
    return by_profile,references


def ranks(attributes, priorities, profiles, allowed):
    weights=normalized_weights(priorities)
    result=[(pid,sum(scores[a]*w for a,w in weights.items()))
            for pid,scores in attributes.items() if pid in allowed and weights.keys()<=scores.keys()]
    result.sort(key=lambda item:(-item[1],-profiles[item[0]]["minutes"],item[0]))
    seen=set()
    ranked=[]
    for pid,score in result:
        player=profiles[pid]["identity"]
        if player not in seen:
            ranked.append([pid,score])
            seen.add(player)
    return dict(eligible=len(allowed), scored_profiles=len(result), ranking=ranked)


def compare(base,other,profiles):
    a,b=({profiles[p]["identity"]:i for i,(p,_) in enumerate(x["ranking"],1)} for x in (base,other))
    pairs=a.keys()&b.keys()
    changes=sorted(((name,b[name]-a[name]) for name in pairs),key=lambda x:(-abs(x[1]),x[0]))
    return dict(before=base["scored_profiles"],after=other["scored_profiles"],
                overlap=[len({profiles[p]["identity"] for p,_ in base["ranking"][:n]} &
                             {profiles[p]["identity"] for p,_ in other["ranking"][:n]}) for n in (10,25)],
                rank_rho=correlation([a[k] for k in sorted(pairs)],[b[k] for k in sorted(pairs)]),
                common=len(pairs),rank_swings=changes[:5])


def audit(diagnose=None):
    start=perf_counter()
    OUT.mkdir(parents=True,exist_ok=True)
    with Session(database_engine()) as db:
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        rows=db.execute(performance_query().where(Season.label==SEASON).order_by(PlayerSeasonStats.id)).all()
        source,checks=source_rows(db,rows)
        historical=start_counts(db,[r[0].id for r in rows])
        chosen=valuation_provider_code(db)
        valuation=eligible_observation(chosen,CUTOFF)
        valued={p:(int(v),d.isoformat()) for p,v,d in db.execute(select(Player.id,valuation.c.amount_eur,valuation.c.observed_on).join(valuation,true()))}
        profile={r[0].id:dict(name=r[1].display_name,identity=r[1].id,club=r[2].name,league=r[3].name,
                            league_id=r[3].id,minutes=r[0].minutes, age=r[4].ends_on.year-r[1].birth_year if r[1].birth_year else None,
                            value=valued.get(r[1].id)) for r in rows}
        roles={r[0].id:resolve_role(r[0],historical.get(r[0].id,{})) for r in rows}
        briefs={name:dict(position=family,max_age=age,max_value_eur=budget*1_000_000,priorities=weights)
                for name,(family,age,budget,weights) in BRIEFS.items()}
        hard_ids={}
        for name,q in briefs.items():
            filters=SearchFilters(max_age=q["max_age"],max_value_eur=q["max_value_eur"],min_minutes=900,
                                  valuation_provider=chosen,valuation_as_of=CUTOFF)
            statement,_=filtered_performances(filters)
            hard_ids[name]={r[0].id for r in db.execute(statement.where(Season.label==SEASON))}
        audit=dict(snapshot=fingerprint(rows),counts=checks,source_matches=len(source),profiles=len(rows),
                   players=len({r[1].id for r in rows}),leagues=sorted({r[3].name for r in rows}),
                   definitions=ATTRIBUTES,provider=chosen,families={},experiments={},briefs={})
    active={k for attrs in ATTRIBUTES.values() for keys in attrs.values() for k in keys}
    invalid=Counter()
    for stats,*_ in rows:
        for key in active:
            m=METRICS[key]
            value=m.value(stats.metric_observations or {},stats.minutes)
            if value is None: continue
            if not value.is_finite() or m.unit=="%" and not 0<=value<=100 or m.operation=="rate" and value<0 and key!="psxg":
                invalid[key]+=1
    audit["invalid_metrics"]=invalid
    audit["keeper_field_scope"] = {
        key: dict(Counter(stats.position for stats,*_ in rows
                         if METRICS[key].value(stats.metric_observations or {},stats.minutes) is not None))
        for key in ("psxg","launched","sweeps","crosses_stopped")
    }
    for family,attrs in ATTRIBUTES.items():
        keys={k for values in attrs.values() for k in values}
        eligible=[r[0] for r in rows if r[0].minutes>=900 and assess_compatibility(family,roles[r[0].id]).eligible]
        cohort={r.id:observed_values(r,keys) for r in eligible}
        for pid in cohort:
            profile[pid]["role_evidence"]=roles[pid].model_dump()
        base,refs=prepare(attrs,cohort)
        ids=set(cohort)
        assert all(len(ref)>=max(5,(len(ids)+1)//2) for ref in refs.values())
        output=dict(cohort=len(ids),metrics={},attrs={},correlations=[],attribute_correlations=[],subsets={},constraints={})
        exposure_columns = {
            "shots": ("Sh",), "aerial_attempts": ("Won","Lost_stats_misc"),
            "total_touches": ("Touches",), "pass_attempts": ("Att",),
            "keeper_shots_on_target_against": ("SoTA",), "keeper_launch_attempts": ("Att_stats_keeper_adv",),
        }
        output["exposure"]={}
        for name,columns in exposure_columns.items():
            totals=[sum(float(source[pid][column]) for column in columns)
                    for pid in ids if all(source[pid].get(column) for column in columns)]
            if totals:
                output["exposure"][name]={**distribution(totals,len(ids)),
                                           "below":{n:sum(x<n for x in totals) for n in (5,10,20,30,50)}}
        for key,ref in refs.items():
            available=list(float(n) for n in ref)
            all_values=[METRICS[key].value(r.metric_observations or {},r.minutes) for r in eligible]
            output["metrics"][key]={**distribution(available,len(ids)),
                                    "source_missing":sum(v is None for v in all_values),
                                    "exposure_excluded":sum(v is not None for v in all_values)-len(ref)}
        for name,measures in attrs.items():
            missing=exposure=0
            for r in eligible:
                if any(METRICS[k].value(r.metric_observations or {},r.minutes) is None for k in measures):
                    missing+=1
                elif name not in base[r.id]:
                    exposure+=1
            output["attrs"][name]=dict(metrics=measures,eligible=len(ids),missing=missing,exposure=exposure,
                                       remaining=len(ids)-missing-exposure)
        for first,second in combinations(keys,2):
            pairs=[(float(v[first]),float(v[second])) for v in cohort.values()
                   if v.get(first) is not None and v.get(second) is not None]
            if pairs:
                rho=correlation(*zip(*pairs))
                output["correlations"].append([first,second,len(pairs),rho,
                      any(first in group and second in group for group in attrs.values())])
        for first,second in combinations(attrs,2):
            pairs=[(v[first],v[second]) for v in base.values() if first in v and second in v]
            if pairs: output["attribute_correlations"].append([first,second,len(pairs),correlation(*zip(*pairs))])
        for count in range(1,len(attrs)+1):
            for subset in combinations(attrs,count):
                result=ranks(base,dict.fromkeys(subset,4),profile,ids)
                output["subsets"][" | ".join(subset)]=result
        output["balanced_all"]=ranks(base,dict.fromkeys(attrs,2),profile,ids)
        # Two alternating priorities per family, retaining all active attributes.
        output["contrast"]=[ranks(base,{name:4 if i%2==favor else 1 for i,name in enumerate(attrs)},profile,ids)
                            for favor in (0,1)]
        for name,q in briefs.items():
            if q["position"]==family:
                result=ranks(base,q["priorities"],profile,ids&hard_ids[name])
                audit["briefs"][name]=result
        # A league selection changes the percentile reference population as well as candidate scope.
        for league in LEAGUES:
            subset={pid:cohort[pid] for pid in ids if profile[pid]["league"]==LEAGUES[league][1]}
            values,league_refs=prepare(attrs,subset)
            if all(len(s)>=max(5,(len(subset)+1)//2) for s in league_refs.values()):
                allowed={p for p in subset if profile[p]["age"] is not None and profile[p]["age"]<=28
                         and profile[p]["value"] and profile[p]["value"][0]<=40_000_000}
                output["constraints"][league]=dict(cohort=len(subset),**ranks(values,dict.fromkeys(attrs,2),profile,allowed))
        audit["families"][family]=output
        variants={}
        if family=="st":
            for pid,values in cohort.items():
                raw=source[pid]
                minutes=Decimal(raw["Min"])
                goals=Decimal(raw["G-PK"]) if raw["G-PK"] else None
                shots=Decimal(raw["Sh"]) if raw["Sh"] else None
                values["npg"]=goals*90/minutes if goals is not None else None
                for min_shots in (20,30,50):
                    values[f"conv{min_shots}"]=goals*100/shots if goals is not None and shots and shots>=min_shots else None
            variants={"rename_only":attrs,
                      "output":{**attrs,"Finishing":("npg",)},
                      "output_residual":{**attrs,"Finishing":("npg","finishing")},
                      **{f"conversion_{n}":{**attrs,"Finishing":(f"conv{n}",)} for n in (20,30,50)},
                      "separate":{**attrs,"Goalscoring output":("npg",)}}
            output["experimental_covariance"]={k:correlation(*zip(*[
                (float(v[k]),float(v["npxg"])) for v in cohort.values()
                if v.get(k) is not None and v.get("npxg") is not None]))
                for k in ("npg","finishing","conv30")}
        if "Possession retention" in attrs:
            for pid,values in cohort.items():
                raw=source[pid]
                touches=Decimal(raw["Touches"]) if raw["Touches"] else None
                values["loss_rate"]=Decimal(raw["Dis"])*100/touches if touches and raw["Dis"] else None
            variants["touch_adjusted_dispossessions"]={**attrs,"Possession retention":("loss_rate",)}
        if "Aerial ability" in attrs:
            for pid,values in cohort.items():
                raw = source[pid]
                won, lost = raw["Won"], raw["Lost_stats_misc"]
                attempts = float(won) + float(lost) if won and lost else 0
                values["aerial20"] = values.get("aerial") if attempts >= 20 else None
            variants["aerial_exposure_20"]={**attrs,"Aerial ability":("aerial20",)}
        if "Dribbling" in attrs:
            variants["take_on_volume_only"]={**attrs,"Dribbling":("takeons",)}
        audit["experiments"][family]={}
        for label, variant in variants.items():
            started=perf_counter()
            alternative,alternative_references=prepare(variant,cohort)
            priorities=dict.fromkeys(variant,4)
            comparison=compare(output["balanced_all"],ranks(alternative,priorities,profile,ids),profile)
            paired=[(name,q["priorities"],ids&hard_ids[name]) for name,q in briefs.items() if q["position"]==family]
            if family=="st":
                paired += [(f"striker diagnostic: {name}",dict.fromkeys(name.split(" | "),4),ids) for name in output["subsets"]
                           if set(name.split(" | "))<={"Finishing","Goal threat","Aerial ability"}]
            for attribute in ("Finishing","Possession retention","Aerial ability","Dribbling"):
                if attribute in attrs:
                    paired.append((attribute+" only",{attribute:4},ids))
            comparisons={}
            for name,w,allowed in paired:
                previous=ranks(base,w,profile,allowed)
                revised=ranks(alternative,w,profile,allowed)
                comparisons[name]={**compare(previous,revised,profile),"baseline":previous,"alternative":revised,
                                   "elapsed_ms":(perf_counter()-started)*1000}
            if label=="separate":
                old_weights={"Finishing":4,"Goal threat":4,"Aerial ability":4}
                st_priorities={"Finishing":2,"Goalscoring output":2,"Goal threat":4,"Aerial ability":4}
                unchanged=ranks(base,old_weights,profile,ids)
                separate=ranks(alternative,st_priorities,profile,ids)
                comparisons["separate attribute, same combined weight"]={**compare(unchanged,separate,profile),
                        "baseline":unchanged,"alternative":separate}
            audit["experiments"][family][label]=dict(all_active=comparison,cases=comparisons,
                                                     metric_coverage={k:len(v) for k,v in alternative_references.items()},
                                                     scores=alternative,elapsed_ms=(perf_counter()-started)*1000)
        output["attribute_scores"]=base
        output["raw_values"]={p:{k:float(v) if v is not None else None for k,v in vs.items()} for p,vs in cohort.items()}
    audit["elapsed_seconds"]=perf_counter()-start
    with gzip_open(OUT/"full-population.json.gz","wt",encoding="utf8") as stream:
        json.dump(dict(audit=audit,profiles=profile),stream,ensure_ascii=False,allow_nan=False)
    print({f:(r["cohort"],len(r["subsets"])) for f,r in audit["families"].items()},
          audit["counts"],audit["invalid_metrics"],round(audit["elapsed_seconds"],2))
    reported=[(pid,p) for pid,p in profile.items() if diagnose and normalize(p["name"])==normalize(diagnose)]
    for pid,p in reported:
        print(p, {k:source[pid][k] for k in ("Min","G-PK","npxG","Won%","Won","Lost_stats_misc","Sh","Touches","Dis")})
        for family, family_results in audit["families"].items():
            for name,result in family_results["subsets"].items():
                match = next(((i,s) for i,(j,s) in enumerate(result["ranking"],1) if j==pid),None)
                if match and (len(name.split(" | ")) == 1 or family == "st"
                              and set(name.split(" | ")) <= {"Finishing","Goal threat","Aerial ability"}):
                    print(family,name,match)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnose", help="Print the raw observations and diagnostic ranks for a player name.")
    audit(parser.parse_args().diagnose)
