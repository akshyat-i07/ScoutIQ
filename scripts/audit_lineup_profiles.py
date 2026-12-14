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

FAMILIES = {
    "Goalkeeper": "gk", "Centre-Back": "cb", "Sweeper": "cb",
    "Left-Back": "fb", "Right-Back": "fb", "Left Wing-Back": "fb", "Right Wing-Back": "fb",
    "Defensive Midfield": "cdm", "Central Midfield": "cm", "Attacking Midfield": "cam",
    "Left Midfield": "wing", "Right Midfield": "wing", "Left Winger": "wing", "Right Winger": "wing",
    "Centre-Forward": "st", "Second Striker": "st",
}


def profile_evidence(positions, conflicts, primary_min=5, secondary_min=3, share=.20, preferred=None):
    totals = Counter()
    for label, count in positions.items():
        if label in FAMILIES:
            totals[FAMILIES[label]] += count
    count = sum(positions.values())
    primary = max(totals, key=lambda role: (totals[role], role)) if totals else None
    # Evidence for either tied family remains usable. The existing lens is
    # a deterministic tie-breaker only when the start counts support it.
    primary_set = {k for k,v in totals.items() if primary is not None and v==totals[primary]}
    if preferred in primary_set:
        primary = preferred
    supported = sorted(role for role,n in totals.items()
                       if n>=secondary_min and n/count>=share)
    if conflicts or (totals.get("gk") and len(totals)>1):
        return "conflicting", None, []
    if primary is None or totals[primary]<primary_min or primary not in supported:
        return "insufficient" if count else "missing", None, []
    return "recorded_starts", primary, supported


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
    with gzip.open(".phase2/similarity-v1.jsonl.gz","rt",encoding="utf8") as stream:
        baseline=json.loads(next(stream))["metadata"]
        missing_role={r["profile_id"] for l in stream if (r:=json.loads(l))["reason"]=="reference_role_evidence"}
    snapshot=fingerprint(rows)
    assert snapshot==baseline["snapshot"], "The active performance snapshot differs from the prior V1 audit."
    output={}
    for stats,player,club,league,season,*_ in rows:
        external=next(iter(links[player.id])) if len(links[player.id])==1 else None
        possible=clubs[normalize(club.name)]
        match=next(iter(possible)) if len(possible)==1 else None
        entries=per_key[external,match,league.code]
        positions=Counter(p for _,p,_ in entries)
        conflict=conflicts[external,match,league.code]
        role=resolve_role(stats)
        quality, primary, compatible=profile_evidence(positions,conflict,preferred=role.template)
        total=sum(positions.values())
        output[stats.id]=dict(profile_id=stats.id,player_id=player.id,tm_id=external,tm_club=match,
                              name=player.display_name,club=club.name,league=league.name,season=season.label,
                              minutes=stats.minutes,broad=stats.position,v1=role.template,v1_basis=role.basis,
                              starts=positions,shares={k:v/total for k,v in positions.items()},sample=total,
                              confidence=quality,primary_family=primary,
                              primary_position=max(positions,key=positions.get) if positions else None,
                              secondary_positions=sorted(p for p,n in positions.items() if n>=3 and n/total>=.20
                                                         and p!=max(positions,key=positions.get)),
                              compatible=compatible,conflicts=conflict,v1_conflict=bool(primary and role.template not in compatible),
                              reason=None if primary else "missing_external_identity" if not external else
                              "ambiguous_historical_club" if not match else quality,missing_role_v1=stats.id in missing_role,
                              associated_match_minutes=dict((p,sum(m for _,label,m in entries if label==p)) for p in positions))
    (OUT/"player-positions.json").write_text(json.dumps(dict(snapshot=snapshot,profiles=output),ensure_ascii=False),encoding="utf8")
    print("snapshot",snapshot,"profiles",len(rows),"unique",len({r[0].player_id for r in rows}),"metric registry",len(METRICS))
    options=((3,2,.10),(5,3,.20),(8,5,.25))
    for minimum,secondary,share in options:
        values=[profile_evidence(r["starts"],r["conflicts"],minimum,secondary,share) for r in output.values()]
        print((minimum,secondary,share), Counter(v[0] for v in values),sum(len(v[2])>1 for v in values))
    for group, subset in (("all",list(output.values())),
                          ("linked",[p for p in output.values() if p["tm_id"]]),
                          ("900",[p for p in output.values() if p["minutes"]>=900]),
                          ("missing V1 role",[p for p in output.values() if p["missing_role_v1"]])):
        print(group,len(subset),"starts",sum(bool(p["sample"]) for p in subset),"confidence",
              Counter(p["confidence"] for p in subset),"mapped clubs",sum(bool(p["tm_club"]) for p in subset),
              "multi label",sum(len(p["starts"])>1 for p in subset),"V1 conflicts",sum(p["v1_conflict"] for p in subset))


if __name__=="__main__":
    main()
