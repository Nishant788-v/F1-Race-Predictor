# F1 Race Analysis System - Version 0.2

A beginner-friendly C++ command-line project that loads the current Formula 1 driver grid from a CSV file and provides simple race-season analysis.

## Features

1. Show all active-grid drivers
2. Search by a full or partial driver name (case-insensitive)
3. Sort drivers by 2026 season points
4. Show the 2026 season points leader
5. List current-grid World Champions and their title counts
6. Show the drivers for a selected team
7. Show a summary of the current grid and its 2026 season statistics
8. Exit

## 2026 data snapshot

The CSV is a fixed snapshot dated **October 6, 2026**, after the 2026 Bahrain Grand Prix in Malaysia on October 4. It lists the 22 active race drivers across all 11 teams. Yuki Tsunoda is not included because he is a reserve driver, not one of the active 2026 line-up drivers.

The `season_points`, `season_wins`, and `season_podiums` columns all describe the 2026 season through the same snapshot date. Summary totals are calculated from the 22 drivers in this file.

### Sources

- [Official 2026 driver roster](https://www.formula1.com/en/drivers) and [full 2026 line-up announcement](https://www.formula1.com/en/latest/article/2026-line-ups-confirmed-in-full-who-is-on-the-grid-for-next-season.3TyLfOUjOwpBKOp3KX1PiS.3TyLfOUjOwpBKOp3KX1PiS) for active drivers, teams, and reserve status.
- [Official 2026 driver standings](https://www.formula1.com/en/results/2026/drivers) for season points.
- [2026 race statistics](https://www.lightsoutblog.com/2026-f1-grand-prix-statistics/) and the [official 2026 Bahrain Grand Prix in Malaysia race result](https://www.formula1.com/en/results/2026/races/1308/bahrain/race-result) for season wins and podiums through October 4.
- [Formula 1 guide to the Drivers' Championship](https://www.formula1.com/en/latest/article/the-beginners-guide-to-the-f1-drivers-championship.53MjXJzTDxQnfxfoCLnxNZ) for career World Drivers' Championship title counts.

## How CSV loading works

`main.cpp` opens `drivers.csv` with `std::ifstream`. It skips the first line because that line contains the column names. It then reads the file one line at a time. A `std::stringstream` and `std::getline` split each row at commas. The numeric fields are converted from text to integers with `std::stoi`, then used to construct a `Driver` object in a `std::vector<Driver>`.

This is a deliberately simple CSV reader. The current file has no quoted commas inside values.

## Compile with g++

From this folder, run:

```sh
g++ -std=c++17 main.cpp Driver.cpp -o F1RacePredictor
```

## Compile with CMake

```sh
cmake -S . -B build
cmake --build build
```

CMake copies `drivers.csv` into the build folder so the program can find the data when launched there.

## Run

From this folder:

```sh
./F1RacePredictor
```

On Windows with MinGW, run `F1RacePredictor.exe`.

Team search expects the full team name but ignores capitalization. Sorting changes the order of the in-memory driver vector until the program exits.
