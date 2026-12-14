"""Stream the pinned local exports. No database writes."""
import csv
from hashlib import file_digest
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
from sys import intern
from time import perf_counter

ROOT = Path("data/raw/transfermarket")
OUT = Path(".phase2/lineup-audit")
LEAGUES = {"GB1", "ES1", "L1", "IT1", "FR1"}


def read(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def key(g,p,c):
    return int(g)<<64 | int(p)<<32 | int(c)


def recorded_start(flags, minutes):
    if len(flags) == 1 and minutes is not None and minutes > 0:
        kind, position = next(iter(flags))
        if kind == "starting_lineup" and position:
            return position
    return None


def in_scope(game):
    return game["season"] == "2024" and game["competition_id"] in LEAGUES


def audit():
    start = perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    players = {r["player_id"]:r["sub_position"] for r in read("players")}
    clubs = {r["club_id"] for r in read("clubs")}
    games = {r["game_id"]:r for r in read("games")}
    scope = {g:r for g,r in games.items() if in_scope(r)}
    inventory = {p.name:dict(bytes=p.stat().st_size,columns=list(next(read(p.stem)))) for p in ROOT.glob("*.csv")}
    apps, scoped_apps = set(), {}
    counts, scoped_counts = Counter(), Counter()
    for a in read("appearances"):
        g,p,c = a["game_id"],a["player_id"],a["player_club_id"]
        k = key(g,p,c)
        apps.add(k)
        if g in scope:
            game = scope[g]
            if (a["date"],a["competition_id"]) != (game["date"],game["competition_id"]) or c not in (game["home_club_id"],game["away_club_id"]):
                scoped_counts["appearance_join_conflict"] += 1
                continue
            minutes = int(a["minutes_played"])
            if k in scoped_apps:
                scoped_counts["duplicate_appearance"] += 1
                if scoped_apps[k] != minutes:
                    scoped_apps[k] = -1
            else:
                scoped_apps[k] = minutes
    positions, kinds = Counter(), Counter()
    positions_by_type, coverage = defaultdict(Counter), defaultdict(Counter)
    ids, seen, conflicts = set(), {}, set()
    pu,gu,cu = set(),set(),set()
    detailed = defaultdict(set)
    earliest,latest = "9999",""
    for r in read("game_lineups"):
        g,p,c = r["game_id"],r["player_id"],r["club_id"]
        pos,kind,day = r["position"],r["type"],r["date"]
        counts["rows"] += 1
        try:
            date.fromisoformat(day)
        except ValueError:
            counts["malformed_date"] += 1
        else:
            earliest,latest=min(earliest,day),max(latest,day)
        positions[pos]+=1; kinds[kind]+=1; positions_by_type[kind][pos]+=1
        pu.add(p); gu.add(g); cu.add(c)
        lid=r["game_lineups_id"]
        try:
            token=bytes.fromhex(lid)
            if len(token)!=16: counts["malformed_id"]+=1
        except ValueError:
            counts["malformed_id"]+=1
            token=lid
        if token in ids: counts["duplicate_id_rows"]+=1
        ids.add(token)
        k=key(g,p,c)
        pos=intern(pos)
        if k in seen:
            counts["duplicate_player_game_club_rows"]+=1
            if seen[k]!=pos: conflicts.add(k)
        else:
            seen[k]=pos
        for name, value, lookup in (("player",p,players),("club",c,clubs),("game",g,games),("appearance_"+kind,k,apps)):
            if value not in lookup: counts["missing_"+name]+=1
        for field in ("number","team_captain"):
            if not r[field].isdigit(): counts["null_or_nonnumeric_"+field]+=1
        game=games.get(g)
        if game is None: continue
        coverage[game["season"]][game["competition_id"]]+=1
        same_date=day==game["date"]
        game_club=c in (game["home_club_id"],game["away_club_id"])
        if not same_date: counts["game_date_mismatch"]+=1
        if not game_club: counts["club_not_in_game"]+=1
        if g not in scope: continue
        scoped_counts["lineup_rows"]+=1
        if not same_date or not game_club or p not in players or c not in clubs:
            scoped_counts["lineup_join_conflict"]+=1
            continue
        minutes=scoped_apps.get(k)
        state="missing" if minutes is None else "positive" if minutes>0 else "nonpositive"
        scoped_counts[kind+"_"+state]+=1
        detailed[g,p,c].add((kind,pos))
    safe=[]
    invalid=[]
    by_game=defaultdict(Counter)
    for (g,p,c), flags in detailed.items():
        competition=scope[g]["competition_id"]
        if len(flags)!=1:
            scoped_counts["conflicting_listings"]+=1
            invalid.append((p,c,competition,g))
            continue
        minutes=scoped_apps.get(key(g,p,c))
        if pos := recorded_start(flags, minutes):
            safe.append((p,c,competition,g,pos,minutes))
            by_game[g,c][pos]+=1
    compositions=Counter()
    for (g,c), labels in by_game.items():
        game=scope[g]
        formation=game["home_club_formation"] if c==game["home_club_id"] else game["away_club_formation"]
        if sum(labels.values())==11:
            compositions[(game["competition_id"],formation,labels["Goalkeeper"])]+=1
    by_player=defaultdict(set)
    for p,c,l,g,pos,m in safe:
        by_player[p].add(pos)
    with (ROOT/"game_lineups.csv").open("rb") as stream:
        digest = file_digest(stream,"sha256").hexdigest()
    report=dict(lineup_sha256=digest,inventory=inventory,counts=counts,positions=positions,types=kinds,positions_by_type=positions_by_type,
                coverage=coverage,unique=[len(pu),len(gu),len(cu)],dates=[earliest,latest],position_conflicts=len(conflicts),
                scoped_counts=scoped_counts,scope_games=Counter(g["competition_id"] for g in scope.values()),
                supported_starts=len(safe),variable_players=sum(len(x)>1 for x in by_player.values()),
                compared_players=len(by_player),registered_disagreement=sum(pos!=players[p] for p,c,l,g,pos,m in safe),
                formations=[(*k,n) for k,n in compositions.most_common()],elapsed=perf_counter()-start)
    (OUT/"source-audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    (OUT/"scoped-starts.json").write_text(json.dumps(dict(starts=safe,conflicts=invalid)),encoding="utf8")
    print({k:v for k,v in report.items() if k not in ("inventory","coverage","positions_by_type","formations")})


if __name__=="__main__":
    audit()
