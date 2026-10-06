# F1 Race Analysis System — Version 0.1

A beginner C++ command-line program for displaying and searching example F1 driver data, sorting drivers by championship points, and showing the leader.

In this version, the example `Driver` objects are created directly in `main.cpp`. `drivers.csv` is included as the external dataset, but the program does not read it yet. CSV loading is the planned Version 0.2 step.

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

## Run

```sh
./F1RacePredictor
```

On Windows with MinGW, run `F1RacePredictor.exe` instead.

Search uses an exact, case-sensitive full-name match. Sorting is from highest points to lowest and changes the in-memory vector's order for the rest of that run.
