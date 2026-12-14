# ScoutIQ similarity engine

The production engine uses historical recorded starting positions from PostgreSQL for eligibility, with observed statistical roles as a fallback on sparse or missing evidence. The same engine supplies Pure Statistical Similarity, Balanced Similarity and Prioritize Same League. Phase 3A awaits manual acceptance. [Historical lineup audit](LINEUP_DATA_EVALUATION.md) · [Earlier V1 and V2 investigation](SIMILARITY_EVALUATION.md)

## Position evidence and eligibility

A start joins the source game, player and historical club IDs to a same-game positive-minute appearance. Import scope is the 2024–25 domestic competition and the matched club-season profile. Substitute listings and disputed keys are excluded. PostgreSQL stores one row per profile and source game with the recorded position, game date, source SHA-256 and associated match minutes. The API groups those rows by detailed position.

The eight analysis families are goalkeeper, centre-back, full-back, defensive midfield, central midfield, attacking midfield, wing and striker. It preserves the original sided position labels and distinguishes established alternatives from limited experience. A supported family requires at least three starts and 20% of the recorded starts. A profile normally needs five starts in the strongest family. A split profile with at least five total starts and at least two independently supported families can also qualify. Automatic selection prefers the leading family, using an existing inferred lens to break a tie if it is one of the leaders. Repeated but insufficient or contradictory evidence can block a detailed search. Sparse or absent evidence may fall back to a labelled statistical inference. Eligibility considers all supported families regardless of recorded primary position. Goalkeepers stay separate.

Recorded lineup labels support positional experience. Season-aggregate statistics describe playing characteristics across all positions in the stint. The data cannot verify going inside, overlapping, pressing duties, or exact minutes spent at a specific position.

## Ranking

The role template supplies the feature groups in `scoutiq_api/similarity_dimensions.py`. Both reference and candidates use the same retained axes and cohort-wide standardization. Keep varying axes with at least 80% observed coverage, at least one axis per essential group and at least five complete reference records. Counts and differences use observed totals per 90. Minimum denominators apply to selected ratio axes. Missing observations remain missing.

Each group gets weight `1 + min(0.5, mean(abs(reference z)) / 4)`, split equally among retained axes. Weighted cosine uses vectors multiplied by the square roots of their axis weights. Style is `(1 + weighted cosine) / 2`. Each group agreement is `1 / (1 + RMS standardized gap)`. Their weighted geometric mean is the agreement term.

| Mode | Style | Group agreement | Same-league preference |
| --- | ---: | ---: | ---: |
| Pure | 1.00 | 0.00 | 0.00 |
| Balanced | 0.70 | 0.20 | 0.10 |
| Prioritize Same League | 0.55 | 0.15 | 0.30 |

Rank by descending score within each evidence tier. A standard match requires positive weighted cosine and maximum/mean gaps at most 2.0/1.25 SD. Exploratory matches follow standard matches and use caps of 2.5/1.5. Role, age, league, club, minutes and date-specific budget limits always apply. Exclude the reference player's identity, keep one candidate stint per identity and use profile ID to break exact ties. The league term expresses a preference and does not measure competitive strength.

## API and local setup

`GET /api/v1/similarity/role?profile_id=...` returns the automatic family, supported alternatives and position distribution. `GET /api/v1/similarity` keeps the existing filters and modes. Supply an evidence-supported `template` to request a different analysis family. Unsupported overrides return 422. Results include candidate compatibility, historical evidence, raw cosine, weighted style, agreement, context and the largest and smallest statistical differences. Legitimate empty searches report their reason.

With the existing local PostgreSQL environment configured, run the migration after making a verified local backup. Source CSVs and intermediate exports remain private.

```powershell
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m scripts.audit_lineup_source
.venv/Scripts/python.exe -m scripts.audit_lineup_profiles
.venv/Scripts/python.exe -m scripts.import_lineup_starts
.venv/Scripts/python.exe -m scripts.similarity_experiment .phase2/lineup-audit/similarity-final.jsonl.gz
```

The import validates the snapshot, external identities, clubs, game scope and expected profile distributions. It rejects conflicting replay data, runs in one transaction and uses profile/game uniqueness. Normal requests read PostgreSQL only. The synthetic database requires the same migration and works without lineup rows. Upstream rights remain unconfirmed. See [Data sources](DATA_SOURCES.md).

## Integration validation

The final engine was evaluated on the same 2,854 performance profiles and five leagues in all three modes, using 900 minutes and top ten with no age, club or budget constraints. The scoring formulas were unchanged from the lineup experiment.

| Metric per mode | Preserved V3 | Final |
| --- | ---: | ---: |
| References with results | 1,539 | 1,545 |
| References with at least five | 1,535 | 1,541 |
| References with ten | 1,530 | 1,536 |
| Reference role evidence failures | 30 | 24 |
| Below requested minutes | 1,284 | 1,284 |
| No defensible statistical match | 1 | 1 |
| Unexplained empty searches | 0 | 0 |

Coverage for references with at least 900 minutes is 1,545 of 1,570 (98.41%). The database has 35,589 starts across 2,276 active player profiles. The final resolver identifies 1,760 profiles with recorded family evidence, 516 with limited starts, and 578 without starts. Import replay inserted zero rows. Player, club, competition and valuation counts remain 2,718, 96, five and 54,825, respectively. One shortlist remains, with zero entries both before and after integration.

Four of the five previous split-position regressions return ten results: Ruben Loftus-Cheek, Badredine Bouanani, Khalil Fayad and Rassoul Ndiaye. Pedro’s four attacking-midfield and two right-wing starts remain below the strongest-family or two-family rule. Two additional searches recovered. No previously nonempty search became empty. The Frankfurt stint for Omar Marmoush went from nine results to eight.

Balanced mode retained zero recorded-position conflicts. Its large-gap count stayed at 1,937. Mean weighted style was 0.8702 before and 0.8702 after to four decimals, and mean agreement moved from 0.6297 to 0.6298. The three modes retained zero unexplained empty searches, duplicate player identities, goalkeeper/outfield mixes or invalid scores in the full audit. These measurements reflect position-source consistency and statistics rather than independent scouting accuracy. Mixed-role players can still have statistically credible but tactically debatable matches because position-specific performance splits are unavailable.

Gvardiol defaults to full-back based on 23 starts and offers centre-back based on 13. Cucurella’s primary is left-back, and Acerbi remains excluded from that comparison. Cubarsí’s constrained Bundesliga search continues to exclude Davies. Vinicius’s wide search continues to exclude De Ketelaere while they can share an eligible central-forward family. Shortlist endpoints and existing fixtures passed regression tests.

The live API benchmark covered 75 sequential requests, including the Cubarsí league and age case, and returned a **485 ms median and 667 ms approximate p95** on this machine. The earlier V1 HTTP benchmark had 383 ms median and 555 ms approximate p95. These runs were taken at different times. The production path now includes a grouped PostgreSQL evidence query, position validation and additional response serialization. The offline Balanced numerical pass was 19.5 ms median and 40.6 ms p95, versus 17.8 and 38.3 in the preserved V3 run. No caching or background services were introduced.

The final backend suite passed **61 tests** after cleanup and the production frontend build passed. The local Chrome flow verified the profile distribution, automatic and alternate positions, direct comparison, Back, refresh, session persistence, a narrow viewport and Clear All. Start the app with the normal `start-scoutiq.ps1` launcher. A suggested manual check is to open Gvardiol’s profile, search from each of his positions, compare a candidate, return and confirm the selection is retained. Repeat with a dated budget and a league filter.

## Repository and rollback

Source code is separated across `scoutiq_api` for evidence, ranking and routes, `scoutiq_db` and `migrations` for storage, `scripts` for local audit, import and evaluation, `frontend/src` for the UI, and `tests` and `docs` for verification. The scoped cleanup removed the retired V2/V3 adapters, their experimental tests, the superseded evaluation scripts and the unused feature extractor. Historical decisions and measured results remain in the two evaluation documents. The final reusable offline evaluator and comparison tool remain. Generated private artifacts and the database backup remain ignored.

There were 104 tracked repository files at the pre-integration tag and 101 after the integration. The checkpoint `scoutiq-pre-lineup-integration` points to `355c247`. To inspect or run the previous version safely, check out the tag in a separate checkout. Its application can ignore the additive lineup table. The private backup `data/exports/scoutiq_real-pre-lineup.dump` was verified by listing archive contents and checking its pre-integration shortlist entries. The archive SHA-256 is `F4944799571CF5D6EFF080DFA210B1A9ED4B5A3634B93D78AD3C89A4400B4876`. For a full data rollback, restore the archive into a separate PostgreSQL database and validate it before reconnecting. Applying `alembic downgrade 0002` removes imported lineup observations and is only needed if explicitly rolling back the additive schema.

Phase 3A implementation is complete and awaiting manual acceptance. Phase 3B and Phase 4 remain paused.

The timed final repeat took 83.0 seconds and peaked at 189,513,728 bytes (about 181 MiB) in the Python worker. All 8,562 final search records reproduced exactly after excluding timings. Live checks included the representative names from all eight families, rejection of an unsupported goalkeeper override, deterministic Gvardiol centre-back ranking, and combined league/age/budget and club constraints across all modes. A deliberately empty search returned a specific filter explanation.
