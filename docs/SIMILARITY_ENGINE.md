# Player similarity

ScoutIQ compares observed 2024–25 club-season profiles locally. FastAPI resolves the reference and compatible role from PostgreSQL. NumPy builds vectors from the [metric registry](METRICS.md), and scikit-learn fits a shared scaler. Recruitment filters run before ranking and have no effect on the scaler. React displays ranked profiles and their statistical explanations. The calculation needs no additional database tables or external service.

## Features by template

All features carry equal weight. Counts use the registry's per-90 definitions. Age, nationality, club and value do not enter the vectors.

| Template | Features and rationale |
| --- | --- |
| Striker | Non-penalty xG and goals minus npxG separate expected threat and finishing. Key passes, box touches, aerial success and take-ons cover creation, presence and duels. |
| Winger | Non-penalty goals and xAG describe output. Progressive carries, take-on success, box crosses and progressive receptions cover advancement, efficiency, delivery and receiving. |
| Attacking midfielder | xAG, through balls and progressive passes cover creativity and distribution. Progressive carries, take-ons and non-penalty goals add ball movement, duels and finishing. |
| Central midfielder | Pass completion, progressive passes and carries cover retention and movement. Key passes, interceptions and dispossessions add creativity, defensive involvement and possession loss. |
| Defensive midfielder | Tackles won, interceptions and recoveries distinguish defensive events. Aerial success, completion and progressive passes add duels and distribution. |
| Centre-back | Tackles won, interceptions, clearances and aerial success summarize distinct defensive events. Pass completion and progressive passing add distribution. |
| Full-back or wing-back | Tackles won and interceptions cover defence. Progressive carries and passes, box crosses and take-ons describe advancing and delivering the ball. |
| Goalkeeper | Post-shot xG differential, crosses stopped, actions outside the box, launched pass completion and defensive action distance cover shot stopping, handling, distribution and sweeping style. |

The templates avoid combining goals, shots, xG and conversion as separate votes in the same vector. Related statistics can still correlate.

## Automatic roles and compatibility

The season source records ordered broad position groups. The role service preserves the recorded primary group and known secondary groups. Detailed positional metadata in the linked Transfermarkt export is undated and remains outside the compatibility decisions. The local snapshot has no dated position or positional minutes. See [position evidence and coverage](DATA_SOURCES.md#position-evidence-for-similarity).

Each club-season profile can independently meet multiple evidence rules. Goalkeeper is a verified season group. For outfielders, fixed screening rules require at least 450 minutes and observed metrics that support each inferred lens. Missing evidence cannot pass a threshold. When several lenses are supported, favour the recorded primary group and use a fixed priority within that group. The similarity API accepts an optional supported lens override. A broad fallback retains the display context and returns insufficient data for similarity. Reducing the search minimum below 450 minutes cannot waive the role evidence floor.

| Lens | Evidence rule |
| --- | --- |
| Centre-back | Defender group; ≥2.5 clearances/90, ≥45% aerial wins, <0.25 box crosses/90 and <3.2 progressive carries/90. |
| Full-back or wing-back | Defender group; ≥0.20 box crosses/90 and either ≥3 progressive passes/90 or ≥1.5 progressive carries/90; alternatively ≥3 progressive carries/90 and ≥0.8 successful take-ons/90. |
| Winger | Forward group; ≥2.5 progressive carries/90 and ≥0.8 take-ons/90, or a combination of ≥0.35 box crosses/90, ≥0.15 xAG/90 and ≥1.6 progressive carries/90. |
| Striker | Forward group; ≥0.28 non-penalty xG/90, ≥2 box touches/90 and <3.2 progressive carries/90. |
| Defensive midfielder | Midfield group; tackles won plus interceptions ≥2/90, recoveries ≥4.5/90 and xAG <0.18/90. |
| Central midfielder | Midfield group; ≥80% pass completion, ≥3 progressive passes/90 and ≥4 recoveries/90. |
| Attacking midfielder | Midfield group; ≥0.20 xAG/90 and ≥1.9 key passes/90. |
| Goalkeeper | Recorded primary goalkeeper group. |

Thresholds are screening rules. Season aggregates are influenced by team tactics, possession and opponents. They support descriptive traits such as distribution-led play, carry-led progression, clearance volume and chance creation. They do not establish inverted positioning, an inside-forward starting lane, link-up duties, a target-forward role, or minutes in any position. Inference uses no trained classifier, labels from undated metadata, or affinity percentages. There is no verified historical outfield ground truth for measuring accuracy or confusion.

The compatibility service returns verified direct, verified versatile, inferred, insufficient evidence or incompatible. Verified direct is used for goalkeepers; verified versatile requires verified alternate-role evidence, which the current sources lack. Inferred candidates qualify when their evidence meets the requested lens even if its template differs from their automatic lens. Insufficient evidence yields no recommendation for that lens. Incompatible denotes conflicting recorded groups; it does not establish universal tactical inability. Role eligibility is a gate with no ranking bonus or penalty, so a secondary-role candidate can outrank a primary-role candidate. No uncertain-discovery mode is enabled.

All candidates use the reference lens and the same feature columns. The centre-back features retain distribution, interceptions, clearances, tackles won and aerial success. A possession-loss axis was considered; pass completion already contributes a possession-related signal and the gate's carrying and crossing checks stay outside the centre-back cosine. Full-backs already compare carries, crosses, take-ons and progressive passes alongside defensive contributions. The choice keeps the prior vector definitions fixed for the before-and-after test.

Selected leagues constrain the eligible candidates. The scaler uses role-compatible profiles in those leagues plus the reference league within the same season and provider. Age, budget and club do not affect fitting.

## Preprocessing and ranking

- Reference and candidate pools share a season label, provider, supported analysis lens and league scope. The minimum playing time is configurable and defaults to 900 minutes. A low-minute reference returns an insufficient-data result.
- Retain at least 80% of the template features, rounded up. Each retained feature must be observed in the reference, finite on at least 80% of cohort profiles, and varying. Fit on at least five complete reference rows. Exclude candidates with missing retained features and zero-length vectors. Genuine zeros remain observations. No values are imputed.
- StandardScaler fits `z = (x − mean) / population standard deviation`. Every candidate and the query get the same transform. Cosine uses `dot(z_query, z_candidate) / (norm(z_query) × norm(z_candidate))`. Scores range from −1 to 1 and express directional alignment relative to the cohort. They have no probabilistic or player-quality interpretation.
- Compare all candidates satisfying the constraints, then take the first K. Exclude all profiles with the reference's internal player ID. Keep each other player's best-scoring stint. Ties use ascending profile ID. Explanations describe the closest and largest absolute differences in standard-deviation units and show the raw observations for context.
- Historical value bounds are inclusive. When a budget is active, the configured valuation provider and 180-day freshness policy exclude missing or stale estimates. Unbudgeted searches can return players with unavailable valuations.
- RobustScaler was evaluated with median/IQR scaling. Euclidean distance was evaluated as L2 distance in the standardized space. StandardScaler makes explained gaps interpretable in standard deviations. Cosine emphasizes the profile's direction, while Euclidean also incorporates distance in magnitude. The overlap results quantify sensitivity, with no claim about predictive accuracy.

## API

GET or HEAD `/api/v1/similarity/role?profile_id=...` describes the automatic role. GET or HEAD `/api/v1/similarity` requires an active `profile_id`. Repeat `competition_ids` to select candidate leagues, or omit it for all available leagues. Additional parameters include `club_id`, `min_age`, `max_age`, `min_value_eur`, `max_value_eur`, `min_minutes`, `valuation_as_of`, and `top_k` (1–25). The explicit template, scope and singular competition fields remain available for existing API callers. A template override uses the same eligibility gate as automatic selection. The UI converts €M to integer euros. The cutoff defaults to 30 May 2025 and the API resolves the configured provider.

The response includes the reference, cohort leagues and complete sample count, retained features, warnings, ranked profiles and actual and scaled explanation values. An active reference with insufficient evidence returns HTTP 200 and status `insufficient_data`. Invalid filters or a template conflicting with the recorded groups return 422, an unknown active reference returns 404, and a budget with no available valuation source returns 409.

## Results controls

The eight sort choices reorder the returned recommendation set locally, preserve the original similarity rank and score, and place unavailable ages and values last. Clear All restores the initial form and clears results. Compare passes both performance profile IDs and the analysis template in the URL, so refreshing retains the comparison.

## Initial evaluation

Same-league results at 900 minutes. Overlap compares the default top five to the indicated alternative.

| Reference | Top recommendation | Cosine | Cohort | Robust cosine overlap | Standard Euclidean overlap |
| --- | --- | ---: | ---: | ---: | ---: |
| Erling Haaland | Yoane Wissa | 0.948 | 77 | 4/5 | 5/5 |
| Mohamed Salah | Bukayo Saka | 0.871 | 77 | 5/5 | 3/5 |
| Bruno Fernandes | Bruno Guimarães | 0.981 | 95 | 5/5 | 4/5 |
| Declan Rice | Harry Winks | 0.795 | 95 | 4/5 | 4/5 |
| Virgil van Dijk | Trevoh Chalobah | 0.805 | 124 | 3/5 | 2/5 |
| David Raya | Nick Pope | 0.836 | 26 | 3/5 | 4/5 |
| Pedri | Iñigo Ruiz de Galarreta | 0.911 | 118 | 5/5 | 5/5 |
| Trent Alexander-Arnold | Pedro Porro | 0.844 | 124 | 4/5 | 3/5 |

Across 80 warm sequential local requests inclusive of HTTP and PostgreSQL, the median was 57.9 ms and the 95th percentile was 70.9 ms. Haaland's pooled cohort included 343 complete profiles. A €20M cap and ages 20–29 produced 25 recommendations at K=25, and K=5 returned the same first five. The top two neighbours of all eight reference players were checked against original CSV observations.

## Automatic-role evaluation

Same-league runs at the default 900 minutes:

| Reference | Role and evidence | Top recommendation | Cosine |
| --- | --- | --- | ---: |
| Haaland | Inferred striker | Yoane Wissa | 0.922 |
| Salah | Inferred winger | Bukayo Saka | 0.801 |
| Saka | Inferred winger | Yankuba Minteh | 0.868 |
| Pedri | Inferred central midfielder | Iñigo Ruiz de Galarreta | 0.904 |
| Rodri | Broad midfield fallback | Insufficient playing time, 73 minutes | — |
| Van Dijk | Inferred centre-back | Trevoh Chalobah | 0.781 |
| Alexander-Arnold | Inferred full-back or wing-back | Pedro Porro | 0.766 |
| Raya | Verified goalkeeper group | Nick Pope | 0.836 |

For Salah, a La Liga and Bundesliga search recommended only players in those leagues and included the Premier League in the scaler. Combining a €30M cap and ages 20–29 left the reference size unchanged. On 20 sequential five-league Salah requests, median API latency was 138.5 ms and p95 was 189.7 ms.

## Limitations

### Context-aware ranking modes

Set `ranking_mode=pure|balanced|same_league` on the similarity API. Pure Statistical Similarity is the default and retains the original signed cosine order. Balanced and Prioritize Same League are experimental. They change which players can enter the top K after recruitment filters. The separate table sort still only reorders the returned set.

For standardized vectors (z_q) and (z_i) on (d) retained features:

- Style (S = (1 + cos(z_q, z_i))/2).
- Magnitude match (M = 1/(1 + |∥z_i∥_2-∥z_q∥_2|/√d)). This matches the size of the departure from the pooled mean. The direction of that departure is already captured by cosine. A similar radius does not establish equal ability or identical values on every axis.
- League match (L = 1) when both profiles are in the same competition and (0) otherwise. All different leagues receive the same value. League selection and other recruitment constraints still apply.
- Ranking is (w_S S + w_M M + w_L L). The three weight sets are Pure 100/0/0, Balanced 70/20/10, and Prioritize Same League 55/15/30. The response preserves raw cosine and returns the three components and weighted ranking score.

Euclidean distance combines both direction and magnitude, as shown by ∥(z_i-z_q)∥² = ∥(z_i)∥² + ∥(z_q)∥² − 2 ∥(z_i)∥ ∥(z_q)∥ cosine. Using it alongside cosine would count angle again. Using the radial difference avoids that explicit double count. The components still share data and may correlate.

### Historical league proxy review

- UEFA's end-of-2024–25 association coefficient covers 2020–21 through 2024–25. Season club results and bonuses in UEFA competitions are divided by the number of participating clubs. The coefficient is suitable for allocating European competition places and covers qualifying clubs. It provides no calibration for individual domestic player metrics. UEFA's platform terms §6.2 restrict systematic database collection and using platform content to develop software or models. [UEFA methodology](https://www.uefa.com/nationalassociations/uefarankings/country/?year=2025/index.html) · [UEFA terms](https://www.uefa.com/termsconditions/)
- ClubElo offers a dated club-rating snapshot for 30 May 2025. Its result pages show prior ratings, home-field adjustments and post-match updates. Club ratings could support a future point-in-time opponent-strength study if matched at game level. No suitable reuse grant for importing the historic series was verified. [Dated ClubElo snapshot](https://clubelo.com/2025-05-30) · [ClubElo rating calculations](https://clubelo.com/Results)
- Opta Analyst's 14 October 2024 article averages individual club ratings by league. Its methodology describes an Elo-based team model and scaling to a global 0–100 rating. The article is an early-season snapshot. Commercial history is available separately, and the published attribution guidelines do not establish a right to ingest a season-long ratings feed. [October 2024 Opta analysis](https://theanalyst.com/articles/strongest-leagues-world-football-opta-power-rankings) · [Methodology](https://theanalyst.com/articles/power-rankings-your-club-ranked) · [Stats Perform historical data](https://www.statsperform.com/insights/power-of-historical-data-unlock-insights-opta-archives/) · [Attribution guidance](https://theanalyst.com/press)

No external ratings were imported. Domestic percentiles answer where a profile sits among its domestic peers. They convey neither absolute strength nor how a player would transfer between leagues. The domestic normalization experiment changed much of the top five, so pooled scaling remains the production default in all three modes.

Pooled comparisons do not adjust for league strength. Team tactics, opponent strength, injuries and future availability are outside the analysis. Multiple club stints can contribute to the reference distribution. Deduplication uses known internal identities, so unresolved source records can leave separate identities. Scores depend on the selected features, minutes and observed coverage.

## Context-aware evaluation

All seven references use the same five eligible leagues, 2024–25, a 900-minute minimum and no age or budget constraint in the main comparison. Pooled StandardScaler is fixed across modes. Each ranked entry below shows raw cosine / normalized style / magnitude match / same-league indicator / ranking score. The score components are rounded to three decimals.

| Reference | Mode | Top five in ranked order |
| --- | --- | --- |
| Trent Alexander-Arnold | Pure | Przemysław Frankowski (Ligue 1) [0.945/0.973/0.674/0/0.973]; Ruben Aguilar (Ligue 1) [0.898/0.949/0.510/0/0.949]; Maximilian Mittelstädt (Bundesliga) [0.827/0.914/0.982/0/0.914]; Ismaily (Ligue 1) [0.816/0.908/0.506/0/0.908]; Kenny Lala (Ligue 1) [0.804/0.902/0.418/0/0.902] |
| Trent Alexander-Arnold | Balanced | Pedro Porro (Premier League) [0.791/0.896/0.598/1/0.846]; Maximilian Mittelstädt (Bundesliga) [0.827/0.914/0.982/0/0.836]; Mats Wieffer (Premier League) [0.565/0.783/0.903/1/0.828]; Pervis Estupiñán (Premier League) [0.775/0.887/0.522/1/0.825]; Przemysław Frankowski (Ligue 1) [0.945/0.973/0.674/0/0.816] |
| Trent Alexander-Arnold | Prioritize Same League | Pedro Porro (Premier League) [0.791/0.896/0.598/1/0.882]; Pervis Estupiñán (Premier League) [0.775/0.887/0.522/1/0.866]; Mats Wieffer (Premier League) [0.565/0.783/0.903/1/0.866]; Malo Gusto (Premier League) [0.734/0.867/0.512/1/0.854]; Destiny Udogie (Premier League) [0.578/0.789/0.654/1/0.832] |
| Mohamed Salah | Pure | Michael Olise (Bundesliga) [0.968/0.984/0.721/0/0.984]; Leroy Sané (Bundesliga) [0.957/0.979/0.909/0/0.979]; Khvicha Kvaratskhelia (Ligue 1) [0.932/0.966/0.808/0/0.966]; Serge Gnabry (Bundesliga) [0.927/0.964/0.802/0/0.964]; Raphinha (La Liga) [0.917/0.958/0.967/0/0.958] |
| Mohamed Salah | Balanced | Bukayo Saka (Premier League) [0.851/0.926/0.993/1/0.947]; Son Heung-min (Premier League) [0.832/0.916/0.681/1/0.877]; Cody Gakpo (Premier League) [0.795/0.897/0.721/1/0.872]; Leroy Sané (Bundesliga) [0.957/0.979/0.909/0/0.867]; Raphinha (La Liga) [0.917/0.958/0.967/0/0.864] |
| Mohamed Salah | Prioritize Same League | Bukayo Saka (Premier League) [0.851/0.926/0.993/1/0.958]; Son Heung-min (Premier League) [0.832/0.916/0.681/1/0.906]; Cody Gakpo (Premier League) [0.795/0.897/0.721/1/0.902]; Luis Díaz (Premier League) [0.807/0.903/0.626/1/0.891]; Harvey Barnes (Premier League) [0.810/0.905/0.610/1/0.889] |
| Erling Haaland | Pure | Serhou Guirassy (Bundesliga) [0.949/0.975/0.950/0/0.975]; Yoane Wissa (Premier League) [0.916/0.958/0.736/1/0.958]; Robert Lewandowski (La Liga) [0.892/0.946/0.743/0/0.946]; Gonçalo Ramos (Ligue 1) [0.889/0.944/0.426/0/0.944]; Kai Havertz (Premier League) [0.888/0.944/0.643/1/0.944] |
| Erling Haaland | Balanced | Yoane Wissa (Premier League) [0.916/0.958/0.736/1/0.918]; Ollie Watkins (Premier League) [0.872/0.936/0.729/1/0.901]; Kai Havertz (Premier League) [0.888/0.944/0.643/1/0.890]; Rodrigo Muniz (Premier League) [0.681/0.840/0.970/1/0.882]; Serhou Guirassy (Bundesliga) [0.949/0.975/0.950/0/0.872] |
| Erling Haaland | Prioritize Same League | Yoane Wissa (Premier League) [0.916/0.958/0.736/1/0.937]; Ollie Watkins (Premier League) [0.872/0.936/0.729/1/0.924]; Kai Havertz (Premier League) [0.888/0.944/0.643/1/0.916]; Rodrigo Muniz (Premier League) [0.681/0.840/0.970/1/0.908]; Darwin Núñez (Premier League) [0.699/0.849/0.693/1/0.871] |
| Pedri | Pure | Fabián Ruiz Peña (Ligue 1) [0.951/0.976/0.664/0/0.976]; Thiago Almada (Ligue 1) [0.933/0.966/0.851/0/0.966]; James Maddison (Premier League) [0.922/0.961/0.588/0/0.961]; Iñigo Ruiz de Galarreta (La Liga) [0.914/0.957/0.516/1/0.957]; Dani Ceballos (La Liga) [0.910/0.955/0.919/1/0.955] |
| Pedri | Balanced | Dani Ceballos (La Liga) [0.910/0.955/0.919/1/0.952]; Rodrigo De Paul (La Liga) [0.889/0.945/0.948/1/0.951]; Frenkie de Jong (La Liga) [0.886/0.943/0.805/1/0.921]; Luka Modrić (La Liga) [0.894/0.947/0.739/1/0.911]; Isco (La Liga) [0.793/0.897/0.822/1/0.892] |
| Pedri | Prioritize Same League | Dani Ceballos (La Liga) [0.910/0.955/0.919/1/0.963]; Rodrigo De Paul (La Liga) [0.889/0.945/0.948/1/0.962]; Frenkie de Jong (La Liga) [0.886/0.943/0.805/1/0.939]; Luka Modrić (La Liga) [0.894/0.947/0.739/1/0.932]; Isco (La Liga) [0.793/0.897/0.822/1/0.916] |
| Rodri | All modes | Insufficient data. The historical profile has 73 minutes. |
| Virgil van Dijk | Pure | Jonathan Tah (Bundesliga) [0.913/0.956/0.894/0/0.956]; Anthony Rouault (Bundesliga) [0.891/0.945/0.625/0/0.945]; Julian Chabot (Bundesliga) [0.889/0.944/0.692/0/0.944]; Ladislav Krejčí (La Liga) [0.880/0.940/0.864/0/0.940]; Thilo Kehrer (Ligue 1) [0.876/0.938/0.709/0/0.938] |
| Virgil van Dijk | Balanced | Aurélien Tchouaméni (La Liga) [0.862/0.931/0.991/0/0.850]; Jonathan Tah (Bundesliga) [0.913/0.956/0.894/0/0.848]; Trevoh Chalobah (Premier League) [0.764/0.882/0.640/1/0.846]; Lilian Brassier (Ligue 1) [0.849/0.924/0.976/0/0.842]; Jan Paul van Hecke (Premier League) [0.548/0.774/0.989/1/0.840] |
| Virgil van Dijk | Prioritize Same League | Trevoh Chalobah (Premier League) [0.764/0.882/0.640/1/0.881]; Jan Paul van Hecke (Premier League) [0.548/0.774/0.989/1/0.874]; Dean Huijsen (Premier League) [0.550/0.775/0.952/1/0.869]; Harry Maguire (Premier League) [0.523/0.762/0.981/1/0.866]; Joško Gvardiol (Premier League) [0.553/0.776/0.905/1/0.863] |
| David Raya | Pure | Nick Pope (Premier League) [0.888/0.944/0.887/1/0.944]; Julen Agirrezabala (La Liga) [0.870/0.935/0.951/0/0.935]; Augusto Batalla (La Liga) [0.847/0.923/0.475/0/0.923]; Robert Sánchez (Premier League) [0.840/0.920/0.912/1/0.920]; Jean Butez (Serie A) [0.814/0.907/0.811/0/0.907] |
| David Raya | Balanced | Nick Pope (Premier League) [0.888/0.944/0.887/1/0.938]; Robert Sánchez (Premier League) [0.840/0.920/0.912/1/0.926]; Arijanet Muric (Premier League) [0.715/0.858/0.797/1/0.860]; Julen Agirrezabala (La Liga) [0.870/0.935/0.951/0/0.845]; Guglielmo Vicario (Premier League) [0.695/0.848/0.605/1/0.814] |
| David Raya | Prioritize Same League | Nick Pope (Premier League) [0.888/0.944/0.887/1/0.952]; Robert Sánchez (Premier League) [0.840/0.920/0.912/1/0.943]; Arijanet Muric (Premier League) [0.715/0.858/0.797/1/0.891]; Guglielmo Vicario (Premier League) [0.695/0.848/0.605/1/0.857]; Emiliano Martínez (Premier League) [0.645/0.822/0.659/1/0.851] |

### Statistical diagnostics

Domestic ranks used tied empirical midpercentiles separately by league on each retained axis, centered at 0.5 and compared using cosine. Cohorts under five complete profiles were excluded from that experiment. Standardized Euclidean uses both angle and magnitude. All overlaps are out of five. Largest mean spread compares the observed league cohort means, in pooled standard deviations, without attributing the spread to strength.

| Reference | Domestic vs pure | Euclidean vs pure | 80/15/5 vs balanced | 60/25/15 vs balanced | Largest league mean spread | Leader and supporting observation |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Trent Alexander-Arnold | 1 | 3 | 4 | 4 | Interceptions (0.70 pooled SD) | Przemysław Frankowski (Ligue 1) to Pedro Porro (Premier League). Balanced leader Progressive passes: 8.83 → 5.31 per 90 (2.61 SD). |
| Mohamed Salah | 3 | 5 | 3 | 3 | Expected assisted goals (0.68 pooled SD) | Michael Olise (Bundesliga) to Bukayo Saka (Premier League). Balanced leader Non-penalty goals: 0.53 → 0.26 per 90 (1.82 SD). |
| Erling Haaland | 2 | 2 | 4 | 4 | Non-penalty xG (0.73 pooled SD) | Serhou Guirassy (Bundesliga) to Yoane Wissa (Premier League). Balanced leader Opposition box touches: 6.25 → 5.03 per 90 (0.95 SD). |
| Pedri | 0 | 3 | 4 | 5 | Interceptions (0.74 pooled SD) | Fabián Ruiz Peña (Ligue 1) to Dani Ceballos (La Liga). Balanced leader Dispossessions: 1.09 → 0.52 per 90 (1.24 SD). |
| Virgil van Dijk | 2 | 2 | 3 | 1 | Pass completion (0.67 pooled SD) | Jonathan Tah (Bundesliga) to Aurélien Tchouaméni (La Liga). Balanced leader Clearances: 5.14 → 3.08 per 90 (1.35 SD). |
| David Raya | 4 | 4 | 4 | 4 | Launched pass completion (1.00 pooled SD) | Nick Pope (Premier League) to Nick Pope (Premier League). Balanced leader Crosses stopped: 13.18 → 10.86 % (0.90 SD). |

At least one balanced top five had a cross-league result above a same-league result. Salah's €30M, age 20–29 search under Prioritize Same League returned only La Liga and Bundesliga profiles when those two leagues were selected. The top five matched the first five of the top-25 search.

### Why the rankings moved

Pure cosine can match direction while overlooking magnitude. Frankowski had 0.945 cosine against Alexander-Arnold and a 0.674 magnitude match. Mittelstädt had a lower cosine of 0.827 and a 0.982 magnitude match. The experimental ranking also lifted same-league Pedro Porro despite a 2.61 SD progressive-pass gap. Conversely, Haaland's pure leader Guirassy had a 0.950 magnitude match, so his drop under Balanced largely reflects the league preference, rather than a magnitude mismatch.

Feature choice and classification matter independently. Wieffer has recorded defender and midfielder labels and a broad defender fallback, so an automatic full-back search can admit his Brighton stint. Tchouaméni has recorded defender and midfielder labels and an inferred centre-back lens. His magnitude match with Van Dijk was 0.991 even though he recorded 3.08 clearances per 90 to Van Dijk's 5.14. A high magnitude match can offset large differences on individual features. Rodri's 73 minutes explain the empty results in every mode.

League means differ on several selected features, but team style, role mix, playing time and cohort size can all contribute. The data do not isolate a league-strength effect. The experimental before-and-after results and weight sensitivity do not establish improved predictive accuracy.

## Functional-role evaluation

Local 2024–25 PostgreSQL snapshot, Balanced Similarity, default 900 minutes. Rankings in earlier sections describe earlier versions of the engine.

### Scenario A — Pau Cubarsí, Bundesliga, age at most 25

The original centre-back clearance threshold was 3/90. Cubarsí recorded 2.9565 and entered a broad defender fallback that admitted every broad defender regardless of the candidate's evidence. Davies also fell through the full-back rule because he recorded only 0.12 box crosses/90. His 4.67 progressive carries and 1.79 take-ons per 90 were outside the centre-back feature vector, versus Cubarsí's 0.89 and 0.21. Neither player had missing values on the six retained features.

|  | Tackles won | Interceptions | Clearances | Aerial win % | Pass completion % | Progressive passes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cubarsí raw | 0.7907 | 0.5500 | 2.9565 | 58.5 | 93.4716 | 6.5661 |
| Davies raw | 0.9808 | 0.7500 | 1.2692 | 52.9 | 89.7013 | 6.9231 |
| Cubarsí standardized | −0.6672 | −1.2249 | −0.7174 | 0.4841 | 1.6464 | 2.1213 |
| Davies standardized | −0.2040 | −0.7249 | −1.7107 | 0.0219 | 1.1097 | 2.3763 |

The corresponding cosine was 0.90072, style 0.95036, magnitude match 0.97093 and league match 0. Balanced score was 0.85944. Every eligible Bundesliga candidate shared a zero league match against the La Liga reference. Similar passing figures and aligned standardized vectors explain the scoring after eligibility admitted Davies. The revised service infers wide-defender resemblance for Davies and reports insufficient centre-back evidence. This reduces the complete scaler cohort from 234 to 130 and leaves the underlying score formulas unchanged.

| Rank | Original | Revised |
| ---: | --- | --- |
| 1 | Alphonso Davies (0.859) | Piero Hincapié (0.710) |
| 2 | Lutsharel Geertruida (0.731) | Lutsharel Geertruida (0.708) |
| 3 | Piero Hincapié (0.712) | Castello Lukeba (0.672) |
| 4 | Castello Lukeba (0.708) | Anthony Rouault (0.601) |
| 5 | Arthur Theate (0.621) | Joe Scally (0.597) |
| 6 | Anthony Rouault (0.585) | David Nemeth (0.574) |
| 7 | El Chadaille Bitshiabu (0.579) | Nnamdi Collins (0.568) |
| 8 | Nnamdi Collins (0.527) | Arthur Theate (0.551) |
| 9 | Jeremie Frimpong (0.513) | El Chadaille Bitshiabu (0.493) |
| 10 | David Nemeth (0.511) | Konstantinos Koulierakis (0.381) |

### Scenario B — Pau Cubarsí, all five leagues, age at most 25

Gvardiol qualifies as an inferred centre-back and ranks fourth at 0.815, previously eighth at 0.818. FBref records defender. The linked undated player row records Centre-Back, which is excluded from the evidence decision. The season metrics used include 3.35 clearances/90, 56.8% aerial wins, 0.03 box crosses/90 and 2.50 progressive carries/90. His 7.25 progressive passes/90 and 90.2% pass completion support the distribution trait. The data did not establish his full-back lens in this snapshot. Scally is a separate overlap example: his automatic full-back lens and independently supported centre-back evidence let him rank fifth in Scenario A.

### Representative searches — all five leagues

| Reference | Original lens and top five | Revised lens and top five | Complete cohort |
| --- | --- | --- | ---: |
| Pau Cubarsí | cb: Eric García, Marcos Alonso, David López, Iñigo Martínez, Arnau Martinez | cb: David López, Marcos Alonso, Iñigo Martínez, Arnau Martinez, Antonio Rüdiger | 617 → 338 |
| Virgil van Dijk | cb: Aurélien Tchouaméni, Jonathan Tah, Trevoh Chalobah, Lilian Brassier, Jan Paul van Hecke | cb: Alexsandro Ribeiro, Jonathan Tah, Trevoh Chalobah, Aurélien Tchouaméni, Ladislav Krejčí | 403 → 338 |
| Joško Gvardiol | cb: Jan Paul van Hecke, Lisandro Martínez, Kieran Trippier, Rúben Dias, Lewis Dunk | cb: Lisandro Martínez, Jan Paul van Hecke, Kieran Trippier, Rúben Dias, Lewis Dunk | 403 → 338 |
| Trent Alexander-Arnold | fb: Pedro Porro, Maximilian Mittelstädt, Mats Wieffer, Pervis Estupiñán, Przemysław Frankowski | fb: Pedro Porro, Maximilian Mittelstädt, Pervis Estupiñán, Przemysław Frankowski, Achraf Hakimi | 357 → 244 |
| Alphonso Davies | cb: Konrad Laimer, Raphaël Guerreiro, Edmond Tapsoba, Álex Grimaldo, Nico Schlotterbeck | fb: Konrad Laimer, Antonio Nusa, Leonardo Spinazzola, Omar Traoré, Hugo Álvarez | 617 → 244 |
| Rodri | Broad midfielder, insufficient minutes | cm: Insufficient evidence | 0 → 0 |
| Declan Rice | cm: İlkay Gündoğan, Dominik Szoboszlai, James Maddison, Phil Foden, Mateo Kovačić | cm: Dominik Szoboszlai, İlkay Gündoğan, Jacob Ramsey, Youri Tielemans, Rémy Cabella | 436 → 247 |
| Pedri | cm: Dani Ceballos, Rodrigo De Paul, Frenkie de Jong, Luka Modrić, Isco | cm: Rodrigo De Paul, Dani Ceballos, Luka Modrić, Frenkie de Jong, Isco | 436 → 247 |
| Joshua Kimmich | cam: Angelo Stiller, Exequiel Palacios, Kevin Stöger, Granit Xhaka, Romano Schmid | cm: Angelo Stiller, Granit Xhaka, Aleix García, Luka Modrić, Dani Ceballos | 349 → 247 |
| Bruno Fernandes | cam: Martin Ødegaard, Bruno Guimarães, James Maddison, Youri Tielemans, Mateo Kovačić | cam: Martin Ødegaard, Mikkel Damsgaard, Pedri, Joshua Kimmich, Angelo Stiller | 349 → 77 |
| Mohamed Salah | wing: Bukayo Saka, Son Heung-min, Cody Gakpo, Leroy Sané, Raphinha | wing: Bukayo Saka, Son Heung-min, Leroy Sané, Raphinha, Cody Gakpo | 337 → 221 |
| Bukayo Saka | wing: Mohamed Salah, Sávio, Yankuba Minteh, Son Heung-min, Désiré Doué | wing: Mohamed Salah, Sávio, Désiré Doué, Yankuba Minteh, Son Heung-min | 337 → 221 |
| Jarrod Bowen | wing: João Pedro, Diogo Jota, Dejan Kulusevski, Facundo Buonanotte, Anthony Elanga | wing: João Pedro, Diogo Jota, Anthony Elanga, Eddie Nketiah, Dejan Kulusevski | 337 → 221 |
| Erling Haaland | st: Yoane Wissa, Ollie Watkins, Kai Havertz, Rodrigo Muniz, Serhou Guirassy | st: Yoane Wissa, Ollie Watkins, Diogo Jota, Serhou Guirassy, Rodrigo Muniz | 187 → 141 |
| David Raya | gk: Nick Pope, Robert Sánchez, Arijanet Muric, Julen Agirrezabala, Guglielmo Vicario | gk: Nick Pope, Robert Sánchez, Arijanet Muric, Julen Agirrezabala, Guglielmo Vicario | 120 → 120 |

Salah retains wide attackers and profiles that meet wide evidence despite other characteristics. Haaland has no winger evidence under this filter, and Raya's goalkeeper cohort and ranking are unchanged. Bowen meets the wide lens and the file records both forward and midfield groups. His season scoring and carrying mix leaves central-forward capability unresolved. Kimmich supports central and creative midfield lenses; the snapshot does not verify full-back experience. Rice supports the central lens, with defensive actions contributing to his vector; the defensive midfield rule did not pass. Rodri's Manchester City profile has 73 minutes. Under the 900-minute default the search yields insufficient minutes, and at 73 minutes the evidence floor still prevents an inferred lens.

The screening trade-off is visible at both ends. Davies and Jeremie Frimpong were false inclusions in the original use case. Eric García loses eligibility under the new screen even though the current metadata says Centre-Back and his distribution and defensive observations make him plausible. That metadata cannot establish what he played in this stint. Kieran Trippier's aggregate defensive evidence still admits him in Gvardiol's centre-back search. Treat such results as inferred leads. Scally demonstrates retained overlap, with no rank discount for an alternate lens.

Changing the centre-back clearance cutoff from 2.5 to 2.0 increases the same-primary-defender Bundesliga and La Liga evidence pool from 127 to 131; changing it to 3.0 reduces it to 122 and removes the reference's supported lens. This sensitivity check isolates the clearance threshold on primary-defender rows. The production cohort also includes secondary defender evidence. Davies fails centre-back eligibility under all three settings. These are coverage and relevance checks, not positional classification or predictive accuracy measurements.

Determinism, top-K prefix consistency, historical budget constraints, comparison navigation, cached search restoration and read-only shortlist persistence were checked against the local app. The frontend production build and all 44 backend regression tests passed.

## Universal grouped similarity

This revision replaces the earlier production scoring described above. The earlier sections retain baseline results for the role eligibility and contextual weighting experiments.

### Pipeline audit and role evidence

The confirmed Cubarsí failure came from broad fallback eligibility in the original release. Davies entered the pool despite his carrying-heavy profile. The role-aware release had already excluded him. This revision keeps that gate and adds comparable carrying and retention observations to the centre-back space. In the Bundesliga under-25 search the last role-aware build returned 10 profiles. The grouped build returns five with Hincapié still first. The original 0.901 raw cosine for Davies used the old six-axis space and is not comparable to the revised eight-axis cosine.

The original report for Vinícius Júnior omitted filters and ranking mode. The local raw row is `Vinicius Júnior` at Real Madrid, born in 2000. The audit selects the exact club-season display identity and does not substitute Carlos Vinícius. Across the tested all-league searches the report did not establish De Ketelaere as number one for this reference. Balanced previously returned Antony first and now returns Lamine Yamal. A nearby reproducible example is Rafael Leão → Charles De Ketelaere. Both support the statistical winger lens. Their 5.89 and 5.87 box touches/90 and 0.387 and 0.391 box crosses/90 align, while their 2.25 and 1.70 key passes/90 differ. The revised group agreements are 0.886 goal threat, 0.545 creation, 0.753 directness and 0.783 delivery. De Ketelaere remains first for Leão at 0.892 versus Chukwueze at 0.889. This is inferred overlap between two aggregate profiles. The source cannot confirm that their actual tactical responsibilities match.

For Trent Alexander-Arnold, no particular cross-league candidate or filter set was supplied. In the pooled reproduction, Pedro Porro's pass completion is 73.20% versus Trent's 73.47%, while progressive passes are 5.31 versus 8.83 per 90. The corresponding standardized progressive-pass values are +1.06 and +3.69. Grouping the passing axes exposes distribution agreement of 0.349. Porro remains first, and Przemysław Frankowski reaches second across leagues at 0.762. Frankowski's 0.939 weighted style is higher than Porro's 0.895, and his same-league signal is zero. He outranks lower same-league results. There is no evidence in these snapshots for adjusting for club tactics, opponent quality or overall league strength.

Identity remains tied to the selected active profile ID and joined internal player ID. Source checks used the original performance rows and existing external identities. See [position coverage](DATA_SOURCES.md#position-evidence-for-similarity). Broad primary and secondary groups remain historical source observations. Transfermarkt metadata remains undated, game appearances lack positions and there is no local lineup file. Multiple roles still require independent evidence; keepers remain isolated. Gvardiol passes centre-back role eligibility from his season observations. For Cubarsí specifically, his carrying and dispossession group gap is 2.524 pooled standard deviations, despite an aerial gap of 0.224 and distribution gap of 0.590. His mean group gap is 1.079, but his carrying group exceeds the 2.0 cap, so he is outside this search under the current settings. This separates role eligibility from suitability for a particular statistical replacement. Alternate supported lenses receive the same metrics and weights. The engine reuses the shared role resolver for eligibility; a future recruitment service can call the same compatibility function.

No tracking-dependent subtype is claimed. Shot stopping, cross handling, launched distribution and sweeping are distinct goalkeeper dimensions. For defenders, distribution, aerial success, defensive activity and carrying can differ independently. Midfield lenses separate ball winning, recoveries, progression, possession indicators and creation where measured. Attacking lenses separate goal threat, shot volume, creation, delivery and dribbling. These are statistical characteristics. They do not establish a holding position, inside-forward movement, full-back inversion, target play or off-ball linking. No training data or classifier was introduced.

### Metric selection and calculation

The [metric registry](METRICS.md) binds all 41 measures to stored JSONB source observations. See `scoutiq_api/similarity_dimensions.py` for the complete per-lens group definitions. The feature set selects a subset per lens, keeping group influence independent of how many axes it contains. Counts use 90 × observed total / minutes, and differences use the same exposure. Percentage metrics are either stored source percentages or verified numerator/denominator pairs. Pass completion requires 100 attempts, take-on success 20 attempts, cross stopping 30 opportunities, and launched pass completion 30 attempts. A suppressed value is missing for this analysis. Counts of successful actions remain independent of the efficiency gate. Aerial win percentage remains a limited source measure because the production JSONB contract does not retain its duel-attempt denominator. No volume claim or minimum-duel validation is based on it. Shot conversion, saves and penalties were audited but are outside this ranking subset. Goalkeeping uses PSxG differential, not overlapping saves and goals-conceded axes. Non-penalty xG measures shot threat and goals minus npxG measures finishing residual. Their separate uses avoid adding goals, conversion and finishing as near-duplicate scoring axes.

At 900 minutes, the audit found 1,570 profiles including 120 keepers. Most outfield-populated count fields have 1,570 numeric observations including source zeros. Aerial success has 1,567, take-on success 1,480, tackle success against dribblers 1,534 and the shot ratios 1,453. Goalkeeper dimensions are present in 120 records before the volume guard; the penalty-save ratio is available for 117. The evaluation script prints every metric's actual observation count. The similarity scaler still requires 80% template coverage, at least one observed and varying axis per essential group, and five complete reference profiles. Individual candidates must supply all retained dimensions. Low-minute or unobserved player records stay browseable.

### Formulas and selection

1. Fit StandardScaler on the eligible reference cohort. Apply the same retained columns and transform to every candidate. Keep raw unweighted cosine on the expanded space for explanation.
2. For group g, use weight w_g = 1 + min(0.5, mean absolute reference z within g / 4). Divide w_g equally over retained axes within that group. Compute weighted cosine by multiplying each standardized axis by the square root of its weight. Style S = (1 + weighted cosine) / 2.
3. For each group compute RMS standardized gap d_g. Its similarity is A_g = 1 / (1 + d_g). Global agreement A is the weighted geometric mean of A_g. This captures absolute discrepancies and can correlate with weighted cosine; the second term is not independent evidence.
4. Require positive weighted cosine, every group gap at or below two standard deviations, and weighted average group gap at or below 1.25 standard deviations. Apply these guardrails before ranking so league and other groups cannot rescue an excessive mismatch. These are experimental retrieval guardrails rather than calibrated boundaries.
5. Rank with S alone in Pure. Balanced uses 0.70 S + 0.20 A + 0.10 L. Prioritize Same League uses 0.55 S + 0.15 A + 0.30 L, where L is the existing same-league flag. Preserve strict recruitment filters, deterministic profile-ID ties and one result per internal player. Top-K is a maximum.

### System-wide checks and limitations

The read-only evaluation samples one deterministic identity per league and role cell, excluding duplicate reference identities and their other stints from fitting and ranking. It covers 40 identities across all eight families and five leagues. The accompanying dataset diagnostics cover 2,718 players, 2,854 stints, 872 profiles below the inference minutes floor and 1,199 uncertain profiles. Profiles whose eligibility cannot be established are outside the role-based matrix; the automated tests exercise uncertainty, zeros, denominator cutoffs and missing groups. These are descriptive holdout checks and do not provide independent relevance labels. There is no basis for reporting Precision@K, Recall@K, NDCG or measured position accuracy.

| Experimental representation | Mean overlap with selected Pure top ten |
| --- | ---: |
| Standard cosine on revised axes | 9.00 |
| Weighted cosine without profile gate | 9.65 |
| Standard Euclidean | 7.08 |
| Weighted Euclidean | 7.38 |
| RobustScaler cosine | 7.90 |
| Pooled percentile cosine | 6.65 |
| Domestic percentile cosine | 5.10 |
| Group agreement only | 6.40 |

Euclidean distances emphasize absolute gaps, while cosine can overlook differences in scale. Robust scaling changes the influence of extreme values and can amplify narrow IQRs. Percentiles reduce tail magnitudes and introduce rank ties. Domestic percentiles compare where each player stands among domestic peers and discard between-league differences in absolute values. The retained standard representation makes gap explanations readable in pooled standard deviations. Weighted cosine preserves most unweighted results in this sample and the group gate bounds compensation. Separate group-only and Euclidean rankings changed more neighbors without independent relevance data to justify replacing direction altogether.

Moving the maximum group gap from 1.5 to 2.0 to 2.5 yielded 9.55, 9.88 and 9.97 matches on average in the stratified sample, with no empty searches. This availability test supports retaining 2.0 as a middle experimental setting. Outlying named references can be noticeably more constrained: the revised Balanced engine returned four for Trent, five for Hakimi, five for Pedri, five for the Bundesliga Cubarsí case and zero for low-minute Rodri. The gap screen maintains legitimate versatility when the requested group evidence qualifies. Eric García's earlier centre-back false-exclusion risk and Kieran Trippier's plausible false-inclusion risk remain where only historical season aggregates can be checked. Their actual detailed assignments are not verified by these files.

On the same local server, 75 sequential API requests per build for 25 search scenarios evaluated in all three modes took **198 ms median and 264 ms approximate p95 before**, and **211 ms median and 304 ms approximate p95 after**. Timings include HTTP round trips and varying response cardinalities. No concurrent load or cold-start benchmark was run.

To repeat the stratified audit, use the existing local PostgreSQL environment configuration and run `python -m scripts.evaluate_similarity` from the project root. The script only reads database records. All 46 backend tests and the frontend production build passed. Chrome verified historical filters, detailed group explanations, direct comparison, navigation, cached state, reload and Clear All.


### Before-and-after top ten

Balanced mode, 900 minutes, all five leagues unless the row specifies Bundesliga with age at most 25. Scores are shown to three decimals. Earlier sections record the original pre-gate Davies ranking. Pure and Prioritize Same League were also exercised for every reference; the local evaluation captures the full returned evidence in all modes.

| Reference | Previous role-aware engine | Grouped engine |
| --- | --- | --- |
| Vinícius Júnior | Antony (0.910) · Alfon (0.879) · Chidera Ejuke (0.862) · Lamine Yamal (0.860) · Nicolas Pépé (0.837) · Noni Madueke (0.817) · Rodrygo (0.812) · Kylian Mbappé (0.808) · Arnaut Danjuma (0.796) · Amad Diallo (0.789) | Lamine Yamal (0.843) · Nicolas Pépé (0.812) · Sávio (0.812) · Kylian Mbappé (0.804) · Alfon (0.797) · Rafael Leão (0.783) · Rodrygo (0.772) · Nico Williams (0.767) · Amad Diallo (0.760) · Charles De Ketelaere (0.750) |
| Mohamed Salah | Bukayo Saka (0.930) · Son Heung-min (0.864) · Leroy Sané (0.857) · Raphinha (0.851) · Cody Gakpo (0.847) · Ademola Lookman (0.843) · Serge Gnabry (0.832) · Yankuba Minteh (0.830) · Khvicha Kvaratskhelia (0.829) · Michael Olise (0.828) | Bukayo Saka (0.872) · Sávio (0.847) · Luis Díaz (0.828) · Harvey Barnes (0.799) · Noni Madueke (0.792) · Ademola Lookman (0.790) · Bradley Barcola (0.784) · Leroy Sané (0.771) · Serge Gnabry (0.769) · Khvicha Kvaratskhelia (0.763) |
| Bukayo Saka | Mohamed Salah (0.930) · Sávio (0.901) · Désiré Doué (0.874) · Yankuba Minteh (0.861) · Son Heung-min (0.851) · Lamine Yamal (0.847) · Khvicha Kvaratskhelia (0.831) · Michael Olise (0.820) · Pedro Neto (0.818) · Kevin De Bruyne (0.813) | Sávio (0.883) · Mohamed Salah (0.873) · Amad Diallo (0.846) · Désiré Doué (0.801) · Son Heung-min (0.798) · Khvicha Kvaratskhelia (0.794) · Rafael Leão (0.786) · Ademola Lookman (0.784) · Michael Olise (0.783) · Samuel Chukwueze (0.751) |
| Rafael Leão | Charles De Ketelaere (0.941) · Samuel Chukwueze (0.902) · Francisco Conceição (0.849) · Florian Wirtz (0.833) · Ademola Lookman (0.821) · Yankuba Minteh (0.819) · Khvicha Kvaratskhelia (0.802) · Amad Diallo (0.801) · Osame Sahraoui (0.799) · Lamine Yamal (0.797) | Charles De Ketelaere (0.892) · Samuel Chukwueze (0.889) · Ademola Lookman (0.838) · Khvicha Kvaratskhelia (0.812) · Francisco Conceição (0.810) · Sávio (0.792) · Bukayo Saka (0.788) · Vinicius Júnior (0.785) · Michael Olise (0.781) · Désiré Doué (0.780) |
| Charles De Ketelaere | Rafael Leão (0.941) · Samuel Chukwueze (0.872) · Yankuba Minteh (0.871) · Francisco Conceição (0.843) · Amad Diallo (0.839) · Christian Pulisic (0.823) · Ademola Lookman (0.816) · Florian Wirtz (0.804) · Vinicius Júnior (0.788) · Kenan Yıldız (0.783) | Rafael Leão (0.895) · Ademola Lookman (0.837) · Maghnes Akliouche (0.792) · Samuel Chukwueze (0.785) · Francisco Conceição (0.781) · Dango Ouattara (0.779) · Noni Madueke (0.762) · Mohamed Salah (0.758) · Vinicius Júnior (0.752) · Sávio (0.745) |
| Florian Wirtz | Jamal Musiala (0.878) · Michael Olise (0.809) · Xavi Simons (0.786) · Léo Scienza (0.780) · Désiré Doué (0.748) · Osame Sahraoui (0.744) · Samuel Chukwueze (0.700) · Lazar Samardzic (0.687) · Matheus Cunha (0.679) · Sávio (0.662) | Jamal Musiala (0.825) · Osame Sahraoui (0.774) · Xavi Simons (0.741) · Désiré Doué (0.719) · Matheus Cunha (0.713) · Lazar Samardzic (0.682) · Sávio (0.671) · Adama Traoré (0.666) · Samuel Chukwueze (0.650) · Khvicha Kvaratskhelia (0.645) |
| Bruno Fernandes | Martin Ødegaard (0.937) · Mikkel Damsgaard (0.882) · Pedri (0.849) · Joshua Kimmich (0.820) · Angelo Stiller (0.810) · Iago Aspas (0.804) · Giovani Lo Celso (0.782) · Luka Modrić (0.781) · James Maddison (0.778) · Kevin De Bruyne (0.775) | Martin Ødegaard (0.845) · Kevin De Bruyne (0.751) · Pedri (0.748) · James Maddison (0.743) · Joshua Kimmich (0.731) · Enzo Fernández (0.730) · Giovani Lo Celso (0.730) · Mikkel Damsgaard (0.726) · Kevin Stöger (0.716) · Lee Kang-in (0.712) |
| Erling Haaland | Yoane Wissa (0.894) · Ollie Watkins (0.864) · Diogo Jota (0.861) · Serhou Guirassy (0.859) · Rodrigo Muniz (0.857) · Ermedin Demirović (0.833) · Kai Havertz (0.818) · Robert Lewandowski (0.795) · Deniz Undav (0.789) · Harry Kane (0.778) | Rodrigo Muniz (0.847) · Serhou Guirassy (0.824) · Yoane Wissa (0.795) · Robert Lewandowski (0.790) · Beto (0.776) · Ermedin Demirović (0.769) · Raúl Jiménez (0.764) · Lautaro Martínez (0.753) · Ollie Watkins (0.753) · Paul Onuachu (0.751) |
| Alexander Isak | Diogo Jota (0.883) · Marcus Thuram (0.859) · Matheus Cunha (0.830) · Luis Díaz (0.828) · Pedro (0.818) · Julián Álvarez (0.810) · Ayoze Pérez (0.809) · Hugo Ekitike (0.803) · Evann Guessand (0.802) · Iliman Ndiaye (0.791) | Eddie Nketiah (0.917) · Diogo Jota (0.900) · Ayoze Pérez (0.844) · Marcus Thuram (0.803) · Luis Díaz (0.802) · Antoine Semenyo (0.801) · Hugo Ekitike (0.800) · Dango Ouattara (0.782) · Leandro Trossard (0.770) · Julián Álvarez (0.750) |
| Harry Kane | Oliver Burke (0.890) · Victor Boniface (0.881) · Marcus Thuram (0.845) · Maximilian Beier (0.832) · Ermedin Demirović (0.813) · Serhou Guirassy (0.783) · Erling Haaland (0.778) · Tim Kleindienst (0.774) · Mateo Retegui (0.770) · Patrik Schick (0.762) | Oliver Burke (0.854) · Victor Boniface (0.841) · Maximilian Beier (0.757) · Lautaro Martínez (0.746) · Serhou Guirassy (0.742) · Gaëtan Laborde (0.739) · Tim Kleindienst (0.731) · Mateo Retegui (0.727) · Erling Haaland (0.711) · Valentín Castellanos (0.706) |
| Pedri | Rodrigo De Paul (0.938) · Dani Ceballos (0.910) · Luka Modrić (0.907) · Frenkie de Jong (0.900) · Isco (0.858) · Arda Güler (0.839) · Thiago Almada (0.830) · Iñigo Ruiz de Galarreta (0.817) · Fabián Ruiz Peña (0.810) · Joshua Kimmich (0.809) | Iñigo Ruiz de Galarreta (0.848) · Fabián Ruiz Peña (0.780) · Joshua Kimmich (0.736) · Nicolò Barella (0.716) · Vitinha (0.712) |
| Rodri | Insufficient data | Insufficient data |
| Declan Rice | Dominik Szoboszlai (0.906) · İlkay Gündoğan (0.853) · Jacob Ramsey (0.833) · Youri Tielemans (0.832) · Rémy Cabella (0.820) · Fermin López (0.813) · Sávio (0.812) · Lucas Da Cunha (0.796) · Adrian Bernabe (0.795) · Michael Olise (0.778) | Dominik Szoboszlai (0.888) · Youri Tielemans (0.823) · Alexis Mac Allister (0.823) · Rémy Cabella (0.806) · İlkay Gündoğan (0.799) · Fermin López (0.793) · Thiago Almada (0.786) · Osame Sahraoui (0.785) · Maghnes Akliouche (0.783) · Matìas Soulé (0.778) |
| Federico Valverde | Aurélien Tchouaméni (0.933) · Pablo Barrios (0.909) · José Campaña (0.872) · Pathé Ciss (0.865) · Ryan Gravenberch (0.840) · Enzo Barrenechea (0.839) · Pierre Ekwah Elimby (0.823) · Daniel Parejo (0.818) · Leon Goretzka (0.817) · Leandro Paredes (0.815) | Aurélien Tchouaméni (0.825) · Koke (0.790) · Lucien Agoume (0.778) · Leandro Paredes (0.776) · Marc Casado (0.773) · Marc Roca (0.763) · Ryan Gravenberch (0.758) · Leon Goretzka (0.754) · Pablo Barrios (0.746) · Kevin Kampl (0.743) |
| Joshua Kimmich | Angelo Stiller (0.895) · Granit Xhaka (0.893) · Aleix García (0.875) · Luka Modrić (0.833) · Dani Ceballos (0.829) · Pedri (0.809) · Fabián Ruiz Peña (0.788) · Hakan Çalhanoğlu (0.788) · Leon Goretzka (0.781) · Frenkie de Jong (0.778) | Granit Xhaka (0.870) · Angelo Stiller (0.862) · Aleix García (0.812) · Fabián Ruiz Peña (0.786) · Hakan Çalhanoğlu (0.773) · Luka Modrić (0.750) · Pedri (0.743) · Dani Ceballos (0.726) · João Neves (0.723) · Thiago Almada (0.721) |
| Pau Cubarsí | David López (0.897) · Marcos Alonso (0.897) · Iñigo Martínez (0.885) · Arnau Martinez (0.866) · Antonio Rüdiger (0.861) · Rúben Dias (0.857) · Lewis Dunk (0.857) · Logan Costa (0.842) · Marquinhos (0.835) · Ladislav Krejčí (0.828) | Logan Costa (0.833) · Antonio Rüdiger (0.831) · David López (0.830) · Benjamin Pavard (0.814) · Lewis Dunk (0.814) · Marquinhos (0.790) · Igor (0.784) · Gabriel Magalhães (0.782) · Rúben Dias (0.780) · Marcos Alonso (0.779) |
| Cubarsí Bundesliga | Piero Hincapié (0.710) · Lutsharel Geertruida (0.708) · Castello Lukeba (0.672) · Anthony Rouault (0.601) · Joe Scally (0.597) · David Nemeth (0.574) · Nnamdi Collins (0.568) · Arthur Theate (0.551) · El Chadaille Bitshiabu (0.493) · Konstantinos Koulierakis (0.381) | Piero Hincapié (0.663) · Lutsharel Geertruida (0.649) · Anthony Rouault (0.571) · Arthur Theate (0.545) · Konstantinos Koulierakis (0.477) |
| Virgil van Dijk | Alexsandro Ribeiro (0.845) · Jonathan Tah (0.835) · Trevoh Chalobah (0.835) · Aurélien Tchouaméni (0.829) · Ladislav Krejčí (0.827) · Harry Maguire (0.823) · Yann Aurel Bisseck (0.823) · Lilian Brassier (0.814) · Jan Paul van Hecke (0.813) · Jan Bednarek (0.805) | Trevoh Chalobah (0.851) · Ibrahima Konaté (0.835) · Aurélien Tchouaméni (0.814) · Jonathan Tah (0.809) · Alexsandro Ribeiro (0.800) · Max Kilman (0.798) · Harry Maguire (0.795) · Ladislav Krejčí (0.785) · Amir Rrahmani (0.778) · Konstantinos Mavropanos (0.771) |
| William Saliba | Calvin Bassey (0.905) · Levi Colwill (0.897) · Gabriel Magalhães (0.893) · Ibrahima Konaté (0.890) · Ezri Konsa (0.882) · Igor (0.868) · Federico Gatti (0.860) · Niklas Süle (0.860) · Malick Thiaw (0.856) · Derek Cornelius (0.843) | Levi Colwill (0.897) · Malick Thiaw (0.816) · Trevoh Chalobah (0.814) · Gabriel Magalhães (0.811) · Ezri Konsa (0.793) · Lewis Dunk (0.789) · Igor (0.783) · Ibrahima Konaté (0.781) · Calvin Bassey (0.781) · Derek Cornelius (0.772) |
| Joško Gvardiol | Lisandro Martínez (0.940) · Jan Paul van Hecke (0.922) · Kieran Trippier (0.891) · Rúben Dias (0.885) · Lewis Dunk (0.877) · Sead Kolašinac (0.875) · Marcos Alonso (0.852) · Manuel Akanji (0.849) · Kim Min-jae (0.842) · Anthony Jung (0.818) | Jan Paul van Hecke (0.870) · Kieran Trippier (0.856) · Manuel Akanji (0.844) · Lisandro Martínez (0.825) · Rúben Dias (0.814) · Marcos Alonso (0.814) · Sead Kolašinac (0.813) · Ben White (0.810) · Leny Yoro (0.789) · Arnau Martinez (0.779) |
| Alphonso Davies | Konrad Laimer (0.927) · Antonio Nusa (0.825) · Leonardo Spinazzola (0.825) · Omar Traoré (0.795) · Hugo Álvarez (0.788) · Dilane Bakwa (0.787) · Achraf Hakimi (0.785) · Ansgar Knauff (0.782) · Samuel Lino (0.779) · Andrei Ratiu (0.777) | Konrad Laimer (0.869) · Kyle Walker-Peters (0.770) · Andrea Cambiaso (0.753) · Stephan El Shaarawy (0.751) · Gabriel Gudmundsson (0.743) · Samuel Lino (0.727) · Leonardo Spinazzola (0.724) · Djed Spence (0.721) · Lorenz Assignon (0.719) · Andrei Ratiu (0.717) |
| Trent Alexander-Arnold | Pedro Porro (0.836) · Maximilian Mittelstädt (0.823) · Pervis Estupiñán (0.817) · Przemysław Frankowski (0.812) · Achraf Hakimi (0.785) · Malo Gusto (0.779) · Daley Blind (0.767) · Ruben Aguilar (0.761) · Andrew Robertson (0.756) · Ashley Young (0.733) | Pedro Porro (0.831) · Przemysław Frankowski (0.762) · Ruben Aguilar (0.736) · Maximilian Mittelstädt (0.695) |
| Achraf Hakimi | Thomas Meunier (0.893) · Ruben Aguilar (0.874) · Nuno Mendes (0.861) · Caio Henrique Oliveira Silva (0.835) · Przemysław Frankowski (0.835) · Konrad Laimer (0.809) · Gabriel Gudmundsson (0.809) · Lorenz Assignon (0.788) · Trent Alexander-Arnold (0.785) · Alphonso Davies (0.785) | Ruben Aguilar (0.863) · Nuno Mendes (0.851) · Przemysław Frankowski (0.792) · Konrad Laimer (0.730) · Matheus Nunes (0.719) |
| David Raya | Nick Pope (0.938) · Robert Sánchez (0.926) · Arijanet Muric (0.860) · Julen Agirrezabala (0.845) · Guglielmo Vicario (0.814) · Emiliano Martínez (0.808) · Jean Butez (0.797) · Martin Dúbravka (0.771) · José Sá (0.767) · Augusto Batalla (0.741) | Nick Pope (0.893) · Robert Sánchez (0.886) · Arijanet Muric (0.854) · Guglielmo Vicario (0.841) · Emiliano Martínez (0.831) · Julen Agirrezabala (0.812) · Jean Butez (0.756) · Zion Suzuki (0.735) · Robin Zentner (0.729) · Federico Ravaglia (0.689) |
| Alisson | Kepa Arrizabalaga (0.919) · Jordan Pickford (0.888) · Gregor Kobel (0.836) · Ederson (0.812) · Rui Silva (0.797) · Dean Henderson (0.768) · Lukáš Hrádecký (0.745) · Alex Meret (0.737) · Alphonse Areola (0.735) · Donovan Léon (0.730) | Kepa Arrizabalaga (0.873) · Jordan Pickford (0.856) · Gregor Kobel (0.831) · Rui Silva (0.788) · Łukasz Fabiański (0.774) · Ederson (0.759) · Finn Dahmen (0.719) · Dean Henderson (0.716) · Donovan Léon (0.706) · Péter Gulácsi (0.703) |




## Adaptive retrieval and coverage audit

This change retains the grouped feature templates, normalization, weighted style, group agreement and contextual ranking formulas. Earlier sections record prior versions and remain useful for comparison.

### Cucurella's zero results

The original search resolved Marc Cucurella's Chelsea stint to a broad defender fallback and exited before loading or scoring the compatible candidate pool. He played 2,988 minutes. He had 0.090 box crosses, 1.054 progressive carries and 0.120 successful take-ons per 90, so the previous full-back evidence routes did not pass. His 36% aerial success also fell below the 45% centre-back rule. His reference metrics were populated. The 900-minute minimum, coverage requirements and similarity caps therefore did not cause the original zero, and the reproduced search had no age, budget or club filters.

| Stage | Prior search | Revised search |
| --- | ---: | ---: |
| Active 2024–25 profiles across the five leagues | 2,854 | 2,854 |
| Other profiles meeting 900 minutes | 1,569 | 1,569 |
| Reference role gate | Stopped at broad fallback | Inferred full-back |
| Other role-compatible profiles | Skipped | 245 |
| Candidates with all retained features | Skipped | 245 |
| Players passing strict similarity thresholds, after identity deduplication | Skipped | 103 |
| Players within either standard or exploratory limits, after identity deduplication | Skipped | 125 |
| Top ten returned | 0 | 10 standard matches |

The full-back scaler fit on 246 profiles including the reference. The revised Balanced top ten is Emerson Palmieri, Kristoffer Ajer, Joël Veltman, Youssouf Sabaly, Kyle Walker, Lutsharel Geertruida, Francesco Acerbi, Zeki Çelik, Diogo Dalot and Malo Gusto. These are still statistical leads. For example, Acerbi meets the existing delivery and progression rule through his recorded crosses and passes. His inferred eligibility illustrates the limits of aggregate data for tactical assignments.

### Role overlap and a bounded second pass

Verified role evidence is evaluated before a recorded broad-group conflict, with goalkeeper separation enforced first. Verified primary and secondary or historical evidence can enter the same requested lens. This snapshot verifies only the goalkeeper group in detail. Outfield retrieval continues through independent statistical role evidence and distinguishes it from verified positional experience. Undated player metadata is excluded.

Additional inference paths supplement the existing rules. The full-back path requires a recorded defender group, at least 1.2 tackles won, 0.75 interceptions, 3 progressive passes and 1.5 box touches per 90, and observed aerial success below 45%. The defensive-midfield path requires a recorded midfield group, at least 4.5 recoveries, 0.75 tackles won, 0.75 interceptions and 4 progressive passes per 90, plus 80% pass completion. The central-forward path requires a recorded forward group, at least 0.20 npxG, 2.5 shots and 5 box touches per 90. Each path uses multiple measured responsibilities. These screening rules use the same minimum evidence minutes as the preceding rules. They are heuristic and lack independent historical position labels for validation.

Evidence can come from a recorded secondary group. The supported automatic lens remains preferred when an additional lens for the same group is found. Gvardiol qualifies for centre-back, while his 2.524 carrying gap against Cubarsí remains outside even the exploratory 2.5 gap limit in the pooled comparison. Kimmich supports central, creative and defensive midfield in this snapshot. His full-back experience remains unverified and there is no recorded secondary defender group. Rice supports central and defensive midfield, and Bowen supports wide and central attack. Valverde's recorded midfield and defender groups both remain available to the evidence service. His current profile supports central and defensive midfield.

Use standard matches first. If fewer than the requested maximum are available, append exploratory candidates who still have supported role evidence, positive weighted cosine, a maximum group gap of 2.5 and a weighted mean gap of at most 1.5 standard deviations. The previous standard caps remain 2.0 and 1.25. Ranking within each tier uses the existing formula and identity deduplication. Neither tier changes user filters, exposure requirements or missing observations. The UI labels exploratory matches and gives separate empty-result messages for recruitment constraints, missing evidence and excessive statistical differences.

### Exhaustive profile coverage

The audit evaluated every active profile with all five leagues, default 900 minutes, Balanced mode, no age, valuation or club limits and a maximum of ten recommendations. It applies the same evidence, feature and ranking functions used by the API. The file records one row per reference, including candidates available for the inferred or fallback lens, complete candidates, strict and final counts, exploratory use and zero reason. A fallback lens count is diagnostic because searches exit before scoring that pool. The baseline was captured before modifying the resolver and ranker.

| Outcome, out of 2,854 profiles | Before | After |
| --- | ---: | ---: |
| At least one | 1,299 (45.52%) | 1,307 (45.80%) |
| At least five | 1,287 (45.09%) | 1,304 (45.69%) |
| Ten | 1,270 (44.50%) | 1,300 (45.55%) |
| Returned exploratory candidates | 0 | 30 |
| Zero | 1,555 | 1,547 |
| Below the requested minutes | 1,284 | 1,284 |
| Insufficient reference role evidence | 265 | 262 |
| Complete comparison fails the agreement gate | 6 | 1 |

All 1,299 formerly successful profiles still return results. Eight newly return results. Three gained a supported lens, and five were recovered from the agreement threshold category. The remaining statistics-based zero was Jérémy Doku's profile. Among profiles meeting 900 minutes, coverage rose from 1,299 of 1,570 to 1,307 of 1,570. The separately requested 450-minute audit returned matches for 292 of the 412 references with 450–899 minutes. Of the other 120, 117 lacked adequate role evidence and three failed the agreement gate. The 872 profiles below 450 minutes were outside that run's explicit limit. Lowering the retrieval minute requirement further does not waive the 450-minute outfield inference floor.

| Group | Profiles | With results before | With results after |
| --- | ---: | ---: | ---: |
| Bundesliga | 492 | 217 | 217 |
| La Liga | 601 | 274 | 276 |
| Ligue 1 | 553 | 258 | 261 |
| Premier League | 574 | 283 | 284 |
| Serie A | 634 | 267 | 269 |
| Defender | 1,022 | 541 | 544 |
| Forward | 720 | 268 | 271 |
| Goalkeeper | 212 | 119 | 120 |
| Midfielder | 900 | 371 | 372 |

Run `python -m scripts.audit_similarity_coverage .phase2/coverage-after.csv --adaptive` with the existing local database environment. Add `--minimum 450` and use a separate output path to repeat the lower-minutes investigation. The audit only reads the database. Outputs contain local player data and belong in the ignored workspace folder.

All three ranking modes were exercised through the real API for Cucurella, Gvardiol, Kimmich, Rice, Bowen, Valverde, Cubarsí and Vinicius Júnior. The Cubarsí Bundesliga search returned five standard and three exploratory profiles with Davies excluded. De Ketelaere remained below number one in all three Vinicius runs. A Bundesliga-only, age-18 and €1 maximum search correctly returned zero with constraint-specific filter hints. The backend suite passed 48 tests, the frontend build passed, and Chrome verified comparison, filter persistence, sidebar, Back, reload and Clear All.
