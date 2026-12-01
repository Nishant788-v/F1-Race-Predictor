# F1 Race Outcome Prediction & Strategy Simulator

**Current Version:** V0.2 — CSV-Based Driver Management & Analysis System

## Project Overview

This project is an incremental C++ application aimed at building a Formula 1 race outcome prediction and strategy simulation system. Version 0.2 establishes the CSV-backed driver management and championship analysis foundation using object-oriented C++.

> **Note:** Machine learning, race outcome prediction, weather modeling, tyre degradation, pit-stop strategy optimization, and external API integrations are **not yet implemented** in V0.2. They belong to future development milestones.

## Project Objectives

The long-term goal of the system is to simulate and predict Formula 1 race outcomes using realistic race factors—such as driver and constructor performance, circuit characteristics, weather, tyre compounds, pit-stop strategies, qualifying results, and reliability—rather than relying solely on championship points.

To achieve this cleanly, the project is being built incrementally:
1. **V0.1:** Basic C++ OOP driver management system (completed).
2. **V0.2 (Current):** CSV-based driver loading, validation, filtering, and championship analysis.
3. **V0.3 (Next):** Tracks & circuits management.
4. **Future Milestones:** Race simulation, historical F1 data collection, and machine learning integration.

## Technologies Used

### Implemented in V0.2
- **C++17** (Standard Library: `<fstream>`, `<vector>`, `<string>`, `<algorithm>`, `<cctype>`, `<stdexcept>`)
- **Object-Oriented Programming** (`Driver` class separated into `Driver.h` and `Driver.cpp`)
- **CSV File Storage** (`drivers.csv`)
- **CMake** (build configuration via `CMakeLists.txt`) and **g++**

### Planned for Future Versions (Not Yet Implemented)
- **Python**, **FastF1**, **Jolpica API**, and machine learning libraries for historical data preprocessing and race outcome modeling.

## Implemented Features (V0.2)

1. **Show all current-grid drivers** — Displays every driver loaded from `drivers.csv` with car number, name, team, nationality, season points, wins, podiums, and world championships.
2. **Search by full or partial driver name** — Case-insensitive substring search with whitespace trimming and empty-query validation.
3. **Sort drivers by season points** — Orders drivers from highest to lowest season points (breaking ties by wins, podiums, and name).
4. **Show season points leader** — Identifies and displays the current championship points leader.
5. **Show World Champions in the current grid** — Lists active drivers with at least one World Drivers' Championship title and totals the titles represented.
6. **Show drivers for a selected team** — Filters drivers by full constructor/team name (case-insensitive).
7. **Show current-grid summary** — Aggregates active driver count, team count, total season points, wins, podiums, World Champions, and points leader.
8. **Robust CSV loading & input handling** — Validates the 8-column CSV header, detects missing or empty CSV files, skips malformed/incomplete/non-numeric rows with line numbers, and handles invalid menu choices or empty datasets without crashing.
9. **Exit** — Cleanly terminates the application.

## 2026 Data Snapshot (`drivers.csv`)

The included CSV file is a fixed snapshot dated **October 6, 2026**, after the 2026 Bahrain Grand Prix in Malaysia on October 4. It lists the 22 active race drivers across all 11 teams. Yuki Tsunoda is not included because he is a reserve driver, not one of the active 2026 line-up drivers.

The `season_points`, `season_wins`, and `season_podiums` columns all describe the 2026 season through the same snapshot date. Summary totals are calculated from the 22 drivers in this file.

### Data Sources
- [Official 2026 driver roster](https://www.formula1.com/en/drivers) and [full 2026 line-up announcement](https://www.formula1.com/en/latest/article/2026-line-ups-confirmed-in-full-who-is-on-the-grid-for-next-season.3TyLfOUjOwpBKOp3KX1PiS.3TyLfOUjOwpBKOp3KX1PiS) for active drivers, teams, and reserve status.
- [Official 2026 driver standings](https://www.formula1.com/en/results/2026/drivers) for season points.
- [2026 race statistics](https://www.lightsoutblog.com/2026-f1-grand-prix-statistics/) and the [official 2026 Bahrain Grand Prix in Malaysia race result](https://www.formula1.com/en/results/2026/races/1308/bahrain/race-result) for season wins and podiums through October 4.
- [Formula 1 guide to the Drivers' Championship](https://www.formula1.com/en/latest/article/the-beginners-guide-to-the-f1-drivers-championship.53MjXJzTDxQnfxfoCLnxNZ) for career World Drivers' Championship title counts.

### Data Verification Note
The `drivers.csv` dataset is preserved as a **historical mid-season snapshot dated October 6, 2026** (following Round 16, the 2026 Bahrain Grand Prix held at Sepang, Malaysia on October 4, 2026). All 22 driver names, numbers, teams, and championship points match that Round 16 snapshot (e.g., Kimi Antonelli at 320 pts, George Russell at 236 pts, Lewis Hamilton at 214 pts, Charles Leclerc at 191 pts, Lando Norris and Max Verstappen tied at 188 pts, and 16 total wins / 48 total podiums across 16 rounds). Individual career title counts and full win/podium tallies for lower-scoring drivers are retained from the original snapshot; the full 2026 season concluded later in December 2026.

## Project Directory Structure

```text
F1-Race-Predictor/
├── Driver.h          # Driver class declaration
├── Driver.cpp        # Driver class implementation
├── main.cpp          # CSV loader, analysis functions, and menu UI
├── drivers.csv       # 2026 F1 active-grid driver dataset (Oct 6, 2026 snapshot)
├── tests/
│   └── test_v02.cpp  # Automated V0.2 unit and integration tests
├── CMakeLists.txt    # CMake & CTest build configuration (C++17)
├── .gitignore        # Ignores compiled executables and build/
└── README.md         # Project documentation
```

## Prerequisites

- A C++17-compatible compiler (such as **g++** / MinGW on Windows, GCC on Linux, or Clang on macOS).
- **CMake 3.10+** (optional, if building via CMake).

## Compilation Instructions

### Option 1: Compile with `g++`
From the repository root directory:

```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic main.cpp Driver.cpp -o F1RacePredictor
```

On Windows with MinGW:

```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic main.cpp Driver.cpp -o F1RacePredictor.exe
```

### Option 2: Compile with `CMake`
From the repository root directory:

```sh
cmake -S . -B build
cmake --build build
```

CMake automatically copies `drivers.csv` into the `build/` directory.

## Execution Instructions

Ensure `drivers.csv` is present in the working directory where you launch the executable.

### Run after `g++` build
Linux / macOS:
```sh
./F1RacePredictor
```

Windows:
```sh
.\F1RacePredictor.exe
```

### Run after `CMake` build
```sh
cd build
./F1RacePredictor
```
(On Windows, run `.\F1RacePredictor.exe` or `.\Debug\F1RacePredictor.exe` depending on your generator.)

## Testing Instructions

### Automated Tests with `g++`
```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN tests/test_v02.cpp main.cpp Driver.cpp -o test_v02
./test_v02
```

### Automated Tests with `CMake` / `CTest`
```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Example Application Usage

```text
Loaded 22 drivers from drivers.csv.

=== F1 Race Analysis System (Version 0.2) ===
1. Show all current-grid drivers
2. Search by full or partial driver name
3. Sort drivers by season points
4. Show season points leader
5. Show World Champions in the current grid
6. Show drivers for a selected team
7. Show current-grid summary
8. Exit
Choose an option: 4
2026 season points leader:
#12 | Kimi Antonelli | Mercedes | Italian | Season points: 320 | Wins: 8 | Podiums: 13 | World titles: 0

=== F1 Race Analysis System (Version 0.2) ===
...
Choose an option: 6
Enter a team name (for example, Mercedes): Mercedes
#63 | George Russell | Mercedes | British | Season points: 236 | Wins: 3 | Podiums: 8 | World titles: 0
#12 | Kimi Antonelli | Mercedes | Italian | Season points: 320 | Wins: 8 | Podiums: 13 | World titles: 0

=== F1 Race Analysis System (Version 0.2) ===
...
Choose an option: 7
Current-grid summary (2026 snapshot):
Active drivers: 22
Teams: 11
Season points: 1795
Season wins: 16
Season podiums: 48
World Champions: 4
Points leader: Kimi Antonelli (320 points)
```

## Current Limitations

- **Static local dataset:** Reads only from a fixed local `drivers.csv` file (`number,name,team,nationality,season_points,season_wins,season_podiums,world_championships`) in the current working directory.
- **Simple CSV parser:** Splits strictly on commas and does not support quoted fields containing embedded commas.
- **In-memory sorting:** Option 3 changes the order of drivers in memory for the current session only and does not write back to `drivers.csv`.
- **Exact team name matching:** Option 6 ignores capitalization and leading/trailing spaces, but expects the full team name (e.g., `Red Bull Racing`, `Haas F1 Team`).
- **Driver-only scope:** Circuits, weather, tyre degradation, pit stops, race simulations, and outcome predictions are not implemented in V0.2.

## Future Development Roadmap

- **V0.3 — Tracks & Circuits Management** (planned next): Introduce a `Circuit` / track management system and circuit attributes.
- **Race & Strategy Simulation** (planned): Model race conditions, tyre compounds/degradation, pit-stop strategies, and reliability/DNFs.
- **Data Pipeline & Machine Learning** (planned): Integrate Python, FastF1, and Jolpica API historical data with ML models for race outcome prediction.
