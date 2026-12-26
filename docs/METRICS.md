# ScoutIQ comparison metrics

The local 2024–25 FBref-derived CSV has 2,854 rows and 267 columns. The comparison registry exposes 41 measures from 44 source fields. Forty measures are new to the comparison interface. Assists per 90 was already available. Goals and xG remain in the overview alongside minutes, assists and their existing per-90 rates.

The previous importer prepared some advanced fields in memory, but PostgreSQL persisted only minutes, goals, assists and xG. FastAPI and React therefore only had those persisted performance measures. Revision 0002 adds a nullable provider-observation JSONB column. The registry calculates comparison measures on demand and the profile and comparison API expose them to React. No third-party licensing permission is asserted for this operator-authorized local workflow.

## Availability matrix

The observations column counts source rows with a populated field before role, minutes and denominator checks. Source fields for integrated rows are stored on the existing PostgreSQL profile; the derived values are exposed by the API and display in React. The registry is the authoritative binding.

| Metric | Original columns and populated rows | Formula | Unit | Before upgrade | Now | Direction |
| --- | --- | --- | --- | --- | --- | --- |
| Minutes, goals, assists, xG | Min, Gls, Ast, xG | Source totals; supported counts × 90 / Min | minutes / total / per 90 | PostgreSQL, API, React | Unchanged | Context / attacking rates |
| Non-penalty goals | `G-PK` (2,854) | G-PK × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Non-penalty xG | `npxG` (2,854) | npxG × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Non-penalty conversion | `G-PK` (2,854), `Sh` (2,854) | G-PK × 100 / Sh | % | Source only | DB inputs, API, React | Higher |
| Shots | `Sh` (2,854) | Sh × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Shots on target | `SoT` (2,854), `Sh` (2,854) | SoT × 100 / Sh | % | Source only | DB inputs, API, React | Higher |
| Goals minus npxG | `G-PK` (2,854), `npxG` (2,854) | (G-PK − npxG) × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Assists | `Ast` (2,854) | Ast × 90 / Min | per 90 | Existing per 90 | DB inputs, API, React | Higher |
| Key passes | `KP` (2,854) | KP × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Opposition box touches | `Att Pen` (2,854) | Att Pen × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Aerial duels won | `Won%` (2,632) | Won% | % | Source only | DB inputs, API, React | Higher |
| Successful take-ons | `Succ` (2,854) | Succ × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Expected assisted goals | `xAG` (2,854) | xAG × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Shot-creating actions | `SCA` (2,854) | SCA × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Progressive carries | `PrgC` (2,854) | PrgC × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Take-on success | `Succ` (2,854), `Att_stats_possession` (2,854) | Succ × 100 / Att_stats_possession | % | Source only | DB inputs, API, React | Higher |
| Carries into the box | `CPA` (2,854) | CPA × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Crosses into the box | `CrsPA` (2,854) | CrsPA × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Progressive passes received | `PrgR` (2,854) | PrgR × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Progressive passes | `PrgP` (2,854) | PrgP × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Passes into the box | `PPA` (2,854) | PPA × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Through balls | `TB` (2,854) | TB × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Pass completion | `Cmp` (2,854), `Att` (2,854) | Cmp × 100 / Att | % | Source only | DB inputs, API, React | Higher |
| Final-third passes | `1/3` (2,854) | 1/3 × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Tackles | `Tkl` (2,854) | Tkl × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Interceptions | `Int` (2,854) | Int × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Ball recoveries | `Recov` (2,854) | Recov × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Dispossessions | `Dis` (2,854) | Dis × 90 / Min | per 90 | Source only | DB inputs, API, React | Lower |
| Tackles won | `TklW` (2,854) | TklW × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Blocks | `Blocks_stats_defense` (2,854) | Blocks_stats_defense × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Dribblers tackled | `Tkl%` (2,500) | Tkl% | % | Source only | DB inputs, API, React | Higher |
| Clearances | `Clr` (2,854) | Clr × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Errors leading to a shot | `Err` (2,854) | Err × 90 / Min | per 90 | Source only | DB inputs, API, React | Lower |
| Save percentage | `Save%` (206) | Save% | % | Source only | DB inputs, API, React | Higher |
| Goals conceded | `GA` (212) | GA × 90 / Min | per 90 | Source only | DB inputs, API, React | Lower |
| Post-shot xG minus goals | `PSxG+/-` (212) | PSxG+/- × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Clean sheet share | `CS` (212), `Starts_stats_keeper` (212) | CS × 100 / Starts_stats_keeper | % | Source only | DB inputs, API, React | Higher |
| Penalty saves per faced | `PKsv` (212), `PKatt_stats_keeper` (212) | PKsv × 100 / PKatt_stats_keeper | % | Source only | DB inputs, API, React | Higher |
| Crosses stopped | `Stp` (212), `Opp` (212) | Stp × 100 / Opp | % | Source only | DB inputs, API, React | Higher |
| Actions outside the box | `#OPA` (212) | #OPA × 90 / Min | per 90 | Source only | DB inputs, API, React | Higher |
| Launched pass completion | `Cmp_stats_keeper_adv` (212), `Att_stats_keeper_adv` (212) | Cmp_stats_keeper_adv × 100 / Att_stats_keeper_adv | % | Source only | DB inputs, API, React | Higher |
| Defensive action distance | `AvgDist` (208) | AvgDist | yards | Source only | DB inputs, API, React | Context |
| Long-pass completion percentage | Dedicated long-pass completions and attempts absent | Cannot isolate long passes from overall pass totals | % | Unavailable | Unavailable | — |
| Detailed tactical position | Source Pos contains broad groups and mixed labels | Kept as broad positions | — | Unavailable | Manual template | — |

The CSV includes fields outside the comparison scope, such as cards, shot distance, set-piece counts, net on-pitch results and goalkeeper launch distance. The full source-column inventory is in the ignored local Phase 2C audit JSON.

## Templates

- **Striker** (forward) — Non-penalty goals, Non-penalty xG, Non-penalty conversion, Shots, Shots on target, Goals minus npxG, Assists, Key passes, Opposition box touches, Aerial duels won, Successful take-ons.
- **Winger** (forward) — Non-penalty goals, Expected assisted goals, Key passes, Shot-creating actions, Progressive carries, Successful take-ons, Take-on success, Carries into the box, Crosses into the box, Progressive passes received.
- **Attacking midfielder** (midfielder) — Assists, Expected assisted goals, Key passes, Shot-creating actions, Progressive passes, Passes into the box, Through balls, Progressive carries, Successful take-ons, Non-penalty goals.
- **Central midfielder** (midfielder) — Pass completion, Progressive passes, Final-third passes, Progressive carries, Key passes, Tackles, Interceptions, Ball recoveries, Dispossessions.
- **Defensive midfielder** (midfielder) — Tackles won, Interceptions, Ball recoveries, Blocks, Dribblers tackled, Aerial duels won, Pass completion, Progressive passes, Dispossessions.
- **Centre-back** (defender) — Tackles won, Interceptions, Clearances, Blocks, Aerial duels won, Dribblers tackled, Pass completion, Progressive passes, Errors leading to a shot.
- **Full-back or wing-back** (defender) — Tackles won, Interceptions, Dribblers tackled, Ball recoveries, Progressive carries, Progressive passes, Crosses into the box, Key passes, Expected assisted goals, Successful take-ons.
- **Goalkeeper** (goalkeeper) — Save percentage, Goals conceded, Post-shot xG minus goals, Clean sheet share, Penalty saves per faced, Crosses stopped, Actions outside the box, Launched pass completion, Defensive action distance.

The UI suggests a default lens for a shared broad role. It never claims that a player is a confirmed striker, winger, centre-back or other tactical subtype. Mixed or unknown roles need an explicit manual selection. The chart uses one broad reference group throughout and warns when selected roles differ from it.

## Reference population and missingness

- Use active club-season profiles from the selected season label, performance provider, broad template role and reference league scope. A player may contribute separate club stints. The default minimum is 900 observed minutes and can be changed in the comparison controls.
- Same-league selections default to their league. Cross-league selections default to pooling the available leagues. Users can benchmark against one of the selected leagues. Pooled ranks do not adjust for league strength.
- For observed value x, use 100 × (number below x + half the number tied at x) / number of valid observations. Lower-is-better measures reverse the rank with 100 minus the result. Constant or undersized cohorts have no percentile. At least five observed, varying reference profiles are required per measure. Context-only distance receives no percentile.
- A radar axis needs usable percentiles for every selected profile. At least three axes must qualify. Low-minute selections retain raw values; absent observations and zero denominators remain unavailable. A recorded zero stays zero. Totals, per-90 rates and percentages are labeled separately.
- Non-penalty conversion uses non-penalty goals and the shooting-table shots that exclude penalties. The source G/Sh field agrees within its rounding on the checked penalty scorers. Shot-on-target percentage uses SoT over the same shots. Clean sheets use keeper starts, penalty saves use penalties faced, and launched pass completion uses the advanced goalkeeper launch completions and attempts. The published PSxG differential is normalized per 90 and its total remains visible.
- The radar represents relative observed production, efficiency, or the direction described for an axis. It does not adjust for team tactics, possession, opponent strength, or small-sample uncertainty. The table retains context-only metrics and unavailable values.

## Grouped similarity exposure

Similarity uses a subset of the 41 registry measures. Its exposure checks apply only to statistical retrieval. Comparisons and player profiles continue displaying the original observations with their source definitions. With fewer than 100 pass attempts, 20 take-ons attempted, 30 cross opportunities, or 30 launched pass attempts, the corresponding ratio is unavailable to the similarity feature space. An observed numerator of zero is valid when the denominator passes. Aerial win percentage has no stored verified duel denominator in the current schema, which limits interpretation. See [grouped similarity and its metric audit](SIMILARITY_ENGINE.md#universal-grouped-similarity).

### Recruitment radar exposure

The local FBref backfill now preserves the optional source totals `Won` (aerial wins), `Lost_stats_misc` (aerial losses) and `SoTA` (goalkeeper shots on target faced). They supplement the existing shot, goal, xG, passing, take-on and cross observations. They are evidence fields only. No formula, percentage denominator or exposure minimum used in scoring changed. Aerial duel total is available only when both source counts exist. The single-player recruitment radar uses comparison-template axes and the compatible recruitment reference population. Unavailable values remain null and are listed separately from observed zeros.
