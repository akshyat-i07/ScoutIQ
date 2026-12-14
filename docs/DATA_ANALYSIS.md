# Phase 1A data analysis

## Workspace and permission status

The workspace contains planning documents and both downloaded dataset candidates. It has no Git repository metadata. The prototype, tests and ignore rules were added locally. A Python 3.13 virtual environment was created at .venv. pip could not resolve RapidFuzz through the configured index or an explicit PyPI retry. No external dependencies were installed. The synthetic run explicitly selected the Python standard-library scorer.

| Local file | Bytes from filesystem metadata |
| --- | ---: |
| data/raw/fbref/players_data-2024_2025.csv | 2,648,432 |
| data/raw/transfermarket/players.csv | 19,624,138 |
| data/raw/transfermarket/player_valuations.csv | 39,647,280 |
| data/raw/transfermarket/clubs.csv | 208,374 |
| data/raw/transfermarket/appearances.csv | 198,398,405 |
| data/raw/transfermarket/games.csv | 28,965,132 |
| data/raw/transfermarket/transfers.csv | 18,112,063 |
| data/raw/transfermarket/transfermarket.zip | 245,743,828 |

The selected files are present. If rebuilding the inputs elsewhere, obtain the full 2024–25 CSV from the Sidorowicz Kaggle release and place it under data/raw/fbref/. Extract the Caribou CSV files listed above into data/raw/transfermarket/. Pin the download versions after verifying permitted use. The published light mirror differs from the local full CSV. The local file size alone cannot establish dimensions or provenance. [Performance release](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025) · [Valuation release](https://www.kaggle.com/datasets/davidcariboo/player-scores)

The source permissions in [DATA_SOURCES.md](DATA_SOURCES.md) remain unresolved. Real rows were left unread for this phase, per the synthetic fallback. Actual dimensions, headers of the local exports, inferred types, missingness, duplicates, historical value observations and match coverage are therefore unmeasured. Published schema references establish expected fields only.

## Role-specific metrics to validate

| Cohort | Candidate metrics | Validation |
| --- | --- | --- |
| Defender | Tackles, interceptions, clearances, aerial win percentage, progressive passes | Confirm tackle and interception definitions and minimum aerial attempts. |
| Midfielder | Progressive passes, key passes, pass completion, interceptions, progressive carries | Use completed passes divided by attempts and avoid overlapping features in similarity. |
| Forward | Non-penalty xG, shots, key passes, successful take-ons, progressive carries | Validate penalty treatment, source take-on definitions and minutes. |
| Goalkeeper | Save percentage, post-shot xG minus goals allowed, clean sheets | Profile only in V1 unless a dedicated, adequately populated comparison cohort is validated. |

Use counts per 90 from the supplied minutes. Keep percentages with their denominators. Hold out metrics with incomplete coverage and use a configurable sample minimum. The public light header confirms candidate names such as npxG, KP, PrgP, PrgC, Tkl, Int, Clr, Succ, Won%, Save% and PSxG+/-. Actual local availability, ranges and missingness require the authorized audit. [Public mirror header](https://raw.githubusercontent.com/Gauransh-Singh/Data-Analytics-Football-season-2024-25/main/Data/players_data_light-2024_2025.csv)

## Synthetic results

The fixture includes 7 performance rows with 7 columns, 6 identity rows with 6 columns and 3 valuation rows with 3 columns. Performance rows include one missing birth year. No exact duplicate or duplicate proposed profile key occurs in this fixture. A separate test verifies duplicate-key and duplicate-row reporting. The generated JSON records columns, observed lexical types, missing values and duplicates for all six synthetic tables.

The run produced 7 integrated profiles, 4 exact-linked profiles across 3 fictional identities, 2 profiles awaiting review with 3 candidate suggestions and 1 unmatched profile. Two profiles share one fresh historical valuation because they describe the same fictional player's two clubs. One linked profile is stale and one has no valuation. The future-dated observation does not enter the snapshot. These figures describe only the fixture and cannot estimate real coverage.

## How to reproduce and interpret the prototype

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m scoutiq_ingest --demo-scorer
```

Output files are .phase1a/synthetic_audit.json, .phase1a/synthetic_integrated.csv and .phase1a/synthetic_manual_review.csv. The CLI accepts only synthetic fixture data. After RapidFuzz becomes available, running without the demo flag exercises the WRatio adapter. The stdlib scorer exercises the review path but does not calibrate RapidFuzz scores.

- audit.py summarizes CSV fields and duplicate counts. A CSV type is inferred from observed values. It is not a database schema.
- pipeline.py takes CSV rows, maps the synthetic clubs and country codes, and uses dated league appearances to build historical matching evidence.
- matching.py checks exact normalized names, birth year and historical club. Fuzzy scores produce review suggestions. No suggested ID receives a valuation automatically.
- valuation.py selects the latest positive amount on or before the cutoff, detects conflicting values and reports stale or missing observations.
- tests/test_phase1a.py exercises the end-to-end fixture, transfer stints, conflicting identity and valuation evidence, and the distinction between a blank and an observed zero.

## Real-data follow-up once permitted

Inspect headers and provider release metadata, confirm the league and season keys, read the large tables in chunks, and validate full club and nationality aliases. Resolve transfers without relying on a player's current club. Record schema drift, missingness and duplicate keys per file. Manually audit a stratified sample of exact links plus every accepted fuzzy suggestion before attaching values. Report verified identity coverage and fresh valuation coverage separately at both distinct-player and profile levels, alongside unresolved counts. Record cutoff, freshness policy, file versions and reconciliation counts before publishing an integrated dataset. The current prototype does not apply overrides or consume real exports. Add and test those paths after permission is verified.

## Interview practice

- What distinguishes a stable player identity from a player-club-season profile?
- Why can a near-perfect fuzzy score still represent the wrong player?
- How does an as-of join prevent future market information from affecting historical decisions?
- Why do missing, stale and verified zero observations need different treatment?

## Phase 1B follow-up

The existing Python 3.13.7 Windows x64 environment and pip 25.2 were retained. Restricted-shell package resolution failed with no matching distributions, and an independent DNS lookup for pypi.org failed with Windows error 11001. pip did not report an alternate configured index. The same interpreter installed RapidFuzz 3.14.3 from PyPI with network access, then ran the synthetic CLI through the real RapidFuzz scorer and generated three review suggestions. This verifies that the original failure was network resolution in that shell. Python 3.12 is unnecessary. [Published CPython 3.13 Windows wheels](https://pypi.org/project/RapidFuzz/3.14.3/#files)

Actual dimensions, columns, types, missingness, duplicates and matching coverage remain unmeasured because intended use is unresolved. The earlier installation result above describes the original Phase 1A run.

## Final-scope preprocessing and integration

The downloaded files remain at the metadata-only inventory above. Private non-commercial scope does not resolve the specific upstream grant for bulk CSV analysis, local storage or identity linkage. Neither export was opened by the pipeline. Real row and column counts, data types, missingness, duplicates, competition/position distributions, club aliases, valuation dates and matching coverage remain unmeasured. No real rows were imported. See [DATA_SOURCES.md](DATA_SOURCES.md) for the exact remaining permission.

The new scoutiq_ingest/preprocess.py adapter validates required fields, trims whitespace, preserves blanks, parses typed counts and decimals, validates birth years and dates, maps broad positions, and derives count per 90 from measured minutes. Zero or missing minutes produce unavailable rates. Percentages stay percentages. The audit counts duplicate rows and the preprocessing path rejects conflicting statistics at the player-club-season level. Candidate country and club aliases are explicit inputs. The pipeline validates a manual match against a historical club and known birth year, and rejects an override that conflicts with an existing exact match.

The existing PostgreSQL synthetic seed now calls that adapter with RapidFuzz before writing its transaction. It persists goals, assists and xG using existing nullable columns. Other selected metrics and rates remain in the prepared output, pending a permitted dataset audit and a genuine schema need. Missing minutes remain null in the prepared profile, while this schema's required minutes field rejects such a batch before database writes. The loader still accepts built-in fixtures only. An approved real-file adapter, verified country and club mappings, and a reviewed source crosswalk are needed to import the downloaded data.

On the expanded fictional fixture, performance has 7 rows and 10 columns. Birth year is missing on 1 row, goals on 5, assists on 6 and xG on 5. There are no repeated raw statistics rows or profile keys in that fixture. The other fixture inputs contain 6 identity rows, 2 clubs, 2 games, 7 appearances and 3 valuation observations. RapidFuzz produced 3 candidates for 2 profiles. Four profiles matched exactly, two remained in review, and one was unmatched. Two profiles share one available valuation via the same fictional identity. One linked profile has a stale value and one has no value. These numbers apply only to fictional records.

Run `.venv/Scripts/python.exe -m scoutiq_ingest` to write the local synthetic audit, integrated profiles and review candidates. Set the PostgreSQL development and test URLs following [DATABASE.md](DATABASE.md), then run Alembic, the seed command twice and pytest. No migration was needed for this change.

### Verification on PostgreSQL 19

All 17 tests passed, including the six PostgreSQL tests. Alembic found no new upgrade operations. The first synthetic CLI seed imported the batch and the second reported it already imported. The tested batch contains six fictional players, seven player-club-season rows, and three dated valuation records. The temporary loopback instance was stopped and its password file removed.

## Phase 2C audit status

The operator-authorized local audit measured the following dimensions. No duplicate rows, repeated complete candidate keys, or malformed record widths were flagged across the seven files. Valuation dates in the export range from 20 January 2000 to 12 June 2026. Budget eligibility uses the historical cutoff.

| File | Rows | Columns |
| --- | ---: | ---: |
| Performance | 2,854 | 267 |
| Players | 50,149 | 26 |
| Clubs | 796 | 17 |
| Games | 88,958 | 23 |
| Appearances | 1,894,350 | 13 |
| Valuations | 656,301 | 6 |
| Transfers | 175,165 | 10 |

The performance export covers the Premier League, La Liga, Bundesliga, Serie A and Ligue 1. Minutes, goals, assists, expected goals, shots, progressive passes, key passes, tackles, interceptions, clearances, successful take-ons and progressive carries were populated on every row. Birth year was missing on eight rows, nationality on seven and pass completion on 19. All headers, per-column types, missing percentages and coverage breakdowns are in the ignored local audit JSON. Only metrics supported by the existing PostgreSQL schema appear in the app. [Imports, matching and coverage](DATA_INTEGRATION.md)
