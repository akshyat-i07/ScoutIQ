"""Clearly fictional records for offline Phase 1A verification."""

STATS = """Player,Born,Nation,Squad,Comp,Pos,Min,Gls,Ast,xG
Ana Ficción,2000,es ESP,Fiction FC,eng Premier League,MF,1800,0,4,1.5
Ana Ficción,2000,es ESP,Example Town,eng Premier League,MF,450,0,,0
Bea Inventd,2001,eng ENG,Fiction FC,eng Premier League,DF,1400,,,
Cora Unknown,,eng ENG,Example Town,eng Premier League,FW,900,,,
Dan Duplicate,2002,eng ENG,Fiction FC,eng Premier League,FW,600,,,
Eli Stale,2003,eng ENG,Example Town,eng Premier League,GK,450,,,
Flo Missing,2004,eng ENG,Example Town,eng Premier League,DF,1200,,,
"""
PLAYERS = """player_id,name,first_name,last_name,date_of_birth,country_of_citizenship
1,Ana Ficcion,Ana,Ficcion,2000-01-02,Spain
2,Bea Invented,Bea,Invented,2001-02-03,England
3,Dan Duplicate,Dan,Duplicate,2002-03-04,England
4,Dan Duplicate,Dan,Duplicate,2002-04-05,England
5,Eli Stale,Eli,Stale,2003-05-06,England
6,Flo Missing,Flo,Missing,2004-06-07,England
"""
CLUBS = """club_id,name
10,Fiction FC
11,Example Town
"""
GAMES = """game_id,competition_id,season,date
100,GB1,2024,2024-10-11
101,GB1,2024,2025-03-15
"""
APPEARANCES = """player_id,player_club_id,game_id,competition_id
1,10,100,GB1
1,11,101,GB1
2,10,100,GB1
3,10,100,GB1
4,10,100,GB1
5,11,101,GB1
6,11,101,GB1
"""
VALUATIONS = """player_id,date,market_value_in_eur
1,2025-05-30,17000000
1,2025-06-03,20000000
5,2024-07-01,3000000
"""

