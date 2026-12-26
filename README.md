# ScoutIQ

ScoutIQ is a private, local football scouting application. Normal startup uses the real 2024–25 dataset in PostgreSQL database `scoutiq_real`.

## Start on Windows

In VS Code, choose **Tasks: Run Task → ScoutIQ: Start All**. To start the services independently, run these commands in separate integrated PowerShell terminals.

```powershell
.\start-backend.ps1
.\start-frontend.ps1
```

Use Ctrl+C in the relevant terminal to stop a service. Uvicorn reloads Python source changes and Vite handles frontend hot reload. [ScoutIQ](http://127.0.0.1:5173) · [Local startup and troubleshooting](docs/LOCAL_STARTUP.md)

PostgreSQL must already be running, and the real database must already be migrated and populated. First-time setup and dependency commands are in [the backend guide](docs/BACKEND.md) and [the frontend guide](docs/FRONTEND.md). If credentials have never been saved, run `.\start-backend.ps1 -Configure` in PowerShell. The encrypted credential file `.env.postgres.clixml` is ignored by Git. The committed frontend environment file contains public loopback settings only.

## Explicit synthetic testing

Automated tests use a separate `SCOUTIQ_TEST_DATABASE_URL`. For an interactive synthetic backend, explicitly run `.\start-backend.ps1 -Database scoutiq -Port 8000`. If you want a frontend for that backend, run `.\start-frontend.ps1 -BackendPort 8000` after stopping any existing Vite instance for this checkout. Normal startup uses the real database and reports failures when it is unavailable.

## Final player similarity

Profiles show recorded historical starting positions where available. Similarity selects an analysis position automatically and offers alternate supported families for versatile profiles. On a database from before the lineup integration, apply migration `0003` and use the [local ingestion and evaluation commands](docs/SIMILARITY_ENGINE.md#api-and-local-setup). Phase 3A awaits manual acceptance.

## Recruitment Intelligence

Use the [Recruitment Intelligence page](http://127.0.0.1:5173/recruitment) to rank historical players using position evidence, hard constraints and weighted performance priorities. [Scoring, request format and validation](docs/RECRUITMENT_ENGINE.md)

Use the [Recruitment assistant](http://127.0.0.1:5173/assistant) to search the same historical database in natural language. A clear brief runs automatically and follow-up instructions refine the active search. Set a server-side Gemini key before startup to enable the assistant. [Configuration and privacy](docs/AI_RECRUITMENT_ASSISTANT.md)
