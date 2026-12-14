# ScoutIQ

ScoutIQ is a private, local football scouting application. Normal startup uses the real 2024–25 dataset in PostgreSQL database `scoutiq_real`.

## Start on Windows

From the project root, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-scoutiq.ps1
```

Open [ScoutIQ](http://127.0.0.1:5173). The launcher runs both services in the background and verifies the frontend proxy reaches the real database through backend port 8001. Running it again reuses verified healthy instances. If a port belongs to another application or an old ScoutIQ instance, the launcher explains what to check without stopping it. Service logs are kept under the ignored `.phase2/startup` directory.

PostgreSQL must already be running, and the real database must already be migrated and populated. First-time setup and dependency commands are in [the backend guide](docs/BACKEND.md) and [the frontend guide](docs/FRONTEND.md). If credentials have never been saved, run `.\start-backend.ps1 -Configure` in PowerShell. The encrypted credential file `.env.postgres.clixml` is ignored by Git. The committed frontend environment file contains public loopback settings only.

## Explicit synthetic testing

Automated tests use a separate `SCOUTIQ_TEST_DATABASE_URL`. For an interactive synthetic backend, explicitly run `.\start-backend.ps1 -Database scoutiq -Port 8000`. If you want a frontend for that backend, run `.\start-frontend.ps1 -BackendPort 8000` after stopping any existing Vite instance for this checkout. Normal startup uses the real database and reports failures when it is unavailable.

## Final player similarity

Profiles show recorded historical starting positions where available. Similarity selects an analysis position automatically and offers alternate supported families for versatile profiles. On a database from before the lineup integration, apply migration `0003` and use the [local ingestion and evaluation commands](docs/SIMILARITY_ENGINE.md#api-and-local-setup). Phase 3A awaits manual acceptance.

## Recruitment Intelligence

Use the [Recruitment Intelligence page](http://127.0.0.1:5173/recruitment) to rank historical players using position evidence, hard constraints and weighted performance priorities. [Scoring, request format and validation](docs/RECRUITMENT_ENGINE.md)
