"""Import independently audited domestic starting observations into PostgreSQL."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import file_digest
import json

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from scoutiq_api.position_evidence import FAMILIES
from scoutiq_db.config import database_engine
from scoutiq_db.models import DatasetProvider, ExternalPlayerIdentity, LineupStart
from scoutiq_ingest.matching import normalize
from scripts.audit_lineup_profiles import load_profile_rows
from scripts.audit_lineup_source import OUT, ROOT, in_scope, read
from scripts.similarity_experiment import fingerprint


def merge_starts(session, records):
    expected = {(r["profile_id"],r["external_game_id"]):
                (r["match_date"],r["position"],r["match_minutes"],r["source_digest"]) for r in records}
    if len(expected) != len(records):
        raise ValueError("The validated batch contains duplicate starts.")
    if not records:
        return 0
    # Do not overwrite conflicting evidence from a different source release.
    for start in session.scalars(select(LineupStart).where(LineupStart.profile_id.in_(
            sorted({row["profile_id"] for row in records})))):
        actual = (start.match_date,start.position,start.match_minutes,start.source_digest)
        if expected.get((start.profile_id,start.external_game_id)) != actual:
            raise ValueError("Existing lineup evidence differs from the validated batch.")
    inserted = 0
    for offset in range(0,len(records),1000):
        statement = (insert(LineupStart).values(records[offset:offset+1000]).on_conflict_do_nothing()
                     .returning(LineupStart.profile_id))
        inserted += len(session.scalars(statement).all())
    for start in session.scalars(select(LineupStart).where(LineupStart.profile_id.in_(
            sorted({row["profile_id"] for row in records})))):
        actual = (start.match_date,start.position,start.match_minutes,start.source_digest)
        if expected.get((start.profile_id,start.external_game_id)) != actual:
            raise ValueError("Imported lineup evidence differs from the validated batch.")
        del expected[start.profile_id,start.external_game_id]
    if expected:
        raise ValueError("Some validated lineup observations are absent after import.")
    return inserted


def main():
    source=json.loads((OUT/"scoped-starts.json").read_text(encoding="utf8"))
    audited=json.loads((OUT/"player-positions.json").read_text(encoding="utf8"))
    with (ROOT/"game_lineups.csv").open("rb") as stream:
        digest=file_digest(stream,"sha256").hexdigest()
    source_report=json.loads((OUT/"source-audit.json").read_text(encoding="utf8"))
    pinned="06af8b0fcffc675eb2dc6363f185caad0ffb6835d018004dcc9a0eb1c5a50145"
    if digest != source_report.get("lineup_sha256",pinned):
        raise ValueError("The lineup file differs from the audited release. Rebuild the audit artifacts.")
    games={r["game_id"]:r for r in read("games") if in_scope(r)}
    clubs=defaultdict(set)
    for club in read("clubs"):
        clubs[normalize(club["name"])].add(club["club_id"])
    with Session(database_engine()) as session, session.begin():
        session.execute(text("SELECT pg_advisory_xact_lock(202425, 3)"))
        rows=load_profile_rows(session)
        if fingerprint(rows)!=audited["snapshot"]:
            raise ValueError("Active performance profiles differ from the audited snapshot.")
        links=defaultdict(set)
        for internal,external in session.execute(select(ExternalPlayerIdentity.player_id,ExternalPlayerIdentity.external_id)
                .join(DatasetProvider).where(DatasetProvider.code=="transfermarkt-kaggle")):
            links[internal].add(external)
        keys={}
        for stats,player,club,league,*_ in rows:
            profile=audited["profiles"][str(stats.id)]
            source_player,source_club=profile["tm_id"],profile["tm_club"]
            if source_player is None or source_club is None:
                continue
            if links[player.id]!={source_player} or clubs[normalize(club.name)]!={source_club}:
                raise ValueError("Historical identity or club no longer matches the audited evidence.")
            scope=source_player,source_club,league.code
            if scope in keys:
                raise ValueError("Ambiguous club-season stint in the import batch.")
            keys[scope]=stats.id
        records=[]
        counts=defaultdict(Counter)
        for player,club,league,game,pos,minutes in source["starts"]:
            profile=keys.get((player,club,league))
            if profile is None:
                continue
            match=games[game]
            if match["competition_id"]!=league or club not in (match["home_club_id"],match["away_club_id"]) or pos not in FAMILIES or minutes<=0:
                raise ValueError("Invalid audited starting observation.")
            records.append(dict(profile_id=profile,external_game_id=int(game),match_date=date.fromisoformat(match["date"]),
                                position=pos,match_minutes=minutes,source_digest=digest))
            counts[profile][pos]+=1
        if any(counts[int(pid)] != Counter(item["starts"]) for pid,item in audited["profiles"].items()):
            raise ValueError("The batch does not reconcile to the audited position distributions.")
        inserted=merge_starts(session,records)
    print(f"Validated {len(records)} starts across {sum(bool(c) for c in counts.values())} profiles. Inserted {inserted}.")


if __name__=="__main__":
    main()
