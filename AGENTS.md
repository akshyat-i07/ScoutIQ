# ScoutIQ development instructions

## Scope and workflow

- ScoutIQ is a private, local, single-user, non-commercial college and portfolio project. Real-data processing is limited to the downloaded 2024–25 performance and valuation snapshots when permitted, starting with the Premier League. Public deployment, commercialization, advertising and data redistribution are outside the approved scope.

- Read docs/PRD.md, docs/ARCHITECTURE.md, docs/ROADMAP.md and docs/DATA_SOURCES.md before changing the project. Follow the user's latest instructions when they update the plan.
- Phase 1A authorizes the local Python audit and integration prototype, tests and minimal dependencies. Use synthetic fixtures for automated testing. The Phase 2C operator authorization applies only to the named local real-data workflow. Phase 1B is authorized on synthetic data. Work in small, reviewable phases and verify each phase at its normal entry point.
- Keep the seven agreed features in one modular monolith with React, TypeScript, Tailwind and Recharts on the frontend, and FastAPI, PostgreSQL, SQLAlchemy and Alembic on the backend. Use Pandas, NumPy, scikit-learn, Gemini and Pytest for their roles in the architecture.
- Explain consequential engineering decisions in plain language. Name what you verified and flag what remains uncertain. Record changes to accepted scope or data contracts in the relevant plan document.

## Data and credentials

- Use environment configuration for database credentials and API keys. Keep real values, raw data and local database dumps out of Git. Document required variables with placeholders. Keep the Gemini key on the server.
- Preserve source IDs, provenance, documented units and the distinction between missing values and observed zeros. Compute rates and cohort statistics from imported data. Keep isolated test fixtures out of the demo database.
- Keep one local shortlist without authentication or account ownership. Validate historical EUR ranges against dated estimates. Use broad roles for historical filters until detailed positions are validated. Preserve the broad source role and ground report language in the metric definition and sample.
- Verify source rights and attribution for intended use. Pass only permitted, necessary evidence to Gemini.
- Validate all inputs at the API boundary and after LLM output. Use bound SQLAlchemy queries. Resolve IDs against database records. Keep filtering, ranking and numeric report claims grounded in backend-validated evidence.

## Changes and verification

- Keep the development lifecycle user-controlled. Never automatically stop or restart the user-managed backend or frontend during implementation. Preserve existing VS Code terminals. Ask the user before a disruptive restart, and open external terminal windows only with explicit authorization.
- Prefer Uvicorn reload, Vite hot reload, pytest with isolated fixtures, FastAPI TestClient, mocked Gemini, frontend builds, and smoke tests against existing healthy services. Start isolated test servers only when necessary and clean up only the processes created for that test. Never indiscriminately terminate Python, Node.js, or PowerShell processes.

- Manage schema changes with Alembic. Keep imports transactional, reproducible and idempotent. Test deduplication and failure behavior where relevant.
- Use Pytest for backend logic and integration. Mock external Gemini calls in automated tests. Run the checks relevant to the change, and manually verify affected frontend workflows.
- Keep diffs focused and preserve existing user changes. Report any test you could not run and the specific reason.



Phase 2A authorizes the local FastAPI backend and configurable CSV adapter. Run the integration suite using [BACKEND.md](docs/BACKEND.md). Phase 2C authorizes private local processing and ingestion of the downloaded 2024–25 snapshots in scoutiq_real. Record third-party licensing status as unconfirmed, and respect any specifically applicable prohibition. Phase 2B authorizes the local React frontend. Wait for user approval before implementing similarity or AI.




