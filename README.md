# F1 Race Outcome Prediction & Strategy Simulator

**Current Version:** V0.6.8 — Driver consistency

[Feature guide and worked examples](FEATURE_ENGINEERING.md) · [Driver form](data/features/driver_form_features.csv) · [Constructor strength](data/features/constructor_features.csv) · [Circuit history](data/features/circuit_features.csv)

PodiumPredict has eight offline feature builders for Python 3.11+ with the packages in
`requirements-features.txt`. Driver and constructor form use up to five earlier GPs.
Circuit history uses every earlier visit by that driver or constructor to that circuit
since 2022. Each CSV has one pre-race row per driver and GP. Only a command with
no arguments rebuilds its feature pair. Filters and `--preview` read saved data.
The five new datasets add 46 features, bringing the total to 68 across separate CSVs.

| Dataset | What the pre-race history measures |
| --- | --- |
| [Reliability](data/features/reliability_features.csv) | Retirements, finish streaks and identified causes |
| [Starting grid](data/features/grid_features.csv) | Eligible starting positions, spread and front-row rates |
| [Racecraft](data/features/racecraft_features.csv) | Net grid-to-finish changes |
| [Teammates](data/features/teammate_features.csv) | Comparable finishes, starts and points against previous teammates |
| [Consistency](data/features/consistency_features.csv) | Finish and points variation, median and range |

```powershell
python scripts/build_driver_form_features.py --preview
python scripts/build_driver_form_features.py --driver norris --season 2025
python scripts/build_constructor_features.py
python scripts/build_constructor_features.py --preview
python scripts/build_constructor_features.py --team mclaren --season 2025
python scripts/build_circuit_features.py
python scripts/build_circuit_features.py --preview
python scripts/build_circuit_features.py --driver norris --season 2025
python scripts/build_circuit_features.py --circuit monaco --all
python scripts/build_circuit_features.py --driver max_verstappen --circuit suzuka
python scripts/build_reliability_features.py --driver norris --season 2025
python scripts/build_grid_features.py --driver max_verstappen --season 2025
python scripts/build_racecraft_features.py --driver hamilton --season 2025
python scripts/build_teammate_features.py --team mclaren --season 2025
python scripts/build_consistency_features.py --driver leclerc --season 2025
```

## Pre-race feature visualizations

Explore 68 features from 2,344 driver results across 115 Grands Prix. The chart compares average correlation magnitude across eight groups. Its diagonal compares distinct features within each group.

![Mean absolute Pearson correlations across PodiumPredict feature groups](data/visualizations/pearson_group_heatmap.png)

[Chart gallery and interpretation](data/visualizations/README.md) · [Strongest signed pairs](data/visualizations/strongest_absolute_correlations.png) · [Offline correlation explorer](data/visualizations/correlation_explorer.html)

Download the HTML file and open it locally to switch methods, search features and inspect exact values. No server is required.

## Project Vision

This project is an incremental C++ and Python application aimed at building a Formula 1 race outcome prediction and strategy simulation system. The long-term objective is to predict race outcomes using driver performance, constructor strength, circuit characteristics, historical race results, weather conditions, tyre compounds, pit-stop strategies, qualifying performance, and reliability/DNFs.

> **Scope Note:** V0.4 provides automatically updated standings, race calendars, and completed race results via the Jolpica F1 API. **Live timing**, race simulation, tyre degradation modeling, and machine learning prediction are **not yet implemented** and belong to future milestones.

## Architecture

The application combines a modular C++17 terminal interface with a standard-library Python API integration module:

- **Driver Module (`Driver.h`, `Driver.cpp`)**: Encapsulates driver identity and season/career statistics for the local snapshot (`drivers.csv`).
- **Circuit Module (`Circuit.h`, `Circuit.cpp`)**: Encapsulates circuit characteristics for the local snapshot (`circuits.csv`).
- **Python Data Integration (`scripts/update_standings.py`, `scripts/fetch_race_results.py`)**: Fetches and validates Jolpica F1 API data, stages a complete update, revalidates its generated artifacts, then publishes live driver standings, constructor standings, race calendars, completed race results, and update metadata.
- **Historical Data Builder (`scripts/build_historical_dataset.py`)** stores one row per driver per Grand Prix in `data/historical/`. The [verified 2022–2026 snapshot](HISTORICAL_DATA.md) covers 115 races and 2,344 driver results.
- **C++ Coordinator (`main.cpp`)**: Coordinates local CSV driver/circuit analysis (Options 1–13), triggers Python data updates for a user-selected season (Option 14), reads generated live standings/race files (Options 15–18), and continues working offline with local CSV data if the API is unavailable.
- **Automated Tests**:
  - Python tests for the updater, historical builder and features use `unittest`. Independent calculations check every saved feature against the archive.
  - C++ tests (`tests/test_v02.cpp`, `tests/test_v03.cpp`, `tests/test_v04.cpp`) using standard C++ assertions and CTest integration.

## Technologies Used

### Implemented through V0.5
- **C++17** (Standard Library only; no external C++ libraries)
- **Python 3** (Standard Library only: `urllib.request`, `json`, `csv`, `argparse`, `datetime`, `pathlib`, `unittest`)
- **Jolpica F1 API** (`https://api.jolpi.ca/ergast/f1/`)
- **CSV & JSON Storage** (`drivers.csv`, `circuits.csv`, `data/`)
- **CMake & CTest** (`CMakeLists.txt`) and **g++**

### Offline features (V0.6)
- Pandas groups and shifts race results before calculating rolling or expanding statistics. NumPy helps validate numeric inputs and outputs.

### Planned for Future Versions (Not Yet Implemented)
- Race & strategy simulation engine, FastF1 telemetry/tyre/weather integration, and machine learning outcome prediction.

## Jolpica API Endpoints Used

- Driver standings: `https://api.jolpi.ca/ergast/f1/{season}/driverStandings.json`
- Constructor standings: `https://api.jolpi.ca/ergast/f1/{season}/constructorStandings.json`
- Season race calendar: `https://api.jolpi.ca/ergast/f1/{season}.json`
- Completed race results (paginated): `https://api.jolpi.ca/ergast/f1/{season}/results.json?limit=100&offset={offset}`

`{season}` supports `'current'` or a 4-digit year (e.g., `2026`, `2025`, `2024`).

## Implemented Features

### Driver Management — Local CSV (V0.2)
1. **Show all drivers**
2. **Search driver** (case-insensitive full or partial name)
3. **Sort drivers by points** (with deterministic tie-breakers)
4. **Show championship leader**
5. **Show World Champions**
6. **Filter drivers by team**
7. **Driver championship summary**

### Circuit Management — Local CSV (V0.3)
8. **Show all circuits**
9. **Search circuit** (case-insensitive full or partial name)
10. **Filter circuits by country**
11. **Sort circuits by track length** (ascending or descending)
12. **Show longest and shortest circuits**
13. **Circuit summary** (total circuits, countries, average track length, extremes)

### Automated Live Data & Standings — Jolpica API (V0.4)
14. **Update championship data** — Prompts for a target season (`current` or 4-digit year), validates input, invokes `scripts/update_standings.py`, stages and validates every generated artifact before publishing, and reloads the generated files. On network/API failure, the existing generated data remains unchanged and local CSV features continue to work.
15. **Show current driver standings** — Displays `data/live_driver_standings.csv`.
16. **Show constructor standings** — Displays `data/live_constructor_standings.csv`.
17. **Show completed race results** — Displays round-by-round winners and race summaries from `data/race_results/completed_races.csv`.
18. **Show last successful update time** — Displays API source, season, round, record counts, and UTC timestamp from `data/standings_metadata.json`.
19. **Exit**

## Directory Structure

```text
F1-Race-Predictor/
├── Driver.h
├── Driver.cpp
├── Circuit.h
├── Circuit.cpp
├── main.cpp
├── drivers.csv                        # Preserved historical snapshot (Oct 6, 2026)
├── circuits.csv                       # Preserved 2026 F1 23-round circuit dataset
├── scripts/
│   ├── update_standings.py            # Fetches & validates live standings + metadata
│   ├── fetch_race_results.py          # Fetches calendar & paginated race results
│   ├── build_historical_dataset.py    # Builds the multi-season dataset
│   ├── build_driver_form_features.py  # Recent driver form
│   ├── build_constructor_features.py  # Recent team form
│   ├── build_circuit_features.py      # Driver and team circuit history
│   ├── build_reliability_features.py  # Starts, finishes and retirement causes
│   ├── build_grid_features.py         # Starting grid history
│   ├── build_racecraft_features.py    # Net position changes
│   ├── build_teammate_features.py     # Comparable pairs per constructor and GP
│   ├── build_consistency_features.py  # Finish and points dispersion
│   ├── feature_common.py              # Shared validation, publication and preview
│   ├── feature_checks.py              # Shared test helpers
│   ├── test_*_features.py             # Builder tests and independent calculations
│   ├── test_build_historical_dataset.py
│   └── test_update_standings.py       # Python unit tests (mocked API & edge cases)
├── data/
│   ├── historical/                    # Combined results, metadata and seasons/<year>/
│   ├── features/                      # Pre-race CSVs and their JSON manifests
│   ├── live_driver_standings.csv      # Generated live driver standings
│   ├── live_constructor_standings.csv # Generated live constructor standings
│   ├── standings_metadata.json        # API source, season, round, UTC timestamp
│   └── race_results/
│       ├── race_calendar.csv          # Season race schedule
│       ├── completed_races.csv        # Completed race winners summary
│       └── round_XX_results.csv       # Full classification per completed round
├── tests/
│   ├── test_v02.cpp                   # Automated V0.2 tests
│   ├── test_v03.cpp                   # Automated V0.3 tests
│   └── test_v04.cpp                   # Automated V0.4 C++ integration tests
├── CMakeLists.txt
├── .gitignore
└── README.md
```

## Prerequisites

- A C++17-compatible compiler (`g++` / MinGW on Windows, GCC on Linux, or Clang on macOS).
- **Python 3.10+** available as `python` on `PATH` (for fetching live Jolpica API updates).
- **CMake 3.10+** (optional, for CMake/CTest builds).

## Compilation Instructions

### Compile with `g++`
Windows (MinGW):
```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic main.cpp Driver.cpp Circuit.cpp -o F1RacePredictor.exe
```

Linux / macOS:
```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic main.cpp Driver.cpp Circuit.cpp -o F1RacePredictor
```

### Compile with `CMake`
```sh
cmake -S . -B build
cmake --build build
```

## Execution Instructions

### 1. Update live F1 data via Python (optional standalone step)
```sh
python scripts/update_standings.py --season current
```
Or target a specific season (e.g., `2025`):
```sh
python scripts/update_standings.py --season 2025
```
To fetch only calendar and race results:
```sh
python scripts/fetch_race_results.py --season 2026
```

### 1a. Build the V0.5 historical dataset
```powershell
python scripts/build_historical_dataset.py --seasons 2022 2023 2024 2025 2026
```

This downloads only source-confirmed results, validates them before publication, and replaces `data/historical/` as one staged dataset. See [HISTORICAL_DATA.md](HISTORICAL_DATA.md) for the schema, limitations, and validation details.

### 2. Run the C++ application
From the repository root directory:
```sh
.\F1RacePredictor.exe
```
(On Linux/macOS: `./F1RacePredictor`)

## Testing Instructions

### Python Automated Tests

The full suite needs the [feature dependencies](FEATURE_ENGINEERING.md#powershell-setup). The V0.4 and V0.5 scripts still use only the standard library.

```sh
python -m unittest discover -s scripts -p "test_*.py" -v
```

### C++ Automated Tests (`g++`)
```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN tests/test_v02.cpp main.cpp Driver.cpp Circuit.cpp -o test_v02.exe
.\test_v02.exe

g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN tests/test_v03.cpp main.cpp Driver.cpp Circuit.cpp -o test_v03.exe
.\test_v03.exe

g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN tests/test_v04.cpp main.cpp Driver.cpp Circuit.cpp -o test_v04.exe
.\test_v04.exe
```

### CMake / CTest
```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

### Continuous Integration

GitHub Actions runs the Python test suite, CMake configure/build, and CTest on every push and pull request. The workflow is defined in `.github/workflows/ci.yml`.

## Current Limitations

- **Not live timing:** Data is refreshed on demand from the Jolpica F1 API (completed sessions and standings), not real-time race telemetry or live timing streams.
- **Python CLI dependency for updates:** Option 14 requires `python` on `PATH` and network access to `api.jolpi.ca`; when unavailable, Options 1–13 continue working using local CSV data.
- **Static historical snapshots preserved:** `drivers.csv` (Oct 6, 2026 snapshot) and `circuits.csv` (2026 calendar) remain untouched by API updates.
- **No simulation or ML yet:** Race simulation, weather, tyre degradation, pit-stop optimization, and outcome prediction are planned for future versions.

## Future Development Roadmap

- **V0.1 (Completed):** Basic C++ OOP driver management system.
- **V0.2 (Completed):** CSV-based driver loading, validation, filtering, and championship analysis.
- **V0.3 (Completed):** Tracks & circuits management (`Circuit` class and `circuits.csv`).
- **V0.4 (Completed):** Automated F1 data integration via Python + Jolpica F1 API (`live_driver_standings.csv`, `live_constructor_standings.csv`, `race_results/`, `standings_metadata.json`).
- **V0.5 (Completed):** Historical race results for 2022–2026.
- **V0.6.1 (Completed):** Pre-race driver form features and read-only terminal previews.
- **V0.6.2 (Completed):** Constructor strength from prior race totals, positions, wins, podiums and retirement rates.
- **V0.6.3 (Completed):** Circuit history for drivers and constructors, including eligible grid-to-finish changes.
- **V0.6.4 (Completed):** Driver and team reliability analysis.
- **V0.6.5 (Completed):** Starting grid performance.
- **V0.6.6 (Completed):** Racecraft and net position changes.
- **V0.6.7 (Completed):** Teammate comparisons.
- **V0.6.8 (Current):** Driver consistency.
