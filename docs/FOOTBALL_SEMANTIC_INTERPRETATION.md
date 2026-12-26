# Football semantic interpretation

Prompt version: `football-semantics-v1`.

Gemini receives one synthetic or user-authored instruction at a time, a bounded sequence of pending user messages, a projection of the last successful brief, and application-authored capabilities. The prompt draws attributes, labels, metric units, and directions from the recruitment registry. Club and competition directories, raw observations, valuations, and results stay on the local server. No generated tool calls are executed.

## Football language and evidence

| Family | Examples of supported interpretation |
| --- | --- |
| Striker | Number nine, poacher, clinical finisher, target man, deep-lying forward |
| Winger | Direct runner, one-versus-one specialist, wide playmaker, touchline delivery |
| Attacking midfielder | Number ten, advanced creator, through-ball specialist |
| Central midfielder | Number eight, box-to-box, metronome, progressive midfielder |
| Defensive midfielder | Anchor, number six, ball winner, passing-lane reader, regista in context |
| Centre-back | Ball-playing defender, stopper, aerially dominant defender |
| Full-back or wing-back | Overlap and inversion descriptions as limited proxies, crossing, wide progression |
| Goalkeeper | Sweeper keeper, shot stopper, launched-pass distributor, cross collector |

The prompt provides guidance for each family and models why proxies are limited. Aerial win evidence describes aerial ability. Interceptions describe observed defensive actions. Dispossession avoidance describes one class of turnover. These do not directly measure strength, anticipation or press resistance. Leadership, wages, live contract status, injuries, sprint speed and future potential remain unsupported. Numeric hard thresholds for performance statistics are outside the recruitment request contract.

## Execution policy

The model proposes both an executable patch and typed records for the requirements it identified. The policy derives blockers from the requirement classifications and checks mappings against the actual position registry. Direct and equivalent criteria proceed. Defensible optional proxies, disclosed assumptions and omitted optional criteria can proceed with notes. Mandatory unsupported or proxy criteria, contradictions, invalid position mappings, missing position and unresolved local entities block execution. The final patch is validated again with the existing recruitment request model. The scoring engine runs unchanged.

The available recruitment snapshot is 2024–25. Unqualified league experience may use participation in an available season as a limited proxy. Explicit preferences to play in a particular league stay outside hard filters. Required career, earlier-season or current participation needs clarification when the evidence cannot support it. An unqualified age descriptor can map to a fixed historical age band: young up to 23, very young up to 21, prime 24–29 and veteran at least 30. Explicit age bounds take precedence. An unspecified affordable preference gets no automatic euro cap. High priority means 3 and Essential means 4; either is a weight and does not enforce a statistical threshold.

Follow-ups patch only changed fields. A null clears the relevant filter. League additions and removals resolve against local season records and preserve unaffected leagues. A change of position retains only priorities that have the same registered metrics in both families. Pending user messages are separate from the last successful brief, so a short answer can complete the deferred search. A failed or canceled follow-up preserves existing recommendations. Empty results retain the selected requirements and use the engine's actual explanation.

## Evaluation

`tests/football_semantic_cases.jsonl` contains synthetic briefs with properties for mocked interpretation and execution tests. The suite checks the policy and patch boundary. Mocked cases cannot measure whether a live model will extract these properties from unseen language. Run the full PostgreSQL regression suite for entity resolution, endpoint behavior and manual-to-assistant result parity. See the [assistant setup guide](AI_RECRUITMENT_ASSISTANT.md) for operational details.

The reliability check used Gemini 3.1 Flash-Lite with SDK 3.9.0. The original semantic response schema exceeded the provider's state limit. The compact envelope restored generation. The first acceptance run completed three of five briefs. After follow-up guidance and validation fixes, the two initially blocked briefs also completed. The physical defensive-midfielder brief ranked 56 Premier League profiles using interceptions at priority 4 and aerial ability at priority 2. The €50M follow-up retained La Liga and creativity at priority 3, ranking 52 profiles. This targeted sample does not measure general interpretation accuracy. The live model can misread emphasis, omit constraints or misclassify uncommon expressions. Inspect applied criteria for consequential searches.
