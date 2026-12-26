# ScoutIQ roadmap

## V1 — Historical scouting platform

Four-week target, starting with one league-season and a local single-user shortlist.

| Week | Deliverable | Exit check |
| --- | --- | --- |
| 1 | Phase 1A audits inputs, prototypes matching, validates dated valuations and produces review outputs. Phase 1B adds migrations and synthetic imports. Audit real inputs only after confirming usage rights. | Run fixture tests. Verify rights, actual coverage and representative real cases before relying on real data. Confirm an import replay is idempotent. |
| 2 | Player explorer, profile and valuation history, one shortlist. | Check filters, budget unknowns, transfer stints and persistence. |
| 3 | Comparison, role percentiles, similarity and lower-value alternatives. | Verify rates, cohorts, small samples and strict valuation comparisons. |
| 4 | Gemini brief extraction, grounded reports and end-to-end tests. | Validate budgets server-side, reject fictional claims, test unavailable evidence and reserve time for fixes. |

Phase 1A excludes database, API, frontend, Gemini and scheduled updates. Rights, club-stint coverage, matching precision and usable valuation coverage are the major gates. After validation, extend the same pipeline to La Liga, Bundesliga, Serie A and Ligue 1 with league-specific valuation dates.

## Local scope and next approval

Complete the verified synthetic Phase 1A/1B integration path. Audit or import either downloaded real dataset only after its intended private educational processing is cleared. The project remains local and non-commercial. Expand the historical imports to the other four major leagues after the Premier League is validated. Phases 2A and 2B are approved. [Setup and tests](DATABASE.md)

## Phase 2A — Local API

Use [BACKEND.md](BACKEND.md) to run the player, valuation, comparison and shortlist endpoints. The permission gate applies to opening and loading the two downloaded exports. The synthetic API can run immediately. The local API serves the Phase 2B frontend.

## Phase 2B — Local frontend

The frontend provides the dashboard, player explorer, club-season profiles, comparison, market valuations and the persistent shortlist. See [FRONTEND.md](FRONTEND.md) for startup and verification. Similarity and AI remain placeholders pending approval for the next phase.

## Phase 2C — Premier League 2024–25

The operator authorized the local audit and import. After the Premier League pilot validated, all five leagues were imported into scoutiq_real and replayed without duplicate profiles. Third-party licensing permission remains unconfirmed. [Phase 2C results and local startup](DATA_INTEGRATION.md)

## Phase 3A — Player similarity

Manually approved. The live engine uses PostgreSQL starting-position evidence, automatic roles and optional supported overrides. [Method and verification](SIMILARITY_ENGINE.md)

## Phase 3B — Recruitment Intelligence

The recruitment page supports all eight families, historical constraints, weighted percentiles and deterministic evidence. [Recruitment implementation and results](RECRUITMENT_ENGINE.md)

## Phase 4A — Recruitment Assistant

The assistant interprets natural-language requirements and automatically runs the existing ranking for valid briefs. Manual acceptance covers clarification, follow-up filters, result parity and shared player actions. Phase 4B remains gated by approval. [Assistant setup and testing](AI_RECRUITMENT_ASSISTANT.md)
