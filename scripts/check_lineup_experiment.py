"""Local parity and hard-filter checks for both evaluation versions."""
import json
from sqlalchemy import text
from sqlalchemy.orm import Session

from scoutiq_api.queries import filtered_performances, valuation_provider_code
from scoutiq_api.schemas import SearchFilters
from scoutiq_db.config import database_engine
from scoutiq_db.models import Competition, PlayerSeasonStats
from scripts.audit_lineup_profiles import load_profile_rows
from scripts.audit_lineup_source import OUT
from scripts.similarity_experiment import evaluate, v1
from scripts.similarity_v3 import historical_role


def main():
    evidence=json.loads((OUT/"player-positions.json").read_text(encoding="utf8"))["profiles"]
    cases = [
        ("Cubarsi Bundesliga under 25",726,{"L1"},dict(max_age=25)),
        ("Cucurella budget and age",114,{"GB1","L1"},
         dict(min_age=20,max_age=30,max_value_eur=60_000_000,valuation_as_of="2025-05-30")),
        ("Cucurella restrictive zero",114,{"L1"},
         dict(min_age=18,max_age=18,max_value_eur=1,valuation_as_of="2025-05-30")),
        ("Cucurella club",114,{"GB1"},dict(club_id=13)),
    ]
    output={}
    with Session(database_engine()) as database:
        database.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        rows=load_profile_rows(database)
        for name,profile_id,leagues,requested in cases:
            target=next(row for row in rows if row[0].id==profile_id)
            filters=SearchFilters(**requested, valuation_provider=valuation_provider_code(database)
                                  if "max_value_eur" in requested else None)
            query,_=filtered_performances(filters)
            eligible={r[0].id for r in database.execute(query.where(
                Competition.code.in_(leagues),PlayerSeasonStats.minutes>=900))}
            scoped=[r for r in rows if r[3].code in (leagues|{target[3].code})]
            for label,kwargs in (("v1",{}),("v3",{"role_resolver":lambda p:historical_role(p,evidence[str(p.id)])})):
                def run():
                    return next(evaluate(scoped,v1,reference_ids={profile_id},recruitment_ids=eligible,**kwargs))
                result=run()
                current={mode:data["results"] for mode,data in result["modes"].items()}
                previous={mode:data["results"] for mode,data in run()["modes"].items()}
                assert current==previous
                for mode,recommendations in current.items():
                    assert all(row["id"] in eligible for row in recommendations)
                    assert len({r["player_id"] for r in recommendations})==len(recommendations)
                output[name,label]=current
    (OUT/"filtered-cases.json").write_text(json.dumps({f"{k[0]} / {k[1]}":v for k,v in output.items()},ensure_ascii=False),
                                           encoding="utf8")
    for case,modes in output.items():
        print(case, {mode:[r["name"] for r in recs] for mode,recs in modes.items()})


if __name__=="__main__":
    main()
