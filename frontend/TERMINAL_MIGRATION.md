# Terminal-to-web functionality map

The C++ terminal application remains the source implementation for all of these operations. The web interface is additive and does not launch, replace, or require the terminal executable.

| Terminal option | Existing terminal operation | Web location | Status / limitation |
| --- | --- | --- | --- |
| 1 | Show all local drivers | Drivers | Implemented: all `drivers.csv` rows are shown. |
| 2 | Search local drivers by name | Drivers search | Implemented: searches name, team, and nationality. |
| 3 | Sort drivers by season points | Drivers sort | Implemented: points, wins, and name sort choices. |
| 4 | Show local season points leader | Overview / Drivers | Implemented: overview leader card and sorted driver records use local/live data as labelled. |
| 5 | Show World Champions | Drivers | Implemented: World Champions filter and title count from `drivers.csv`. |
| 6 | Filter local drivers by team | Drivers team filter | Implemented. |
| 7 | Local driver championship summary | Drivers summary strip | Implemented: active drivers, teams, points, and champions use `drivers.csv`. |
| 8 | Show all local circuits | Circuits | Implemented: all `circuits.csv` rows are shown. |
| 9 | Search circuits by name | Circuits search | Implemented: searches circuit, location, and country. |
| 10 | Filter circuits by country | Circuits country filter | Implemented. |
| 11 | Sort circuits by track length | Circuits sort | Implemented: track length, name, and first Grand Prix sort choices. |
| 12 | Show longest and shortest circuit | Circuits summary strip | Implemented from actual track-length values. |
| 13 | Circuit summary | Circuits summary strip | Implemented: circuit count, country count, average, longest and shortest. |
| 14 | Run Python/Jolpica championship-data update | Data Management | Pending backend integration. The browser never duplicates or runs the updater, preserving V0.4 transactional safeguards. |
| 15 | Show current driver standings | Driver Standings | Implemented from `data/live_driver_standings.csv`; searchable, filterable, sortable. |
| 16 | Show constructor standings | Constructor Standings | Implemented from `data/live_constructor_standings.csv`; searchable, filterable, sortable. |
| 17 | Show completed race results | Race Results | Implemented from `completed_races.csv` and available `round_XX_results.csv` classifications. |
| 18 | Show last successful update time / metadata | Data Management | Implemented from `data/standings_metadata.json`. |
| 19 | Exit terminal application | Not applicable | The browser does not need a matching Exit action. |

## Data boundaries

- `drivers.csv`, `circuits.csv`, live standings, calendar, results, and metadata are bundled as read-only snapshots at frontend build time.
- The What-if Predictor intentionally makes no prediction. Its inputs are visual and interaction-ready only.
- Driver Comparison and Analytics use the read-only Grand Prix archive and existing pre-race features. The official standings snapshot has its own cutoff. Data Management shows coverage, missing values and validation reports for each dataset.
- A future FastAPI service should expose read-only data endpoints and a controlled update endpoint that calls the existing Python updater rather than rewriting it in JavaScript.
