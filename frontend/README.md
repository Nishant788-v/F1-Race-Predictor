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

## Homepage data and photography

The 2026 standings and classifications come from the same [Jolpica snapshot](../data/standings_metadata.json). Its results stop at Qatar, Round 22. Its calendar also lists Abu Dhabi, Round 23. The [historical archive](../data/historical/metadata.json) was generated later, on 27 December, and includes that final race. The footer reads the archive and feature metadata separately. The homepage never adds the extra race to Round 22 points, wins or podiums.

The featured races follow an editorial order by circuit ID. Each slide uses the calendar, completed race summary and classification for the same event. The margin comes from the runner-up’s time gap. Positions gained compares the grid and final positions of finished or lapped drivers with a valid grid slot. Team points sum the winning constructor’s Grand Prix results, excluding the sprint. Use the arrows, swipe, or focus a carousel control and press Left or Right. A result link such as `#/results/17` opens that round directly.

The [photography credits](src/layouts/SiteFooter.tsx) link to each original Wikimedia Commons file and licence. The local WebP versions illustrate the venues, drivers and teams across seasons. The [fonts](public/fonts) ship with their SIL Open Font Licences. The original intro is available from **More → Replay intro**.
