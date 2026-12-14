# Phase 2C data integration

## Status

The operator authorized private local processing, matching and import of the downloaded releases. Third-party licensing permission remains unconfirmed. The CLI uses --authorize-local-processing to record operator authorization. Keep the original and derived data local. No source files were modified.

The already migrated scoutiq_real database was used for the real import. The synthetic database and its shortlist remain independent.

## Verified real import

| League | Profiles | Distinct players in league | Clubs | Exact links | Candidate review | Unmatched | Fresh valuation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Premier League | 574 | 563 | 20 | 528 | 44 | 2 | 512 |
| La Liga | 601 | 590 | 20 | 512 | 83 | 6 | 458 |
| Bundesliga | 492 | 481 | 18 | 455 | 34 | 3 | 440 |
| Serie A | 634 | 600 | 20 | 595 | 32 | 7 | 538 |
| Ligue 1 | 553 | 544 | 18 | 498 | 49 | 6 | 434 |
| Total | 2,854 | 2,718 across leagues | 96 | 2,588 | 242 | 24 | 2,382 |

Exact linkage covers 90.7% of profiles. Fresh valuations cover 83.5% at 30 May 2025. The remaining profiles had stale observations (141), no eligible observation by the cutoff (65), or an unresolved identity (266). No fuzzy candidates were automatically accepted. Linked identities can be shared across multiple club and league profiles. Unresolved profiles remain visible and do not qualify for budget filters.

PostgreSQL contains 54,825 dated market observations and ten import records. Replaying each league reported that the batch already existed. Verification found no duplicate player-club-season-provider profiles or synthetic providers in the real database. The five mapping files and five candidate review files are under ignored data/review. Club aliases were checked against historical league club catalogues. The importer accepts both ISO dates and ISO timestamps for birth dates.

Chrome checks against the live real database passed for dashboard coverage, Explorer search and filtering, pagination, global autocomplete, profile statistics and valuation history, comparison, shortlist persistence after reload, and Market budget results. The browser test removed its temporary shortlist entry. The 31 existing automated tests and the frontend production build passed.

Local sequential API requests on Windows and PostgreSQL 19, 20 measured requests per endpoint after one warm-up:

| Endpoint or query | p50 | p95 |
| --- | ---: | ---: |
| Player list | 35.7 ms | 38.5 ms |
| Name search | 17.4 ms | 18.2 ms |
| Season-filtered page | 18.8 ms | 20.6 ms |
| Player profile | 7.2 ms | 8.3 ms |
| Valuation history | 4.3 ms | 5.2 ms |
| Historical budget | 140.2 ms | 164.8 ms |
| Comparison | 7.8 ms | 9.3 ms |

| Local file under data/raw | Observed bytes |
| --- | ---: |
| fbref/players_data-2024_2025.csv | 2,648,432 |
| transfermarket/appearances.csv | 198,398,405 |
| transfermarket/clubs.csv | 208,374 |
| transfermarket/games.csv | 28,965,132 |
| transfermarket/player_valuations.csv | 39,647,280 |
| transfermarket/players.csv | 19,624,138 |
| transfermarket/transfers.csv | 18,112,063 |

## Pipeline and verified behavior

The audit reads CSV records sequentially and keeps fingerprints to count repeated rows and keys. Review headers against the documented adapter and inspect missing fields, invalid dates, season and competition labels, positions and duplicate keys before proceeding. A repeated candidate key may be a source collision or a legitimate observation. Inspect conflicts and verify the season of the performance export from its release and contents. The current adapter selects the documented Premier League labels and 2024 league games, drops the recognized combined-stint labels, and preserves individual clubs. Confirm the source uses those labels before accepting the pilot.

The existing pipeline preserves display names and uses normalized names for linkage. A unique exact name with compatible birth year and historical club evidence can qualify automatically, with nationality checked when known. RapidFuzz suggestions require human review. Review all proposed manual links and a sample of exact links. Inspect ambiguous candidates and unresolved profiles separately. The adapter prints exact, manual, review and unmatched counts by profile, plus distinct linked provider identities. Keep unresolved profiles visible. A player with multiple stints can contribute several profiles, so profile linkage coverage and distinct linked identities answer different questions.

The 30 May 2025 snapshot considers only positive observations on or before the cutoff. Values more than 180 days old are stale. Missing and unlinked values stay unavailable, and conflicting observations need reconciliation. The database stores dated observations for linked identities, including later history. Historical budget queries enforce the cutoff and freshness independently. These amounts are market estimates. Reviewed mappings and candidate reports go under ignored data/review.

The existing schema persists minutes, goals, assists, expected goals and dated valuation history. The API calculates supported per-90 rates using stored minutes. The adapter prepares additional metrics without adding database columns. Missing goals, assists and xG remain NULL. The current schema requires observed minutes, so a batch with a missing minutes record fails validation before writes.

The fictional CSV integration test verified two separate club stints for one player, replay idempotence and PostgreSQL-backed API search. New tests check audit counts and rejection of mixed real and synthetic provider families in both write orders. All 31 tests passed with isolated PostgreSQL 19 and the frontend production build passed.

## Replay the local import

From the project root in Windows PowerShell, with operator authorization for the stated private local scope:

~~~powershell
$performance = 'data/raw/fbref/players_data-2024_2025.csv'
$valuations = 'data/raw/transfermarket'
.venv/Scripts/python.exe -m scoutiq_ingest.audit_csv --performance $performance --transfermarkt-dir $valuations --authorize-local-processing

# Use the same pinned release label when verifying a replay.
$release = 'local-2024-25'
.venv/Scripts/python.exe -m scoutiq_ingest.import_csv --performance $performance --transfermarkt-dir $valuations --release $release --authorize-local-processing --mappings data/review/GB1-mappings.json
~~~

Check data/review/phase2c-audit.json and data/review/premier-league-2024-25.csv. Record the release references, operator authorization and unconfirmed licensing status privately. Give the adapter a reviewed JSON file with --mappings when needed, using the shape described in [BACKEND.md](BACKEND.md). Reconcile disagreements and prove actual league coverage before writing.

The existing scoutiq_real database is already migrated. For a fresh installation only, create the database using the local PostgreSQL administrator in psql connected to postgres:

~~~sql
CREATE DATABASE scoutiq_real OWNER scoutiq ENCODING 'UTF8' TEMPLATE template0 LOCALE 'C';
~~~

Use the role from the existing encrypted startup configuration if it differs from scoutiq. In the PowerShell session holding the previous variables, prompt for that role's password and run the migration and import:

~~~powershell
$credential = Get-Credential -UserName scoutiq -Message 'Local ScoutIQ database login'
$dbUser = [Uri]::EscapeDataString($credential.UserName)
$dbPassword = [Uri]::EscapeDataString($credential.GetNetworkCredential().Password)
$env:SCOUTIQ_REAL_DATABASE_URL = "postgresql+psycopg://${dbUser}:${dbPassword}@127.0.0.1:5432/scoutiq_real"
Remove-Variable credential, dbUser, dbPassword

$previous = $env:SCOUTIQ_DATABASE_URL
try {
    $env:SCOUTIQ_DATABASE_URL = $env:SCOUTIQ_REAL_DATABASE_URL
    .venv/Scripts/python.exe -m alembic upgrade head
    if ($LASTEXITCODE) { throw 'Migration failed.' }
    $argsForImport = @('--performance', $performance, '--transfermarkt-dir', $valuations, '--release', $release, '--authorize-local-processing', '--mappings', 'data/review/GB1-mappings.json', '--write-db')
    # For another league, append --league and its code and use its corresponding mappings file.
    .venv/Scripts/python.exe -m scoutiq_ingest.import_csv @argsForImport
    if ($LASTEXITCODE) { throw 'Import failed.' }
    .venv/Scripts/python.exe -m scoutiq_ingest.import_csv @argsForImport
    if ($LASTEXITCODE) { throw 'Replay failed.' }
} finally {
    $env:SCOUTIQ_DATABASE_URL = $previous
    Remove-Item Env:SCOUTIQ_REAL_DATABASE_URL -ErrorAction SilentlyContinue
}
~~~

Verify the replay says “Batch already imported” and that profile, identity and valuation counts are unchanged. Use a separate backend port to preserve the existing synthetic service and shortlist. Run in separate terminals. If Vite is already running for this checkout, stop it in its original terminal before starting it with the new backend URL.

~~~powershell
# Backend terminal
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-backend.ps1 -Database scoutiq_real -Port 8001

# Frontend terminal
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-frontend.ps1
~~~

Open [the local frontend](http://127.0.0.1:5173) and confirm the historical dataset label and league counts. Test name search, autocomplete, filters, pagination, profiles, comparisons, market filters, missing fields and shortlist persistence. Reconcile sample transfer stints and valuation observations with the authorized source. Check that after-cutoff and stale observations cannot qualify. For timings, warm up each local endpoint and record sample count, median and 95th percentile for search, filtered pagination, profile, valuation history and budget filters. Record the profile count, query shape and hardware with the measurements. Keep timings and reconciliation counts private if the source scope requires it.
