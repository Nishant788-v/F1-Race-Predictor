# PodiumPredict frontend

An isolated React/Vite interface for the existing F1 Race Predictor datasets. It does not modify the C++ terminal application, Python updater, or CSV files.

## Requirements

- Install the current **Node.js LTS** release (Node 20 or newer) from [nodejs.org](https://nodejs.org/). The installer includes npm.
- Close and reopen PowerShell after installation, then verify:

```powershell
node --version
npm --version
```

## Run locally

```powershell
cd frontend
npm install
npm run dev
```

Vite normally serves the app at `http://localhost:5173/`. Use the exact URL printed by Vite if it selects a different free port.

## Production check

```powershell
npm run build
```

## Architecture

- React + Vite + TypeScript
- Tailwind CSS for utility foundations and project CSS for the motorsport design system
- Framer Motion for the optional cinematic intro and restrained transitions
- Lucide React icons
- Recharts for charts calculated from existing standings snapshots
- No Three.js: the repository contains no licensed RB19 3D model, so the intro uses a clearly-labelled, replaceable illustrative image instead.

See [TERMINAL_MIGRATION.md](./TERMINAL_MIGRATION.md) for the V0.1–V0.4 menu mapping and backend boundaries.

## Driver comparison

Open **More → Driver comparison** or choose **Compare drivers** on a driver profile. Select either portrait to search by name, code, number or team. **Copy link** preserves the drivers, season, circuit, view and selected chart or pre-race cutoff. For example, [Norris vs Piastri at Monza](http://localhost:5173/#/comparison/norris/piastri/all/monza/history) opens their circuit history.

The page covers 34 drivers in the 2022–2026 Grand Prix archive. A shared race counts toward the head-to-head score only when both drivers have numeric finishes with finished or lapped status. A tie awards no win. A dash indicates missing or ineligible data. Unequal samples show their counts without highlighting a winner.

- **Overview, trends and race results** use the selected Grand Prix classifications. The 2026 archive includes Round 23. Official standings use the separate Round 22 snapshot, including sprint points and championship adjustments.
- **Circuit history** includes earlier seasons from 2022 through the selected year. **Career** uses profile totals through the 2026 finale, independent of filters.
- **Pre-race form** reads the existing [combined features](../data/features/combined_features.csv) for the selected race and constructor. The calculation windows exclude that race and can cross seasons and circuits.

Run `node --test tests/comparison.test.mjs` from `frontend` for the comparison checks or `node --test --test-concurrency=1 tests/*.test.mjs` for the full frontend suite.

## Analytics and data management

[Analytics](http://localhost:5173/#/analytics) shows the selected driver or constructor alongside up to four other GP points leaders. Select a legend name to isolate a series. Filter the field by circuit and season, then select a year in the points-per-GP panel to change the season. The field table shows the sample sizes behind averages, population standard deviations and rates.

Team points combine the cars for each race. Reliability counts car starts individually. Grid versus finish uses only paired observations because starting slots can be missing or invalid. The archive contains no qualifying classifications. Pre-race form uses earlier races across all circuits, even with a circuit filter active.

[Data management](http://localhost:5173/#/data-management) compares the bundled records with the archive and feature metadata. It shows the results of saved integration and leakage checks, along with disagreements between the archive and the standings snapshot. Run `node --test tests/analytics.test.mjs` from `frontend` to reconcile field totals, dataset checksums and blank counts against the source CSVs.

## Homepage data and photography

The 2026 standings and classifications come from the same [Jolpica snapshot](../data/standings_metadata.json). Its results stop at Qatar, Round 22. Its calendar also lists Abu Dhabi, Round 23. The [historical archive](../data/historical/metadata.json) was generated later, on 27 December, and includes that final race. The footer reads the archive and feature metadata separately. The homepage never adds the extra race to Round 22 points, wins or podiums.

The featured races follow an editorial order by circuit ID. Each slide uses the calendar, completed race summary and classification for the same event. The margin comes from the runner-up’s time gap. Positions gained compares the grid and final positions of finished or lapped drivers with a valid grid slot. Team points sum the winning constructor’s Grand Prix results, excluding the sprint. Use the arrows, swipe, or focus a carousel control and press Left or Right. A result link such as `#/results/17` opens that round directly.

The [photography credits](src/layouts/SiteFooter.tsx) link to each original Wikimedia Commons file and licence. The local WebP versions illustrate the venues, drivers and teams across seasons. The [fonts](public/fonts) ship with their SIL Open Font Licences. The original intro is available from **More → Replay intro**.
