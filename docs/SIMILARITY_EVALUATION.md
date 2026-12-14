# ScoutIQ similarity evaluation

> Historical investigation. Reproduce the retired experimental commands from Git tag scoutiq-pre-lineup-integration. The live application is documented in [SIMILARITY_ENGINE.md](SIMILARITY_ENGINE.md).


## Decision and safety

V1 remains the only application engine. The offline V2 module has no HTTP route or production import. Both application phases after similarity remain paused. This workspace has no Git repository or history. Git status and log both failed with “not a git repository,” so tracked and untracked status could not be established. Before edits, the source, tests, docs and startup configuration were copied to the private `.phase2/similarity-checkpoint` directory. The manifest SHA-256 is `803526334FDFFF54E58A30395626912F67A604F24285EA61349655C4B3CFACCF`. Database data, dependency trees, ignored data and credential files were excluded. To recover a file if later needed, compare it with the same relative path in the checkpoint, verify its SHA-256 against `sha256.txt` and selectively restore that file after preserving any newer edits. No rollback is needed to continue serving V1.

The read-only evaluation used one PostgreSQL repeatable-read transaction per run, database `scoutiq_real`, Alembic revision `0002`, the pinned local 2024–25 FBref release, 5,306 external identity rows across providers and 54,825 valuation rows. The sorted performance, provider, season and identity snapshot digest was `dac805d7a3627e84fb1df88b385cf51d124e704893329c6f21e9538db6381d19`. The fingerprint covers the ranking inputs and linked internal identity. It does not hash the valuation table contents because the exhaustive baseline has no budget filter. Hard-filter spot checks separately use the live dated valuation query. No database changes or external transfers were made.

## Pipeline and systemic findings

- **Source to PostgreSQL.** A read-only reconciliation reused the importer’s canonical club aliases and source stint IDs. It joined all 2,854 source stints to their active database profiles and verified equality of the complete stored metric-observation sets, minutes and broad positions. This verifies the database copy against the selected snapshot. It does not independently establish correctness of all source statistics or all Transfermarkt links.
- **Exposure and representation.** The metric registry uses totals × 90 / minutes for rates, percentage inputs as percentages, and numerator × 100 / denominator for reconstructed ratios. Missing values remain absent. The retrieved axes apply denominators of 100 pass attempts, 20 take-on attempts, 30 cross opportunities and 30 launched pass attempts. The aerial win percentage has no stored exposure denominator. Passes, chance creation and touches can reflect team usage and possession. Closely related axes share group influence but may still correlate across groups. The production search applies a common feature mask, requires 80% populated and varying axes plus at least one axis per group, fits the eligible complete cases and excludes candidates missing a retained value.
- **Role evidence.** The source records broad primary and sometimes secondary groups. Of 2,854 profiles, 823 record a second broad group, 212 record goalkeeper and 2,588 have an existing link to undated detailed Transfermarkt metadata. Verified historical detailed outfield primary and secondary assignments and positional minutes are unavailable. Appearances have date, club and minutes without player position. Games list team formations without player assignments, and the local export has no lineup file. Neither overlap nor inversion, starting lane, set-piece context, target play, screening or off-ball duties can be certified from these exports. Carrying, delivery, pass progression, duels, chance creation, shooting, keeper distribution and sweeping can be compared as aggregate observations.
- **Primary failure.** An individual rule can assign a detailed statistical lens based on counts shared across tactical positions. In V1, a defender with at least 0.20 crosses into the box per 90 and enough progression can acquire an inferred full-back lens regardless of aerial and clearance signals or the nature of their chance creation. The grouped similarity gates then compare execution patterns, including low action rates, rather than reconsidering the meaning of that role inference. The expanded defensive full-back path fixed absent reference evidence for Cucurella and exposed this existing gap in candidate evidence. Exploratory gap relaxation is downstream and did not cause Acerbi’s inclusion.
- **Query and UI.** The active query uses the latest matching import version per player, club, season and provider. Selection and valuation constraints are applied before ranking and stable identity deduplication. The frontend persists submitted search parameters and uses a TanStack Query key containing those parameters. Browser return restores results for that key. Infinite freshness within the tab means the same key could retain prior results if data changed externally, but the observed failure was repeated with fresh HTTP calls. The default list uses server order. Sorting by cosine deliberately reorders that list by unweighted cosine, which can expose different names near the top without any server ranking change.

## V1 scoring and targeted V2

For retained standardized axes, V1 assigns group salience `1 + min(0.5, mean(abs(z_reference)) / 4)` and divides that weight among its axes. Weighted cosine is computed on vectors scaled by square roots of axis weights. Style is `(1 + weighted cosine) / 2`. For each group the RMS standardized gap g gives agreement `1 / (1 + g)`; the overall agreement is the weighted geometric mean of those values. Pure ranks by style. Balanced uses `0.70 × style + 0.20 × agreement + 0.10 × same_league`. Prioritize Same League uses `0.55 × style + 0.15 × agreement + 0.30 × same_league`. The final term is a preference, with no calibration of league strength. The positive cosine and group caps apply before context. The standard maximum and weighted mean gap caps are 2.0 and 1.25 SD. Exploratory caps are 2.5 and 1.5 SD. Standard matches precede exploratory matches.

V2 tests a narrow candidate abstention for an inferred full-back role when observed clearances ≥2.5/90, aerial wins ≥45%, and carries <3.2/90 also support a central-defending reading. Require independent corroboration through xAG ≥0.15/90 or both progressive carries ≥1.5/90 and successful take-ons ≥0.8/90. These constants reuse scale anchors from existing statistical role rules. They are exploratory and lack independently verified historical labels. Verified evidence bypasses the experimental abstention and goalkeeper separation is preserved. Other roles, overlapping lenses, score components, the reference role resolver, frozen V1 scaler cohort and hard constraints remain unchanged. Freezing the cohort isolates candidate eligibility from normalization changes. A candidate who is deferred for full-back retains their other supported lenses. The experiment also keeps V1 reference selection to measure availability with precisely the same requests. This asymmetry would need review before product adoption.

Prior alternatives include standard and weighted cosine, Euclidean and weighted Euclidean, RobustScaler, pooled and domestic percentile scaling, group-only agreement and the directional/group hybrid. The separate 40-player league-by-role evaluation covers each of the eight lenses in each league with an identity-level holdout selection. It measures score and neighbor sensitivity and provides no relevance labels. The unchanged grouped methodology and its benchmarking are in [SIMILARITY_ENGINE.md](SIMILARITY_ENGINE.md#universal-grouped-similarity). Changing distance would not fix the evidence ambiguity established here.

## Reproduction

From the project root with the existing real database environment set locally:

```powershell
.venv/Scripts/python.exe -m scripts.similarity_experiment .phase2/similarity-v1.jsonl.gz
.venv/Scripts/python.exe -m scripts.similarity_experiment .phase2/similarity-v2.jsonl.gz --version v2
.venv/Scripts/python.exe -m scripts.compare_similarity_experiment .phase2/similarity-v1.jsonl.gz .phase2/similarity-v2.jsonl.gz .phase2/similarity-comparison.json
```

The baseline and experiment enumerate all active profiles and each mode with all available leagues, no hard filters, 900 minutes and top 10. They call the active numerical and role functions directly without HTTP serialization or concurrent load. JSONL includes profile evidence, candidate stage counts, score components, axes and candidate vectors, weighting and per-axis cosine contributions, group gaps via agreement, fallback, reason and timings. Zero-result profiles retain an explicit reason. Private machine-readable files belong under the ignored `.phase2` directory.

## Full-snapshot results

Each version attempted 8,562 searches across 2,854 profiles and three ranking modes. The availability counts below apply to each mode.

| Outcome | V1 | V2 |
| --- | ---: | ---: |
| At least one result | 1,307 | 1,307 |
| At least five results | 1,304 | 1,304 |
| Full top ten | 1,300 | 1,299 |
| Results returned per mode | 13,042 | 13,035 |
| Zero results | 1,547 | 1,547 |
| Reference under 900 minutes | 1,284 | 1,284 |
| Missing reference role evidence | 262 | 262 |
| No defensible match | 1 | 1 |

Coverage below uses all active profiles per group. Position means the broad source label. Role means the automatic lens, including fallback labels.

| Group | Profiles | V1 with results | V2 with results | V1 total list entries | V2 total list entries |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bundesliga | 492 | 217 | 217 | 2170 | 2165 |
| La Liga | 601 | 276 | 276 | 2750 | 2750 |
| Ligue 1 | 553 | 261 | 261 | 2600 | 2598 |
| Premier League | 574 | 284 | 284 | 2840 | 2840 |
| Serie A | 634 | 269 | 269 | 2682 | 2682 |
| broad_fallback | 1194 | 0 | 0 | 0 | 0 |
| cam | 43 | 39 | 39 | 390 | 390 |
| cb | 745 | 319 | 319 | 3188 | 3188 |
| cdm | 202 | 171 | 171 | 1710 | 1710 |
| cm | 595 | 115 | 115 | 1150 | 1150 |
| defender | 1022 | 544 | 544 | 5431 | 5424 |
| fb | 290 | 236 | 236 | 2353 | 2346 |
| forward | 720 | 271 | 271 | 2701 | 2701 |
| gk | 212 | 120 | 120 | 1190 | 1190 |
| goalkeeper | 212 | 120 | 120 | 1190 | 1190 |
| inferred | 1448 | 1187 | 1187 | 11852 | 11845 |
| midfielder | 900 | 372 | 372 | 3720 | 3720 |
| st | 533 | 119 | 119 | 1187 | 1187 |
| verified | 212 | 120 | 120 | 1190 | 1190 |
| wing | 234 | 188 | 188 | 1874 | 1874 |

| Mode | Changed lists | Large-group-gap flags V1 → V2 | Cross-league results V1 → V2 | Mean style V1 → V2 | Mean group agreement V1 → V2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| pure | 173 | 1,332 → 1,379 | 10,191 → 10,162 | 0.8880 → 0.8853 | 0.6345 → 0.6326 |
| balanced | 186 | 1,741 → 1,778 | 5,323 → 5,441 | 0.8641 → 0.8620 | 0.6279 → 0.6264 |
| same_league | 196 | 3,090 → 3,173 | 1,114 → 1,188 | 0.7984 → 0.7942 | 0.5913 → 0.5897 |

A large-gap flag means at least one agreement below 0.4 (an RMS gap above 1.5 SD). It is a descriptive diagnostic, not a tactical error label. Either version can produce a match near the edge of an allowed band. The audit detected zero goalkeeper mixtures, role conflicts by the declared eligibility rules, repeated internal players, invalid scores, ordering errors or unexplained empty responses. No verified detected conflicts implies nothing about unknown historical assignments. Exploratory entries decreased from 140 to 136 per mode.

V2 changes only full-back candidate eligibility. Two searches lost list entries in every mode.

| Reference | V1 count | V2 count | Missing names in Balanced |
| --- | ---: | ---: | --- |
| Lukas Kübler | 10 | 5 | Frederic Guilbert, Clinton Mata, Hans Hateboer, Anton Stach, Ramy Bensebaini, Mika Mármol, Léo Pétrot, Kenny Tete |
| Paul Joly | 9 | 7 | Nahuel Tenaglia, Kenny Tete |

Live V1 HTTP benchmark across 75 sequential diagnostic requests was 383.0 ms median and 554.6 ms approximate p95. Offline Balanced kernel median/p95 was 20.6/39.3 ms in V1 and 19.1/35.1 ms in V2 with candidate preprocessing, SQL and HTTP excluded. No V2 API was created; modest timing differences across sequential runs do not establish an application speedup.

## Cucurella feature and score trace

All selected top-five profiles and Acerbi carry inferred full-back evidence from season statistics. There is no verified match position or alternate historical position in the snapshot. All entries below are standard matches. The grouped features are ordered as tackles won, interceptions, box crosses, xAG, progressive carries, successful take-ons, progressive passes and pass completion. The first seven numbers are per 90. Completion is a percentage.

Raw Cucurella [1.355, 0.843, 0.090, 0.063, 1.054, 0.120, 3.554, 87.683]. Standardized [0.352, -0.236, -1.747, -0.754, -1.233, -1.249, -0.254, 1.623]. Axis weights [0.537, 0.537, 0.656, 0.656, 0.655, 0.655, 0.617, 0.617].

| Candidate | Raw axes | Standardized axes | Weighted cosine contributions | Style / agreement / league / Balanced |
| --- | --- | --- | --- | --- |
| Emerson Palmieri | 1.320, 0.894, 0.213, 0.064, 2.002, 0.426, 2.811, 79.944 | 0.270, -0.099, -1.233, -0.744, -0.176, -0.606, -0.812, 0.333 | 0.014, 0.003, 0.389, 0.101, 0.039, 0.137, 0.035, 0.092 | 0.905, 0.640, 1.000, 0.862 |
| Kristoffer Ajer | 1.127, 0.751, 0.250, 0.075, 1.690, 0.438, 3.505, 78.261 | -0.187, -0.484, -1.076, -0.576, -0.524, -0.581, -0.291, 0.052 | -0.011, 0.020, 0.396, 0.091, 0.136, 0.153, 0.015, 0.017 | 0.908, 0.601, 1.000, 0.856 |
| Joël Veltman | 1.538, 1.008, 0.265, 0.027, 1.697, 0.212, 4.508, 80.194 | 0.782, 0.206, -1.014, -1.305, -0.516, -1.056, 0.462, 0.375 | 0.033, -0.006, 0.259, 0.144, 0.093, 0.193, -0.016, 0.084 | 0.892, 0.607, 1.000, 0.846 |
| Youssouf Sabaly | 1.423, 0.740, 0.285, 0.046, 1.423, 0.455, 3.529, 86.720 | 0.512, -0.514, -0.932, -1.020, -0.822, -0.544, -0.273, 1.462 | 0.021, 0.014, 0.229, 0.108, 0.142, 0.095, 0.009, 0.314 | 0.966, 0.727, 0.000, 0.822 |
| Kyle Walker | 0.928, 0.278, 0.371, 0.037, 1.113, 0.278, 5.938, 87.651 | -0.655, -1.755, -0.569, -1.146, -1.167, -0.917, 1.537, 1.618 | -0.018, 0.033, 0.096, 0.084, 0.139, 0.111, -0.036, 0.239 | 0.824, 0.543, 1.000, 0.785 |
| Francesco Acerbi | 1.000, 1.368, 0.263, 0.032, 1.000, 0.158, 3.263, 92.521 | -0.485, 1.176, -1.022, -1.229, -1.294, -1.170, -0.473, 2.429 | -0.013, -0.021, 0.164, 0.085, 0.146, 0.134, 0.010, 0.340 | 0.923, 0.651, 0.000, 0.776 |

Acerbi ranks third in Pure and seventh in Balanced for the pooled V1 reproduction. The user did not provide the original filters or mode. Similar low take-on and carry activity aligns strongly in the full-back space. Acerbi has 4.26 clearances/90 and 67% aerial wins with 1.00 carry/90. His 0.263 crosses into the box and 3.263 progressive passes per 90 pass the original wide rule, whereas 0.032 xAG and 0.158 take-ons per 90 give weak independent corroboration. V2 defers his full-back eligibility. V2 preserves Cucurella’s inferred defensive full-back evidence. The pre-adaptive zero search exited before normalization due to no established role: the then-existing crossing and carrying tests missed his profile and aerial success was below the central threshold. Prior logs preserve that reproduction.

## Diagnostic results

Every row below uses the same five-league default and shows Balanced top five. All three modes with individual raw and standardized observations, role provenance and scores are in the machine-readable files. Cubarsí’s separate Bundesliga under-25 live V1 result retained Hincapié first with Davies excluded; V2 cannot change the centre-back lens. The Real Madrid Vinicius profile did not rank De Ketelaere first under any tested V1 mode; V2 cannot change winger ranking. The original Vinicius search filters were unavailable. For the Gvardiol example, V2 preserves the centre-back gate and comparison gap independently of any current full-back metadata.

| Reference | V1 top five | V2 top five |
| --- | --- | --- |
| Marc Cucurella (Chelsea FC) | Emerson Palmieri (0.862), Kristoffer Ajer (0.856), Joël Veltman (0.846), Youssouf Sabaly (0.822), Kyle Walker (0.785) | Youssouf Sabaly (0.822), Kyle Walker (0.785), Diogo Dalot (0.770), Malo Gusto (0.763), Philipp Treu (0.762) |
| Francesco Acerbi (Inter Milan) | Sebastian Walukiewicz (0.842), Adam Marušić (0.828), Nicolò Savona (0.808), Clinton Mata (0.803), Álex Valle (0.800) | Sebastian Walukiewicz (0.842), Adam Marušić (0.828), Nicolò Savona (0.808), Álex Valle (0.800), Gerard Martín (0.775) |
| Pau Cubarsí (FC Barcelona) | Logan Costa (0.833), Antonio Rüdiger (0.831), David López (0.830), Benjamin Pavard (0.814), Lewis Dunk (0.814) | Logan Costa (0.833), Antonio Rüdiger (0.831), David López (0.830), Benjamin Pavard (0.814), Lewis Dunk (0.814) |
| Alphonso Davies (Bayern Munich) | Konrad Laimer (0.869), Kyle Walker-Peters (0.769), Andrea Cambiaso (0.753), Stephan El Shaarawy (0.751), Gabriel Gudmundsson (0.743) | Konrad Laimer (0.869), Kyle Walker-Peters (0.769), Andrea Cambiaso (0.753), Stephan El Shaarawy (0.751), Gabriel Gudmundsson (0.743) |
| Joško Gvardiol (Manchester City) | Jan Paul van Hecke (0.870), Kieran Trippier (0.856), Manuel Akanji (0.844), Lisandro Martínez (0.825), Rúben Dias (0.814) | Jan Paul van Hecke (0.870), Kieran Trippier (0.856), Manuel Akanji (0.844), Lisandro Martínez (0.825), Rúben Dias (0.814) |
| Trent Alexander-Arnold (Liverpool FC) | Pedro Porro (0.831), Przemysław Frankowski (0.762), Ruben Aguilar (0.738), Maximilian Mittelstädt (0.696), Andrew Robertson (0.733) | Pedro Porro (0.831), Przemysław Frankowski (0.762), Ruben Aguilar (0.738), Maximilian Mittelstädt (0.696), Andrew Robertson (0.733) |
| Achraf Hakimi (Paris Saint-Germain) | Ruben Aguilar (0.863), Nuno Mendes (0.851), Przemysław Frankowski (0.792), Konrad Laimer (0.730), Matheus Nunes (0.718) | Ruben Aguilar (0.863), Nuno Mendes (0.851), Przemysław Frankowski (0.792), Konrad Laimer (0.730), Matheus Nunes (0.718) |
| Virgil van Dijk (Liverpool FC) | Trevoh Chalobah (0.851), Ibrahima Konaté (0.835), Aurélien Tchouaméni (0.814), Jonathan Tah (0.809), Alexsandro Ribeiro (0.800) | Trevoh Chalobah (0.851), Ibrahima Konaté (0.835), Aurélien Tchouaméni (0.814), Jonathan Tah (0.809), Alexsandro Ribeiro (0.800) |
| William Saliba (Arsenal FC) | Levi Colwill (0.897), Malick Thiaw (0.816), Trevoh Chalobah (0.814), Gabriel Magalhães (0.811), Ezri Konsa (0.793) | Levi Colwill (0.897), Malick Thiaw (0.816), Trevoh Chalobah (0.814), Gabriel Magalhães (0.811), Ezri Konsa (0.793) |
| Vinicius Júnior (Real Madrid) | Lamine Yamal (0.843), Nicolas Pépé (0.812), Sávio (0.812), Kylian Mbappé (0.804), Alfon (0.797) | Lamine Yamal (0.843), Nicolas Pépé (0.812), Sávio (0.812), Kylian Mbappé (0.804), Alfon (0.797) |
| Charles De Ketelaere (Atalanta BC) | Rafael Leão (0.895), Ademola Lookman (0.837), Maghnes Akliouche (0.792), Samuel Chukwueze (0.785), Francisco Conceição (0.781) | Rafael Leão (0.895), Ademola Lookman (0.837), Maghnes Akliouche (0.792), Samuel Chukwueze (0.785), Francisco Conceição (0.781) |
| Mohamed Salah (Liverpool FC) | Bukayo Saka (0.872), Sávio (0.847), Luis Díaz (0.828), Harvey Barnes (0.799), Noni Madueke (0.792) | Bukayo Saka (0.872), Sávio (0.847), Luis Díaz (0.828), Harvey Barnes (0.799), Noni Madueke (0.792) |
| Bukayo Saka (Arsenal FC) | Sávio (0.883), Mohamed Salah (0.873), Amad Diallo (0.846), Désiré Doué (0.801), Son Heung-min (0.798) | Sávio (0.883), Mohamed Salah (0.873), Amad Diallo (0.846), Désiré Doué (0.801), Son Heung-min (0.798) |
| Rafael Leão (AC Milan) | Charles De Ketelaere (0.892), Samuel Chukwueze (0.889), Ademola Lookman (0.838), Khvicha Kvaratskhelia (0.812), Francisco Conceição (0.810) | Charles De Ketelaere (0.892), Samuel Chukwueze (0.889), Ademola Lookman (0.838), Khvicha Kvaratskhelia (0.812), Francisco Conceição (0.810) |
| Rodri (Manchester City) | No result | No result |
| Declan Rice (Arsenal FC) | Dominik Szoboszlai (0.888), Youri Tielemans (0.823), Alexis Mac Allister (0.823), Rémy Cabella (0.806), İlkay Gündoğan (0.799) | Dominik Szoboszlai (0.888), Youri Tielemans (0.823), Alexis Mac Allister (0.823), Rémy Cabella (0.806), İlkay Gündoğan (0.799) |
| Pedri (FC Barcelona) | Iñigo Ruiz de Galarreta (0.848), Fabián Ruiz Peña (0.780), Joshua Kimmich (0.736), Nicolò Barella (0.716), Vitinha (0.712) | Iñigo Ruiz de Galarreta (0.848), Fabián Ruiz Peña (0.780), Joshua Kimmich (0.736), Nicolò Barella (0.716), Vitinha (0.712) |
| Federico Valverde (Real Madrid) | Aurélien Tchouaméni (0.831), Luka Modrić (0.793), Koke (0.776), Leandro Paredes (0.774), Marc Casado (0.767) | Aurélien Tchouaméni (0.831), Luka Modrić (0.793), Koke (0.776), Leandro Paredes (0.774), Marc Casado (0.767) |
| Joshua Kimmich (Bayern Munich) | Granit Xhaka (0.870), Angelo Stiller (0.862), Aleix García (0.812), Fabián Ruiz Peña (0.786), Hakan Çalhanoğlu (0.773) | Granit Xhaka (0.870), Angelo Stiller (0.862), Aleix García (0.812), Fabián Ruiz Peña (0.786), Hakan Çalhanoğlu (0.773) |
| Florian Wirtz (Bayer 04 Leverkusen) | Jamal Musiala (0.825), Osame Sahraoui (0.774), Xavi Simons (0.741), Désiré Doué (0.719), Matheus Cunha (0.713) | Jamal Musiala (0.825), Osame Sahraoui (0.774), Xavi Simons (0.741), Désiré Doué (0.719), Matheus Cunha (0.713) |
| Bruno Fernandes (Manchester United) | Martin Ødegaard (0.845), Kevin De Bruyne (0.751), Pedri (0.748), James Maddison (0.743), Joshua Kimmich (0.731) | Martin Ødegaard (0.845), Kevin De Bruyne (0.751), Pedri (0.748), James Maddison (0.743), Joshua Kimmich (0.731) |
| Erling Haaland (Manchester City) | Rodrigo Muniz (0.862), Yoane Wissa (0.858), Serhou Guirassy (0.834), Beto (0.832), Ollie Watkins (0.828) | Rodrigo Muniz (0.862), Yoane Wissa (0.858), Serhou Guirassy (0.834), Beto (0.832), Ollie Watkins (0.828) |
| Harry Kane (Bayern Munich) | Victor Boniface (0.881), Oliver Burke (0.877), Leroy Sané (0.771), Serhou Guirassy (0.759), Maximilian Beier (0.750) | Victor Boniface (0.881), Oliver Burke (0.877), Leroy Sané (0.771), Serhou Guirassy (0.759), Maximilian Beier (0.750) |
| Alexander Isak (Newcastle United) | Eddie Nketiah (0.917), Diogo Jota (0.900), Ayoze Pérez (0.844), Marcus Thuram (0.803), Luis Díaz (0.802) | Eddie Nketiah (0.917), Diogo Jota (0.900), Ayoze Pérez (0.844), Marcus Thuram (0.803), Luis Díaz (0.802) |
| David Raya (Arsenal FC) | Nick Pope (0.893), Robert Sánchez (0.886), Arijanet Muric (0.854), Guglielmo Vicario (0.841), Emiliano Martínez (0.831) | Nick Pope (0.893), Robert Sánchez (0.886), Arijanet Muric (0.854), Guglielmo Vicario (0.841), Emiliano Martínez (0.831) |
| Alisson (Liverpool FC) | Kepa Arrizabalaga (0.873), Jordan Pickford (0.856), Gregor Kobel (0.831), Rui Silva (0.788), Łukasz Fabiański (0.774) | Kepa Arrizabalaga (0.873), Jordan Pickford (0.856), Gregor Kobel (0.831), Rui Silva (0.788), Łukasz Fabiański (0.774) |

**Cucurella pure V1 top ten** — Youssouf Sabaly (0.966), Lutsharel Geertruida (0.926), Francesco Acerbi (0.923), Zeki Çelik (0.922), Philipp Treu (0.915), Piero Hincapié (0.910), Kristoffer Ajer (0.908), Sebastian Walukiewicz (0.906), Emerson Palmieri (0.905), Emerson (0.902).

**Cucurella pure V2 top ten** — Youssouf Sabaly (0.966), Philipp Treu (0.915), Sebastian Walukiewicz (0.906), Pep Chavarría (0.899), Dimitri Foulquier (0.897), Gerard Martín (0.888), Adam Marušić (0.886), Álex Valle (0.875), Marco Komenda (0.865), Giovanni Di Lorenzo (0.863).

**Cucurella balanced V1 top ten** — Emerson Palmieri (0.862), Kristoffer Ajer (0.856), Joël Veltman (0.846), Youssouf Sabaly (0.822), Kyle Walker (0.785), Lutsharel Geertruida (0.783), Francesco Acerbi (0.776), Zeki Çelik (0.773), Diogo Dalot (0.770), Malo Gusto (0.763).

**Cucurella balanced V2 top ten** — Youssouf Sabaly (0.822), Kyle Walker (0.785), Diogo Dalot (0.770), Malo Gusto (0.763), Philipp Treu (0.762), Sebastian Walukiewicz (0.758), Lewis Hall (0.751), Dimitri Foulquier (0.749), Lewis Cook (0.745), Pep Chavarría (0.743).

**Cucurella same_league V1 top ten** — Emerson Palmieri (0.894), Kristoffer Ajer (0.889), Joël Veltman (0.881), Kyle Walker (0.835), Diogo Dalot (0.822), Malo Gusto (0.817), Marcos Senesi (0.815), Lewis Hall (0.808), Lewis Cook (0.803), Kenny Tete (0.796).

**Cucurella same_league V2 top ten** — Kyle Walker (0.835), Diogo Dalot (0.822), Malo Gusto (0.817), Lewis Hall (0.808), Lewis Cook (0.803), Matty Cash (0.778), Yukinari Sugawara (0.747), Nélson Semedo (0.736), Ola Aina (0.680), Ian Maatsen (0.664).


## Recommendation and remaining uncertainty

Retain V1. The narrow V2 screen demonstrates that the Acerbi issue can be separated from cosine, context and exploratory retrieval. Its full-database results also show the cost of applying that screen. Lukas Kübler loses five alternatives and Paul Joly loses two. Several provisionally useful names, including Kenny Tete, disappear under both searches without dated evidence resolving the ambiguity. All eight reference families retain their previous nonempty search counts, but full-back style and agreement averages decline slightly after the removal and replacement of candidates. Context did influence ordering: Balanced V2 still had 1,107 searches where a cross-league alternative ranked ahead of a same-league alternative, versus 1,102 in V1. Neither version establishes league equivalence or validated tactical fit.

The low-minute category is expected at the configured 900-minute requirement. The separately documented 450-minute investigation provides context for those profiles. Jérémy Doku remains the single 900-minute search failing the statistical gate despite an available lens. No independent historical position or ranking relevance labels are available here, so Precision@K, NDCG and role-accuracy metrics remain unevaluated. An authorized source of dated, player-level lineup assignments and positional minutes would support independent compatibility labels. Event origin and open-play/set-piece flags or tracking would help distinguish crossing and inward progression from tactical role. Any later validation should hold out identities, keeping transfer stints of one player together, and use reviewed compatible, conflicting and ambiguous labels.

The engineering gate passed for existing V1 interfaces and experimental invariants. The product-quality gate did not pass because the V2 changes are not independently validated and the weaker coverage and group-agreement diagnostics argue against activation. No activation or merge is pending.

## Verification and files

- **Backend:** 50 automated tests passed on isolated synthetic PostgreSQL, including the two experimental compatibility tests. The real database sessions used read-only transactions during evaluation.
- **Frontend:** production TypeScript/Vite build passed. Local Chrome verified the current V1 filters, comparison navigation, Back, refresh, cached session recovery and Clear All.
- **Live V1 filters:** three repeated requests per mode covered league, age, budget, valuation date, club, minimum minutes and top-K combinations. The feasible combinations returned 10 and one result respectively, satisfying all conditions. A deliberately restrictive combination returned zero with the recruitment-constraint explanation. Repeat responses were identical.
- **Checkpoint verification:** all 91 captured files still matched their original hashes.
- **New workspace files:** `scripts/similarity_experiment.py`, `scripts/compare_similarity_experiment.py`, `scripts/similarity_v2.py`, `tests/test_similarity_experiment.py` and this report. Private artifacts under `.phase2` include both compressed full evaluations, the comparison JSON and the checkpoint. Existing source files remained unchanged.
