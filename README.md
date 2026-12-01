# F1 Race Outcome Prediction & Strategy Simulator

**Current Version:** V0.3 — Tracks & Circuits Management + Driver Analysis System

## Project Vision

This project is an incremental C++ application aimed at building a Formula 1 race outcome prediction and strategy simulation system. The long-term objective is to predict race outcomes using driver performance, constructor/car strength, circuit characteristics, historical race results, weather conditions, tyre compounds and degradation, pit-stop strategies, qualifying performance, and reliability/DNFs—rather than relying solely on championship standings.

> **Note:** Machine learning, Python data pipelines, FastF1/Jolpica API integrations, weather modeling, tyre degradation, pit-stop strategy optimization, and race simulation are **not yet implemented** in V0.3. They belong to future development milestones.

## Architecture

The application follows a modular, object-oriented C++17 design with independent domain classes coordinated by `main.cpp`:

- **Driver Module (`Driver.h`, `Driver.cpp`)**: Encapsulates driver identity and season/career statistics (`number`, `name`, `team`, `nationality`, `seasonPoints`, `seasonWins`, `seasonPodiums`, `worldChampionships`).
- **Circuit Module (`Circuit.h`, `Circuit.cpp`)**: Encapsulates circuit characteristics (`circuitId`, `circuitName`, `location`, `country`, `trackLengthKm`, `numberOfLaps`, `raceDistanceKm`, `firstGrandPrix`).
- **Application Coordinator (`main.cpp`)**: Provides shared CSV loading/validation utilities (`openCsvAndValidateHeader`, `splitCsvRow`, `parseNonNegativeInt`, `parsePositiveInt`, `parsePositiveDouble`), driver and circuit analysis functions, and the unified 14-option terminal menu.
- **Automated Tests (`tests/test_v02.cpp`, `tests/test_v03.cpp`)**: Lightweight C++17 test suites integrated with CTest via `CMakeLists.txt`.

## Technologies Used

### Implemented in V0.3
- **C++17** (Standard Library: `<fstream>`, `<vector>`, `<string>`, `<algorithm>`, `<iomanip>`, `<cctype>`, `<cmath>`, `<stdexcept>`)
- **Object-Oriented Programming** (separate `Driver` and `Circuit` classes)
- **CSV Structured Storage** (`drivers.csv` and `circuits.csv`)
- **CMake & CTest** (`CMakeLists.txt`) and **g++**

### Planned for Future Versions (Not Yet Implemented)
- **Python**, **FastF1**, **Jolpica API**, and machine learning libraries for historical race data collection, preprocessing, and outcome prediction.

## Implemented Features

### Driver Management (V0.2)
1. **Show all drivers** — Displays every driver loaded from `drivers.csv`.
2. **Search driver** — Case-insensitive full or partial name search with whitespace trimming and empty-query validation.
3. **Sort drivers by points** — Orders drivers from highest to lowest season points (breaking ties by wins, podiums, and name).
4. **Show championship leader** — Identifies and displays the current championship points leader.
5. **Show World Champions** — Lists active-grid World Champions and totals represented titles.
6. **Filter drivers by team** — Filters drivers by full constructor/team name (case-insensitive).
7. **Driver championship summary** — Aggregates active drivers, teams, season points, wins, podiums, World Champions, and points leader.

### Circuit Management (V0.3)
8. **Show all circuits** — Displays all circuits loaded from `circuits.csv` with full details.
9. **Search circuit** — Case-insensitive full or partial circuit name search.
10. **Filter circuits by country** — Displays all circuits located in a selected country (case-insensitive full country name).
11. **Sort circuits by track length** — Sorts circuits in either ascending (`1`/`asc`) or descending (`2`/`desc`) order by track length (km).
12. **Show longest and shortest circuits** — Identifies and displays both the longest and shortest circuits on the calendar.
13. **Circuit summary** — Calculates total circuits, unique countries represented, average track length (km), longest circuit, and shortest circuit from the loaded CSV data.

### Reliability & Error Handling
- Detects missing CSV files, empty files, and invalid CSV headers.
- Skips malformed, incomplete, extra-column, empty-field, negative, non-numeric, or out-of-range CSV records with line numbers.
- Handles empty datasets, empty search queries, invalid sort orders, and invalid menu choices (`1`–`14`) gracefully without crashing.

## Directory Structure

```text
F1-Race-Predictor/
├── Driver.h            # Driver class declaration
├── Driver.cpp          # Driver class implementation
├── Circuit.h           # Circuit class declaration
├── Circuit.cpp         # Circuit class implementation
├── main.cpp            # Shared CSV utilities, analysis logic, and V0.3 menu UI
├── drivers.csv         # 2026 F1 active-grid driver dataset (Oct 6, 2026 snapshot)
├── circuits.csv        # 2026 F1 23-round circuit calendar dataset
├── tests/
│   ├── test_v02.cpp    # Automated V0.2 driver & CSV tests
│   └── test_v03.cpp    # Automated V0.3 circuit & integration tests
├── CMakeLists.txt      # CMake & CTest build configuration (C++17)
├── .gitignore          # Ignores compiled executables and build/
└── README.md           # Project documentation
```

## Dataset Sources & Verification

### 1. `drivers.csv` (22 Drivers — Historical Snapshot: October 6, 2026)
Preserved as a fixed mid-season snapshot dated **October 6, 2026**, following Round 16 (the 2026 Bahrain Grand Prix held at Sepang, Malaysia on October 4, 2026). All 22 active race drivers across 11 teams, car numbers, teams, and standings points match that Round 16 snapshot (16 total wins and 48 total podiums across 16 rounds). Individual career title counts and lower-order tally details are retained from the original snapshot; the full 2026 season concluded later in December 2026.

- [Official 2026 driver roster](https://www.formula1.com/en/drivers) and [2026 line-ups confirmation](https://www.formula1.com/en/latest/article/2026-line-ups-confirmed-in-full-who-is-on-the-grid-for-next-season.3TyLfOUjOwpBKOp3KX1PiS.3TyLfOUjOwpBKOp3KX1PiS)
- [Official 2026 driver standings](https://www.formula1.com/en/results/2026/drivers)
- [Official 2026 Bahrain Grand Prix in Malaysia result](https://www.formula1.com/en/results/2026/races/1308/bahrain/race-result)

### 2. `circuits.csv` (23 Circuits — 2026 F1 Season Calendar Snapshot: December 1, 2026)
Contains the 23 circuits that hosted rounds on the revised 2026 FIA Formula One World Championship calendar (`circuit_id,circuit_name,location,country,track_length_km,number_of_laps,race_distance_km,first_grand_prix`):
- Originally scheduled early-season races in Sakhir (Bahrain) and Jeddah (Saudi Arabia) were cancelled on March 14, 2026; **Sepang International Circuit** (Kuala Lumpur, Malaysia) replaced Round 16 on October 2–4, 2026 (branded as the Bahrain Grand Prix in Malaysia), resulting in a 23-round season.
- Includes Madrid's debut street circuit (**Madring**, first Grand Prix 2026) alongside Barcelona-Catalunya.
- Verified against official [Formula 1](https://www.formula1.com) circuit specifications and [FIA](https://www.fia.com) 2026 calendar data.

## Prerequisites

- A C++17-compatible compiler (`g++` / MinGW on Windows, GCC on Linux, or Clang on macOS).
- **CMake 3.10+** (optional, for CMake/CTest builds).

## Compilation Instructions

### Option 1: Compile with `g++`
From the repository root directory:

```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic main.cpp Driver.cpp Circuit.cpp -o F1RacePredictor
```

On Windows with MinGW:

```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic main.cpp Driver.cpp Circuit.cpp -o F1RacePredictor.exe
```

### Option 2: Compile with `CMake`
```sh
cmake -S . -B build
cmake --build build
```

CMake automatically copies `drivers.csv` and `circuits.csv` into `build/`.

## Execution Instructions

Ensure both `drivers.csv` and `circuits.csv` are present in the current working directory when launching the executable.

Linux / macOS:
```sh
./F1RacePredictor
```

Windows:
```sh
.\F1RacePredictor.exe
```

## Testing Instructions

### Automated Tests with `g++`
```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN tests/test_v02.cpp main.cpp Driver.cpp Circuit.cpp -o test_v02
./test_v02

g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN tests/test_v03.cpp main.cpp Driver.cpp Circuit.cpp -o test_v03
./test_v03
```

### Automated Tests with `CMake` / `CTest`
```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Current Limitations

- **Static local CSV snapshots:** Reads fixed local `drivers.csv` and `circuits.csv` files from the working directory; no live API syncing or file writing.
- **Simple comma-delimited parser:** Assumes field values do not contain embedded commas inside quotes.
- **In-memory sorting:** Sorting drivers (Option 3) or circuits (Option 11) updates only the in-memory vectors for the active session.
- **Full-name matching for filters:** Team filter (Option 6) and country filter (Option 10) are case-insensitive and trimmed, but require the full team or country name.
- **No simulation or prediction yet:** Weather, tyre compounds, pit stops, qualifying, race simulation, and ML prediction are not yet implemented.

## Future Development Roadmap

- **V0.1 (Completed):** Basic C++ OOP driver management system.
- **V0.2 (Completed):** CSV-based driver loading, validation, filtering, and championship analysis.
- **V0.3 (Current):** Tracks & circuits management (`Circuit` class, `circuits.csv`, search, country filter, sorting, extremes, and summary).
- **V0.4+ (Planned):** Race & strategy simulation (circuit-driver modeling, tyres, pit stops, weather, reliability).
- **Future Milestones (Planned):** Python historical data pipeline (FastF1, Jolpica API) and machine learning race outcome prediction.
