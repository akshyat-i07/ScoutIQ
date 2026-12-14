# ScoutIQ product requirements

## Goal and audience

ScoutIQ helps a sporting director or scout turn a recruitment brief into a shortlist backed by observed football performance. The MVP is a local, single-user portfolio demo using one historical league-season of real data. Start with the 2024–25 Premier League and the candidate sources in [DATA_SOURCES.md](DATA_SOURCES.md), subject to usage rights and data validation. Display that coverage throughout the workflow and compute age at season end. A historical shortlist supports an evaluation exercise. Current availability, transfer fees, salaries and projected performance are outside the historical MVP. ScoutIQ is a private, local, single-user, non-commercial college and portfolio project. Real-data processing is limited to the downloaded 2024–25 performance and valuation snapshots when permitted, starting with the Premier League. Public deployment, commercialization, advertising and data redistribution are outside the approved scope.

## Core workflow

A scout opens the database, filters for a role and minutes played, inspects a profile, and compares candidates. They can use similarity to find alternatives, enter a natural-language brief to get ranked matches, generate an evidence-backed report and save players to a persistent shortlist. Each tool also works directly from its own entry point.

| Feature | MVP acceptance criteria |
| --- | --- |
| Database search | Match full or partial player names case-insensitively. Combine club, league, season, nationality, broad role, age, minutes, supported metric and EUR valuation filters. Sort by name, minutes or a supported metric. Paginate with stable ordering. Show a clear empty state and allow filters to be cleared. |
| Player profiles | Show player name, historical club, source position group, age at season end, appearances, minutes and available metrics with units and source. Show unavailable values explicitly. |
| Comparison | Select two or three distinct records in the same position group and league-season. Display raw values in a table and cohort percentiles for comparable metrics on a Plotly radar. Display the cohort, sample size and any reason the radar is unavailable. |
| Similarity | From a player profile, return up to five eligible peers with similarity scores and shared metric values. Exclude the query player, explain the cohort and handle an ineligible query or insufficient peers. |
| Recruitment assistant | Accept a short brief. Show interpreted supported constraints, any unsupported requirements and up to five candidates from the database. Every candidate satisfies all supported hard constraints. If an unsupported hard requirement could change eligibility, ask for a supported revision. Explain rankings with actual values and show explicit empty results. |
| Scouting reports | Generate a report for a selected profile with a statistical summary, strengths and limitations supported by stored observations. Show minutes, period and source. Limit each claim to an approved evidence template and validate its references before rendering. |
| Shortlist | Add, list and remove saved profiles. Prevent duplicate entries and preserve the shortlist across app restarts. |

## Scope and quality

Use source roles to group players as defenders, midfielders, forwards and goalkeepers. Keep the same three outfield groups for comparisons, similarity and recruitment. Allow goalkeeper profiles and shortlisting, and show goalkeeper reports limited to supported observations. Display validated attacking, defensive, passing, creativity and tagged take-on metrics from the data document. Use a smaller role-specific set for the radar and similarity. Source roles support broad filtering. Treat exact tactical positions as unsupported and ask the scout before substituting a broader role. Show missing and small-sample states rather than presenting rankings on incomplete evidence.

Keep the experience usable on a laptop with keyboard-accessible controls and a readable comparison table. Validate requests on the server, bound page sizes and model input sizes, and report invalid input, unavailable analytics and provider errors clearly. Gemini failures leave browsing, comparisons, similarity and shortlisting available. Store credentials server-side in environment variables.

The MVP uses one local shortlist with no authentication, account setup or multi-user ownership. Budget-based recruitment is in V1 where verified dated valuations exist. Treat EUR ranges as market-estimate filters and display valuation dates. Profiles show available history and comparison tables include valuation. Similarity can filter to verified cheaper alternatives. Preserve unvalued players and mark budget eligibility unverified. Expansion to the other four major European leagues follows successful Premier League integration under the same private scope. Use permitted fixtures for functionality that needs external AI until the exact source evidence is cleared.

## Completion check

Demonstrate the full scout workflow with imported data, including a no-match brief and a report with evidence. Reconcile sample player totals with source records and rerun the same import without duplicate rows. Confirm persistence after restarting the app. Run the automated quality checks and repeat the core workflow in the browser. See [ROADMAP.md](ROADMAP.md) for phase gates.


## Feasibility with the proposed release

| Workflow | Feasible MVP scope |
| --- | --- |
| Search and filtering | Name, historical club, broad role, observed minutes and historical age when birth date is present. |
| Profiles | Source metadata and validated counts, rates and coverage. |
| Comparison | Raw statistics and a radar for one outfield cohort with sufficient comparable data. |
| Similarity | Cosine similarity within an eligible outfield cohort. Results reflect measured actions and their sample. |
| Recruitment | Database-backed ranking for supported historical filters and observed performance, including requests for chance creation or interceptions. Use validated EUR estimates for budget constraints. Exact tactical positions need clarification. |
| Grounded reports | Evidence-backed summaries of measured actions and relevant sample limitations. Goalkeeper reports are limited to supported facts. |
| Shortlist | One persistent local shortlist, independent of dataset coverage beyond valid profile IDs. |



