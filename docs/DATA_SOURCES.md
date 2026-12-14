# ScoutIQ data sources

Use the [Hubert Sidorowicz 2024–25 performance snapshot](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025) and the [David Caribou valuations export](https://www.kaggle.com/datasets/davidcariboo/player-scores) as historical candidates. [Publisher schemas](https://github.com/dcaribou/transfermarkt-datasets/blob/master/data/prep/dataset-metadata.json)

Pin both releases. Import per-player club-season performance rows, preserving missing metrics and multiple club stints. FBref columns expected include Player, Born, Age, Nation, Squad, Comp, Pos, Min, xG, xA, xAG, PrgP, KP, Tkl, Int, Clr, Succ and PrgC. Preserve provider definitions, especially xA versus xAG. Match by normalized name, birth year and dated club appearances. Citizenship is corroboration. RapidFuzz suggests alternatives for manual review. Never attach a valuation based on similarity alone.

Transfermarkt inputs are players.csv, player_valuations.csv, clubs.csv, appearances.csv and games.csv. Use transfers.csv only to resolve exceptional club history. Use the latest valid EUR estimate at or before 30 May 2025 for the 2024–25 Premier League. Show its observation date, flag values older than the configured freshness limit and preserve unlinked players. Future competitions get their own cutoffs. Profile sub-positions carry no historical assignment guarantee. Keep broad positions for MVP filtering.

## Usage decision

A [third-party index](https://nichedb.dev/i/752390340) reports MIT for the FBref-derived release. The original file license and upstream scope are unresolved. [Sports Reference's policy](https://www.sports-reference.com/data_use.html) covers database/tool uses and AI prompting. The Caribou repository declares [CC0](https://github.com/dcaribou/transfermarkt-datasets/blob/master/LICENSE), while [Transfermarkt's terms](https://www.transfermarkt.us/intern/anb) restrict automated copying and reserve upstream rights. Neither downstream label resolves local processing, database storage, public display, redistribution, commercial/non-commercial use or external AI sharing of the upstream data. Confirm each intended use separately before processing, publishing or sending evidence. Do not scrape the upstream sites.

Use synthetic fixtures until permission is established. [Pappalardo Wyscout CC BY data](https://figshare.com/collections/Soccer_match_event_dataset/4415000) is a permitted historical performance alternative subject to attribution and exact file terms. It needs event processing and lacks market values. It cannot alone power valuation filtering. Licensed statistics and valuation products should be evaluated independently in [DATA_PROVIDERS.md](DATA_PROVIDERS.md).

## Phase 1B licensing verification

The two Kaggle catalog pages returned no readable license metadata in this environment. The reported FBref-derived MIT label remains secondary evidence. Caribou's official repository publishes CC0 1.0 for its downstream project. CC0 only waives rights the person applying it holds. Neither establishes the rights held by an upstream football data provider. [Sidorowicz listing](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025) · [Caribou listing](https://www.kaggle.com/datasets/davidcariboo/player-scores) · [Caribou license](https://github.com/dcaribou/transfermarkt-datasets/blob/master/LICENSE) · [CC0 legal text](https://creativecommons.org/publicdomain/zero/1.0/legalcode)

| Intended use | FBref-derived snapshot | Transfermarkt-derived snapshot |
| --- | --- | --- |
| Private educational analysis and local storage | Sports Reference distinguishes reuse of facts under applicable law from restricted database, tool and AI uses. Its data-request policy discusses student requests. I could not verify permission for local bulk processing or storing this exact historical third-party export for ScoutIQ. | Transfermarkt's terms describe a limited individual-use grant and restrict automated access or copying of digital content. I could not verify that the grant covers a bulk processed third-party export or local database storage. |
| Public display and redistribution | Confirm the specific provider's rights. Sports Reference says it cannot redistribute some datasets and may lack authority to authorize bulk reuse. Its site terms restrict competing or materially substitutive data stores and services. | Obtain upstream terms or permission covering the export, displayed values and redistribution. The consumer-site terms and downstream CC0 do not establish that scope. |
| Commercial use | Obtain terms covering the intended use from the rights holders. | Obtain an appropriate license covering the requested use and endpoints. |
| External AI processing | The published site policy expressly addresses prompting, instructing, training and related ML uses. Obtain authorization for passing evidence to Gemini. | No express authorization to send this export to Gemini was verified. Keep estimates in backend filters and display them directly when authorized. |

[Sports Reference data-use policy](https://www.sports-reference.com/data_use.html) · [FBref advanced-data removal](https://www.sports-reference.com/blog/category/fbref/) · [Transfermarkt terms](https://www.transfermarkt.us/intern/anb)

A private educational audit and a public recruiting product have different exposure and rights questions. The unresolved scope here is permission for this particular bulk local workflow, not a determination that every individual football fact is prohibited. Under the project instruction, the local raw CSVs remain unread by the pipeline. Phase 1B uses fictional data.

## Final local educational scope

The two downloaded Kaggle datasets remain the selected candidates. Initial work targets the historical 2024–25 Premier League and the 30 May 2025 valuation cutoff. Expansion to the other four major European leagues follows successful validation. The project is private, local and non-commercial. The prior public-product provider studies are archived planning context.

For the FBref-derived file, the exact Kaggle grant is still unverified. The published Sports Reference data-use policy distinguishes facts used in accordance with applicable law from restrictions involving competing databases and tools and AI use. I found no express restriction aimed at every private manual analysis of factual observations, and no adequate basis to verify the proposed bulk copying and per-player database import of this exact third-party export. For the Transfermarkt-derived archive, Caribou's CC0 release covers rights Caribou can waive. Transfermarkt's consumer terms restrict automated collection and AI training/development. Offline analysis of a previously downloaded copy is distinct from scraping the site, but I could not verify third-party extraction and reuse rights for this bulk local integration. The needed clearance is permission for private educational CSV processing, identity linkage, retention and storage in local PostgreSQL for the specific exports. External processing of player evidence is outside that request and remains disabled.

[Sports Reference policy](https://www.sports-reference.com/data_use.html) · [Sidorowicz dataset listing](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025) · [Caribou export license](https://github.com/dcaribou/transfermarkt-datasets/blob/master/LICENSE) · [Transfermarkt consumer terms §11](https://www.transfermarkt.de/intern/anb)

## Exact permission request for the local workflow

Use the existing provider policies and ask only about the selected snapshots and private college use. No message has been sent.

- **FBref-derived CSV.** Sports Reference's policy addresses competing or materially substitutive databases/services and AI-related use. Its acknowledgement that facts may be reused under applicable law does not settle rights to this bulk export or its provider inputs. I have not verified an explicit prohibition on the proposed isolated local educational analysis as such. The open question is permission to process and retain the full snapshot locally, including applicable advanced-stat rights. Use the data-request route on Sports Reference's policy page. Identify the Sidorowicz listing and exact file/version, and ask Sports Reference to confirm permission or identify the upstream rightsholder who can grant it. Ask the Kaggle publisher to confirm the exact release and the scope of their grant. [Policy and data-request route](https://www.sports-reference.com/data_use.html) · [Selected CSV listing](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025)
- **Transfermarkt-derived CSVs.** Transfermarkt's consumer terms §11.1 explicitly restrict automated retrieval/copying of site content and use for AI training or development. Reading existing local files is distinct from scraping the website. Permission to use the previously extracted third-party archive for this bulk workflow remains unverified. Caribou's CC0 applies to rights the publisher can waive. Use Transfermarkt's official contact page, write to sales@transfermarkt.com, identify the Caribou export and version, and ask for permission to process the offline files and store them locally or for a permitted static extract. [Transfermarkt terms](https://www.transfermarkt.de/intern/anb) · [Official contact](https://www.transfermarkt.com/intern/tmteam) · [Caribou license](https://github.com/dcaribou/transfermarkt-datasets/blob/master/LICENSE)

Include the following scope in both requests:

> I am building ScoutIQ, a private, non-commercial college project on my own computer. May I read and validate the identified downloaded CSVs, normalize the rows, link records to the other named dataset by player identity, and store the source and derived records in a local PostgreSQL database and local backup for the project? The first slice is the 2024–25 Premier League. The local application will display the results only to me. I will not scrape your site, publish or redistribute the data, commercialize it, send records to external AI services, or train a model on it. Please identify any upstream consent, attribution, date range, retention or deletion conditions, and confirm whether the answer covers the exact release listed.

Save the written responses outside Git with the release identifiers. If a response covers analysis only, separate local inspection from database storage until storage is cleared. If a response names a different rightsholder, obtain corresponding written scope there. The API works independently with fixtures. [Backend and adapter commands](BACKEND.md)

## Phase 2C decision

The operator authorized private local processing, identity linkage, local review files and import into scoutiq_real for the two downloaded releases. This authorization is separate from third-party licensing permission, which remains unconfirmed. Raw files, candidate reviews and database records stay local. [Phase 2C integration and commands](DATA_INTEGRATION.md)

## Position evidence for similarity

The role audit used the downloaded CSV headers, active 2024–25 performance profiles and existing PostgreSQL external identities. No new identity links were created.

| Source | Available evidence | Application use |
| --- | --- | --- |
| FBref-derived performance CSV | Ordered GK, DF, MF and FW groups in `Pos`, sometimes with a second broad label. Category-specific copies of `Pos` do not add detail. Statistics are aggregated by club and season. | Preserve group order and provenance. Use observed registry values for statistical inference at 450 or more minutes. |
| Transfermarkt-derived `players.csv` | `player_id`, `position` and a single `sub_position` with no observation date. `last_season` does not date the position. | Existing matched identities support measuring metadata coverage. The undated values are excluded from historical role selection. |
| Transfermarkt-derived `appearances.csv` | `player_id`, `player_club_id`, `game_id`, `date` and `minutes_played`. No position column. | Establish club and appearance context. Positional minutes cannot be derived from these records. |
| Transfermarkt-derived `games.csv` and `game_lineups.csv` | The games file contains team formations without player assignments. No lineup CSV is present in the local download. | Team formations cannot establish a player's position. |

Coverage uses club-season profiles unless specified. The 823 second labels are broad groups, and verified detailed historical outfield primary and secondary position coverage is zero in each league. Match-level position coverage is also zero. The undated metadata column counts profiles linked by existing identities to a non-empty `sub_position`. No additional identity matching was done to raise coverage.

| League | Profiles | Second broad group | Linked undated sub-position | Verified GK | Inferred outfield profiles | Multiple inferred lenses | Insufficient role evidence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Premier League | 574 | 147 | 528 | 44 | 309 | 70 | 221 |
| La Liga | 601 | 177 | 512 | 45 | 309 | 58 | 247 |
| Bundesliga | 492 | 162 | 455 | 38 | 236 | 49 | 218 |
| Serie A | 634 | 166 | 595 | 49 | 292 | 39 | 293 |
| Ligue 1 | 553 | 171 | 498 | 36 | 297 | 78 | 220 |
| Total | 2,854 | 823 | 2,588 | 212 | 1,443 | 294 | 1,199 |

Undated metadata covers 2,452 unique players. Multiple inferred lenses occur in 294 profiles across 293 unique players. There are 1,759 outfield lens assignments because profiles can meet multiple rules. These counts precede the 900-minute default recommendation filter and do not measure positional accuracy. [Role methodology and evaluation](SIMILARITY_ENGINE.md#functional-role-evaluation)

## Historical lineup release

The audited lineup evidence is now used for the local 2024–25 domestic position distributions. The earlier missing-lineup observation above reflects the original input inventory. Read the [lineup audit](LINEUP_DATA_EVALUATION.md) for verified joins and limits and the [production methodology](SIMILARITY_ENGINE.md) for the current eligibility policy. Third-party usage rights remain unconfirmed.
