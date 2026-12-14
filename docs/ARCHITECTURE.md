# ScoutIQ architecture

## Design

Use a modular monolith. One FastAPI application owns request validation, queries, analytics and Gemini orchestration. PostgreSQL stores the imported records and shortlist. React with TypeScript and Tailwind renders screens and Plotly charts. Keep HTTP routes thin, feature rules in services, SQLAlchemy models and sessions in the database layer, and Alembic migrations in version control. Use Pandas and NumPy in the importer and analytics, and scikit-learn for cosine similarity. A manual import command keeps ingestion separate from interactive requests while sharing the same schema and metric definitions.

## Data model

The implemented schema is in [DATABASE.md](DATABASE.md). It separates internal players, source identities, clubs, seasons, dated membership observations, versioned statistics, valuations and shortlist targets. A club-season performance row retains the source import and stable player ID. Shortlists reference the player ID so later imports and club changes preserve the target.

## Request and data flow

1. **Import** — Read pinned local CSV snapshots through source adapters, validate typed rows and club-stint grain, reconcile external identities, and select dated valuations. Future API adapters emit the same validated import batches. Print a reconciliation summary and commit validated rows atomically.
2. **Browse and shortlist** — React calls JSON endpoints under `/api/v1`. FastAPI validates IDs, ranges, sorting and pagination. Database changes use a transaction. A duplicate shortlist add is idempotent and a removed entry can be added again.
3. **Compare and find peers** — The backend selects one season and position group, with a provisional minimum of 450 observed minutes. Use a small predefined set of metrics per outfield group and share that set between radar and similarity. Choose axes from validated coverage in week 3. Defender candidates include interceptions, clearances, aerial duels and passing. Midfielder candidates include passing, final-third entries, key passes and interceptions. Forward candidates include non-penalty goals, shots, key passes and tagged take-ons. Use complete rows for the selected metrics. Exclude constant cohort metrics from normalization, and return an unavailable state if fewer than three usable axes or three eligible cohort rows remain. The backend sends raw numbers and tie-aware empirical percentiles to React for comparison. For similarity, apply min–max scaling across eligible peers and compute cosine scores with scikit-learn. Skip zero-length vectors, omit all rows for the query player and retain one best row per candidate player. Use a stable profile ID tie-breaker. A score describes similarity in the chosen metrics.
4. **Interpret recruitment briefs** — Gemini extracts structured filters and preferences from bounded input. FastAPI validates enums, known teams, filter ranges and permitted metrics. Validate EUR valuation ranges and filter against the selected competition snapshot. Treat unavailable values as unverified. Recognize exact tactical positions and unmeasured attributes as unsupported pending historical coverage checks. Ask for a revised brief if a hard requirement cannot be evaluated. Query PostgreSQL using server-owned query code. Rank qualifying rows by the average of requested, direction-adjusted metric percentiles within each candidate's eligible cohort. Require usable observations for requested ranking metrics, use minutes and then profile ID as tie-breakers, and fall back to minutes then ID when the brief has no ranking preferences. Show the interpreted brief, including the effective minimum minutes for metric-based ranking, and display the values that explain each result.
5. **Generate a report** — Fetch one profile and bounded, permitted evidence from the database. Assign evidence IDs to observed values and compute any supported cohort comparisons in Python. Gemini selects and orders predefined claim types and evidence references. Validate IDs, claim types, metric direction and required comparison context, then render the report from server-owned templates. Include the sample period and minutes. Confine interpretations to the metric observed and its cohort. For example, report a high rate of tagged interceptions in context and leave tactical positioning unevaluated. When evidence is too thin, return the available facts and a coverage limitation. When provider output is invalid or a call times out, return a retryable error.

## API sketch

| Path | Purpose |
| --- | --- |
| GET /players and GET /players/{id} | Filter and page historical profiles, or load one profile |
| GET /comparisons and GET /players/{id}/similar | Compare 2–3 profile IDs or find peers from one profile |
| POST /recruitment/query and POST /players/{id}/report | Interpret a brief or generate a grounded report |
| GET /shortlist, PUT /shortlist/{id}, DELETE /shortlist/{id} | Read shortlist and change membership |

Use typed request and response schemas. Return 422 for malformed requests, 404 for unknown profiles and a clear unavailable response for valid requests with insufficient evidence. Map Gemini timeouts and rate limits to actionable errors and keep provider payloads and keys out of logs. Treat user prompts and model output as untrusted data. Gemini receives only the fields needed for each task and has no database credentials or tool access.

## Proposed folder structure

```text
Scout/
├── AGENTS.md
├── docs/                  # project plans, setup and data notes
├── requirements.txt       # Python dependencies
├── .env.example                 # names and placeholders only
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── db/                  # SQLAlchemy models and sessions
│   │   ├── players/             # search, profiles and comparisons
│   │   ├── analytics/           # metrics, cohorts and similarity
│   │   ├── recruitment/         # Gemini adapter, briefs and reports
│   │   ├── shortlist/
│   │   └── ingestion/
│   ├── alembic/
│   └── tests/
├── frontend/
│   └── src/
│       ├── api/
│       ├── components/
│       └── features/
└── data/
    └── raw/                    # pinned local inputs, ignored by Git
```

Create folders as their phases begin. A service function holds rules that need testing independently of HTTP. Add a dedicated repository layer only if shared SQL logic makes it useful.



## Local deployment boundary

The project runs locally as a single-user educational app. Use downloaded, versioned sources and keep raw data, processed data, database exports and credentials out of Git. API provider work and public deployment are outside this scope. The data model can support more leagues after the Premier League import is validated. External AI receives only permitted inputs. Use synthetic evidence where permission remains unresolved.

## Phase 1B implementation

See [DATABASE.md](DATABASE.md) for the implemented schema, migrations, synthetic loader, PostgreSQL setup and tests. This implementation version keeps club-season statistics by import version and keys shortlist targets to stable players. Use the earlier API sketch as a design guide for a later phase.



## Implemented Phase 2A API

[BACKEND.md](BACKEND.md) records the implemented endpoint contract, Swagger setup, current performance columns and configurable CSV adapter. Active profiles use the newest version per source and club-season. The PostgreSQL schema is unchanged.

## Final Phase 3A application path

FastAPI reads recorded starts from PostgreSQL, derives position evidence through the shared resolver, then builds a reference cohort and ranks filtered unique candidates. React requests the evidence through the same similarity API used for rankings. Historical lineup auditing and importing run separately from application requests. [Similarity architecture and contract](SIMILARITY_ENGINE.md)

## Phase 3B recruitment ranking

The recruitment API reads the existing historical performance and lineup evidence, builds a position-compatible percentile cohort and scores qualified candidates with user-defined statistical weights. It shares existing valuation and position services. It creates no records and requires no migration. React submits a structured brief and displays deterministic explanations. [Recruitment contract and results](RECRUITMENT_ENGINE.md)
