# Phase 2A local backend

The FastAPI server reads the existing PostgreSQL tables. Bind it to loopback. It runs as a private single-user application, with one persistent shortlist and no external data or model calls.

## Setup and start

Use PostgreSQL 17 or later with a UTF-8 database for the built-in Unicode name collation. Phase 2A was tested on PostgreSQL 19. Follow [DATABASE.md](DATABASE.md) to start your own PostgreSQL instance, create scoutiq and scoutiq_test, and set SCOUTIQ_DATABASE_URL and SCOUTIQ_TEST_DATABASE_URL in PowerShell. Keep database secrets in the environment. Run from the project root:

```powershell
.venv/Scripts/python.exe -m pip install -r requirements.txt
npm.cmd install --prefix .phase2 --no-audit --no-fund --ignore-scripts --save-exact swagger-ui-dist@5.36.0
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m scoutiq_db.seed
.venv/Scripts/python.exe -m uvicorn scoutiq_api.main:app --host 127.0.0.1 --port 8000
```

npm supplies only the local Swagger UI assets under an ignored directory. It is a setup step. The running API and documentation do not fetch from a CDN. Open [Swagger](http://127.0.0.1:8001/docs), [OpenAPI JSON](http://127.0.0.1:8001/openapi.json), or [health](http://127.0.0.1:8001/health). Use a dedicated scratch database for fixtures and point the same API environment variable at a separate authorized import database when ready.

## Endpoints

| Method and route | Behavior |
| --- | --- |
| GET /api/v1/players | Pages active player–club–season rows. Filters name, club, competition, season, broad role, nationality, minimum minutes and birth-year interval. Sorts by name, minutes or goals. A maximum EUR estimate requires valuation_provider and valuation_as_of. Results with absent or older-than-180-day estimates do not qualify under that ceiling. |
| GET /api/v1/players/{player_id} | Player identity and club-season performance, with source, release, historical season, nullable goals/assists/xG and per-90 rates. |
| GET /api/v1/players/{player_id}/valuations | Dated EUR estimates and provenance, newest first. Optional as_of excludes later observations. An unknown player returns 404. An existing player with no estimates returns an empty list. |
| GET /api/v1/comparisons?profile_id=1&profile_id=2 | Compare two or three distinct active profile IDs from the same competition-season and stats provider. Includes basic raw and per-90 values in the requested order. |
| GET /api/v1/shortlist | List saved player identities. |
| PUT or DELETE /api/v1/shortlist/{player_id} | Add or remove a player. Repeating the operation returns 204 and does not duplicate an entry. |

Example search: [midfielders](http://127.0.0.1:8001/api/v1/players?position=midfielder&min_minutes=450). For a first comparison, copy two profile_id values from the search response. Shortlists use player IDs, which remain stable across profile import versions.

## Authorized CSV adapter

The selected local exports were imported under Phase 2C operator authorization. The adapter accepts input paths, encoding, release label, league code and a local JSON alias/review file. It validates headers, selects 2024–25 performance profiles and historical appearances, excludes recognizable combined-club summaries and writes RapidFuzz suggestions to the ignored data/review directory. The five supported league codes are GB1, ES1, L1, IT1 and FR1. Historical club verification uses appearances. The API and schema are shared by both loading paths.

For the operator-authorized private local workflow, run the review pass:

```powershell
.venv/Scripts/python.exe -m scoutiq_ingest.import_csv --performance data/raw/fbref/players_data-2024_2025.csv --transfermarkt-dir data/raw/transfermarket --release 2024-25-approved --authorize-local-processing
```

Inspect the release and review file before the database write. Optionally pass `--mappings data/review/approved-mappings.json`. A mapping uses `club_aliases` from stats club display names to Transfermarkt club IDs, `nation_aliases` from source country codes to normalized citizenship names, and `reviewed` entries with player, birth_year, club_id and transfermarkt_id. Record the reviewed evidence privately. For operator-authorized local database storage, `--write-db` uses the separate local database configured through `SCOUTIQ_REAL_DATABASE_URL`. See [DATA_INTEGRATION.md](DATA_INTEGRATION.md) for setup. The authorization flag records operator authorization for local processing. Third-party licensing permission remains unconfirmed. No mapping file or credential belongs in Git.

Missing minutes and conflicting observations fail before or during the atomic write. The source profile remains visible in the adapter review work. Unknown valuation amounts stay unavailable. The current table stores minutes, goals, assists and xG. Extra prepared metrics need an approved schema addition before the API can serve them. The current import uses a deterministic performance stint key because the documented performance export lacks a player ID. An override that would merge existing internal identities fails for manual reconciliation. Normalized club name changes can require an alias and review before a replacement release.

## Engineering and tests

- scoutiq_api/main.py defines routes, request-scoped sessions, loopback host validation, and locally served docs.
- scoutiq_api/queries.py selects the most recent import version per player, club, season and source with a window function. Old versions stay in PostgreSQL. The budget filter uses a dated lookup and an explicit provider.
- scoutiq_api/schemas.py defines the typed OpenAPI contract. Query parameters are validated before SQL execution. PostgreSQL uniqueness makes repeated shortlist writes safe.
- scoutiq_ingest/csv_source.py reads selected rows from documented exports. scoutiq_db/seed.py shares one transactional persistence function between generated fixtures and a validated CSV batch.
- tests/test_api.py exercises the HTTP API with PostgreSQL. tests/test_csv_source.py verifies the configurable path with fictional export files. Run `.venv/Scripts/python.exe -m pytest -q` with SCOUTIQ_TEST_DATABASE_URL set to the dedicated scoutiq_test database. Without it the PostgreSQL tests are skipped.

A player is an identity. A profile ID identifies one versioned club-season performance row. That distinction explains why a transfer adds a second profile and why one shortlist entry survives both transfers and refreshes. Versioned imports, a transaction and a deterministic fingerprint keep a failed or repeated load from corrupting the user-facing slice.

## Verification

All 26 tests passed with the PostgreSQL test URL and local Swagger assets configured. The Uvicorn smoke test confirmed successful health, seven fixture profiles and locally served Swagger. Alembic reported no schema drift. Running the seed twice imported the batch once. The temporary API and database were stopped after testing.

## Windows one-command startup

From the repository in PowerShell, run the configuration command once. Enter your PostgreSQL username and password directly in the local credential prompt.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-backend.ps1 -Configure
```

Pass -DatabaseUser followed by your login name if it differs from scoutiq. Windows encrypts the stored password for the current Windows user on this computer. The file is .env.postgres.clixml and the repository already excludes .env.* files. Treat the saved file as a credential. The startup script accepts the literal password from Windows and URL-encodes it internally. After PostgreSQL is running and the development database is migrated and seeded, launch ScoutIQ with:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-backend.ps1
```

The script defaults to scoutiq_real on 127.0.0.1:5432 and binds Uvicorn to 127.0.0.1:8001. Select the synthetic demo explicitly with -Database scoutiq -Port 8000. The API runs while the script is open. Stop it with Ctrl+C. Run -Configure again after a password change.

If this checkout's backend is already listening and its PostgreSQL-backed health check passes, the startup command prints its URL and exits successfully. If the check fails, verify PostgreSQL, stop the backend with Ctrl+C in its original terminal, and run the startup command again. A port conflict reports the owning PID. For a different backend port, pass that same port to start-frontend.ps1 using -BackendPort.


Read-only API resources support GET and HEAD. HEAD returns the GET status and headers without a response body. OPTIONS advertises supported methods through Allow. Unsupported methods return 405 with the same Allow header. Shortlist membership uses idempotent PUT and DELETE, both returning 204 without a body. The health response includes the connected database and listener port in the `X-ScoutIQ-Database` and `X-ScoutIQ-Backend-Port` headers. The combined launcher verifies them directly and through the frontend proxy.

Player search accepts optional `min_age` and `max_age` filters for approximate historical age calculated from the profile season end year and birth year. Existing birth-year parameters remain supported. Performance responses expose the same calculation as `approximate_age` and return null when birth year is absent. `GET /api/v1/dataset` supplies the snapshot valuation date and the configured or sole provider with stored valuations. Set `SCOUTIQ_VALUATION_PROVIDER` when more than one valuation provider is present. An unavailable or ambiguous source returns null. Historical valuation bounds use integer euros and require both a provider and a cutoff date.

The advanced comparison uses revision `0002`. GET `/api/v1/comparisons` returns two or three ordered profiles and allows a shared season label across leagues when the provider matches. GET `/api/v1/comparisons/metrics` accepts one to three profile IDs, a template ID, an optional reference competition ID and a minimum minutes threshold. Player Profile uses the single-profile form. An omitted competition ID pools available leagues. The response includes raw values, direction-adjusted percentiles, per-metric sample sizes and warnings. GET `/api/v1/dataset` lists supported templates and the default minimum. Player detail includes a `profile_metrics` map keyed by performance profile ID. [Source definitions and cohort rules](METRICS.md)

Market uses GET `/api/v1/players` with `valuation_provider` and `valuation_as_of` together. An optional positive integer `min_value_eur` or `max_value_eur` bounds the latest eligible observation, and both bounds are inclusive. Requests with provider and date alone return fresh observations suitable for combining with other scouting criteria. PostgreSQL resolves the latest observation in the 180-day window before applying either monetary bound, counts, or sorting. Scoped results include `eligible_valuation` with amount and date, and unscoped rows return null. Value ascending, value descending and age are additional server-side sorts with profile ID as the stable tie-breaker. Dataset metadata includes club and competition options from the active profiles. This update uses the existing schema.

### Diagnose a 503 from health

Swagger can load before the API opens a database connection. GET /health runs SELECT 1 against the PostgreSQL target loaded by start-backend.ps1. Use the permanent listener on 127.0.0.1:5432 for development. Temporary test databases use separate configuration. If PostgreSQL reports that scoutiq does not exist, authenticate to the postgres maintenance database, check the database list, and create the development database if it is missing. Run Alembic and the synthetic seed as described above before restarting. Leave the password in the Windows credential prompt and the Git-excluded encrypted credential file.

## Player similarity

GET and HEAD /api/v1/similarity use the existing database and metric registry. Install the pinned NumPy and scikit-learn dependencies from requirements.txt before restarting the backend. [API parameters, formulas, and benchmark](SIMILARITY_ENGINE.md)
