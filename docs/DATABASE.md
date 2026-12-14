# ScoutIQ database

## Schema and relationships

Phase 1B uses PostgreSQL, SQLAlchemy and Alembic. The project still runs as a local, single-user modular monolith. Its player IDs belong to ScoutIQ and survive transfers.

| Table | Reason and keys |
| --- | --- |
| players | One internal person ID and basic attributes. Names can repeat. |
| external_player_identities | Maps each unique provider and external ID to one internal player. Several sources can link to the same player. |
| clubs | One internal ID and stable code per club. |
| competitions | One internal ID and stable code per competition. |
| seasons | One row per competition and season label, with date bounds. |
| club_memberships | Links a player, club, provider and dated stint or observation. Synthetic appearances prove membership only on their recorded dates. |
| player_season_stats | Links player, club, competition-season and import. Each import has at most one row for that stint. Later import versions can coexist with earlier observations. Nullable metrics distinguish unavailable values from recorded zeros. The initial slice includes minutes, goals, assists and xG. Add verified fields through later migrations. |
| market_valuations | Stores one EUR estimate per external identity and observation date, with provenance. The as-of query takes a provider and cutoff and returns the latest eligible observation. Callers can apply freshness separately. |
| dataset_providers | Identifies input sources and scopes their IDs. |
| dataset_imports | Uniquely records provider, release and SHA-256 fingerprint, plus ingestion time. |
| shortlists | Names the local recruitment lists. |
| shortlist_entries | Composite primary key of shortlist and player prevents duplicate targets. Linking to a player preserves the target across transfers and later statistics imports. Club-season selection stays in comparison queries. |

A primary key identifies one row. A foreign key verifies that a referenced row exists. Composite foreign keys keep a valuation's provider aligned with both its identity and import. Normalization keeps club names, players and source identities in their own tables, so a transfer adds observations without duplicating the person's profile. PostgreSQL indexes primary and unique keys automatically. Explicit player and club indexes support history queries. The season, position and minutes index supports scouting cohorts, and the unique identity/date index supports valuation history lookups.

## Import and migration flow

The Phase 1A CSV adapter and matcher produce synthetic club-season profiles and identity decisions. The seeder maps verified links to internal players, keeps unlinked profiles, stores dated club observations and writes all fixture valuation observations. It stores later observations for history even when they are outside the selected snapshot. The tests use an observed zero on the fictional match and missing goals on other profiles.

A transaction treats the entire batch as one operation. The seed locks its statistics provider row, checks the unique import fingerprint and inserts using database keys. Concurrent replays serialize at the source. An identical file replay returns without creating another batch. A failed write rolls back all work. Incremental API adapters can reuse the normalized schema and batch transaction. Future work must define each provider's identity crosswalk and metric semantics, select the authoritative successful import for queries, and establish how to review corrections to same-day valuation conflicts.

SQLAlchemy models map Python classes to relational tables and expose typed SQL queries. Alembic applies a frozen, reversible migration. The application does not create tables by inspecting live models on startup.

## Windows setup

PostgreSQL 19.0 binaries were found under C:/Program Files/PostgreSQL/19/bin. If another machine has no PostgreSQL, use the official Windows installer, install the server and command-line tools, set an administrator password, and keep the default local port 5432 if free. Keep PostgreSQL listening locally. [Official Windows installer](https://www.postgresql.org/download/windows/)

In PowerShell, check the selected instance with pg_isready and connect as the installation administrator. Adjust path and port for the actual installation.

```powershell
$pgBin = 'C:/Program Files/PostgreSQL/19/bin'
& "$pgBin/pg_isready.exe" -h 127.0.0.1 -p 5432
& "$pgBin/psql.exe" -h 127.0.0.1 -p 5432 -U postgres -d postgres -W
```

In psql, create the role and two database names on a fresh instance. The password prompt avoids entering the password as visible SQL.

```sql
CREATE ROLE scoutiq LOGIN;
\password scoutiq
CREATE DATABASE scoutiq OWNER scoutiq ENCODING 'UTF8' TEMPLATE template0 LOCALE 'C';
CREATE DATABASE scoutiq_test OWNER scoutiq ENCODING 'UTF8' TEMPLATE template0 LOCALE 'C';
\q
```

Use the variable names in .env.example. The scripts read the process environment directly. The following prompts populate both URLs for the session. Clear the URLs afterward when working in a shared shell.

```powershell
$credential = Get-Credential -UserName scoutiq -Message 'ScoutIQ PostgreSQL login'
$encodedPassword = [Uri]::EscapeDataString($credential.GetNetworkCredential().Password)
$env:SCOUTIQ_DATABASE_URL = "postgresql+psycopg://scoutiq:${encodedPassword}@127.0.0.1:5432/scoutiq"
$env:SCOUTIQ_TEST_DATABASE_URL = "postgresql+psycopg://scoutiq:${encodedPassword}@127.0.0.1:5432/scoutiq_test"
Remove-Variable credential, encodedPassword
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m scoutiq_db.seed
.venv/Scripts/python.exe -m scoutiq_db.seed
.venv/Scripts/python.exe -m pytest -q
```

Seed commands operate on the development database. Tests require the database named scoutiq_test, install the migration in a unique temporary test schema, and roll its transaction back. A missing test URL skips the PostgreSQL tests. The test role needs permission to create schemas in that dedicated database. Check for model/migration drift on the development database with `.venv/Scripts/python.exe -m alembic check`.

## Interview practice

- Why is a player ID separate from the key of a club-season performance row?
- How do unique constraints and the import transaction cooperate under a retry?
- What would break if historical valuations were overwritten by the newest amount?
- Why is a missing metric stored as SQL NULL?
- How would you decide whether a proposed new index improves a recruitment query?
- How do you roll back a migration while preserving the previous application version?

## Verified Phase 1B results

PostgreSQL 19.0 ran an isolated UTF-8 test database on loopback port 55432. Final pytest run passed all 11 tests, including six PostgreSQL integration tests. Alembic found no model drift. The standalone seed command imported once and skipped the replay, leaving six players, seven club-season records and three dated valuations. The temporary server was stopped after verification.

The latest synthetic batch uses the typed preprocessing and RapidFuzz path before persistence. It writes the existing goals, assists and xG columns and preserves unknowns as SQL NULL. The migration is unchanged. [Fixture results and real-data usage boundary](DATA_ANALYSIS.md)

## Separate Phase 2C database

The existing `scoutiq` database and its shortlist remain the synthetic demo. Phase 2C uses the existing migrated `scoutiq_real` database. The real CSV writer requires `SCOUTIQ_REAL_DATABASE_URL` and rejects mixing the designated real and synthetic providers in either order. [Exact setup and verification commands](DATA_INTEGRATION.md)

## Advanced comparison observations

Alembic revision `0002` adds nullable JSONB `player_season_stats.metric_observations`. It stores validated numeric source fields on the existing profile without changing identity, provenance, or shortlist foreign keys. Missing source fields remain absent. Derived rates and ranks are calculated in the backend.

Run the existing Alembic setup for the real database, then run the following local enrichment step with `SCOUTIQ_REAL_DATABASE_URL` pointing to `scoutiq_real`:

```powershell
.venv/Scripts/python.exe -m scoutiq_ingest.backfill_metrics --performance data/raw/fbref/players_data-2024_2025.csv --mappings-dir data/review --release local-2024-25 --authorize-local-processing
```

The transaction reconciles the pinned league, canonical club and external stint identity, and checks the original minutes, goals, assists and xG before writing. It requires every existing profile in scope to match and rejects conflicting observations. The first backfill updated 2,854 profiles. A replay updated zero. The command also accepts `--clubs` and optional `--league` arguments. The synthetic database needs the schema migration only. [Metric registry and audit matrix](METRICS.md)

## Historical starting positions

Alembic revision `0003` adds `lineup_starts`. Its composite primary key is historical performance profile plus Transfermarkt game ID. The profile foreign key supplies the player, club, season, competition and statistics provider. Game date, recorded position, associated match minutes and source hash track reproducibility. The primary key supports profile replays and grouped distribution queries. Primary/secondary status and shares are computed from the rows so thresholds can change without rewriting history. [Import and rollback workflow](SIMILARITY_ENGINE.md#api-and-local-setup)
