"""Build scoped position evidence artifacts with existing PostgreSQL identities."""
from collections import Counter, defaultdict
import gzip
import json

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from scoutiq_api.analysis_roles import resolve_role
from scoutiq_api.queries import performance_query
from scoutiq_db.config import database_engine
from scoutiq_db.models import DatasetProvider, ExternalPlayerIdentity, PlayerSeasonStats, Season
from scoutiq_ingest.matching import normalize
from scoutiq_ingest.metrics import METRICS

from scripts.audit_lineup_source import OUT, read
from scripts.similarity_experiment import fingerprint

from scoutiq_api.position_evidence import summarize_positions


def load_profile_rows(session):
    return session.execute(performance_query().where(Season.label=="2024-25").order_by(PlayerSeasonStats.id)).all()


def main():
    source=json.loads((OUT/"scoped-starts.json").read_text(encoding="utf8"))
    per_key=defaultdict(list)
    for pid,cid,league,game,pos,minutes in source["starts"]:
        per_key[pid,cid,league].append((game,pos,minutes))
    conflicts=Counter((p,c,l) for p,c,l,g in source["conflicts"])
    # Match the historical league-qualified club key constructed by the importer.
    clubs=defaultdict(set)
    for r in read("clubs"):
        clubs[normalize(r["name"])].add(r["club_id"])
    with Session(database_engine()) as db:
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        rows=load_profile_rows(db)
        links=defaultdict(set)
        for player,external in db.execute(select(ExternalPlayerIdentity.player_id,ExternalPlayerIdentity.external_id)
                .join(DatasetProvider).where(DatasetProvider.code=="transfermarkt-kaggle")):
            links[player].add(external)
    snapshot=fingerprint(rows)
    missing_role = set()
    historical_run = OUT.parent / "similarity-v1.jsonl.gz"
    if historical_run.is_file():
        with gzip.open(historical_run,"rt",encoding="utf8") as stream:
            baseline=json.loads(next(stream))["metadata"]
            if snapshot == baseline["snapshot"]:
                missing_role={r["profile_id"] for l in stream if (r:=json.loads(l))["reason"]=="reference_role_evidence"}
    output={}
    for stats,player,club,league,season,*_ in rows:
        external=next(iter(links[player.id])) if len(links[player.id])==1 else None
        possible=clubs[normalize(club.name)]
        match=next(iter(possible)) if len(possible)==1 else None
        entries=per_key[external,match,league.code]
        positions=Counter(p for _,p,_ in entries)
        conflict=conflicts[external,match,league.code]
        role=resolve_role(stats)
        evidence = summarize_positions(positions, role.template)
        quality = "conflicting" if conflict else evidence.confidence
        primary = None if conflict else evidence.primary_family
        compatible = [] if conflict else sorted(evidence.families)
        total=sum(positions.values())
        output[stats.id]=dict(profile_id=stats.id,player_id=player.id,tm_id=external,tm_club=match,
                              name=player.display_name,club=club.name,league=league.name,season=season.label,
                              minutes=stats.minutes,broad=stats.position,v1=role.template,v1_basis=role.basis,
                              starts=positions,shares={k:v/total for k,v in positions.items()},sample=total,
                              confidence=quality,primary_family=primary,
                              primary_position=evidence.primary_position,
                              secondary_positions=[item.position for item in evidence.distribution
                                                   if item.established and item.position != evidence.primary_position],
                              compatible=compatible,conflicts=conflict,v1_conflict=bool(primary and role.template not in compatible),
                              reason=None if primary else "missing_external_identity" if not external else
                              "ambiguous_historical_club" if not match else quality,missing_role_v1=stats.id in missing_role,
                              associated_match_minutes=dict((p,sum(m for _,label,m in entries if label==p)) for p in positions))
    (OUT/"player-positions.json").write_text(json.dumps(dict(snapshot=snapshot,profiles=output),ensure_ascii=False),encoding="utf8")
    print("snapshot",snapshot,"profiles",len(rows),"unique",len({r[0].player_id for r in rows}),"metric registry",len(METRICS))
    for group, subset in (("all",list(output.values())),
                          ("linked",[p for p in output.values() if p["tm_id"]]),
                          ("900",[p for p in output.values() if p["minutes"]>=900]),
                          ("missing V1 role",[p for p in output.values() if p["missing_role_v1"]])):
        print(group,len(subset),"starts",sum(bool(p["sample"]) for p in subset),"confidence",
              Counter(p["confidence"] for p in subset),"mapped clubs",sum(bool(p["tm_club"]) for p in subset),
              "multi label",sum(len(p["starts"])>1 for p in subset),"V1 conflicts",sum(p["v1_conflict"] for p in subset))


if __name__=="__main__":
    main()
