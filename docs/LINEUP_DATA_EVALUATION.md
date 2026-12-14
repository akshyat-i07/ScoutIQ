# Historical lineup data and V3 similarity evaluation

> Historical investigation. Reproduce the retired experimental commands from Git tag scoutiq-pre-lineup-integration. The live application is documented in [SIMILARITY_ENGINE.md](SIMILARITY_ENGINE.md).


## Scope and checkpoint

The previous finding about a missing lineup export applied to the files available at that time. The current local copy contains `data/raw/transfermarket/game_lineups.csv`. The active similarity algorithm remains V1. V2 and both earlier evaluation archives were preserved. The Git workspace was clean at the start of this audit at commit `6201d23287a43353c4aaef1a1cb6fbd3500ab3a2`. The tracked commit and the private SHA-256 manifest in `.phase2/lineup-audit/checkpoint.txt` identify the baseline. To recover a later edited file, compare the current copy with `git show 6201d23:path/to/file`, then selectively restore the desired changes after preserving newer work. No production rollback is needed.

The user authorized private local inspection. Third-party usage rights remain unconfirmed. Current possession and downstream licensing do not establish rights for publication, redistribution, commercial use or external AI processing. The audit did not scrape, download or send data externally. The production database was queried read-only. The active dataset fingerprint matched the earlier V1 snapshot `dac805d7a3627e84fb1df88b385cf51d124e704893329c6f21e9538db6381d19`.

## Source evidence and interpretation

The lineup file is 415,978,884 bytes with SHA-256 `06AF8B0FCFFC675EB2DC6363F185CAAD0FFB6835D018004DCC9A0EB1C5A50145`. It holds 3,179,016 records and 10 columns. The exact row count, dates 2 July 2013 through 6 July 2026 and 18 non-empty position labels are confirmed. There are 114,893 distinct source players, 81,197 games and 3,144 clubs. The lineup ID is a 32-character hex string. Date is ISO calendar text. Game, player and club identifiers are numeric strings. Player name, listing type and position are strings. Number is an optional integer field with 25,698 empty or nonnumeric rows. The captain field is numeric. The file includes 1,780,759 starter listings and 1,398,257 substitute listings.

The game relation confirms match, date and participating clubs throughout this file. The player and club dimension files omit 315,555 and 386,777 lineup rows respectively. There are zero repeated lineup IDs, 12 extra player-game-club rows and eight keys with conflicting positions. There are three blank position cells. Four values are broad or generic and are excluded from the detailed taxonomy. Referential gaps across the full historical archive include 449,388 starting listings and 973,303 substitute listings without an exact same-key appearance. Global absence has several possible causes, including mismatched archive coverage. In particular, an unused substitute naturally has no positive appearance.

### What a position establishes

For 2024–25 domestic games, the join uses the `season` value `2024` and the five competition codes. It identifies 1,752 games and 74,240 listings. Of the 38,544 starting listings, 38,543 join to positive-minute appearances and one lacks an appearance. No joined start has a conflicting listing, source date or club in this cohort. Among 35,696 substitutes, 15,752 joined to positive-minute appearances. The remaining 19,944 have no appearance record and are consistent with unused substitutes in this slice. They are excluded, as are substitutes who appeared, because the listing does not establish their position after entry.

Of 2,386 distinct players with supported domestic starts, 1,289 have more than one recorded detailed label and 9,564 starts differ from the undated player-table `sub_position`. Across all five leagues there are 3,503 complete club-match lineups with a single goalkeeper. The positions therefore behave like **match-specific recorded starting lineup labels**, rather than a fixed registered-position field. Recorded formations provide a cross-check on the published lineups. The two fields can share the same upstream editorial assignment; no supplied file independently establishes how positions were observed or whether they reflect a manually entered formation, a predicted shape or verified on-pitch movement. The audit treats them as recorded positional experience. It cannot certify tactical duties, later changes during the game, or time spent in each slot.

Joined appearance minutes are retained in the artifact as **match minutes associated with a recorded start**. They are never treated as positional minutes. All counts are distinct consistent player-game-club starts unless described as raw listings. An exact duplicate can contribute only one start. Conflicting keys are quarantined. Match joining uses source game/club IDs and the existing player identity. Mapping club IDs uses the same canonical club names as the importer with an exact unique normalized name and the game’s league. All 2,854 profiles resolve to a unique club in the available catalogue. Player names are descriptive only. No 2025–26, cup, international or UEFA evidence enters the evaluated profile.

## Position evidence and experiment design

Detailed source labels retain their left/right distinction. Goalkeeper maps to GK, centre-back and sweeper to CB, left/right back to FB, defensive/central/attacking midfield to CDM/CM/CAM respectively, wingers and wide midfielders to WING, and centre-forward and second striker to ST. The latter is a shared analysis family, while the source labels remain distinct. No left/right wing-back label appears in this export. The broader labels Attack, midfield, Defender and Midfield establish no detailed family.

The experiment requires at least five starts in the strongest family. An eligible family requires at least three starts and 20% of all joined starts for the club-season. Tied leading families are retained if they meet those criteria. Where an existing analysis lens is tied for first, it provides a deterministic reference-lens tie-breaker. These are evidence-count rules, not model confidence or a tactical claim. Contradictory starter evidence or an unresolved distribution with at least five observations triggers abstention. A sparse or missing distribution uses explicitly labelled V1 inference when available. A supported observed family set prevents statistical fallback from silently expanding compatibility. Goalkeepers remain separate.

V3 uses the same V1 metric definitions, scaler, feature retention, weighted cosine, grouped agreement, eligibility gap limits, exploratory rules, ranking weights and internal player deduplication. Position evidence changes the cohort and selected lens where justified, so score values in nonidentical feature spaces are not directly comparable. V3 is an offline script and is not imported by the app. The grouped football statistics describe playing characteristics. They do not establish inversion, overlapping, target play, pressing or off-ball movement.

### Integration proposal

Store an immutable source starting-position observation for the imported competition-season slice only. Key it by provider and source game/player/club identifiers with a separate internal profile linkage. Retain the raw label, normalized position code, listing type, source release, appearance match and evidence flags. An aggregate keyed by internal player, club, competition, season and source release can store position counts and total starts. Compute distributions from those counts and version the inference policy, so threshold changes do not require reimporting source data. Index candidate lookups by competition-season and family, and profile lookups by internal player and historical club. Treat Champions League as a separately requested competition scope to avoid contaminating domestic evidence. The present experiment requires no migration or 3.18-million-row import.

An approved UI could display the strongest recorded position, other supported positions, start counts and shares, historical scope and evidence provenance. Retain the statistical group explanations and label inference separately. A sparse sample and a tie should remain visible. No frontend logic was changed in this investigation.

### Reproduction

Run from the project root with the existing local database environment. Keep all generated JSON and JSONL files in the ignored evaluation directory.

```powershell
.venv/Scripts/python.exe -m scripts.audit_lineup_source
.venv/Scripts/python.exe -m scripts.audit_lineup_profiles
.venv/Scripts/python.exe -m scripts.similarity_v3
```

The profile artifact includes identity and club keys, V1 lens, raw position counts and shares, evidence status, compatible families, contradictions and missing reasons for all 2,854 profiles. Position observations cover only the season and competitions under audit. V3 uses a verified matching cohort fingerprint against the existing V1 archive.

## Source inventory and coverage tables

| File | Bytes | Actual columns |
| --- | ---: | --- |
| appearances.csv | 198,398,405 | appearance_id, game_id, player_id, player_club_id, player_current_club_id, date, player_name, competition_id, yellow_cards, red_cards, goals, assists, minutes_played |
| clubs.csv | 208,374 | club_id, club_code, name, domestic_competition_id, total_market_value, squad_size, average_age, foreigners_number, foreigners_percentage, national_team_players, stadium_name, stadium_seats, net_transfer_record, coach_name, last_season, filename, url |
| game_lineups.csv | 415,978,884 | game_lineups_id, date, game_id, player_id, club_id, player_name, type, position, number, team_captain |
| games.csv | 28,965,132 | game_id, competition_id, season, round, date, home_club_id, away_club_id, home_club_goals, away_club_goals, home_club_position, away_club_position, home_club_manager_name, away_club_manager_name, stadium, attendance, referee, url, home_club_formation, away_club_formation, home_club_name, away_club_name, aggregate, competition_type |
| player_valuations.csv | 39,647,280 | player_id, date, market_value_in_eur, current_club_name, current_club_id, player_club_domestic_competition_id |
| players.csv | 19,624,138 | player_id, first_name, last_name, name, last_season, current_club_id, player_code, country_of_birth, city_of_birth, country_of_citizenship, date_of_birth, sub_position, position, foot, height_in_cm, contract_expiration_date, agent_name, image_url, international_caps, international_goals, current_national_team_id, url, current_club_domestic_competition_id, current_club_name, market_value_in_eur, highest_market_value_in_eur |
| transfers.csv | 18,112,063 | player_id, transfer_date, transfer_season, from_club_id, to_club_id, from_club_name, to_club_name, transfer_fee, market_value_in_eur, player_name |

The local FBref CSV is 2,648,432 bytes. A local competitions.csv and game_events.csv were not found in the selected export. Competition coverage is derived from games.csv. Full season-by-competition counts for all 69 competition codes are in source-audit.json.

| Raw position | Frequency | Family |
| --- | ---: | --- |
| Defensive Midfield | 279,364 | cdm |
| Centre-Back | 551,970 | cb |
| Left Winger | 205,392 | wing |
| Left-Back | 219,387 | fb |
| Right Winger | 203,171 | wing |
| Goalkeeper | 357,844 | gk |
| Attacking Midfield | 203,736 | cam |
| Centre-Forward | 394,661 | st |
| Central Midfield | 329,361 | cm |
| Right-Back | 230,225 | fb |
| Right Midfield | 79,966 | wing |
| Left Midfield | 78,194 | wing |
| Second Striker | 31,981 | st |
| Defender | 3,288 | Unavailable |
| midfield | 3,631 | Unavailable |
| Attack | 3,648 | Unavailable |
| Sweeper | 439 | cb |
| (blank) | 3 | Unavailable |
| Midfield | 2,755 | Unavailable |

| Group | Profiles | Any aligned start | Established families | Multiple detailed labels |
| --- | ---: | ---: | ---: | ---: |
| All | 2,854 | 2,276 | 1,744 | 1,207 |
| Linked | 2,588 | 2,276 | 1,744 | 1,207 |
| 900+ minutes | 1,570 | 1,456 | 1,448 | 917 |
| Missing V1 role | 262 | 240 | 237 | 186 |
| Bundesliga | 492 | 409 | 321 | 228 |
| La Liga | 601 | 464 | 360 | 232 |
| Ligue 1 | 553 | 424 | 322 | 243 |
| Premier League | 574 | 466 | 359 | 243 |
| Serie A | 634 | 513 | 382 | 261 |
| defender | 1,022 | 873 | 687 | 385 |
| forward | 720 | 520 | 389 | 282 |
| goalkeeper | 212 | 186 | 145 | 0 |
| midfielder | 900 | 697 | 523 | 540 |

| Minimum leading starts / family starts / family share | Established profiles | Profiles with multiple supported families |
| --- | ---: | ---: |
| 3 / 2 / 10% | 1,939 | 697 |
| 5 / 3 / 20% | 1,744 | 397 |
| 8 / 5 / 25% | 1,448 | 225 |

Club-by-club coverage is in the private club-coverage.csv artifact. The appearance-supported snapshot includes five leagues and 41 registered performance metrics. The final selected threshold favors repeated evidence while allowing a reasonably frequent alternate assignment.


## Independent checks and full-database comparison

The lineup-derived candidate compatibility test uses the same source as the proposed eligibility rules. It is a descriptive consistency check. No independent detailed match-position or scouting relevance labels were available, so classification accuracy, Precision@K and NDCG were not measured. Profile thresholds were evaluated across the entire snapshot and across alternative sample sizes. This supports coverage analysis without treating famous players as ground truth.

| Metric across all 2,854 profiles, each mode | V1 | V3 |
| --- | ---: | ---: |
| Any results | 1,307 | 1,539 |
| At least five | 1,304 | 1,535 |
| Full ten | 1,300 | 1,530 |
| Empty | 1,547 | 1,315 |
| Below 900 minutes | 1,284 | 1,284 |
| Role evidence blocked search | 262 | 30 |
| Statistical agreement prevented recommendation | 1 | 1 |
| Exploratory entries | 140 | 167 |

Among 1,570 references with at least 900 minutes, results coverage rose from 83.25% to 98.03%. Of the 262 older reference-role failures, 237 acquired threshold-supported lineup evidence and returned results. Five formerly successful references lost all results, for a net increase of 232. Ten formerly successful references produced fewer results. The 578 profiles without a usable recorded start include 266 without a Transfermarkt identity and 312 linked profiles without a usable exact start. There are 532 additional profiles with some starts below the selected evidence standard. No linked scoped profile had contradictory raw lineup keys in the selected era.

| Mode | Orders changed | Cross-league V1 → V3 | Mean style V1 → V3 | Mean group agreement V1 → V3 | Large-gap flags V1 → V3 | Same-source candidate conflicts V1 → V3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| pure | 1,422 | 10,191 → 11,820 | 0.8880 → 0.8958 | 0.6345 → 0.6376 | 1,332 → 1,455 | 2,532 → 0 |
| balanced | 1,423 | 5,323 → 5,472 | 0.8641 → 0.8702 | 0.6279 → 0.6297 | 1,741 → 1,937 | 2,382 → 0 |
| same_league | 1,421 | 1,114 → 998 | 0.7984 → 0.8127 | 0.5913 → 0.5961 | 3,090 → 3,327 | 2,304 → 0 |

The group-gap flag denotes any agreement below 0.4. Absolute flags rose as more profiles returned results. These are descriptive observations rather than confirmed football errors. Every returned role evidence object contains provenance. The comparison detected zero invalid scores, duplicate identities, goalkeeper mixing, role conflicts under the engine’s own admitted evidence and unexplained empty results. Selected hard filters were tested separately.

| Stratum | Profiles | V1 with results | V3 with results |
| --- | ---: | ---: | ---: |
| V1 family: cam | 43 | 39 | 39 |
| V1 family: cb | 745 | 319 | 386 |
| V1 family: cdm | 202 | 171 | 169 |
| V1 family: cm | 595 | 115 | 221 |
| V1 family: fb | 290 | 236 | 236 |
| V1 family: gk | 212 | 120 | 120 |
| V1 family: st | 533 | 119 | 182 |
| V1 family: wing | 234 | 188 | 186 |
| V3 family: cam | 102 | 58 | 89 |
| V3 family: cb | 695 | 316 | 346 |
| V3 family: cdm | 182 | 132 | 146 |
| V3 family: cm | 519 | 124 | 169 |
| V3 family: fb | 240 | 165 | 191 |
| V3 family: gk | 212 | 120 | 120 |
| V3 family: st | 524 | 130 | 177 |
| V3 family: wing | 380 | 262 | 301 |
| evidence: insufficient | 532 | 5 | 0 |
| evidence: missing | 578 | 92 | 92 |
| evidence: recorded_starts | 1744 | 1210 | 1447 |
| league: Bundesliga | 492 | 217 | 276 |
| league: La Liga | 601 | 276 | 328 |
| league: Ligue 1 | 553 | 261 | 282 |
| league: Premier League | 574 | 284 | 319 |
| league: Serie A | 634 | 269 | 334 |

### Lost searches

| Reference | Starts | V1 → V3 lens | Reason |
| --- | --- | --- | --- |
| Ruben Loftus-Cheek (AC Milan) | {'Central Midfield': 4, 'Attacking Midfield': 4, 'Defensive Midfield': 2} | cm → cm | The recorded starts do not establish a compatible historical position. |
| Pedro (Società Sportiva Lazio S.p.A.) | {'Attacking Midfield': 4, 'Right Winger': 2} | wing → wing | The recorded starts do not establish a compatible historical position. |
| Badredine Bouanani (OGC Nice) | {'Left Winger': 1, 'Right Winger': 3, 'Attacking Midfield': 4, 'Centre-Forward': 3} | wing → wing | The recorded starts do not establish a compatible historical position. |
| Khalil Fayad (Montpellier HSC) | {'Defensive Midfield': 4, 'Central Midfield': 2, 'Left Midfield': 3, 'Centre-Forward': 1} | cdm → cdm | The recorded starts do not establish a compatible historical position. |
| Rassoul Ndiaye (Le Havre AC) | {'Central Midfield': 3, 'Left Midfield': 1, 'Attacking Midfield': 3, 'Right Midfield': 2, 'Defensive Midfield': 2} | cdm → cdm | The recorded starts do not establish a compatible historical position. |

### Named diagnostic searches

The table uses identical pooled Balanced parameters. Score is the final mode rank score; V1 and V3 use different eligible reference populations where the evidence changes. Individual raw and standardized vectors, score components, evidence, and previous and new recommendations for all three modes are in the JSONL results.

| Reference | V1 → V3 lens | Recorded starts | Supported families | V1 top ten | V3 top ten |
| --- | --- | --- | --- | --- | --- |
| Marc Cucurella (Chelsea FC) | fb → fb | Left-Back 32, Centre-Back 1 | fb | Emerson Palmieri (0.862), Kristoffer Ajer (0.856), Joël Veltman (0.846), Youssouf Sabaly (0.822), Kyle Walker (0.785), Lutsharel Geertruida (0.783), Francesco Acerbi (0.776), Zeki Çelik (0.773), Diogo Dalot (0.770), Malo Gusto (0.763) | Jack Hinshelwood (0.904), Sepp van den Berg (0.879), Timothy Castagne (0.861), Axel Tuanzebe (0.854), Ferland Mendy (0.828), Wesley Fofana (0.822), Ben White (0.815), Rico Lewis (0.812), James Bree (0.803), Youssouf Sabaly (0.803) |
| Francesco Acerbi (Inter Milan) | fb → cb | Centre-Back 20 | cb | Sebastian Walukiewicz (0.842), Adam Marušić (0.828), Nicolò Savona (0.808), Clinton Mata (0.803), Álex Valle (0.800), Emerson (0.792), Gerard Martín (0.775), Marc Cucurella (0.773), Lorenzo De Silvestri (0.765), Léo Pétrot (0.759) | Stefan de Vrij (0.841), Berat Djimsiti (0.835), Alessandro Buongiorno (0.835), Renato Veiga (0.822), Malick Thiaw (0.819), Alessio Romagnoli (0.809), Amir Rrahmani (0.807), Marc-Oliver Kempf (0.801), Moussa Niakhate (0.772), Derek Cornelius (0.762) |
| Pau Cubarsí (FC Barcelona) | cb → cb | Centre-Back 29 | cb | Logan Costa (0.833), Antonio Rüdiger (0.831), David López (0.830), Benjamin Pavard (0.814), Lewis Dunk (0.814), Marquinhos (0.790), Igor (0.784), Gabriel Magalhães (0.782), Rúben Dias (0.780), Marcos Alonso (0.779) | Eric García (0.857), Logan Costa (0.836), David López (0.832), Antonio Rüdiger (0.829), Benjamin Pavard (0.820), Lewis Dunk (0.814), Marquinhos (0.797), Igor (0.783), Rúben Dias (0.780), Gabriel Magalhães (0.777) |
| Alphonso Davies (Bayern Munich) | fb → fb | Left-Back 17 | fb | Konrad Laimer (0.869), Kyle Walker-Peters (0.769), Andrea Cambiaso (0.753), Stephan El Shaarawy (0.751), Gabriel Gudmundsson (0.743), Samuel Lino (0.727), Leonardo Spinazzola (0.724), Djed Spence (0.720), Lorenz Assignon (0.718), Andrei Ratiu (0.717) | Konrad Laimer (0.862), Kyle Walker-Peters (0.774), Andrea Cambiaso (0.761), Gabriel Gudmundsson (0.745), Leonardo Spinazzola (0.738), Djed Spence (0.729), Andrei Ratiu (0.726), Alejandro Balde (0.724), Lorenz Assignon (0.712), Nuno Mendes (0.711) |
| Vinicius Júnior (Real Madrid) | wing → wing | Left Winger 13, Centre-Forward 10, Second Striker 1 | st, wing | Lamine Yamal (0.843), Nicolas Pépé (0.812), Sávio (0.812), Kylian Mbappé (0.804), Alfon (0.797), Rafael Leão (0.783), Rodrygo (0.772), Nico Williams (0.767), Amad Diallo (0.760), Charles De Ketelaere (0.750) | Nicolas Pépé (0.871), Lamine Yamal (0.861), Alfon (0.841), Nico Williams (0.827), Rodrygo (0.822), Sávio (0.819), Antony (0.804), Rafael Leão (0.804), Takefusa Kubo (0.799), Amad Diallo (0.786) |
| Charles De Ketelaere (Atalanta BC) | wing → cam | Centre-Forward 9, Attacking Midfield 16 | cam, st | Rafael Leão (0.895), Ademola Lookman (0.837), Maghnes Akliouche (0.792), Samuel Chukwueze (0.785), Francisco Conceição (0.781), Dango Ouattara (0.779), Noni Madueke (0.762), Mohamed Salah (0.758), Vinicius Júnior (0.752), Sávio (0.745) | Christian Pulisic (0.845), Matheus Cunha (0.811), Lazar Samardzic (0.793), Matìas Soulé (0.771), Dani Olmo (0.767), Désiré Doué (0.765), Florian Wirtz (0.757), Morgan Rogers (0.741), Dejan Kulusevski (0.738), Amad Diallo (0.720) |
| Joško Gvardiol (Manchester City) | cb → fb | Centre-Back 13, Left-Back 23 | cb, fb | Jan Paul van Hecke (0.870), Kieran Trippier (0.856), Manuel Akanji (0.844), Lisandro Martínez (0.825), Rúben Dias (0.814), Marcos Alonso (0.814), Sead Kolašinac (0.813), Ben White (0.810), Leny Yoro (0.789), Arnau Martinez (0.779) | Jurriën Timber (0.855), Malo Gusto (0.854), Thomas Partey (0.845), Kieran Trippier (0.832), Warren Zaïre-Emery (0.817), Rico Lewis (0.813), Destiny Udogie (0.808), Daley Blind (0.801), Reece James (0.793), Riccardo Calafiori (0.791) |
| Trent Alexander-Arnold (Liverpool FC) | fb → fb | Right-Back 28 | fb | Pedro Porro (0.831), Przemysław Frankowski (0.762), Ruben Aguilar (0.738), Maximilian Mittelstädt (0.696), Andrew Robertson (0.733), Caio Henrique Oliveira Silva (0.702), Lewis Hall (0.697), Ashley Young (0.693), Kenny Lala (0.686), Anthony Caci (0.683) | Pedro Porro (0.838), Przemysław Frankowski (0.768), Ruben Aguilar (0.756), Maximilian Mittelstädt (0.702), Andrew Robertson (0.749), Lewis Hall (0.739), Kenny Lala (0.716), Ashley Young (0.713), Caio Henrique Oliveira Silva (0.709), Achraf Hakimi (0.691) |
| Mohamed Salah (Liverpool FC) | wing → wing | Right Winger 38 | wing | Bukayo Saka (0.872), Sávio (0.847), Luis Díaz (0.828), Harvey Barnes (0.799), Noni Madueke (0.792), Ademola Lookman (0.790), Bradley Barcola (0.784), Leroy Sané (0.771), Serge Gnabry (0.769), Khvicha Kvaratskhelia (0.763) | Bukayo Saka (0.882), Sávio (0.871), Luis Díaz (0.853), Harvey Barnes (0.845), Noni Madueke (0.827), Bradley Barcola (0.794), Leroy Sané (0.787), Serge Gnabry (0.786), Khvicha Kvaratskhelia (0.779), Rafael Leão (0.773) |
| Bukayo Saka (Arsenal FC) | wing → wing | Right Winger 20 | wing | Sávio (0.883), Mohamed Salah (0.873), Amad Diallo (0.846), Désiré Doué (0.801), Son Heung-min (0.798), Khvicha Kvaratskhelia (0.794), Rafael Leão (0.786), Ademola Lookman (0.784), Michael Olise (0.783), Samuel Chukwueze (0.751) | Sávio (0.895), Mohamed Salah (0.882), Amad Diallo (0.870), Son Heung-min (0.841), Désiré Doué (0.809), Khvicha Kvaratskhelia (0.802), Rafael Leão (0.794), Michael Olise (0.792), Samuel Chukwueze (0.774), Raphinha (0.761) |
| Rafael Leão (AC Milan) | wing → wing | Left Winger 25 | wing | Charles De Ketelaere (0.892), Samuel Chukwueze (0.889), Ademola Lookman (0.838), Khvicha Kvaratskhelia (0.812), Francisco Conceição (0.810), Sávio (0.792), Bukayo Saka (0.788), Vinicius Júnior (0.785), Michael Olise (0.781), Désiré Doué (0.780) | Samuel Chukwueze (0.911), Francisco Conceição (0.857), Christian Pulisic (0.845), Khvicha Kvaratskhelia (0.820), Amad Diallo (0.809), Sávio (0.807), Vinicius Júnior (0.806), Nicolas Pépé (0.805), Matìas Soulé (0.798), Kenan Yıldız (0.797) |
| Achraf Hakimi (Paris Saint-Germain) | fb → fb | Right-Back 23, Right Midfield 1 | fb | Ruben Aguilar (0.863), Nuno Mendes (0.851), Przemysław Frankowski (0.792), Konrad Laimer (0.730), Matheus Nunes (0.718), Lorenz Assignon (0.752), Caio Henrique Oliveira Silva (0.741), Gabriel Suazo (0.721), Mitchel Bakker (0.721), Ismaily (0.719) | Ruben Aguilar (0.865), Nuno Mendes (0.856), Przemysław Frankowski (0.793), Konrad Laimer (0.730), Matheus Nunes (0.725), Lorenz Assignon (0.761), Mitchel Bakker (0.749), Caio Henrique Oliveira Silva (0.748), Ismaily (0.733), Gabriel Gudmundsson (0.732) |
| William Saliba (Arsenal FC) | cb → cb | Centre-Back 35 | cb | Levi Colwill (0.897), Malick Thiaw (0.816), Trevoh Chalobah (0.814), Gabriel Magalhães (0.811), Ezri Konsa (0.793), Lewis Dunk (0.789), Igor (0.783), Ibrahima Konaté (0.781), Calvin Bassey (0.781), Derek Cornelius (0.772) | Levi Colwill (0.902), Trevoh Chalobah (0.816), Malick Thiaw (0.810), Gabriel Magalhães (0.804), Ezri Konsa (0.797), Ibrahima Konaté (0.793), Calvin Bassey (0.789), Derek Cornelius (0.784), Lewis Dunk (0.781), Igor (0.772) |
| Virgil van Dijk (Liverpool FC) | cb → cb | Centre-Back 37 | cb | Trevoh Chalobah (0.851), Ibrahima Konaté (0.835), Aurélien Tchouaméni (0.814), Jonathan Tah (0.809), Alexsandro Ribeiro (0.800), Max Kilman (0.798), Harry Maguire (0.795), Ladislav Krejčí (0.785), Amir Rrahmani (0.778), Konstantinos Mavropanos (0.771) | Trevoh Chalobah (0.854), Ibrahima Konaté (0.821), Aurélien Tchouaméni (0.808), Jonathan Tah (0.804), Max Kilman (0.796), Harry Maguire (0.788), Alexsandro Ribeiro (0.786), Ladislav Krejčí (0.778), Lewis Dunk (0.773), Julian Chabot (0.773) |
| Rodri (Manchester City) | cm → cm | Defensive Midfield 1 | insufficient | No result | No result |
| Declan Rice (Arsenal FC) | cm → cm | Central Midfield 25, Defensive Midfield 8 | cdm, cm | Dominik Szoboszlai (0.888), Youri Tielemans (0.823), Alexis Mac Allister (0.823), Rémy Cabella (0.806), İlkay Gündoğan (0.799), Fermin López (0.793), Thiago Almada (0.786), Osame Sahraoui (0.785), Maghnes Akliouche (0.783), Matìas Soulé (0.778) | James Maddison (0.871), Bernardo Silva (0.867), İlkay Gündoğan (0.858), Enzo Fernández (0.850), Martin Ødegaard (0.845), Bruno Fernandes (0.832), Youri Tielemans (0.810), Alexis Mac Allister (0.804), Joe Willock (0.787), Rodrigo De Paul (0.770) |
| Pedri (FC Barcelona) | cm → cm | Central Midfield 35 | cm | Iñigo Ruiz de Galarreta (0.848), Fabián Ruiz Peña (0.780), Joshua Kimmich (0.736), Nicolò Barella (0.716), Vitinha (0.712), Dani Ceballos (0.816), Rodrigo De Paul (0.800), Thiago Almada (0.723), João Neves (0.698), Exequiel Palacios (0.692) | Iñigo Ruiz de Galarreta (0.874), Dani Ceballos (0.836), Fabián Ruiz Peña (0.790), Aleksandr Golovin (0.777), Bruno Fernandes (0.749), Nicolò Barella (0.747), Vitinha (0.730), Rodrigo De Paul (0.839), Luka Modrić (0.819), Pablo Fornals (0.810) |
| Joshua Kimmich (Bayern Munich) | cm → cdm | Defensive Midfield 30, Right-Back 2 | cdm | Granit Xhaka (0.870), Angelo Stiller (0.862), Aleix García (0.812), Fabián Ruiz Peña (0.786), Hakan Çalhanoğlu (0.773), Luka Modrić (0.750), Pedri (0.743), Dani Ceballos (0.726), João Neves (0.723), Thiago Almada (0.721) | Granit Xhaka (0.904), Angelo Stiller (0.865), Aleksandar Pavlovic (0.790), Hakan Çalhanoğlu (0.754), Vitinha (0.752), Leandro Paredes (0.733), Frenkie de Jong (0.726), Dani Ceballos (0.725), Pierre Højbjerg (0.714), Daniel Parejo (0.708) |
| Federico Valverde (Real Madrid) | cdm → cm | Central Midfield 23, Defensive Midfield 4, Right-Back 5, Left Midfield 1, Right Midfield 1 | cm | Aurélien Tchouaméni (0.831), Luka Modrić (0.793), Koke (0.776), Leandro Paredes (0.774), Marc Casado (0.767), Lucien Agoume (0.764), Ryan Gravenberch (0.755), Leon Goretzka (0.751), Marc Roca (0.747), Kevin Kampl (0.736) | Manu Morlanes (0.827), Djibril Sow (0.817), Pablo Barrios (0.794), Koke (0.789), Leon Goretzka (0.785), Daniel Parejo (0.759), Leonardo Bittencourt (0.757), Frenkie de Jong (0.755), Kevin Kampl (0.752), Eduardo Camavinga (0.732) |
| Florian Wirtz (Bayer 04 Leverkusen) | cam → cam | Attacking Midfield 23, Second Striker 2 | cam | Jamal Musiala (0.825), Osame Sahraoui (0.774), Xavi Simons (0.741), Désiré Doué (0.719), Matheus Cunha (0.713), Lazar Samardzic (0.682), Sávio (0.671), Adama Traoré (0.666), Samuel Chukwueze (0.650), Khvicha Kvaratskhelia (0.645) | Désiré Doué (0.787), Matheus Cunha (0.763), Charles De Ketelaere (0.756), Lazar Samardzic (0.754), Morgan Rogers (0.717), Dani Olmo (0.695), Jamal Musiala (0.834), Xavi Simons (0.817), Romano Schmid (0.762), Sávio (0.709) |
| Bruno Fernandes (Manchester United) | cam → cam | Centre-Forward 2, Attacking Midfield 22, Central Midfield 11 | cam, cm | Martin Ødegaard (0.845), Kevin De Bruyne (0.751), Pedri (0.748), James Maddison (0.743), Joshua Kimmich (0.731), Enzo Fernández (0.730), Giovani Lo Celso (0.730), Mikkel Damsgaard (0.726), Kevin Stöger (0.716), Lee Kang-in (0.712) | Martin Ødegaard (0.876), Kevin De Bruyne (0.858), James Maddison (0.844), Morgan Gibbs-White (0.837), Mikkel Damsgaard (0.832), Giovani Lo Celso (0.773), Kevin Stöger (0.770), Lee Kang-in (0.763), Aleksandr Golovin (0.760), Cole Palmer (0.757) |
| Erling Haaland (Manchester City) | st → st | Centre-Forward 31 | st | Rodrigo Muniz (0.862), Yoane Wissa (0.858), Serhou Guirassy (0.834), Beto (0.832), Ollie Watkins (0.828), Robert Lewandowski (0.803), Raúl Jiménez (0.786), Kai Havertz (0.786), Lautaro Martínez (0.786), Ermedin Demirović (0.774) | Yoane Wissa (0.882), Rodrigo Muniz (0.870), Ollie Watkins (0.866), Kai Havertz (0.865), Raúl Jiménez (0.864), Beto (0.858), Serhou Guirassy (0.838), Paul Onuachu (0.812), Evanilson (0.810), Robert Lewandowski (0.808) |
| Harry Kane (Bayern Munich) | st → st | Centre-Forward 28 | st | Victor Boniface (0.881), Oliver Burke (0.877), Leroy Sané (0.771), Serhou Guirassy (0.759), Maximilian Beier (0.750), Tim Kleindienst (0.748), Patrik Schick (0.746), Rodrigo Muniz (0.738), Lautaro Martínez (0.738), Erling Haaland (0.736) | Oliver Burke (0.889), Victor Boniface (0.881), Maximilian Beier (0.832), Tim Kleindienst (0.815), Serhou Guirassy (0.794), Adam Hložek (0.780), Marcus Thuram (0.760), Lautaro Martínez (0.760), Gaëtan Laborde (0.759), Alexander Sørloth (0.758) |
| Alexander Isak (Newcastle United) | wing → st | Centre-Forward 34 | st | Eddie Nketiah (0.917), Diogo Jota (0.900), Ayoze Pérez (0.844), Marcus Thuram (0.803), Luis Díaz (0.802), Antoine Semenyo (0.801), Hugo Ekitike (0.800), Dango Ouattara (0.782), Leandro Trossard (0.770), Julián Álvarez (0.750) | Omar Marmoush (0.843), Luis Díaz (0.840), Ayoze Pérez (0.805), Nicolas Jackson (0.798), Diogo Jota (0.786), Eddie Nketiah (0.762), Ferrán Torres (0.751), Georges Mikautadze (0.744), Matheus Cunha (0.738), Leandro Trossard (0.737) |
| David Raya (Arsenal FC) | gk → gk | Goalkeeper 38 | gk | Nick Pope (0.893), Robert Sánchez (0.886), Arijanet Muric (0.854), Guglielmo Vicario (0.841), Emiliano Martínez (0.831), Julen Agirrezabala (0.812), Jean Butez (0.756), Zion Suzuki (0.735), Robin Zentner (0.729), Federico Ravaglia (0.689) | Nick Pope (0.893), Robert Sánchez (0.886), Arijanet Muric (0.854), Guglielmo Vicario (0.841), Emiliano Martínez (0.831), Julen Agirrezabala (0.812), Jean Butez (0.756), Zion Suzuki (0.735), Robin Zentner (0.729), Federico Ravaglia (0.689) |
| Alisson (Liverpool FC) | gk → gk | Goalkeeper 28 | gk | Kepa Arrizabalaga (0.873), Jordan Pickford (0.856), Gregor Kobel (0.831), Rui Silva (0.788), Łukasz Fabiański (0.774), Ederson (0.759), Finn Dahmen (0.719), Dean Henderson (0.716), Donovan Léon (0.706), Péter Gulácsi (0.703) | Kepa Arrizabalaga (0.873), Jordan Pickford (0.856), Gregor Kobel (0.831), Rui Silva (0.788), Łukasz Fabiański (0.774), Ederson (0.759), Finn Dahmen (0.719), Dean Henderson (0.716), Donovan Léon (0.706), Péter Gulácsi (0.703) |
| Benjamin Pavard (Inter Milan) | cb → cb | Centre-Back 18 | cb | Sam Beukema (0.885), Jhon Lucumí (0.844), Mario Gila (0.838), Juan Jesus (0.835), Malick Thiaw (0.818), Pau Cubarsí (0.813), Obite N'Dicka (0.812), Matteo Gabbia (0.796), Fikayo Tomori (0.793), Igor (0.777) | Sam Beukema (0.856), Malick Thiaw (0.849), Juan Jesus (0.832), Jhon Lucumí (0.832), Pau Cubarsí (0.819), Mario Gila (0.809), Obite N'Dicka (0.796), Odilon Kossounou (0.787), Stefan de Vrij (0.787), Matteo Gabbia (0.785) |
| Nathan Aké (Manchester City) | cb → cb | Centre-Back 7, Left-Back 1 | cb | No result | No result |
| Jurriën Timber (Arsenal FC) | cb → fb | Left-Back 7, Right-Back 19, Centre-Back 1 | fb | No result | Riccardo Calafiori (0.942), Thomas Partey (0.860), Myles Lewis-Skelly (0.857), Joško Gvardiol (0.852), Rico Lewis (0.849), Destiny Udogie (0.842), Guela Doué (0.802), Warren Zaïre-Emery (0.793), Kieran Trippier (0.782), Kyle Walker-Peters (0.780) |
| Ben White (Arsenal FC) | cb → fb | Right-Back 12, Centre-Back 1 | fb | Wesley Fofana (0.821), Kieran Trippier (0.808), Joško Gvardiol (0.806), Matt Doherty (0.804), Massadio Haïdara (0.799), Michael Amir Murillo (0.780), Noussair Mazraoui (0.779), Jan Paul van Hecke (0.776), Castello Lukeba (0.763), Gianluca Mancini (0.756) | Jack Hinshelwood (0.812), Marc Cucurella (0.811), Malo Gusto (0.798), Axel Tuanzebe (0.793), Mathías Olivera (0.790), Timothy Castagne (0.767), Reece James (0.759), Ramy Bensebaini (0.757), Joël Veltman (0.751), Lewis Cook (0.749) |
| Aurélien Tchouaméni (Real Madrid) | cb → cb | Defensive Midfield 15, Centre-Back 16 | cb, cdm | Ladislav Krejčí (0.911), Virgil van Dijk (0.813), Dante (0.807), Jonathan Tah (0.803), Alexsandro Ribeiro (0.786), Derek Cornelius (0.784), Malang Sarr (0.776), Christopher Wooh (0.768), Yann Aurel Bisseck (0.759), Bafodé Diakité (0.757) | Ladislav Krejčí (0.911), Dante (0.813), Virgil van Dijk (0.808), Jonathan Tah (0.801), Alexsandro Ribeiro (0.781), Malang Sarr (0.775), Derek Cornelius (0.774), Kim Min-jae (0.769), Éder Militão (0.761), Christopher Wooh (0.761) |
| Jarrod Bowen (West Ham United) | wing → wing | Right Winger 14, Centre-Forward 15, Second Striker 1, Right Midfield 2, Attacking Midfield 2 | st, wing | João Pedro (0.959), Joe Willock (0.840), Mathys Tel (0.832), Anthony Elanga (0.803), Morgan Rogers (0.794), Mama Samba Baldé (0.791), Eddie Nketiah (0.788), Jean-Ricner Bellegarde (0.778), Dennis Man (0.769), Jack Harrison (0.756) | Kevin Schade (0.839), Phil Foden (0.826), Leandro Trossard (0.825), Dejan Kulusevski (0.825), Mathys Tel (0.818), Christopher Nkunku (0.807), Morgan Rogers (0.801), Alejandro Garnacho (0.798), Anthony Elanga (0.797), Harvey Barnes (0.783) |


### Interpreting the changed recommendations

- **Cucurella and Acerbi.** Cucurella recorded 32 left-back starts and one centre-back start. Acerbi recorded 20 centre-back starts and no established full-back evidence. His V1 eligibility came from crossings and progression. V3 removes him from the full-back pool. V3 adds Jack Hinshelwood, who recorded 10 full-back starts across both sides, and Sepp van den Berg, who recorded 10 full-back starts alongside 19 centre-back starts. Wesley Fofana’s inclusion remains worth manual review. Four right-back starts out of 14 meet the alternate threshold, but 10 centre-back starts dominate his aggregated statistical season. V3 cannot isolate how he played in those four right-back matches.
- **Cubarsí and Davies.** Cubarsí has 29 centre-back starts and Davies has 17 left-back starts. Davies remains outside the constrained Bundesliga under-25 list. Piero Hincapié led V1. Lutsharel Geertruida leads V3, with eight recorded centre-back starts and eight combined full-back starts in 17. The revised list has seven candidates in each mode versus eight before.
- **Vinicius and De Ketelaere.** Vinicius recorded 13 left-wing starts, 10 centre-forward starts and one second-striker start. Both his winger and central forward roles qualify. De Ketelaere recorded 16 attacking-midfield and nine centre-forward starts. The common central-forward role remains possible, while the historical winger search excludes him. The original conditions for the reported first place were unavailable. The comparable pooled search is recorded in the diagnostic table.
- **Versatility.** Gvardiol has 23 left-back and 13 centre-back starts. V3 selects the full-back lens automatically and retains centre-back eligibility. Tchouaméni, Rice and Bowen also retain multiple evidenced families. Kimmich’s two right-back starts and Valverde’s five right-back starts fall below the chosen alternate count/share combination for those profiles. This is an explicit evidence policy. A reviewer may still consider a smaller number of starts useful, particularly when a transfer or injury splits the season.

The five lost searches have documented sets of starts but have no family above the leading five-start threshold. Examples include Ruben Loftus-Cheek with four central-midfield and four attacking-midfield starts, and Badredine Bouanani with four attacking-midfield and four combined winger starts. This demonstrates the main unresolved threshold trade-off. A future analysis could offer an explicit reference lens for genuinely split histories, or allow repeated secondary evidence to qualify without declaring a dominant family.

### Verification and decision

The raw audit completed in about 41 seconds in a streaming scan. It retained compact identity indexes, exact join keys and only the scoped starts as complete observations. No full CSV was loaded as a dataframe. On the full evaluation, the offline Balanced computation median/p95 were 20.6/39.3 ms for V1 and 16.9/31.0 ms for V3 over ranked searches. These are local kernel timings from sequential runs. They exclude an HTTP service, production SQL query overhead and asset loading. V3 has no HTTP route. Additional filtered-case artifacts verify deterministic scores and stable identity deduplication in each mode for the Bundesliga age scenario, a combined age/budget/league case, a club constraint and a deliberately empty budget case.

The lineup evidence justifies continuing V3 review. **Keep V1 active pending approval.** V3 substantially improves recorded-position coverage and resolves the earlier named compatibility ambiguities, but the five lost searches, aggregate statistics across multiple positions, and lack of independent match-position labels argue for a reviewed preview before adopting a new default. The next decision should address split position histories and grade a sample of cross-role candidates using independent lineup evidence. Phase 3B and Phase 4 remain paused.

Code files added are `scripts/audit_lineup_source.py`, `scripts/audit_lineup_profiles.py`, `scripts/similarity_v3.py`, `scripts/check_lineup_experiment.py` and `tests/test_lineup_experiment.py`. The existing offline `scripts/similarity_experiment.py` now accepts an optional role resolver and diagnostic candidate scope. The active API, database schema and frontend were unchanged.

The timed V3 repeat took 90.9 seconds, with a measured peak Python working set of 187,895,808 bytes (about 179 MiB). All 8,562 search records matched the earlier V3 run after timing fields were excluded. The earlier comparison JSON uses the comparison tool's legacy `v2_` column prefix for the experimental file in its second slot. In this report and for these runs that file is V3.

All **61 backend tests passed** against the isolated synthetic PostgreSQL cluster. The frontend production build passed. Local Chrome verified the live V1 profile comparison workflow, cached similarity state, Back, refresh, filter preservation and Clear All. The checkpoint manifest comparison found only the intentional change to the offline evaluation harness among previously captured files. The live application remained on V1.
