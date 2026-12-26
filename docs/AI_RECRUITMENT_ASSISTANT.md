# AI Recruitment Assistant

The assistant turns a natural-language instruction into a validated, read-only historical recruitment search. A clear instruction runs immediately. The assistant asks a question when a material requirement is missing, ambiguous, contradictory or unsupported. Manual Recruitment Intelligence remains available independently.

### Response outcomes and recovery

The response `code` identifies the application decision. Completed searches report `search_completed`, `search_with_assumptions`, `unsupported_optional`, or `zero_matches`. A blocked brief reports the actual reason, such as `unsupported_mandatory`, `unsupported_threshold`, `unsupported_historical`, `contradictory_constraints`, `invalid_numeric_input`, `unresolved_position`, `unresolved_league`, `unresolved_club`, or `semantic_ambiguity`. The scope guard returns `out_of_scope` before calling Gemini on clear database, shell, or credential requests. Provider and internal failures use an HTTP status and `X-ScoutIQ-Error-Code` header for existing client error handling.

An unresolved issue can return a bounded `pending` snapshot. The browser keeps it separate from the last successful results. A clear response accepting omission of a single unsupported requirement resumes the validated parts of the brief locally. A corrected valuation or age interval retains other known fields. If the issue persists, ScoutIQ explains why the revision did not resolve it. An integer-euro maximum of €0 is valid; a search that matches nobody returns normal empty results without widening the filters.

Malformed JSON gets at most one corrective request using the original bounded prompt and a formatting reminder. Semantically invalid structured output fails closed and the backend records only its validation category. The assistant never exposes provider output or routes natural-language instructions to write endpoints.

The bounded live check ranked 390 creative wingers and disclosed that future potential was excluded. It blocked an injury-free requirement until the user accepted omission, then ranked 225 strikers. It blocked an impossible valuation interval and ranked 198 central midfielders after the user corrected it to €30M. The €0 ceiling returned zero matches, and the database-deletion instruction was rejected before provider execution. A goalscoring centre-back follow-up retained its sole scoring weight and 369 matches. These checks cover the listed prompts and are not a measurement of general extraction accuracy.

Defensible optional proxies and omitted optional traits are disclosed with the result. See the [football interpretation policy](FOOTBALL_SEMANTIC_INTERPRETATION.md) for tactical terminology, fixed age assumptions and the evaluation suite.

Explicit requests can activate verified attributes beyond the usual role template. Position eligibility still defines the comparison cohort. Follow-ups use confirmed concepts and apply relative priority changes locally. [Flexible attributes and coverage audit](FLEXIBLE_RECRUITMENT_ATTRIBUTES.md)

## Local setup

1. Install the pinned backend dependencies with `.venv/Scripts/python.exe -m pip install -r requirements.txt`.
2. Open the project-root `.env` in VS Code and replace the placeholder in `GEMINI_API_KEY=REPLACE_WITH_GEMINI_API_KEY` with your key. Create the file if it is missing. Git ignores this local file. [Google AI Studio](https://aistudio.google.com/api-keys)
3. Start the backend with `.\start-backend.ps1` or choose **ScoutIQ: Start All** in VS Code. If the backend is already running and you changed `.env`, press Ctrl+C in its integrated terminal and start it again. FastAPI reads the root file through either startup path or direct Uvicorn. Explicit process environment values take precedence. The startup log reports whether a key is configured. [Recruitment assistant](http://127.0.0.1:5173/assistant)
4. Set `GEMINI_MODEL` to override `gemini-3.1-flash-lite`. The default `GEMINI_TIMEOUT_SECONDS` is 20 seconds per attempt, and `GEMINI_MAX_ATTEMPTS` defaults to two attempts. The provider schema checks the shallow JSON envelope. Pydantic and the football policy still validate the full interpretation locally. [Local troubleshooting](LOCAL_STARTUP.md) · [Structured output](https://ai.google.dev/gemini-api/docs/structured-output)

## HTTP contract

`POST /api/v1/ai/recruitment/search` accepts a `message` of up to 1,500 characters, the optional `previous` validated recruitment request, and up to three `clarification_context` entries consisting of earlier user messages. The HTTP request body is limited to 64 KiB.

```json
{
  "message": "Find a creative central midfielder younger than 23, under €30M, in La Liga."
}
```

The API returns a `completed` status with a locally generated summary, applied `state` in the existing recruitment request format and `results` in the existing recruitment response format. The response also carries arrays for questions, unsupported or ambiguous requirements, assumptions, and suggested proxies. When the status is `clarification_required` or `unsupported_request`, the response contains no search state or results. For example:

```json
{
  "status": "clarification_required",
  "summary": "ScoutIQ needs one more detail.",
  "questions": ["Which position should the search target?"],
  "unsupported": [],
  "ambiguous": [],
  "assumptions": [],
  "proxies": [],
  "state": null,
  "results": null
}
```

The SDK requests structured JSON with no tools. Pydantic rejects unknown keys, invalid field types, priority values outside 0–4 and malformed JSON. The server applies field changes to the prior state, validates the complete request, resolves local entities, then calls the existing recruitment service. Unchanged fields stay in place. A field explicitly set to null clears its filter or restores the existing default. Position changes retain priorities only when their registered metrics remain identical. An all-zero priority list needs clarification.

League and club resolution uses normalized, exact names and source codes plus a small set of common league aliases. Clubs are scoped to the selected season and leagues. Nationality is matched against locally stored codes. Ambiguous or unknown names require clarification. Exact club names or codes are useful when a nickname cannot be resolved. ScoutIQ asks for a position or measurable revision when the request cannot be supported. Current-season information, leadership, injury predictions, transfer fees and future potential are outside the historical evidence.

### Default priorities

The defaults give equal Medium weight to two registered signals when a new position has no explicit priorities. The UI discloses the applied choices. Priorities are interpreted with the existing 0–4 scale. Essential contributes weight and hard limits such as age or budget affect eligibility.

| Position | Default priorities |
| --- | --- |
| Striker | Goalscoring output, chance creation |
| Winger | Dribbling, chance creation |
| Attacking midfielder | Creativity, ball progression |
| Central midfielder | Ball progression, pass completion |
| Defensive midfielder | Ball recovery, distribution |
| Centre-back | Defensive contribution, aerial ability |
| Full-back or wing-back | Defensive contribution, ball progression |
| Goalkeeper | Shot stopping, long-pass completion |

The prompt explains inclusive integer limits. For example, younger than 23 is a maximum age of 22 and strictly under €30M is a maximum value of €29,999,999. Live extraction is probabilistic. The applied requirements can be inspected and corrected through a follow-up. The backend validates the resulting bounds and combinations and has no independent guarantee that a syntactically valid interpretation captures every nuance in the original text.

## Local state and privacy

The assistant and manual recruitment page share the results renderer and page-query cache. An automatic search populates the first page directly. Pagination, sorting, result filtering, radar, shortlist and comparison use the existing local paths. The tab stores conversation and validated search state in session storage. Results use the query cache and can be fetched locally again after refresh without calling Gemini. Failed, canceled or blocked follow-ups keep the previously applied search available. Cancellation aborts the browser request. A provider call already in flight can finish within its configured timeout. New search clears the conversation and applied search.

The provider receives the user-authored request and pending clarifications, application-authored capability descriptions and a restricted projection of the previous filters and priorities. Database IDs, club and league directories, player names from rankings, raw performance and valuation records, historical lineups, and shortlisted results stay local. The Gemini key is passed only to the SDK for authentication. Keep private material out of the text you submit and review the provider's data handling terms if you use a live key. The transport maps quota, timeout, authentication, invalid configuration and outage errors to short UI messages without returning raw provider errors.

## Verification

Run `.venv/Scripts/python.exe -m pytest -q` with a dedicated PostgreSQL test database configured as described in [BACKEND.md](BACKEND.md). Tests mock the Gemini response and SDK calls. Run `npm run build` from `frontend`. For manual acceptance, try an initial request, a follow-up that clears the budget, a vague position request, rank parity with equivalent manual filters, and radar, shortlist and comparison actions. Live API verification requires an authorized key and can use the example briefs without sending any player records.
