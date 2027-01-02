# PodiumPredict website · V0.6.10

Explore the 2022–2026 Grand Prix archive, championship snapshots and pre-race statistics. All race analysis runs in the browser. The website has no training pipeline, prediction service or write access to the source files.

## Run locally

Install [Node.js](https://nodejs.org/) 24 LTS (the CI version) and npm. Keep the repository directory structure intact. Vite reads the datasets one level above `frontend`. From the repository root, run the following commands.

```sh
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite, usually `http://localhost:5173/`. The lockfile pins the frontend dependencies. In PowerShell, use `npm.cmd` if script execution is restricted.

## Route map

Append a hash path to the local URL. Browser back and forward work across routes. Directory filters are kept in the history entry where supported.

| Hash path | What to explore |
| --- | --- |
| `#/overview` | Season summary, race links and championship leaders |
| `#/drivers`, `#/drivers/44` | Search, team and nationality filters, driver profile, form and race history |
| `#/teams`, `#/teams/mercedes` | Constructors, line-ups, car history and team performance |
| `#/driver-standings`, `#/constructor-standings` | Championship order, points and gaps at the saved cutoff |
| `#/calendar`, `#/calendar/2024` | Season schedule, venue links and result availability |
| `#/circuits`, `#/circuits/17/2022/history` | Circuit directory, maps, technical details and event history. A venue ID alone opens the default profile |
| `#/results`, `#/results/6`, `#/results/2022/6` | Latest race, current season round or historical classification |
| `#/paddock`, `#/paddock/red-bull-radio` | Sourced headlines and editorial briefs |
| `#/comparison`, `#/comparison/44` | Driver picker, profile shortcut and shareable head-to-head views |
| `#/analytics` | Field trends, season comparisons and a separate standings view |
| `#/data-management` | Coverage, generation times, missing cells, discrepancies and saved checks |
| `#/what-if` | Placeholder controls only. No submission, probabilities or simulation |

## Architecture

- `AppShell` provides navigation, the mobile dialog and theme controls. `useAppNavigation` parses hash paths. `PageRouter` loads page modules on demand. Unknown links and failed module loads have recovery actions.
- `src/data/projectData.ts` reads the season snapshot. `archive.ts` groups historical results by season and round. The shared classification logic in `competition.ts` handles retirements, missing grids and ineligible position changes.
- Vite runs [projectFeatures](scripts/projectFeatures.ts) in development and production. It selects eight identity fields and 16 measurements from the 68 engineered features. Circuit history, comparison and analytics share one checked pre-race index. The full CSV stays on disk. Browsing race results requires no feature download.
- Recharts powers interactive plots. Local assets, project CSS and Tailwind support both themes. Framer Motion loads with the optional intro. The [Paddock](PADDOCK.md) can use a bundled news snapshot when its optional refresh is unavailable.

## Verification

Run these commands from `frontend` after installing dependencies.

```sh
node scripts/profile-form.mjs --check
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
npm run preview
```

Playwright starts and stops a local preview on port 4179. Build first. On Windows, use `npm.cmd` and `npx.cmd`. If Edge is installed, skip the Chromium download and set `$env:PLAYWRIGHT_CHANNEL = "msedge"` before running `npm.cmd run test:e2e`. Traces of failed tests stay under `build/browser-tests/`. The format check covers the refactored files and browser tests only.

The tests compare the website against repository CSVs and saved reports. For a browser check, open the preview URL, follow a profile into results, change a season, try an empty search and use Back and Forward. Test the mobile menu, keyboard focus, both themes, an unknown URL and the pre-race charts. Check for horizontal page overflow and browser errors.

## Data boundaries and known issues

Use the [snapshot update sequence](../docs/OPERATIONS.md#refresh-data) before building with changed inputs. Production and development use the bundled Paddock by default. Only set `VITE_PADDOCK_URL` for a verified, separately approved feed. The build expects to be served from the origin root. Asset URLs begin with `/`, so hosting under a repository subpath requires changes and retesting.

Results and feature values are snapshots. Rebuild after refreshing data and keep derived profile extracts aligned with the standings cutoff. The dashboard shows the saved validation results. Run the [repository checks](../docs/OPERATIONS.md#verify-the-snapshot) to verify new inputs. Publication and correction times are unknown. Missing history stays blank. Three archive grid positions conflict with the season files. See [archive notes](RACE_ARCHIVE.md) for the evidence and [terminal mapping](TERMINAL_MIGRATION.md) for the updater boundary.

## Driver comparison

Open **More → Driver comparison** or choose **Compare drivers** on a driver profile. Select either portrait to search by name, code, number or team. **Copy link** preserves the drivers, season, circuit, view and selected chart or pre-race cutoff. For example, [Norris vs Piastri at Monza](http://localhost:5173/#/comparison/norris/piastri/all/monza/history) opens their circuit history.

The page covers 34 drivers in the 2022–2026 Grand Prix archive. A shared race counts toward the head-to-head score only when both drivers have numeric finishes with finished or lapped status. A tie awards no win. A dash indicates missing or ineligible data. Unequal samples show their counts without highlighting a winner.

- **Overview, trends and race results** use the selected Grand Prix classifications. The 2026 archive includes Round 23. Official standings use the separate Round 22 snapshot, including sprint points and championship adjustments.
- **Circuit history** includes earlier seasons from 2022 through the selected year. **Career** uses profile totals through the 2026 finale, independent of filters.
- **Pre-race form** reads the existing [combined features](../data/features/combined_features.csv) for the selected race and constructor. The calculation windows exclude that race and can cross seasons and circuits.

## Analytics and data management

[Analytics](http://localhost:5173/#/analytics) shows the selected driver or constructor alongside up to four other GP points leaders. Select a legend name to isolate a series. Filter the field by circuit and season, then select a year in the points-per-GP panel to change the season. The field table shows the sample sizes behind averages, population standard deviations and rates.

Team points combine the cars for each race. Reliability counts car starts individually. Grid versus finish uses only paired observations because starting slots can be missing or invalid. The archive contains no qualifying classifications. Pre-race form uses earlier races across all circuits, even with a circuit filter active.

[Data management](http://localhost:5173/#/data-management) compares the bundled records with the archive and feature metadata. It shows the results of saved integration and leakage checks, along with disagreements between the archive and the standings snapshot. Run `node --test tests/analytics.test.mjs` from `frontend` to reconcile field totals, dataset checksums and blank counts against the source CSVs.

## Homepage data and photography

The 2026 standings and classifications come from the same [Jolpica snapshot](../data/standings_metadata.json). Its results stop at Qatar, Round 22. Its calendar also lists Abu Dhabi, Round 23. The [historical archive](../data/historical/metadata.json) was generated later, on 27 December, and includes that final race. The footer reads the archive and feature metadata separately. The homepage never adds the extra race to Round 22 points, wins or podiums.

The featured races follow an editorial order by circuit ID. Each slide uses the calendar, completed race summary and classification for the same event. The margin comes from the runner-up’s time gap. Positions gained compares the grid and final positions of finished or lapped drivers with a valid grid slot. Team points sum the winning constructor’s Grand Prix results, excluding the sprint. Use the arrows, swipe, or focus a carousel control and press Left or Right. A result link such as `#/results/17` opens that round directly.

The [photography credits](src/layouts/SiteFooter.tsx) link to each original Wikimedia Commons file and licence. The local WebP versions illustrate the venues, drivers and teams across seasons. The [fonts](public/fonts) ship with their SIL Open Font Licences. The original intro is available from **More → Replay intro**.
