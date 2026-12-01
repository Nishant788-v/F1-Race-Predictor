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
