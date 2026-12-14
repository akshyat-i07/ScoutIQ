# ScoutIQ recruitment statistical audit

## Executive summary

The reported Haaland behavior is reproducible with a ten-result display. With Finishing, Goal threat and Aerial ability equally weighted, he ranks **16th of 225 distinct eligible players**. He appears with the API maximum of 25. Removing Finishing raises him to **sixth**. His data is present, his 31 recorded centre-forward starts establish role eligibility, and the percentile and score calculations match the SQL-backed API. This is a distinction between goalscoring output and goals above expectation. **Finishing** currently represents the latter.

I recommend keeping the production scorer and eligibility rules. The narrowest defensible first change is to relabel several attributes to match their measures and surface available denominator information. Separately exposing non-penalty goals per 90 can support goalscoring briefs if its overlap with xG is disclosed. Automatically blending those metrics or replacing Finishing with conversion would change the selection objective and displace valid candidates. No scoring or production code was changed during the audit.

The audit evaluated **424 nonempty attribute subsets**, 16 opposing-priority configurations, 40 constrained league scenarios and eight original briefs across every role family. Rankings were computed over the full hard-filter-eligible candidate population, using each profile's recorded lineup evidence and applying the production identity deduplication. The original briefs also passed live API replay. No independent tactical-position or recruitment-success labels were available.

## Snapshot and integrity

The production baseline is Git tag `scoutiq-pre-recruitment-audit` at `f9a63f913b49d8ae027c3dae87969b939e5b5a17`. The 2024–25 PostgreSQL performance fingerprint is `dac805d7a3627e84fb1df88b385cf51d124e704893329c6f21e9538db6381d19`. The audit read all 2,854 stints for 2,718 players across the five existing domestic leagues, with repeatable-read, read-only database access and the established 30 May 2025 valuation cutoff. It used the exact registered formulas, directions, denominator rules, role resolver and cohort floor from the tag.

- All 2,854 active stints reconciled to the performance CSV through the pinned provider identity, canonical historical club and competition. There were zero source-to-database mismatches for stored metric observations, broad position or minutes, and zero duplicate matched stints. A player may legitimately contribute multiple club stints. Their recommendations are deduplicated after scoring.
- All 2,632 raw aerial percentages with populated positive duel totals match 100 × wins / attempts to source rounding. The active keeper fields are only populated on goalkeeper profiles in the database. The active registered values showed zero non-finite results, out-of-range percentages or negative count rates. Negative goals-minus-xG and post-shot xG differences are valid.
- Observed zeros were kept, and no unavailable values were replaced with zero. The published passing, take-on, crossing-stopped and launched-passing denominators were reused. Goalkeeper-specific fields filled only on keepers are not evidence of missing outfield observations.
- This verifies the local snapshot and registration of observations. It cannot validate upstream xG modelling, event coding, every independent transfer identity or true position-specific movement. Whole-stint aggregate statistics remain in use, including for players eligible through an alternate position.

## Interpretation by family

| Family | Interpretation and smallest recommended action |
| --- | --- |
| Striker | Relabel **Finishing** to **Non-penalty goals above xG per 90**. **Goal threat** measures chance quality accumulated per 90. **Aerial ability** measures share won, without confidence from duel volume. **Chance creation** is a combination of shot assists and their expected outcome. **Ball carrying** measures progressive carries, with no tactical link-up or movement claim. |
| Winger | **Dribbling** combines successful take-on volume and success rate. **Ball progression** combines progressive passes and carries, so a dribbling priority and progression priority can overlap. **Chance creation** combines xAG and key passes. **Crossing** is crosses into the box per 90, without completion share. **Goal threat** remains xG volume. **Possession retention** should be labelled **Fewer dispossessions per 90** under the current mapping. |
| Attacking midfielder | **Creativity** reflects shot-assist volume and quality. **Through passing** means through-ball volume. **Ball progression** and **Dribbling** include partly overlapping actions. **Goal threat** measures non-penalty xG and **Possession retention** is narrowly measured by recorded dispossessions. Keep through passing separate, and disclose its overlap with creative passing. |
| Central midfielder | **Passing quality** is overall pass completion without difficulty, pressure or direction adjustment. Relabel it **Pass completion**. **Ball progression**, **Creativity**, **Defensive contribution** and **Goal threat** have measurable volume-based meanings. **Possession retention** is missing passing turnovers, miscontrols and contextual touches. Surface dispossessions with a narrower label. |
| Defensive midfielder | **Ball recovery**, **Tackling** and **Interceptions** are distinct observed actions, sensitive to opportunities. **Distribution** is completion plus progressive passing volume. **Possession retention** and **Aerial ability** share the limitations above. Keep recoveries, tackles won and interceptions separate. |
| Centre-back | **Defensive contribution** covers tackles won and interceptions; **Clearances** is a separate event volume. Neither adjusts for team possession or opponent pressure. **Ball progression** measures forward advancement, **Passing quality** measures completion, **Aerial ability** is duel success, and **Possession retention** is dispossessions. Keep the clearances mapping with context, and avoid treating high volume as proof of better positioning. |
| Full-back | **Defensive contribution**, **Ball progression**, **Crossing**, **Chance creation**, **Dribbling** and **Passing quality** each cover measured club-season events. Cropping the crossing axis to delivered balls into the box and following it with xAG/key passes can weight a delivery-heavy profile through two attributes. Preserve the options and explain the overlap. |
| Goalkeeper | **Shot stopping** is post-shot xG differential per 90, affected by shots faced and the source model. **Distribution** is launched-pass completion only and should use that exact name. **Sweeping** counts recorded defensive actions outside the area per 90 and does not measure effectiveness. **Cross handling** is share stopped on available opportunities. Keep the existing formulas with precise labels and sample context. |

## Reliability, overlap and off-policy alternatives

- **Finishing.** Non-penalty goal output correlates with non-penalty xG at Spearman **0.753** in the compatible striker cohort. The residual correlates with npxG at **0.045**. Substituting output into the residual slot increases the influence of chance volume at the exact moment the user also prioritizes Goal threat. A 50/50 output/residual mean was tested as a sensitivity point. Assigning output and residual separate attributes with equal shares of the original weight has the same arithmetic effect, while setting the new output attribute to zero preserves existing briefs exactly. No independent data validates 50/50 or supports an automatic composite.
- **Conversion.** The pinned shooting sheet and registry provide shots and non-penalty goals. The experiment uses the registered non-penalty goals per shot mapping as an efficiency proxy, subject to source shot definitions. The median compatible striker has 46 shots. Minimum 20/30/50 produces 213/173/99 supported profiles. At the 50-shot floor the production half-cohort guard suppresses all conversion rankings. The non-penalty conversion proxy also ignores shot quality and correlates with npxG at **0.539** in the 30-shot subset. There are no held-out finishing observations to estimate repeatability. Keep the residual as its own named contribution and expose shot counts before considering a separately selected efficiency attribute.
- **Dispossessions.** Total touches and dispossessions coexist in the raw possession sheet and both count events in the same stint. The tested denominator is total touches, with no claim about contested touches. It is an opportunity proxy that includes many low-risk touches and omits turnover types other than dispossession. It preserves complete-profile counts in the tested families but changed the creative CM top ten by two players. Keep the current formula under a precise name until the opportunity proxy is independently reviewed. Pass completion and dispossession rate are not interchangeable. Their raw Spearman values are **0.025 CM**, **−0.150 DM** and **−0.117 CB**.
- **Aerial exposure.** Raw Won and Lost support a reliable attempt count, even though it is absent from the current scoring JSONB contract. At 20 attempts, 21 of 227 striker, 35 of 210 defensive midfield and nine of 373 centre-back stints lose availability. Aerial rank order among retained players essentially remains intact; aggregate ranks can still shift. Add evidence counts before adopting a minimum. The 20-attempt threshold is a diagnostic sensitivity point.
- **Dribbling.** The existing 20-attempt guard leaves 350 of 392 wingers, 122 of 145 attacking midfielders and 159 of 250 full-backs when the attribute is active. These are exposure exclusions. Volume alone recovers all three cohorts but changes the winger brief’s top-25 membership by five. Keep the guard for efficiency and consider a distinct take-on-volume control only with explicit approval. This keeps a sparse efficiency measure from being silently treated as usable.
- **Other correlations and ties.** xAG and key passes correlate roughly 0.81–0.88 across the creative families. They both inform the same attribute, so their equal average does not double that attribute's assigned weight. They offer limited independent evidence. Progressive carries and successful take-ons correlate 0.711 in the winger cohort and 0.607 for full-backs, with cross-attribute overlap. Tackles won and interceptions correlate from 0.186 in defensive midfield to 0.363 for full-backs, supporting retention as distinct signals. The centre-back aerial percentage has 248 of 373 observations in ties. Midranks assign equal evidence to equal values; deterministic minutes and ID resolve residual ranking ties without claiming greater measured precision. Tukey flags were audited without winsorizing or removing observed values.

## Representative player checks

- **Finishing versus goal threat:** Patrik Schick had 20 non-penalty goals from 11.9 npxG and 68 shots in 1,684 minutes. His +0.433 residual per 90 led the striker cohort. Gonçalo Ramos had eight non-penalty goals from 11.3 npxG in 1,066 minutes and led the goal-threat cohort. Haaland’s 104 shots and 19 goals were a different high-volume profile. These cases explain why rankings by residual, threat and output can diverge.
- **Aerial and wide roles:** Thierno Barry led the striker aerial percentage at 67.3% over 147 duels. Marnon Busch led winger dispossession avoidance with 0.064 per 90 and qualified through three recorded wide starts, while his club-season includes full-back and centre-back work. Rayan Cherki’s creative and progression evidence led the validated winger brief. The whole-stint qualification limits the tactical interpretation of both.
- **Midfield:** Edu Expósito led attacking-midfield through-ball volume at 1.12 per 90 in 1,045 minutes. Martin Ødegaard’s seven central-midfield starts let his 9.99 progressive passes and 3.56 progressive carries per 90 compete in the CM group. Soungoutou Magassa led defensive-midfield recovery volume at 7.90 per 90 and ranked first in the constrained DM brief.
- **Defenders:** Iñigo Martínez led centre-back progression with 9.40 progressive passes and 2.53 carries per 90 across 28 recorded centre-back starts. Leo Skiri Østigård led clearances at 10.78 per 90 with inferred evidence, and no eligible valuation for the sampled stint. Nuno Tavares led the attacking full-back brief, while Paul Joly led the standalone full-back defensive contribution attribute. These are distinct valid statistical profiles under different priorities.
- **Keepers:** Yehvann Diouf led post-shot xG differential at +0.429 per 90, Brice Samba led launched completion at 50.31%, and Iñaki Peña led sweeping actions at 5.74 per 90. Moritz Nicolas led the constrained two-attribute goalkeeper brief. Different measures select different workloads and styles.

## Findings and proposed next step

| Finding | Classification | Severity | Action |
| --- | --- | --- | --- |
| Haaland drops from sixth to sixteenth when the residual is added | Expected mathematical behavior | Informational | Keep the production ranking. Clarify which attributes drive the cut. |
| Finishing implies broad finishing quality but uses goal residual alone | Misleading attribute naming | High | Rename and explain the period, units and sample. Preserve score and request semantics on existing briefs. |
| Non-penalty output and npxG share volume | Attribute definition limitation | Medium | Evaluate a separately selectable output attribute and warn about correlated priorities. Leave it inactive for existing briefs by default. |
| Conversion and aerial percentages have unequal sample support | Statistical reliability limitation | Medium | Show shot and duel counts. Defer any scoring or eligibility gate until tested with exposure and independent review. |
| Existing take-on guard can exclude valid lower-volume candidates | Missing-data or exposure limitation | Medium | Explain why efficiency is unavailable. Keep the guard. Consider a separate volume-only attribute instead of weakening efficiency evidence. |
| Retention, passing quality, keeper distribution and sweeping names imply more than their measures | Misleading attribute naming | Medium | Use metric-specific labels. Keep rates unchanged initially. Defer touch-normalized dispossessions as a scoring change. |
| Clearance volume and defensive events are opportunity-dependent | Attribute definition limitation | Medium | Retain the raw event priorities and explain effects of role, possession and game state. |
| No repeat-season, per-position action or independently reviewed tactical data | Unresolved issue requiring additional data | Medium | Seek allowed independent observations before claiming role relevance or finishing repeatability. |
| Source-to-database reconciliation and production/offline score parity passed | Confirmed implementation bug / confirmed data-quality issue | None found in audited scope | Keep the existing architecture, formulas, filters and data. |

**Approval proposal:** ship names, metric definitions and available attempt-count context first. Regression-check the seven striker combinations, all eight original briefs, and unchanged cohorts, scores, stable tie ordering, hard filters, role eligibility, missing-value treatment and identities. Compare full scripts and explicit before/after score fingerprints so changes in labels cannot accidentally alter ranking. Offer a separate, initially inactive non-penalty goals objective only as an independently approved follow-up. Do not promote the composite, conversion or touch-adjusted experiments with the evidence available.

## Reproduce locally

From the project root with the established local database URL loaded into the process environment:

```powershell
.venv/Scripts/python.exe -m scripts.audit_recruitment --diagnose "Erling Haaland"
```

The compressed audit under `.phase2/recruitment-audit/full-population.json.gz` contains the raw cohort values, every ranked subset, position evidence, per-metric and attribute associations, exposure counts, alternative attribute scores and candidate ranks. The local API replay is in `.phase2/recruitment-audit/live-replay.json`. Keep both artifacts private and ignored by Git. Third-party usage rights remain unconfirmed.

### Complete Haaland reproduction

The source stint records 31 centre-forward starts and 2,736 league minutes. The original row has 19 non-penalty goals, 18.8 non-penalty expected goals, 104 shots and 57 aerial wins from 107 duels. Its stored aerial success is 53.3%. Finishing is (19 − 18.8) × 90 / 2,736 = **+0.00658 per 90**. Goal threat is 18.8 × 90 / 2,736 = **0.61842 per 90**. The three respective cohort percentiles are **51.32**, **94.49** and **88.11**. He meets every exposure and availability check in the reported combinations. The role cohort is 227 profiles across five leagues. After deduplicating, 225 distinct players are ranked.

| Equal-weight active attributes | Full rank | Score / 100 | Returned at limit 25 |
| --- | ---: | ---: | --- |
| Finishing | 110 | 51.32 | No |
| Goal threat | 13 | 94.49 | Yes |
| Aerial ability | 28 | 88.11 | No |
| Finishing | Goal threat | 37 | 72.91 | No |
| Finishing | Aerial ability | 42 | 69.71 | No |
| Goal threat | Aerial ability | 6 | 91.30 | Yes |
| Finishing | Goal threat | Aerial ability | 16 | 77.97 | Yes |

## Cohort distributions and attribute exposure

Each table uses the compatible 900-minute reference population before age, budget and club filtering. Tied observations count all members of tied groups. SD is population standard deviation. Tukey flags use 1.5 × IQR beyond the quartiles. These are audit flags and were not used to change scoring. Missing includes unreliable exposure where a production minimum applies. A zero is an actual recorded value.

| Family | Compatible profiles | Every attribute complete | Independent attribute subsets |
| --- | ---: | ---: | ---: |
| Striker | 227 | 227 | 31 |
| Winger | 392 | 350 | 63 |
| Attacking midfielder | 145 | 122 | 63 |
| Central midfielder | 261 | 261 | 63 |
| Defensive midfielder | 210 | 210 | 63 |
| Centre-back | 373 | 373 | 63 |
| Full-back or wing-back | 250 | 159 | 63 |
| Goalkeeper | 120 | 120 | 15 |

### Striker

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Finishing | Goals minus npxG (`(G-PK − npxG) × 90 / Min`, higher) | 0 | 0 | 227 |
| Goal threat | Non-penalty xG (`npxG × 90 / Min`, higher) | 0 | 0 | 227 |
| Aerial ability | Aerial duels won (`Won%`, higher) | 0 | 0 | 227 |
| Chance creation | Expected assisted goals (`xAG × 90 / Min`, higher) · Key passes (`KP × 90 / Min`, higher) | 0 | 0 | 227 |
| Ball carrying | Progressive carries (`PrgC × 90 / Min`, higher) | 0 | 0 | 227 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| aerial | 227 / 0.0% | 11.100 / 67.300 | 39.710 / 40.000 / 11.174 | 21.780 / 31.150 / 48.000 / 57.750 | 107 / 0 / 0 |
| carries | 227 / 0.0% | 0.160 / 6.982 | 1.936 / 1.591 / 1.314 | 0.426 / 1.008 / 2.527 / 4.553 | 4 / 0 / 9 |
| finishing | 227 / 0.0% | -0.317 / 0.433 | 0.003 / 0.000 / 0.120 | -0.199 / -0.076 / 0.079 / 0.187 | 4 / 4 / 3 |
| keys | 227 / 0.0% | 0.240 / 3.277 | 1.123 / 1.033 / 0.481 | 0.490 / 0.791 / 1.388 / 2.110 | 2 / 0 / 7 |
| npxg | 227 / 0.0% | 0.062 / 0.954 | 0.334 / 0.306 / 0.155 | 0.138 / 0.231 / 0.409 / 0.629 | 2 / 0 / 8 |
| xag | 227 / 0.0% | 0.012 / 0.427 | 0.135 / 0.115 / 0.076 | 0.035 / 0.080 / 0.176 / 0.283 | 2 / 0 / 5 |

Strongest observed metric associations by absolute Spearman correlation: keys / xag +0.833 (within attribute, n=227), keys / carries +0.538 (cross attribute, n=227), xag / carries +0.503 (cross attribute, n=227).
Top individual-attribute profiles: Finishing: Patrik Schick (Bayer 04 Leverkusen) 99.78; Goal threat: Gonçalo Ramos (Paris Saint-Germain) 99.78; Aerial ability: Thierno Barry (Villarreal CF) 99.78; Chance creation: Ousmane Dembélé (Paris Saint-Germain) 99.78; Ball carrying: Sávio (Manchester City) 99.78.

### Winger

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Dribbling | Successful take-ons (`Succ × 90 / Min`, higher) · Take-on success (`Succ × 100 / Att_stats_possession`, higher, minimum 20 Att_stats_possession) | 0 | 42 | 350 |
| Ball progression | Progressive carries (`PrgC × 90 / Min`, higher) · Progressive passes (`PrgP × 90 / Min`, higher) | 0 | 0 | 392 |
| Chance creation | Expected assisted goals (`xAG × 90 / Min`, higher) · Key passes (`KP × 90 / Min`, higher) | 0 | 0 | 392 |
| Crossing | Crosses into the box (`CrsPA × 90 / Min`, higher) | 0 | 0 | 392 |
| Goal threat | Non-penalty xG (`npxG × 90 / Min`, higher) | 0 | 0 | 392 |
| Possession retention | Dispossessions (`Dis × 90 / Min`, lower) | 0 | 0 | 392 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| box_crosses | 392 / 0.0% | 0.000 / 1.268 | 0.389 / 0.370 / 0.247 | 0.057 / 0.182 / 0.540 / 0.858 | 30 / 14 / 4 |
| carries | 392 / 0.0% | 0.334 / 12.645 | 2.899 / 2.607 / 1.412 | 1.079 / 1.923 / 3.696 / 5.326 | 2 / 0 / 7 |
| dispossessed | 392 / 0.0% | 0.064 / 3.600 | 1.209 / 1.142 / 0.610 | 0.331 / 0.739 / 1.618 / 2.189 | 5 / 0 / 4 |
| keys | 392 / 0.0% | 0.121 / 3.470 | 1.370 / 1.260 / 0.598 | 0.572 / 0.962 / 1.770 / 2.451 | 10 / 0 / 7 |
| npxg | 392 / 0.0% | 0.004 / 0.822 | 0.166 / 0.151 / 0.117 | 0.024 / 0.073 / 0.231 / 0.371 | 0 / 0 / 9 |
| progress | 392 / 0.0% | 0.778 / 9.084 | 3.360 / 3.162 / 1.344 | 1.541 / 2.386 / 4.109 / 5.890 | 0 / 0 / 11 |
| takeon_pct | 350 / 10.7% | 18.605 / 66.667 | 41.523 / 42.248 / 8.432 | 27.080 / 35.928 / 46.667 / 55.319 | 154 / 0 / 3 |
| takeons | 392 / 0.0% | 0.000 / 6.352 | 1.248 / 1.146 / 0.775 | 0.285 / 0.677 / 1.690 / 2.507 | 0 / 1 / 5 |
| xag | 392 / 0.0% | 0.008 / 0.489 | 0.159 / 0.147 / 0.087 | 0.045 / 0.093 / 0.205 / 0.325 | 6 / 0 / 12 |

Strongest observed metric associations by absolute Spearman correlation: keys / xag +0.813 (within attribute, n=392), takeons / carries +0.711 (cross attribute, n=392), takeons / dispossessed +0.629 (cross attribute, n=392).
Top individual-attribute profiles: Dribbling: Chidera Ejuke (Sevilla FC) 96.90; Ball progression: Ousmane Dembélé (Paris Saint-Germain) 98.47; Chance creation: Rayan Cherki (Olympique Lyon) 99.74; Crossing: Gerrit Holtmann (VfL Bochum) 99.87; Goal threat: Ousmane Dembélé (Paris Saint-Germain) 99.87; Possession retention: Marnon Busch (1. Fußballclub Heidenheim 1846) 99.87.

### Attacking midfielder

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Creativity | Expected assisted goals (`xAG × 90 / Min`, higher) · Key passes (`KP × 90 / Min`, higher) | 0 | 0 | 145 |
| Through passing | Through balls (`TB × 90 / Min`, higher) | 0 | 0 | 145 |
| Ball progression | Progressive passes (`PrgP × 90 / Min`, higher) · Progressive carries (`PrgC × 90 / Min`, higher) | 0 | 0 | 145 |
| Dribbling | Successful take-ons (`Succ × 90 / Min`, higher) · Take-on success (`Succ × 100 / Att_stats_possession`, higher, minimum 20 Att_stats_possession) | 0 | 23 | 122 |
| Goal threat | Non-penalty xG (`npxG × 90 / Min`, higher) | 0 | 0 | 145 |
| Possession retention | Dispossessions (`Dis × 90 / Min`, lower) | 0 | 0 | 145 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| carries | 145 / 0.0% | 0.316 / 6.982 | 2.238 / 2.186 / 1.129 | 0.752 / 1.453 / 2.697 / 4.365 | 0 / 0 / 6 |
| dispossessed | 145 / 0.0% | 0.234 / 2.788 | 1.380 / 1.427 / 0.518 | 0.598 / 0.962 / 1.701 / 2.172 | 2 / 0 / 0 |
| keys | 145 / 0.0% | 0.352 / 3.549 | 1.521 / 1.400 / 0.644 | 0.655 / 1.017 / 1.984 / 2.640 | 2 / 0 / 1 |
| npxg | 145 / 0.0% | 0.009 / 0.466 | 0.180 / 0.166 / 0.091 | 0.061 / 0.111 / 0.227 / 0.358 | 0 / 0 / 4 |
| progress | 145 / 0.0% | 0.835 / 9.987 | 4.533 / 4.338 / 1.820 | 2.295 / 3.247 / 5.512 / 8.158 | 0 / 0 / 3 |
| takeon_pct | 122 / 15.9% | 22.951 / 63.636 | 43.666 / 44.977 / 8.436 | 28.334 / 39.079 / 48.969 / 56.853 | 30 / 0 / 1 |
| takeons | 145 / 0.0% | 0.078 / 3.604 | 1.090 / 0.955 / 0.624 | 0.251 / 0.631 / 1.483 / 2.150 | 2 / 0 / 3 |
| through | 145 / 0.0% | 0.000 / 1.120 | 0.328 / 0.255 / 0.252 | 0.043 / 0.138 / 0.462 / 0.831 | 10 / 6 / 4 |
| xag | 145 / 0.0% | 0.022 / 0.423 | 0.158 / 0.144 / 0.086 | 0.051 / 0.084 / 0.216 / 0.307 | 0 / 0 / 1 |

Strongest observed metric associations by absolute Spearman correlation: keys / xag +0.867 (within attribute, n=145), through / progress +0.637 (cross attribute, n=145), keys / through +0.625 (cross attribute, n=145).
Top individual-attribute profiles: Creativity: Kevin De Bruyne (Manchester City) 98.62; Through passing: Edu Expósito (RCD Espanyol Barcelona) 99.66; Ball progression: Martin Ødegaard (Arsenal FC) 94.83; Dribbling: Aleksandr Golovin (AS Monaco) 91.97; Goal threat: Jamal Musiala (Bayern Munich) 99.66; Possession retention: Dani de Wit (VfL Bochum) 99.66.

### Central midfielder

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Passing quality | Pass completion (`Cmp × 100 / Att`, higher, minimum 100 Att) | 0 | 0 | 261 |
| Ball progression | Progressive passes (`PrgP × 90 / Min`, higher) · Progressive carries (`PrgC × 90 / Min`, higher) | 0 | 0 | 261 |
| Creativity | Expected assisted goals (`xAG × 90 / Min`, higher) · Key passes (`KP × 90 / Min`, higher) | 0 | 0 | 261 |
| Possession retention | Dispossessions (`Dis × 90 / Min`, lower) | 0 | 0 | 261 |
| Defensive contribution | Tackles won (`TklW × 90 / Min`, higher) · Interceptions (`Int × 90 / Min`, higher) | 0 | 0 | 261 |
| Goal threat | Non-penalty xG (`npxG × 90 / Min`, higher) | 0 | 0 | 261 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| carries | 261 / 0.0% | 0.316 / 6.982 | 1.447 / 1.275 / 0.766 | 0.546 / 0.934 / 1.788 / 2.863 | 0 / 0 / 8 |
| dispossessed | 261 / 0.0% | 0.030 / 2.091 | 0.902 / 0.861 / 0.418 | 0.311 / 0.583 / 1.131 / 1.701 | 4 / 0 / 4 |
| interceptions | 261 / 0.0% | 0.128 / 2.607 | 0.894 / 0.863 / 0.370 | 0.361 / 0.596 / 1.117 / 1.479 | 6 / 0 / 2 |
| keys | 261 / 0.0% | 0.232 / 3.251 | 1.080 / 0.958 / 0.551 | 0.352 / 0.665 / 1.374 / 2.176 | 0 / 0 / 5 |
| npxg | 261 / 0.0% | 0.005 / 0.335 | 0.093 / 0.079 / 0.063 | 0.019 / 0.045 / 0.119 / 0.216 | 4 / 0 / 10 |
| pass_pct | 261 / 0.0% | 67.882 / 94.425 | 82.610 / 83.099 / 5.395 | 73.423 / 79.233 / 86.974 / 90.127 | 2 / 0 / 0 |
| progress | 261 / 0.0% | 1.383 / 11.254 | 4.903 / 4.583 / 1.806 | 2.452 / 3.663 / 5.919 / 8.626 | 0 / 0 / 10 |
| tackles_won | 261 / 0.0% | 0.196 / 2.471 | 1.220 / 1.151 / 0.447 | 0.571 / 0.918 / 1.517 / 2.020 | 2 / 0 / 2 |
| xag | 261 / 0.0% | 0.010 / 0.352 | 0.100 / 0.085 / 0.062 | 0.021 / 0.055 / 0.134 / 0.211 | 4 / 0 / 6 |

Strongest observed metric associations by absolute Spearman correlation: keys / xag +0.864 (within attribute, n=261), keys / progress +0.522 (cross attribute, n=261), xag / progress +0.397 (cross attribute, n=261).
Top individual-attribute profiles: Passing quality: Frenkie de Jong (FC Barcelona) 99.81; Ball progression: Martin Ødegaard (Arsenal FC) 98.66; Creativity: Luka Modrić (Real Madrid) 99.62; Possession retention: Federico Valverde (Real Madrid) 99.81; Defensive contribution: Mario Lemina (Wolverhampton Wanderers) 97.13; Goal threat: Mikel Merino (Arsenal FC) 99.81.

### Defensive midfielder

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Ball recovery | Ball recoveries (`Recov × 90 / Min`, higher) | 0 | 0 | 210 |
| Tackling | Tackles won (`TklW × 90 / Min`, higher) | 0 | 0 | 210 |
| Interceptions | Interceptions (`Int × 90 / Min`, higher) | 0 | 0 | 210 |
| Distribution | Pass completion (`Cmp × 100 / Att`, higher, minimum 100 Att) · Progressive passes (`PrgP × 90 / Min`, higher) | 0 | 0 | 210 |
| Possession retention | Dispossessions (`Dis × 90 / Min`, lower) | 0 | 0 | 210 |
| Aerial ability | Aerial duels won (`Won%`, higher) | 0 | 0 | 210 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| aerial | 210 / 0.0% | 0.000 / 81.800 | 50.214 / 52.450 / 12.721 | 25.000 / 43.850 / 59.600 / 66.700 | 108 / 1 / 6 |
| dispossessed | 210 / 0.0% | 0.056 / 2.394 | 0.752 / 0.727 / 0.369 | 0.237 / 0.519 / 0.936 / 1.357 | 2 / 0 / 6 |
| interceptions | 210 / 0.0% | 0.128 / 2.607 | 1.118 / 1.090 / 0.399 | 0.499 / 0.829 / 1.369 / 1.753 | 3 / 0 / 3 |
| pass_pct | 210 / 0.0% | 68.700 / 94.425 | 84.317 / 84.561 / 4.921 | 75.479 / 80.902 / 88.187 / 91.802 | 0 / 0 / 1 |
| progress | 210 / 0.0% | 1.902 / 11.444 | 4.792 / 4.438 / 1.758 | 2.579 / 3.592 / 5.856 / 7.789 | 0 / 0 / 7 |
| recoveries | 210 / 0.0% | 2.209 / 7.902 | 5.078 / 5.053 / 0.982 | 3.552 / 4.472 / 5.696 / 6.702 | 2 / 0 / 6 |
| tackles_won | 210 / 0.0% | 0.276 / 3.015 | 1.294 / 1.271 / 0.453 | 0.655 / 0.978 / 1.561 / 2.078 | 0 / 0 / 3 |

Strongest observed metric associations by absolute Spearman correlation: recoveries / progress +0.327 (cross attribute, n=210), recoveries / dispossessed +0.321 (cross attribute, n=210), tackles_won / recoveries +0.293 (cross attribute, n=210).
Top individual-attribute profiles: Ball recovery: Soungoutou Magassa (AS Monaco) 99.76; Tackling: Mats Wieffer (Brighton & Hove Albion) 99.76; Interceptions: Rocco Reitz (Borussia Mönchengladbach) 99.76; Distribution: Dani Ceballos (Real Madrid) 99.29; Possession retention: Robert Andrich (Bayer 04 Leverkusen) 99.76; Aerial ability: Leandro Paredes (Associazione Sportiva Roma) 99.76.

### Centre-back

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Defensive contribution | Tackles won (`TklW × 90 / Min`, higher) · Interceptions (`Int × 90 / Min`, higher) | 0 | 0 | 373 |
| Aerial ability | Aerial duels won (`Won%`, higher) | 0 | 0 | 373 |
| Ball progression | Progressive passes (`PrgP × 90 / Min`, higher) · Progressive carries (`PrgC × 90 / Min`, higher) | 0 | 0 | 373 |
| Passing quality | Pass completion (`Cmp × 100 / Att`, higher, minimum 100 Att) | 0 | 0 | 373 |
| Clearances | Clearances (`Clr × 90 / Min`, higher) | 0 | 0 | 373 |
| Possession retention | Dispossessions (`Dis × 90 / Min`, lower) | 0 | 0 | 373 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| aerial | 373 / 0.0% | 22.200 / 85.500 | 58.155 / 59.000 / 9.626 | 40.720 / 52.300 / 65.100 / 71.980 | 248 / 0 / 6 |
| carries | 373 / 0.0% | 0.000 / 2.530 | 0.724 / 0.621 / 0.513 | 0.110 / 0.348 / 0.948 / 1.754 | 17 / 5 / 16 |
| clearances | 373 / 0.0% | 1.955 / 10.777 | 4.727 / 4.702 / 1.416 | 2.612 / 3.626 / 5.594 / 7.218 | 4 / 0 / 5 |
| dispossessed | 373 / 0.0% | 0.000 / 0.970 | 0.229 / 0.194 / 0.178 | 0.000 / 0.097 / 0.312 / 0.595 | 30 / 28 / 14 |
| interceptions | 373 / 0.0% | 0.175 / 2.621 | 1.107 / 1.070 / 0.411 | 0.524 / 0.834 / 1.353 / 1.833 | 6 / 0 / 6 |
| pass_pct | 373 / 0.0% | 65.461 / 95.000 | 85.864 / 86.450 / 4.928 | 77.242 / 82.980 / 89.231 / 92.994 | 2 / 0 / 6 |
| progress | 373 / 0.0% | 0.954 / 9.398 | 3.465 / 3.206 / 1.433 | 1.566 / 2.383 / 4.190 / 6.144 | 2 / 0 / 11 |
| tackles_won | 373 / 0.0% | 0.278 / 2.831 | 0.972 / 0.896 / 0.355 | 0.474 / 0.720 / 1.171 / 1.659 | 13 / 0 / 6 |

Strongest observed metric associations by absolute Spearman correlation: carries / progress +0.631 (within attribute, n=373), clearances / carries -0.515 (cross attribute, n=373), clearances / dispossessed -0.401 (cross attribute, n=373).
Top individual-attribute profiles: Defensive contribution: Carmona (Sevilla FC) 97.72; Aerial ability: Jon Martin (Real Sociedad) 99.87; Ball progression: Iñigo Martínez (FC Barcelona) 99.87; Passing quality: Federico Gatti (Juventus FC) 99.87; Clearances: Leo Skiri Østigård (TSG 1899 Hoffenheim) 99.87; Possession retention: Logan Costa (Villarreal CF) 96.25.

### Full-back or wing-back

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Defensive contribution | Tackles won (`TklW × 90 / Min`, higher) · Interceptions (`Int × 90 / Min`, higher) | 0 | 0 | 250 |
| Ball progression | Progressive passes (`PrgP × 90 / Min`, higher) · Progressive carries (`PrgC × 90 / Min`, higher) | 0 | 0 | 250 |
| Crossing | Crosses into the box (`CrsPA × 90 / Min`, higher) | 0 | 0 | 250 |
| Chance creation | Expected assisted goals (`xAG × 90 / Min`, higher) · Key passes (`KP × 90 / Min`, higher) | 0 | 0 | 250 |
| Dribbling | Successful take-ons (`Succ × 90 / Min`, higher) · Take-on success (`Succ × 100 / Att_stats_possession`, higher, minimum 20 Att_stats_possession) | 0 | 91 | 159 |
| Passing quality | Pass completion (`Cmp × 100 / Att`, higher, minimum 100 Att) | 0 | 0 | 250 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| box_crosses | 250 / 0.0% | 0.000 / 1.228 | 0.416 / 0.361 / 0.272 | 0.045 / 0.207 / 0.595 / 0.931 | 12 / 8 / 2 |
| carries | 250 / 0.0% | 0.086 / 5.231 | 1.882 / 1.765 / 0.896 | 0.596 / 1.283 / 2.295 / 3.531 | 0 / 0 / 9 |
| interceptions | 250 / 0.0% | 0.197 / 2.590 | 0.985 / 0.958 / 0.352 | 0.523 / 0.750 / 1.161 / 1.620 | 6 / 0 / 6 |
| keys | 250 / 0.0% | 0.060 / 2.582 | 0.896 / 0.793 / 0.503 | 0.234 / 0.529 / 1.148 / 1.905 | 4 / 0 / 8 |
| pass_pct | 250 / 0.0% | 64.456 / 94.418 | 79.652 / 79.597 / 5.908 | 70.218 / 75.666 / 83.807 / 88.782 | 0 / 0 / 0 |
| progress | 250 / 0.0% | 1.256 / 8.829 | 3.918 / 3.668 / 1.354 | 2.148 / 3.002 / 4.543 / 6.415 | 4 / 0 / 9 |
| tackles_won | 250 / 0.0% | 0.291 / 3.015 | 1.245 / 1.192 / 0.433 | 0.645 / 0.924 / 1.501 / 1.973 | 4 / 0 / 3 |
| takeon_pct | 159 / 36.4% | 12.903 / 70.833 | 43.959 / 44.828 / 9.960 | 27.117 / 38.165 / 51.270 / 58.668 | 67 / 0 / 1 |
| takeons | 250 / 0.0% | 0.000 / 2.616 | 0.624 / 0.536 / 0.421 | 0.124 / 0.327 / 0.820 / 1.482 | 2 / 2 / 11 |
| xag | 250 / 0.0% | 0.000 / 0.328 | 0.095 / 0.077 / 0.065 | 0.017 / 0.046 / 0.135 / 0.235 | 8 / 2 / 3 |

Strongest observed metric associations by absolute Spearman correlation: xag / keys +0.881 (within attribute, n=250), keys / box_crosses +0.609 (cross attribute, n=250), carries / takeons +0.607 (cross attribute, n=250).
Top individual-attribute profiles: Defensive contribution: Paul Joly (AJ Auxerre) 99.40; Ball progression: Konrad Laimer (Bayern Munich) 98.00; Crossing: Nuno Tavares (Società Sportiva Lazio S.p.A.) 99.80; Chance creation: David Raum (RB Leipzig) 99.40; Dribbling: Nuno Mendes (Paris Saint-Germain) 95.31; Passing quality: Lucas Beraldo (Paris Saint-Germain) 99.80.

### Goalkeeper

| Attribute | Metric/source formula and direction | Source-missing profiles | Exposure exclusions | Complete profiles |
| --- | --- | ---: | ---: | ---: |
| Shot stopping | Post-shot xG minus goals (`PSxG+/- × 90 / Min`, higher) | 0 | 0 | 120 |
| Distribution | Launched pass completion (`Cmp_stats_keeper_adv × 100 / Att_stats_keeper_adv`, higher, minimum 30 Att_stats_keeper_adv) | 0 | 0 | 120 |
| Sweeping | Actions outside the box (`#OPA × 90 / Min`, higher) | 0 | 0 | 120 |
| Cross handling | Crosses stopped (`Stp × 100 / Opp`, higher, minimum 30 Opp) | 0 | 0 | 120 |

| Metric | Observed / missing % | Min / max | Mean / median / SD | P5 / P25 / P75 / P95 | Ties / zeros / flags |
| --- | --- | --- | --- | --- | --- |
| crosses_stopped | 120 / 0.0% | 1.351 / 15.663 | 6.341 / 5.828 / 2.579 | 2.676 / 4.881 / 7.746 / 11.341 | 8 / 0 / 4 |
| launched | 120 / 0.0% | 22.500 / 50.307 | 34.889 / 35.057 / 5.560 | 25.187 / 31.199 / 38.424 / 44.517 | 4 / 0 / 1 |
| psxg | 120 / 0.0% | -0.472 / 0.429 | 0.011 / 0.028 / 0.164 | -0.262 / -0.088 / 0.110 / 0.309 | 11 / 5 / 3 |
| sweeps | 120 / 0.0% | 0.200 / 5.738 | 1.154 / 1.053 / 0.652 | 0.469 / 0.818 / 1.324 / 1.909 | 17 / 0 / 5 |

Strongest observed metric associations by absolute Spearman correlation: crosses_stopped / sweeps +0.198 (cross attribute, n=120), crosses_stopped / psxg +0.165 (cross attribute, n=120), crosses_stopped / launched -0.151 (cross attribute, n=120).
Top individual-attribute profiles: Shot stopping: Yehvann Diouf (Stade Reims) 99.58; Distribution: Brice Samba (RC Lens) 99.58; Sweeping: Iñaki Peña (FC Barcelona) 99.58; Cross handling: Arijanet Muric (Ipswich Town) 99.58.

## Reproduction of the eight accepted briefs

| Brief | Reference cohort | Eligible / complete profiles | Top five (score) |
| --- | ---: | ---: | --- |
| Goalscoring striker | 227 | 75 / 75 | Rodrigo Muniz (Fulham FC) 89.95, Myron Boadu (VfL Bochum) 83.10, Mika Biereth (AS Monaco) 80.88, Andrej Ilic (1.FC Union Berlin) 80.84, Ferrán Torres (FC Barcelona) 77.43 |
| Progressive winger | 392 | 134 / 126 | Rayan Cherki (Olympique Lyon) 92.35, Osame Sahraoui (LOSC Lille) 85.36, Jadon Sancho (Chelsea FC) 83.52, Yaser Asprilla (Girona FC) 77.55, Antony (Real Betis Balompié) 75.24 |
| Creative attacking midfielder | 145 | 53 / 53 | Charles De Ketelaere (Atalanta BC) 82.55, Fares Chaïbi (Eintracht Frankfurt) 74.76, Gianluca Gaetano (Cagliari Calcio) 73.66, Sebastian Nanasi (RC Strasbourg Alsace) 73.45, Thiago Almada (Olympique Lyon) 72.41 |
| Creative central midfielder | 261 | 66 / 66 | Lucas Da Cunha (Como 1907) 77.80, Billy Gilmour (SSC Napoli) 70.52, Yunus Musah (AC Milan) 68.69, Jordan James (Stade Rennais FC) 66.35, Juanlu Sánchez (Sevilla FC) 66.02 |
| Defensive midfielder | 210 | 89 / 89 | Soungoutou Magassa (AS Monaco) 87.86, Carlos Baleba (Brighton & Hove Albion) 80.41, André (Wolverhampton Wanderers) 79.63, Mats Wieffer (Brighton & Hove Albion) 78.66, Azor Matusiwa (Stade Rennais FC) 77.55 |
| Ball-playing centre-back | 373 | 105 / 105 | Lucas Beraldo (Paris Saint-Germain) 78.04, Strahinja Pavlović (AC Milan) 75.35, Christopher Wooh (Stade Rennais FC) 71.11, Renato Veiga (Juventus FC) 70.68, Lutsharel Geertruida (RB Leipzig) 70.44 |
| Attacking full-back | 250 | 75 / 75 | Nuno Tavares (Società Sportiva Lazio S.p.A.) 96.85, Mitchel Bakker (LOSC Lille) 89.32, Juan Miranda (Bologna Football Club 1909) 84.85, Miguel Gutiérrez (Girona FC) 81.25, Quentin Merlin (Olympique Marseille) 76.11 |
| Goalkeeper | 120 | 38 / 38 | Moritz Nicolas (Borussia Mönchengladbach) 98.27, Finn Dahmen (FC Augsburg) 85.54, Elia Caprile (Cagliari Calcio) 75.54, Joan García (RCD Espanyol Barcelona) 75.18, Alex Meret (SSC Napoli) 75.18 |

All eight API top fives and counts agree with the offline reconstruction and the original documented top-five identities. All seven striker regressions also matched offline scores. In addition to the subset sweep, the output contains two opposite active priority patterns for each family and one age ≤28 / €40M exercise per family and domestic league wherever the five-observation coverage gate was met. These use a separately scoped league reference cohort. The combined local artifact includes evidence for all profiles, raw values, selected metric configurations, attribute-level scores, ordered full-population scores, and scoreable and excluded counts.

## Isolated alternatives

| Family | Variant | Complete stints before → after | Top-10 / top-25 overlap | Spearman rank rho |
| --- | --- | ---: | ---: | ---: |
| st | rename only | 227 → 227 | 10 / 25 | 1.000 |
| st | output | 227 → 227 | 9 / 20 | 0.943 |
| st | output residual | 227 → 227 | 9 / 23 | 0.982 |
| st | conversion 20 | 227 → 213 | 7 / 21 | 0.940 |
| st | conversion 30 | 227 → 173 | 7 / 21 | 0.926 |
| st | conversion 50 | 227 → 0 | 0 / 0 | — |
| st | separate | 227 → 227 | 10 / 23 | 0.961 |
| st | aerial exposure 20 | 227 → 206 | 7 / 19 | 0.986 |
| wing | touch adjusted dispossessions | 350 → 350 | 9 / 22 | 0.992 |
| wing | take on volume only | 350 → 392 | 9 / 21 | 0.978 |
| cam | touch adjusted dispossessions | 122 → 122 | 9 / 23 | 0.990 |
| cam | take on volume only | 122 → 145 | 8 / 23 | 0.986 |
| cm | touch adjusted dispossessions | 261 → 261 | 10 / 22 | 0.988 |
| cdm | touch adjusted dispossessions | 210 → 210 | 9 / 22 | 0.988 |
| cdm | aerial exposure 20 | 210 → 175 | 9 / 23 | 1.000 |
| cb | touch adjusted dispossessions | 373 → 373 | 9 / 24 | 0.995 |
| cb | aerial exposure 20 | 373 → 364 | 10 / 24 | 1.000 |
| fb | take on volume only | 159 → 250 | 8 / 23 | 0.979 |

All-active comparisons use equal weights. Spearman compares only identities present in both rankings, with the original full ranks retained in the JSON. For a 50-shot conversion floor, 99 observations fail the production half-cohort requirement (114), so the reported rank list is empty. The exposure threshold exercise does not silently substitute a lower floor.

| Variant | Original affected brief | Complete stints before → after | Overlap 10/25 | Rank rho | Revised top five |
| --- | --- | ---: | ---: | ---: | --- |
| rename only | Goalscoring striker | 75 → 75 | 10 / 25 | 1.000 | Rodrigo Muniz (Fulham FC) 89.95, Myron Boadu (VfL Bochum) 83.10, Mika Biereth (AS Monaco) 80.88, Andrej Ilic (1.FC Union Berlin) 80.84, Ferrán Torres (FC Barcelona) 77.43 |
| output | Goalscoring striker | 75 → 75 | 8 / 21 | 0.939 | Rodrigo Muniz (Fulham FC) 89.95, Myron Boadu (VfL Bochum) 89.03, Mika Biereth (AS Monaco) 83.60, Thierno Barry (Villarreal CF) 81.04, Maximilian Beier (Borussia Dortmund) 80.60 |
| output residual | Goalscoring striker | 75 → 75 | 9 / 22 | 0.983 | Rodrigo Muniz (Fulham FC) 89.95, Myron Boadu (VfL Bochum) 86.06, Mika Biereth (AS Monaco) 82.24, Andrej Ilic (1.FC Union Berlin) 80.20, Ferrán Torres (FC Barcelona) 78.87 |
| conversion 20 | Goalscoring striker | 75 → 70 | 10 / 21 | 0.939 | Myron Boadu (VfL Bochum) 91.09, Rodrigo Muniz (Fulham FC) 85.74, Mika Biereth (AS Monaco) 84.08, Maximilian Beier (Borussia Dortmund) 82.51, Andrej Ilic (1.FC Union Berlin) 79.82 |
| conversion 30 | Goalscoring striker | 75 → 54 | 8 / 21 | 0.949 | Rodrigo Muniz (Fulham FC) 85.64, Mika Biereth (AS Monaco) 84.06, Maximilian Beier (Borussia Dortmund) 82.44, Nick Woltemade (VfB Stuttgart) 78.68, Thierno Barry (Villarreal CF) 76.52 |
| conversion 50 | Goalscoring striker | 75 → 0 | 0 / 0 | — | Unavailable |
| separate | Goalscoring striker | 75 → 75 | 10 / 25 | 1.000 | Rodrigo Muniz (Fulham FC) 89.95, Myron Boadu (VfL Bochum) 83.10, Mika Biereth (AS Monaco) 80.88, Andrej Ilic (1.FC Union Berlin) 80.84, Ferrán Torres (FC Barcelona) 77.43 |
| aerial exposure 20 | Goalscoring striker | 75 → 71 | 9 / 22 | 0.983 | Rodrigo Muniz (Fulham FC) 89.63, Myron Boadu (VfL Bochum) 82.62, Andrej Ilic (1.FC Union Berlin) 80.29, Mika Biereth (AS Monaco) 79.88, Nick Woltemade (VfB Stuttgart) 74.47 |
| touch adjusted dispossessions | Progressive winger | 126 → 126 | 10 / 25 | 1.000 | Rayan Cherki (Olympique Lyon) 92.35, Osame Sahraoui (LOSC Lille) 85.36, Jadon Sancho (Chelsea FC) 83.52, Yaser Asprilla (Girona FC) 77.55, Antony (Real Betis Balompié) 75.24 |
| take on volume only | Progressive winger | 126 → 134 | 8 / 20 | 0.951 | Rayan Cherki (Olympique Lyon) 93.30, Osame Sahraoui (LOSC Lille) 91.14, Jadon Sancho (Chelsea FC) 86.82, Eliesse Ben Seghir (AS Monaco) 84.23, Matìas Soulé (Associazione Sportiva Roma) 83.56 |
| touch adjusted dispossessions | Creative attacking midfielder | 53 → 53 | 10 / 25 | 1.000 | Charles De Ketelaere (Atalanta BC) 82.55, Fares Chaïbi (Eintracht Frankfurt) 74.76, Gianluca Gaetano (Cagliari Calcio) 73.66, Sebastian Nanasi (RC Strasbourg Alsace) 73.45, Thiago Almada (Olympique Lyon) 72.41 |
| take on volume only | Creative attacking midfielder | 53 → 53 | 10 / 25 | 1.000 | Charles De Ketelaere (Atalanta BC) 82.55, Fares Chaïbi (Eintracht Frankfurt) 74.76, Gianluca Gaetano (Cagliari Calcio) 73.66, Sebastian Nanasi (RC Strasbourg Alsace) 73.45, Thiago Almada (Olympique Lyon) 72.41 |
| touch adjusted dispossessions | Creative central midfielder | 66 → 66 | 8 / 23 | 0.973 | Lucas Da Cunha (Como 1907) 78.77, Billy Gilmour (SSC Napoli) 71.63, Adrian Bernabe (Parma Calcio 1913) 70.76, Hugo Sotelo (Celta de Vigo) 70.13, Lamine Camara (AS Monaco) 67.52 |
| touch adjusted dispossessions | Defensive midfielder | 89 → 89 | 10 / 25 | 1.000 | Soungoutou Magassa (AS Monaco) 87.86, Carlos Baleba (Brighton & Hove Albion) 80.41, André (Wolverhampton Wanderers) 79.63, Mats Wieffer (Brighton & Hove Albion) 78.66, Azor Matusiwa (Stade Rennais FC) 77.55 |
| aerial exposure 20 | Defensive midfielder | 89 → 89 | 10 / 25 | 1.000 | Soungoutou Magassa (AS Monaco) 87.86, Carlos Baleba (Brighton & Hove Albion) 80.41, André (Wolverhampton Wanderers) 79.63, Mats Wieffer (Brighton & Hove Albion) 78.66, Azor Matusiwa (Stade Rennais FC) 77.55 |
| touch adjusted dispossessions | Ball-playing centre-back | 105 → 105 | 10 / 25 | 1.000 | Lucas Beraldo (Paris Saint-Germain) 78.04, Strahinja Pavlović (AC Milan) 75.35, Christopher Wooh (Stade Rennais FC) 71.11, Renato Veiga (Juventus FC) 70.68, Lutsharel Geertruida (RB Leipzig) 70.44 |
| aerial exposure 20 | Ball-playing centre-back | 105 → 103 | 9 / 24 | 1.000 | Lucas Beraldo (Paris Saint-Germain) 77.97, Strahinja Pavlović (AC Milan) 75.29, Christopher Wooh (Stade Rennais FC) 71.07, Renato Veiga (Juventus FC) 70.65, Wesley Fofana (Chelsea FC) 69.90 |
| take on volume only | Attacking full-back | 75 → 75 | 10 / 25 | 1.000 | Nuno Tavares (Società Sportiva Lazio S.p.A.) 96.85, Mitchel Bakker (LOSC Lille) 89.32, Juan Miranda (Bologna Football Club 1909) 84.85, Miguel Gutiérrez (Girona FC) 81.25, Quentin Merlin (Olympique Marseille) 76.11 |

### Striker finishing trade-offs

| Variant in all-three reported brief | Rank for the diagnostic player | Score | Largest common-rank move |
| --- | ---: | ---: | --- |
| rename only | 16 | 77.974 | Cameron Archer (+0) |
| output | 6 | 91.336 | Deniz Undav (-72) |
| output residual | 9 | 84.655 | Diogo Jota (-48) |
| conversion 20 | 8 | 86.610 | Alexandre Lacazette (-78) |
| conversion 30 | 7 | 86.396 | Alexandre Lacazette (-81) |
| conversion 50 | — | — | — |
| separate | 9 | 84.655 | Diogo Jota (-48) |
| aerial exposure 20 | 14 | 77.650 | Amine Gouiri (+89) |

Live production replay took **1024 ms median and 1454 ms approximate p95** over 15 sequential requests. The offline full audit took **3.00 seconds** through preparation and all ranking calculations, before JSON compression. It reused a prepared cohort for each family. The experimental timings in the artifact are local computation and are not end-to-end API benchmarks.


## Verification

The unchanged backend regression suite passed **80 tests** against isolated synthetic PostgreSQL. The read-only real-data audit matched the previous eight briefs and all seven new live striker replays. The final offline rerun took about 3.00 seconds before JSON compression and reproduced the measured ranks. No schema, database rows, active application code, frontend assets or similarity methodology were changed.
