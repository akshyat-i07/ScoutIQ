# Recruitment Intelligence

The role templates below describe the default attributes. The [opt-in compatibility audit](FLEXIBLE_RECRUITMENT_ATTRIBUTES.md) covers additional attributes, the coverage gates and conversational priority changes.

Recruitment Intelligence searches without a reference player. The React form submits a typed request to FastAPI. The service reads the existing PostgreSQL performance, recorded-start and valuation tables. It reuses the shared position resolver, search constraints, valuation policy and percentile formula. Its weights come from the recruitment brief. The existing similarity calculation, schema and comparison workflow are unchanged.

## Request and results

- `GET /api/v1/recruitment/options` returns the eight positions, per-position attributes and metric definitions, plus the available historical season labels.
- `POST /api/v1/recruitment/search` accepts a `RecruitmentRequest`. Required fields are `position` and `priorities`. Optional fields are `season` (default 2024–25), `competition_ids` (default all available), `club_id`, `nationality`, `min_age`, `max_age`, `min_value_eur`, `max_value_eur`, `min_minutes` (default 900), `valuation_as_of` (default selected season end), and `limit` (default page size 10, maximum page size 25), and `offset` (default 0). The UI pre-fills the dataset valuation date, 30 May 2025 for the current snapshot.
- The response includes the selected position, season, leagues, reference cohort size and minutes floor, eligible and scored profile counts, warnings, normalized weights and ranked recommendations. Each recommendation carries a historical performance profile, dated valuation when eligible, recorded position evidence, compatibility, overall score, raw metrics, percentiles and attribute-level weights and scores.
- Invalid priority ranges, unsupported attributes, unknown positions, invalid ranges and unavailable league/season combinations return HTTP 422. A missing provider with an active budget returns 409. Valid searches with insufficient evidence or no matching candidates return HTTP 200 with an explicit empty reason.

Example request:

```json
{
  "position": "cm",
  "priorities": {"Ball progression": 4, "Possession retention": 4, "Creativity": 3},
  "season": "2024-25",
  "min_minutes": 900,
  "max_age": 24,
  "max_value_eur": 35000000,
  "valuation_as_of": "2025-05-30",
  "limit": 5
}
```

Age is calculated from year of birth and the historical season end. Nationality matches the source code case-insensitively. League selection is inclusive across the requested leagues. Club, minutes, nationality, age and EUR ranges combine as filters. Budget uses the most recent configured-provider estimate in the inclusive 180-day window ending at the cutoff. Missing, future and stale estimates cannot satisfy a budget. Without budget bounds, unavailable estimates are shown explicitly and do not exclude the player. Age and market value are absent from the score.

## Eligibility, exposure and ranking

Position eligibility uses recorded primary and established secondary families, or statistical inference for profiles with sparse or missing lineup evidence. The reason is returned per candidate. Strong incompatible evidence, unresolved roles and goalkeeper/outfield conflicts exclude a profile. Profile statistics describe all recorded club-season minutes.

The reference cohort contains compatible club-season stints in the selected season and leagues at or above the greater of 900 minutes and the requested minimum. A user minimum below 900 can admit candidates with fewer minutes while preserving the 900-minute reference floor. Age, budget, nationality and club do not restrict the cohort. Transfers can contribute separate stints to the reference distribution. Candidate recommendations are deduplicated by internal player ID after scoring. Pooled league percentiles have no league-strength adjustment or same-league bonus.

For an observed value x, the percentile is 100 × (count below x + 0.5 × count equal to x) / population size. For a lower-is-better metric, subtract that result from 100. Each active metric needs observations in at least five profiles and at least half of the compatible cohort. Pass completion requires 100 attempts, take-on success 20 attempts, cross handling 30 opportunities and launched pass completion 30 attempts. The aerial win percentage has no stored duel-volume denominator. It measures observed success where available and has weaker exposure evidence.

The athlete needs an observed value for every active metric. When an active metric is missing or below its attempt threshold, the candidate is excluded and counted as incomplete. An observed zero is valid. Each attribute is the arithmetic mean of its metric percentiles with equal internal weights. Only nonzero priorities enter the weighted sum. Priority 0 is Not required, 1 Low, 2 Medium, 3 High and 4 Essential. Divide each nonzero priority by the sum of all active priorities. Final score = sum of (attribute score × normalized priority). Essential adds weight and does not set an automatic cutoff.

Sort by score descending, minutes descending and profile ID ascending. Keep the highest-ranked stint per player, then paginate the ranked population using the requested offset and page size. This is a 0–100 score of statistical fit for the selected priorities. It is uncalibrated to transfer success, player potential or scouting accuracy. Metrics such as low dispossessions can reflect exposure or team usage. No profile is assigned tactical behavior from these measurements. Striker link-up play was omitted because the registry lacks direct measurements of that responsibility.

## Frontend workflow

Open Recruitment Intelligence from the sidebar. Select a family, filter the population and set one or more attribute priorities. Search runs on Find Players. Edits hide the old results until submitted. The table supports local sorting, sequential displayed ranks, score breakdowns, linked profiles and shortlist actions. Select two or three candidates for the existing Comparison page. A tab-local session stores the draft, submitted request, chosen sort, expanded row, comparison selection and scroll. TanStack Query keeps results on navigation and refetches the saved request after refresh. Clear All clears the active search and restores defaults.

Future structured assistant output can populate the same validated request with existing family and attribute identifiers. Future orchestration must validate or clarify unsupported requirements before executing this local endpoint. No external service is wired into this implementation.

## Position attribute registry

| Family | Attribute | Metrics and directions |
| --- | --- | --- |
| st | Finishing | `finishing` Goals minus npxG (higher, (G-PK − npxG) × 90 / Min) |
| st | Goal threat | `npxg` Non-penalty xG (higher, npxG × 90 / Min) |
| st | Aerial ability | `aerial` Aerial duels won (higher, Won%) |
| st | Chance creation | `xag` Expected assisted goals (higher, xAG × 90 / Min) · `keys` Key passes (higher, KP × 90 / Min) |
| st | Ball carrying | `carries` Progressive carries (higher, PrgC × 90 / Min) |
| wing | Dribbling | `takeons` Successful take-ons (higher, Succ × 90 / Min) · `takeon_pct` Take-on success (higher, Succ × 100 / Att_stats_possession) |
| wing | Ball progression | `carries` Progressive carries (higher, PrgC × 90 / Min) · `progress` Progressive passes (higher, PrgP × 90 / Min) |
| wing | Chance creation | `xag` Expected assisted goals (higher, xAG × 90 / Min) · `keys` Key passes (higher, KP × 90 / Min) |
| wing | Crossing | `box_crosses` Crosses into the box (higher, CrsPA × 90 / Min) |
| wing | Goal threat | `npxg` Non-penalty xG (higher, npxG × 90 / Min) |
| wing | Possession retention | `dispossessed` Dispossessions (lower, Dis × 90 / Min) |
| cam | Creativity | `xag` Expected assisted goals (higher, xAG × 90 / Min) · `keys` Key passes (higher, KP × 90 / Min) |
| cam | Through passing | `through` Through balls (higher, TB × 90 / Min) |
| cam | Ball progression | `progress` Progressive passes (higher, PrgP × 90 / Min) · `carries` Progressive carries (higher, PrgC × 90 / Min) |
| cam | Dribbling | `takeons` Successful take-ons (higher, Succ × 90 / Min) · `takeon_pct` Take-on success (higher, Succ × 100 / Att_stats_possession) |
| cam | Goal threat | `npxg` Non-penalty xG (higher, npxG × 90 / Min) |
| cam | Possession retention | `dispossessed` Dispossessions (lower, Dis × 90 / Min) |
| cm | Passing quality | `pass_pct` Pass completion (higher, Cmp × 100 / Att) |
| cm | Ball progression | `progress` Progressive passes (higher, PrgP × 90 / Min) · `carries` Progressive carries (higher, PrgC × 90 / Min) |
| cm | Creativity | `xag` Expected assisted goals (higher, xAG × 90 / Min) · `keys` Key passes (higher, KP × 90 / Min) |
| cm | Possession retention | `dispossessed` Dispossessions (lower, Dis × 90 / Min) |
| cm | Defensive contribution | `tackles_won` Tackles won (higher, TklW × 90 / Min) · `interceptions` Interceptions (higher, Int × 90 / Min) |
| cm | Goal threat | `npxg` Non-penalty xG (higher, npxG × 90 / Min) |
| cdm | Ball recovery | `recoveries` Ball recoveries (higher, Recov × 90 / Min) |
| cdm | Tackling | `tackles_won` Tackles won (higher, TklW × 90 / Min) |
| cdm | Interceptions | `interceptions` Interceptions (higher, Int × 90 / Min) |
| cdm | Distribution | `pass_pct` Pass completion (higher, Cmp × 100 / Att) · `progress` Progressive passes (higher, PrgP × 90 / Min) |
| cdm | Possession retention | `dispossessed` Dispossessions (lower, Dis × 90 / Min) |
| cdm | Aerial ability | `aerial` Aerial duels won (higher, Won%) |
| cb | Defensive contribution | `tackles_won` Tackles won (higher, TklW × 90 / Min) · `interceptions` Interceptions (higher, Int × 90 / Min) |
| cb | Aerial ability | `aerial` Aerial duels won (higher, Won%) |
| cb | Ball progression | `progress` Progressive passes (higher, PrgP × 90 / Min) · `carries` Progressive carries (higher, PrgC × 90 / Min) |
| cb | Passing quality | `pass_pct` Pass completion (higher, Cmp × 100 / Att) |
| cb | Clearances | `clearances` Clearances (higher, Clr × 90 / Min) |
| cb | Possession retention | `dispossessed` Dispossessions (lower, Dis × 90 / Min) |
| fb | Defensive contribution | `tackles_won` Tackles won (higher, TklW × 90 / Min) · `interceptions` Interceptions (higher, Int × 90 / Min) |
| fb | Ball progression | `progress` Progressive passes (higher, PrgP × 90 / Min) · `carries` Progressive carries (higher, PrgC × 90 / Min) |
| fb | Crossing | `box_crosses` Crosses into the box (higher, CrsPA × 90 / Min) |
| fb | Chance creation | `xag` Expected assisted goals (higher, xAG × 90 / Min) · `keys` Key passes (higher, KP × 90 / Min) |
| fb | Dribbling | `takeons` Successful take-ons (higher, Succ × 90 / Min) · `takeon_pct` Take-on success (higher, Succ × 100 / Att_stats_possession) |
| fb | Passing quality | `pass_pct` Pass completion (higher, Cmp × 100 / Att) |
| gk | Shot stopping | `psxg` Post-shot xG minus goals (higher, PSxG+/- × 90 / Min) |
| gk | Distribution | `launched` Launched pass completion (higher, Cmp_stats_keeper_adv × 100 / Att_stats_keeper_adv) |
| gk | Sweeping | `sweeps` Actions outside the box (higher, #OPA × 90 / Min) |
| gk | Cross handling | `crosses_stopped` Crosses stopped (higher, Stp × 100 / Opp) |

## Real PostgreSQL acceptance scenarios

All scenarios used 2024–25, all five leagues, 900 minutes, a 30 May 2025 cutoff and a limit of five. Scores and attribute percentiles below are rounded to one decimal. Dates record the actual eligible valuation observation. Position evidence describes the requested role and preserves recorded experience separately. The first six scenarios use the requested weights. Winger used age ≤25 and €35M, with dribbling and progression Essential and chance creation High. Attacking midfielder used age ≤25 and €40M, with creativity Essential plus through passing and goal threat High. Cross prevention is called Cross handling because the metric is the share of crosses stopped.

### Creative central midfielder

Age ≤24, budget ≤€35M. Cohort 261, 66 eligible profiles, 66 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Lucas Da Cunha, Como 1907 | 77.8 | Primary. Central Midfield 26 · Left Winger 3 · Attacking Midfield 1 | €7M (2025-03-25) | Ball progression 75.3 · Creativity 81.4 · Possession retention 77.6 |
| 2 | Billy Gilmour, SSC Napoli | 70.5 | Secondary. Defensive Midfield 7 · Central Midfield 6 | €16M (2024-12-18) | Ball progression 42.9 · Creativity 79.5 · Possession retention 91.4 |
| 3 | Yunus Musah, AC Milan | 68.7 | Secondary. Central Midfield 7 · Right Midfield 7 · Defensive Midfield 2 · Right Winger 2 · Attacking Midfield 1 | €22M (2024-12-18) | Ball progression 76.8 · Creativity 64.4 · Possession retention 63.8 |
| 4 | Jordan James, Stade Rennais FC | 66.4 | Primary. Central Midfield 13 · Defensive Midfield 1 | €8M (2025-03-24) | Ball progression 65.5 · Creativity 84.7 · Possession retention 53.4 |
| 5 | Juanlu Sánchez, Sevilla FC | 66.0 | Primary. Central Midfield 7 · Right-Back 4 · Attacking Midfield 3 · Right Winger 3 · Second Striker 1 | €12M (2024-12-27) | Ball progression 55.2 · Creativity 73.8 · Possession retention 71.1 |

### Goalscoring striker

Age ≤26, budget ≤€30M. Cohort 227, 75 eligible profiles, 75 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Rodrigo Muniz, Fulham FC | 89.9 | Primary. Centre-Forward 8 | €20M (2025-05-30) | Aerial ability 83.7 · Finishing 95.4 · Goal threat 89.2 |
| 2 | Myron Boadu, VfL Bochum | 83.1 | Primary. Centre-Forward 11 | €7M (2025-03-27) | Aerial ability 78.0 · Finishing 77.3 · Goal threat 92.7 |
| 3 | Mika Biereth, AS Monaco | 80.9 | Primary. Centre-Forward 16 | €25M (2025-03-24) | Aerial ability 45.2 · Finishing 91.0 · Goal threat 97.6 |
| 4 | Andrej Ilic, 1.FC Union Berlin | 80.8 | Primary. Centre-Forward 11 | €2.5M (2024-12-20) | Aerial ability 75.6 · Finishing 93.2 · Goal threat 72.5 |
| 5 | Ferrán Torres, FC Barcelona | 77.4 | Secondary. Left Winger 6 · Centre-Forward 5 · Right Winger 1 | €28M (2024-12-27) | Aerial ability 37.2 · Finishing 89.2 · Goal threat 95.8 |

### Defensive midfielder

Age ≤27, budget ≤€40M. Cohort 210, 89 eligible profiles, 89 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Soungoutou Magassa, AS Monaco | 87.9 | Primary. Defensive Midfield 10 · Central Midfield 2 | €12M (2024-12-10) | Ball recovery 99.8 · Distribution 61.2 · Interceptions 96.0 |
| 2 | Carlos Baleba, Brighton & Hove Albion | 80.4 | Primary. Defensive Midfield 24 · Central Midfield 5 · Centre-Back 2 | €40M (2025-05-30) | Ball recovery 94.0 · Distribution 53.6 · Interceptions 86.9 |
| 3 | André, Wolverhampton Wanderers | 79.6 | Primary. Defensive Midfield 30 · Central Midfield 1 | €28M (2025-05-30) | Ball recovery 97.4 · Distribution 67.9 · Interceptions 70.7 |
| 4 | Mats Wieffer, Brighton & Hove Albion | 78.7 | Secondary. Right-Back 6 · Defensive Midfield 4 | €25M (2025-05-30) | Ball recovery 84.5 · Distribution 62.4 · Interceptions 85.0 |
| 5 | Azor Matusiwa, Stade Rennais FC | 77.6 | Primary. Defensive Midfield 22 · Central Midfield 1 | €10M (2025-03-24) | Ball recovery 77.9 · Distribution 69.8 · Interceptions 83.1 |

### Ball-playing centre-back

Age ≤25, budget ≤€45M. Cohort 373, 105 eligible profiles, 105 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Lucas Beraldo, Paris Saint-Germain | 78.0 | Primary. Centre-Back 17 · Left-Back 5 | €25M (2025-03-24) | Aerial ability 87.1 · Ball progression 62.1 · Defensive contribution 62.2 · Passing quality 99.1 |
| 2 | Strahinja Pavlović, AC Milan | 75.4 | Primary. Centre-Back 21 | €18M (2025-03-25) | Aerial ability 87.1 · Ball progression 88.7 · Defensive contribution 56.3 · Passing quality 67.4 |
| 3 | Christopher Wooh, Stade Rennais FC | 71.1 | Primary. Centre-Back 17 | €7M (2024-12-10) | Aerial ability 91.7 · Ball progression 65.5 · Defensive contribution 77.9 · Passing quality 56.2 |
| 4 | Renato Veiga, Juventus FC | 70.7 | Primary. Centre-Back 12 | €18M (2025-03-25) | Aerial ability 93.4 · Ball progression 56.6 · Defensive contribution 73.6 · Passing quality 65.5 |
| 5 | Lutsharel Geertruida, RB Leipzig | 70.4 | Secondary. Centre-Back 8 · Right-Back 6 · Left-Back 2 · Right Midfield 1 | €27M (2025-03-27) | Aerial ability 82.4 · Ball progression 87.1 · Defensive contribution 61.7 · Passing quality 51.3 |

### Attacking full-back

Age ≤25, budget ≤€30M. Cohort 250, 75 eligible profiles, 75 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Nuno Tavares, Società Sportiva Lazio S.p.A. | 96.9 | Primary. Left-Back 22 | €25M (2024-12-18) | Ball progression 95.3 · Chance creation 95.0 · Crossing 99.8 |
| 2 | Mitchel Bakker, LOSC Lille | 89.3 | Secondary. Right Midfield 5 · Left Midfield 4 · Left-Back 4 · Right Winger 1 | €7M (2025-03-24) | Ball progression 83.8 · Chance creation 93.9 · Crossing 91.4 |
| 3 | Juan Miranda, Bologna Football Club 1909 | 84.9 | Primary. Left-Back 25 | €11M (2024-12-18) | Ball progression 61.2 · Chance creation 97.0 · Crossing 99.4 |
| 4 | Miguel Gutiérrez, Girona FC | 81.3 | Primary. Left-Back 24 · Left Midfield 5 | €25M (2024-12-27) | Ball progression 64.4 · Chance creation 83.8 · Crossing 96.2 |
| 5 | Quentin Merlin, Olympique Marseille | 76.1 | Secondary. Left Midfield 15 · Left-Back 5 · Defensive Midfield 1 | €12M (2024-12-10) | Ball progression 77.0 · Chance creation 86.0 · Crossing 67.8 |

### Goalkeeper

Age ≤28, budget ≤€25M. Cohort 120, 38 eligible profiles, 38 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Moritz Nicolas, Borussia Mönchengladbach | 98.3 | Primary. Goalkeeper 19 | €5M (2025-03-27) | Distribution 98.8 · Shot stopping 97.9 |
| 2 | Finn Dahmen, FC Augsburg | 85.5 | Primary. Goalkeeper 19 | €6M (2025-03-27) | Distribution 67.9 · Shot stopping 98.8 |
| 3 | Elia Caprile, Cagliari Calcio | 75.5 | Primary. Goalkeeper 18 | €8M (2025-03-25) | Distribution 84.6 · Shot stopping 68.8 |
| 4 | Joan García, RCD Espanyol Barcelona | 75.2 | Primary. Goalkeeper 38 | €20M (2025-03-21) | Distribution 57.1 · Shot stopping 88.8 |
| 5 | Alex Meret, SSC Napoli | 75.2 | Primary. Goalkeeper 34 | €12M (2024-12-18) | Distribution 90.4 · Shot stopping 63.8 |

### Progressive winger

Age ≤25, budget ≤€35M. Cohort 392, 134 eligible profiles, 126 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Rayan Cherki, Olympique Lyon | 92.3 | Primary. Right Winger 16 · Attacking Midfield 4 · Centre-Forward 1 · Left Winger 1 | €35M (2025-03-24) | Ball progression 94.4 · Chance creation 99.7 · Dribbling 84.8 |
| 2 | Osame Sahraoui, LOSC Lille | 85.4 | Primary. Left Winger 9 · Attacking Midfield 1 | €12M (2024-12-10) | Ball progression 92.7 · Chance creation 86.2 · Dribbling 77.3 |
| 3 | Jadon Sancho, Chelsea FC | 83.5 | Primary. Left Winger 16 · Right Winger 3 | €28M (2025-05-30) | Ball progression 88.9 · Chance creation 77.2 · Dribbling 82.9 |
| 4 | Yaser Asprilla, Girona FC | 77.6 | Primary. Right Winger 8 · Left Winger 3 · Attacking Midfield 2 · Centre-Forward 1 · Left Midfield 1 | €18M (2024-12-27) | Ball progression 88.4 · Chance creation 65.7 · Dribbling 75.6 |
| 5 | Antony, Real Betis Balompié | 75.2 | Primary. Right Winger 15 | €20M (2024-12-16) | Ball progression 88.9 · Chance creation 87.2 · Dribbling 52.6 |

### Creative attacking midfielder

Age ≤25, budget ≤€40M. Cohort 145, 53 eligible profiles, 53 complete profiles.

| Rank | Player and club | Score | Position evidence | Valuation | Attribute percentiles |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Charles De Ketelaere, Atalanta BC | 82.6 | Primary. Attacking Midfield 16 · Centre-Forward 9 | €38M (2024-12-18) | Creativity 74.5 · Goal threat 91.4 · Through passing 84.5 |
| 2 | Fares Chaïbi, Eintracht Frankfurt | 74.8 | Secondary. Attacking Midfield 3 · Left Winger 3 · Left Midfield 2 · Right Midfield 1 · Right Winger 1 | €9M (2025-03-27) | Creativity 82.4 · Goal threat 76.2 · Through passing 63.1 |
| 3 | Gianluca Gaetano, Cagliari Calcio | 73.7 | Primary. Attacking Midfield 6 · Left Winger 1 · Second Striker 1 | €4M (2025-03-25) | Creativity 70.3 · Goal threat 99.0 · Through passing 52.8 |
| 4 | Sebastian Nanasi, RC Strasbourg Alsace | 73.4 | Primary. Attacking Midfield 15 · Left Winger 10 · Centre-Forward 1 | €15M (2024-12-10) | Creativity 66.2 · Goal threat 85.9 · Through passing 70.7 |
| 5 | Thiago Almada, Olympique Lyon | 72.4 | Primary. Attacking Midfield 7 · Left Winger 1 · Right Winger 1 | €25M (2025-03-24) | Creativity 80.7 · Goal threat 58.3 · Through passing 75.5 |

### Priority sensitivity and precision checks

Progression/retention/creativity changed from priorities 4/4/3 to 1/1/4 on the same 261-profile central-midfield reference cohort. The active metrics and eligible population were held constant.

| Player | Previous rank and score | New rank and score |
| --- | --- | --- |
| Lucas Da Cunha | 1 (77.80) | 1 (79.76) |
| Billy Gilmour | 2 (70.52) | 5 (75.38) |
| Yunus Musah | 3 (68.69) | 9 (66.35) |
| Jordan James | 4 (66.35) | 3 (76.28) |
| Juanlu Sánchez | 5 (66.02) | 6 (70.21) |

Verified 35 raw metric values across all eight scenario leaders against their original CSV stints, including ratios and per-90 counts. A combined club, nationality, league, age and budget search preserved the reference cohort. A €1 budget returned a constraint-specific empty result. Repeated identical requests returned identical content.

Across 24 sequential local HTTP requests, median latency was 1013 ms and approximate p95 was 1572 ms. Timing includes SQL, ranking and response serialization. There was no concurrent load test.


## Verification and acceptance

- 80 backend tests passed against the isolated synthetic database. They cover the attribute registry, priority validation and weighting, midranks, lower-is-better metrics, missing observations, position evidence, identity deduplication, date-specific valuations, filters and response behavior. Existing similarity regression tests passed.
- The frontend production build passed. Chrome verified form and dynamic priorities, combined filters, explanations, all sorts and sequential ranks, shortlist add/remove, comparison and profile links, Back and scroll restoration, refresh, the narrow layout and Clear All. Explorer and Market Intelligence opened successfully. The real Similarity Search sort and navigation regression also passed.
- No migration, data import, external AI call or raw data redistribution was needed. The Git checkpoint is `scoutiq-pre-recruitment` at `f43200e`. Local benchmark artifacts are ignored under `.phase2/recruitment`.
- For manual acceptance, start with the creative central midfielder brief, increase Creativity to Essential and submit again. Verify the new ranking, then select two players, compare them, return and check the saved brief. Repeat with a €1 maximum to see the empty result. Release approval is pending.

## Targeted refinements and player analysis

Existing priority keys remain unchanged in requests and saved briefs. The interface displays **Finishing overperformance**, **Dispossession avoidance**, **Pass completion**, **Long-pass completion** for goalkeepers, **Sweeping activity**, and **Crosses into the box** where those descriptions apply. The options endpoint supplies underlying metrics, formulas, directions and interpretation notes. **Goalscoring output** is a new, optional striker priority using the existing `npg` measure, `(G − PK) × 90 / Minutes`. It defaults to Not required and can be weighted independently from Finishing overperformance and Goal threat. Goals and xG are correlated, so any additional weight is an explicit choice by the user.

The search response supplies `total_ranked`, `matching_ranked` and each player's original `rank`. The `limit` parameter is the page size, and `offset` advances through the complete deduplicated population. Optional `sort` applies to all matching candidates before pagination. `player_query` filters names **after** the complete scoring and identity deduplication pass. Missing ages or valuations sort last. Name search leaves the reference cohort and all scores unchanged. The interface numbers the current view sequentially and shows the original rank when it differs. Named unscored matches expose their missing or attempt-exposure reason by attribute. Overall exclusion buckets are mutually exclusive (missing only, exposure only, or both). Attribute rows can overlap because one profile may lack evidence for multiple attributes.

The expandable analysis is available from each player's name or Score breakdown button. It shows the original recruitment rank, all selected priority scores, position evidence, source counts, profile and shortlist actions, and comparison selection. The radar reuses the Player Comparison chart and the eight existing position-specific templates. The submitted recruitment position selects the template even for a versatile player. The chart benchmarks all usable template metrics against the same compatible recruitment cohort, independent of priority weights, budget, club or name lookup. Raw values remain visible in the metric table. Missing, context-only, under-exposed or insufficient-variation axes are omitted from the plotted radar. A recorded zero remains a real observation. The browser requests this small page-specific radar payload with `include_analysis: true`; opening and closing the panel does not make a new request.

### Exposure data and local replay

Exposure fields display raw season totals: shots attempted, non-penalty goals and xG, aerial wins and losses and their sum, take-on attempts and successes, pass attempts and completions, launched goalkeeper passes and completions, shots on target faced, cross opportunities and crosses stopped. Where the source lacks a count, it stays unavailable. Existing metric formulas and attempt thresholds did not change.

No schema migration was needed. The existing transactional FBref enrichment added only the verified supplemental `Won`, `Lost_stats_misc` and `SoTA` fields to the existing JSONB observations on 2,854 stints, preserving IDs and previous observations. A second replay updated zero profiles. A private backup is stored at `data/exports/scoutiq_real-pre-recruitment-exposure.dump`. To populate those optional counts on another authorized local installation, use the existing `scoutiq_ingest.backfill_metrics` workflow for the pinned local release. Third-party rights remain unconfirmed.

### Refinement verification

The eight original briefs and seven striker diagnostics matched the production baseline exactly for all pre-existing score and ranking fields. All 424 original full-population attribute subsets retained the same scores, ordering, selected raw statistics and per-metric percentiles. The independent metric fingerprint was `e954ad5cc9cd32e560597a61bd1c37c0d33f374860e22c149bcf6dc6dc44b061` before and after. Opening a chart does not change search results or eligibility.

In the unrestricted 900-minute striker cohort, Goalscoring output alone returned Alexander Sørloth (99.78), Patrik Schick (99.34), Ousmane Dembélé (98.90), Mika Biereth (98.46) and Ayoze Pérez (98.02). Weighting Goalscoring output, Finishing overperformance and Goal threat equally returned Ousmane Dembélé (98.16), Patrik Schick (98.16), Alexander Sørloth (96.99), Ayoze Pérez (96.26) and Mika Biereth (95.67). Exact scores break the displayed decimal tie. These examples are rankings for the chosen brief, not estimates of future scoring.

The complete backend suite passed 82 tests and the frontend production build passed. Real-data checks reconciled 77 raw radar axes across the eight templates. Chrome verified keyboard tooltips, the requested template on a versatile player, mobile layout, pagination, name lookup, original rank, shortlist add/remove, comparison, Back and Clear All. Median wall time was 299 ms over the 15 live regression requests with radar data, in a sequential local run. Data and diagnostics remain in the ignored workspace. The checkpoint is `scoutiq-pre-recruitment-refinement`. Phase 4 remains paused.
