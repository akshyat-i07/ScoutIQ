"""Compare two local full-snapshot similarity evaluations without external labels."""
import argparse
from collections import Counter, defaultdict
from gzip import open as gzip_open
import json
from statistics import mean, median


def load(path):
    with gzip_open(path, "rt", encoding="utf8") as stream:
        metadata = json.loads(next(stream))["metadata"]
        return metadata, {r["profile_id"]: r for line in stream if (r := json.loads(line))}


def compare(baseline, experiment):
    old_meta, old = load(baseline)
    new_meta, new = load(experiment)
    inputs = {"database", "identities", "valuations", "snapshot", "min_minutes", "top_k", "leagues", "weights"}
    assert {k:old_meta[k] for k in inputs} == {k:new_meta[k] for k in inputs}
    assert old.keys() == new.keys()
    summaries = {}
    for mode in old_meta["weights"]:
        totals = Counter()
        strata = defaultdict(Counter)
        diagnostics = []
        timings = [[], []]
        for key, previous in old.items():
            revised = new[key]
            a, b = [r["modes"].get(mode, {}) for r in (previous,revised)]
            prior, current = [r.get("results",[]) for r in (a,b)]
            old_ids, new_ids = [{r["player_id"] for r in x} for x in (prior,current)]
            totals["changed_orders"] += [r["id"] for r in prior] != [r["id"] for r in current]
            totals["lost_all"] += bool(prior) and not current
            totals["lost_at_least_one"] += len(current) < len(prior)
            totals["recovered"] += not prior and bool(current)
            for group in (previous["league"], previous["position"], previous["role"]["template"] or "unresolved",
                          previous["role"]["basis"]):
                strata[group]["profiles"] += 1
                strata[group]["old_nonempty"] += bool(prior)
                strata[group]["new_nonempty"] += bool(current)
                strata[group]["old_count"] += len(prior)
                strata[group]["new_count"] += len(current)
            for index, (tag, result, rows) in enumerate((("v1",a,prior),("v2",b,current))):
                if "elapsed_ms" in result:
                    timings[index].append(result["elapsed_ms"])
                for count in (1,5,10):
                    totals[f"{tag}_at_least_{count}"] += len(rows)>=count
                totals[f"{tag}_cross_league"] += sum(not r["league_match"] for r in rows)
                totals[f"{tag}_cross_league_ahead_of_same"] += any(
                    not first["league_match"] and any(later["league_match"] for later in rows[i+1:])
                    for i,first in enumerate(rows))
                totals[f"{tag}_unexplained_empty"] += not rows and not (previous if index == 0 else revised)["reason"]
                for flag, count in result.get("warnings",{}).items():
                    totals[f"{tag}_{flag}"] += count
                    diagnostics.append(dict(profile_id=key, mode=mode, version=tag, flag=flag, count=count))
            if mode == "balanced" and old_ids != new_ids:
                diagnostics.append(dict(profile_id=key, name=previous["name"],
                                        removed=[r for r in prior if r["player_id"] not in new_ids],
                                        added=[r for r in current if r["player_id"] not in old_ids]))
        totals["v1_zero_reasons"] = dict(Counter(r["reason"] for r in old.values() if r["reason"]))
        totals["v2_zero_reasons"] = dict(Counter(r["reason"] for r in new.values() if r["reason"]))
        totals["timing_ms"] = [
            dict(median=median(times), p95=sorted(times)[int(.95*(len(times)-1))]) for times in timings]
        for tag, records in (("v1",old),("v2",new)):
            evidence = [r for search in records.values()
                        for r in search["modes"].get(mode,{}).get("results",[])]
            totals[f"{tag}_mean_style"] = mean(r["style"] for r in evidence)
            totals[f"{tag}_mean_agreement"] = mean(r["agreement"] for r in evidence)
        summaries[mode] = dict(totals=totals, strata=strata, diagnostics=diagnostics)
    return summaries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("experiment")
    parser.add_argument("report")
    args = parser.parse_args()
    summaries = compare(args.baseline,args.experiment)
    with open(args.report, "w", encoding="utf8") as output:
        json.dump(summaries,output,ensure_ascii=False)
    for mode, summary in summaries.items():
        print(mode, dict(summary["totals"]))
