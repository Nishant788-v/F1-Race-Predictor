# Historical Data Infrastructure (V0.5)

V0.5 gives PodiumPredict a reproducible historical race-results dataset for future feature engineering, machine learning, and Monte Carlo simulation. It deliberately does **not** implement an ML model, simulation engine, database, or frontend change.

## Why a separate dataset?

V0.4 stores one selected season in files such as `data/race_results/round_01_results.csv`. Every season has a round 1. V0.5 gives each season its own folder and uses `(season, round, driver_id)` as the unique key for each result. A driver's name, car number or team can change between races, so use the source IDs for joins.

The C++ CLI and React application continue reading their existing V0.4 files. The historical builder never updates or deletes those files.

## Directory layout

```text
data/historical/
├── driver_race_results.csv             # All selected seasons, one driver result per row
├── metadata.json                       # Source, generation time, and per-season counts
└── seasons/
    └── 2022/
        ├── driver_race_results.csv     # One season only
        └── race_calendar.csv           # Validated calendar used for that season
```

The same two files are written for 2023, 2024, 2025, and 2026 when requested.

## Prerequisites and PowerShell commands

Run these commands from the repository root in PowerShell with Python 3.10 or newer. The builder uses only the standard library. The tests run offline. The full rebuild requires access to Jolpica.

```powershell
python --version
python -m unittest discover -s scripts -p "test_*.py" -v
python scripts\build_historical_dataset.py --seasons 2022 2023 2024 2025 2026
Get-Content data\historical\metadata.json
```

To build a small, reproducible subset while learning the pipeline:

```powershell
python scripts\build_historical_dataset.py --seasons 2022 2023 --output-dir build\history-sample
```

Rebuilding replaces the dataset after validation. Keep personal files outside the output folder. The builder refuses to remove existing seasons or driver keys and stops if unexpected files are present. For source corrections that remove a driver, build to a separate directory and compare the two snapshots.

## Verified snapshot on 27 December 2026

| Season | Calendar races | Races with results | Driver results | Driver IDs | Constructor IDs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022 | 22 | 22 | 440 | 22 | 10 |
| 2023 | 22 | 22 | 440 | 22 | 10 |
| 2024 | 24 | 24 | 479 | 24 | 10 |
| 2025 | 24 | 24 | 479 | 21 | 10 |
| 2026 | 23 | 23 | 506 | 25 | 11 |
| All seasons | 115 | 115 | 2,344 | 34 | 14 |

The totals count distinct IDs across seasons. A constructor rebrand can have a different ID. The 2024 Australian and 2025 Spanish Grands Prix each had 19 result rows in Jolpica. The builder keeps those fields as supplied, without assuming a fixed grid size.

Independent calendar and results requests confirmed the season totals. All 17 columns matched the downloaded responses. There were zero duplicate keys, zero missing required values and 440 blank display times. Both a replay of the saved responses and a fresh live download produced 11 byte-identical CSV files. Only the metadata generation time changed. These counts describe this snapshot and are never used as validation thresholds.

## Dataset schema

All CSV files use UTF-8, a header and LF line endings. Results are sorted by numeric season, numeric round and driver ID.

| Field | Meaning |
| --- | --- |
| `season`, `round` | F1 season and race round; together identify a race. |
| `race_date`, `race_name`, `circuit_id` | Race context copied from the validated season calendar. |
| `driver_id`, `driver_name` | Jolpica's stable driver identifier and display name. |
| `constructor_id`, `constructor_name` | Jolpica constructor identifier and display name. |
| `car_number`, `grid` | Entered car number and starting-grid position. |
| `finish_position`, `position_text` | Positive classification order and the source display value. Use `status` to distinguish retirements. |
| `laps`, `status`, `points`, `finish_time` | Result outcome. `finish_time` is blank where Jolpica supplies no classified time. |

Read season, round, car number, grid, finish position and laps as integers. Grid and laps may be zero. Points are non-negative decimals. Dates use YYYY-MM-DD. Treat IDs, names, status, position text and finish time as strings. The time can be an elapsed time, a gap or blank. Never convert a blank to a zero-second finish.

## Source, validation, and reliability

The [Jolpica F1 API](https://api.jolpi.ca/ergast/f1/) supplies `{season}.json` and `{season}/results.json?limit=100&offset=...`. Only Grand Prix results are included. Sprint results and championship adjustments can make season standings differ from the sum of these points.

The calendar must contain the advertised number of consecutive rounds, with valid dates in the requested season. The builder advances by the number of driver rows received because a page can end in the middle of a race. It checks each offset, the stable total, race identity, driver keys and classification positions. Races dated before the current UTC day must have results. Same-day races may still be pending. A delayed or cancelled past event still on the source calendar will block publication until reviewed.

Requests use a 20-second socket timeout and up to three retries for transient network errors, HTTP 429 and server errors. The wait doubles after each failure. A longer `Retry-After` takes precedence. Delays over five minutes stop the run so you can retry later.

The builder reads every staged CSV and the metadata back before publication. It moves an existing dataset to `data/.historical.backup`, then renames the staged directory into place. Each rename is atomic. Between renames a reader can briefly see no directory. Run one writer at a time. A failed second rename triggers rollback. After a hard interruption, inspect the backup and restore it if the destination is absent. The builder refuses to overwrite a leftover backup.

## Limitations and ML path

- Jolpica is a results API, not live timing or telemetry. This dataset has no tyre, weather, lap-by-lap, pit-stop, or qualifying features.
- Upstream corrections can change future downloads. Archive the CSVs with their metadata to reproduce an experiment. The UTC generation timestamp changes on rebuild.
- V0.5 does not run from the React UI or C++ menu, by design. It prevents the interactive application from silently downloading a training dataset.

Each row is one driver's outcome in one race. V0.6 can create features using only earlier races (rolling points, grid performance, circuit history, constructor form) and split train/test data by time to avoid leaking a race's future outcome into a prediction.
