# ScoutIQ frontend

Phase 2B adds a local, single-user React application for the existing ScoutIQ API. The demo uses synthetic records.

## Start locally

Run these commands from the Scout project folder. Keep each server running in its own PowerShell terminal.

```powershell
# Terminal 1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-backend.ps1

# Terminal 2
npm.cmd --prefix frontend ci
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start-frontend.ps1
```

Open [ScoutIQ](http://127.0.0.1:5173). The API health check and Swagger UI are at [Health](http://127.0.0.1:8001/health) and [Swagger](http://127.0.0.1:8001/docs). PostgreSQL must be running. See [backend setup](BACKEND.md) and [database setup](DATABASE.md) for migration, seeding and testing instructions.

Running the frontend command again prints the URL if this checkout's Vite instance is healthy. If its health probe fails, stop it with Ctrl+C in its original terminal and rerun the command. A port conflict reports the owning PID. Use `-Port 5174` to select another free frontend port. Vite permits one dev server per checkout, so stop the existing dev server before moving it to a different port.

Vite proxies same-origin requests under `/api` to `http://127.0.0.1:8001`. The committed frontend/.env sets public loopback defaults. To start against a different local port through the PowerShell launcher, pass -BackendPort. Vite variables are public configuration. Database credentials belong in the backend's local configuration.

## Code organization

| Location | Purpose |
| --- | --- |
| `frontend/src/App.tsx` | Routes, persistent sidebar and global player search |
| `frontend/src/api.ts` | Typed API requests and error handling |
| `frontend/src/state.tsx` | Shared queries and in-session comparison selection |
| `frontend/src/components/` | Accessible autocomplete, charts and shared UI |
| `frontend/src/pages/` | Dashboard, explorer, profiles, comparison, market and shortlist |
| `frontend/src/styles.css` | Tailwind styles, responsive layout and dark theme |

React Router connects the pages. TanStack Query caches server data and refreshes the saved shortlist after mutations. The collapsed sidebar preference is stored locally. Comparison selections last until the application reloads. Shortlist items are stored by the backend in PostgreSQL and survive reloads. Recharts renders the statistical and valuation views.

## Data behavior

- A performance profile represents a specific club, competition, season and provider. Search shows each stint separately and opens the selected profile.
- The explorer opens in a search-first state. A nonblank name or meaningful filter enables server-side results. Name input waits 280 ms, typed filters wait 300 ms and dropdowns apply immediately. Changing criteria resets the page. Clear the search and filters to return to the starting view. The top-bar search still opens a specific profile through autocomplete.
- The API has no dedicated club, competition or season directory. Explorer reuses named options from already loaded dashboard data or observed matches and accepts known IDs when a choice is missing. Opening Explorer or its filter panel does not fetch the complete catalogue. Pagination counts performance profiles, including separate club stints. Dashboard counts distinct players.
- Age filters and profile ages share the backend's calculation of season-end year minus birth year. Both age bounds are optional and unknown ages stay visible without an age filter. Performance tables show stored minutes, goals, assists and expected goals with supported per-90 values. Missing statistics display as a dash. The Explorer table keeps its header visible while scrolling its own container.
- Comparisons accept two or three distinct profiles from the same historical season label and provider, including across leagues. Choose a comparison template, reference league scope and minimum minutes. Same-role profiles receive a suggested template; mixed roles require a manual common template. The responsive radar shows eligible percentiles, and hovering or focusing an axis reveals its measure, unit, percentile and sample size. The grouped table retains raw totals, rates and values with insufficient coverage. [Metric definitions, templates and reference methods](METRICS.md)
- Both budget filters accept amounts in millions of euros, including up to six decimal places for whole-euro precision. The date defaults to 30 May 2025 and can be changed without submitting a form. The valuation source is read-only and comes from API metadata. Incomplete inputs pause matches. The normal Explorer column shows the latest known estimate and observation date, which can be later than a historical cutoff. Compact estimates have full-amount tooltips. The API still applies the 180-day freshness policy. The Market inspector identifies stale and unavailable cutoff estimates.
- Market and budget-filtered Explorer rows display the eligible amount and date returned with that search result. These rows need no per-player history requests. Latest-value Explorer cells still retrieve one observation per distinct player and share their cache across stints. The Market history inspector loads the selected player's history separately.
- The dashboard reads active performance profiles through the existing paginated player API and counts those profiles separately from distinct player IDs. Recent activity shows shortlist additions. Similarity and the AI assistant are placeholders.

## Verify

Player Similarity resolves the analysis role after reference selection. The Leagues dropdown accepts one or more leagues. Sort the returned set without changing its original ranks. Compare opens the reference and recommendation directly using a refreshable URL. Clear All restores the initial form. [Similarity method and examples](SIMILARITY_ENGINE.md)

The similarity form, reference, submitted parameters, sort, expanded explanation and scroll position are saved for the current browser tab. Sidebar and Back navigation reuse the exact recommendation query from the in-memory cache. Unused similarity queries are discarded after 15 minutes. A refresh or cache miss fetches the saved request and restores its role from the response. Recommendation rows and scores are not written to browser storage. Changing an eligibility filter or selecting another reference clears the submitted query until the next search. Clear All removes the saved session.

Market discovery supports optional minimum and maximum values in €M, historical age bounds, position, league, club, minimum minutes, and Valuation as of. Typing waits 300 ms. Dropdowns and the date refresh immediately. Changing any criterion or sort resets pagination. Clearing the last active criterion returns to the initial view. The results count and applied budget describe the current request. The default order is highest eligible value first, with low to high, youngest, minutes and name also available. The previous name order could produce identical first pages for different caps even when totals changed.

```powershell
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

1. Open Explorer directly with DevTools Network open. Confirm sorting and opening Filters produce no player-list request. Type part of a name, then clear it. Try Position alone, change minimum minutes and page through a larger result set. Verify a new criterion resets to page one. Reset and remove filters to return to the initial state.
2. Confirm the dashboard lists unique players and performance profiles separately. In Explorer, set both age bounds to the same value and confirm each displayed age agrees. Reverse the range and check the inline error. Type `30`, then `0.75` into Maximum market value and check requests for `30000000` and `750000`. Verify the automatically selected source and change Valuation as of in both Explorer and Market. With the synthetic database, Ana Ficción's latest known estimate is €20M and her eligible estimate at 30 May 2025 is €17M. Eli Stale's 1 July 2024 observation is excluded from budget matches.
3. Shortlist one profile, reload and remove the player. Use the top-bar autocomplete with arrow keys, Enter and Escape. Compare two then three forwards, change the template, reference scope and minimum minutes, and inspect the corresponding radar and grouped table. Hover and keyboard-focus an axis. Try a cross-league pair and note the pooled reference warning. Use an explicit common template for mixed roles. On the synthetic database, verify the raw overview remains available when advanced observations are absent.
4. At desktop width, toggle the sidebar and check that the content moves with it. At narrow widths, check that only the table scrolls horizontally and the expanded sidebar overlays the content. Enable reduced motion and repeat the toggle.
5. Use the [backend test procedure](BACKEND.md) to run Pytest against a dedicated test database.
