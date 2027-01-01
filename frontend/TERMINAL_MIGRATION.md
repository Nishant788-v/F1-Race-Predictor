# Terminal-to-web functionality map

The C++ terminal keeps its original menu and local catalogues. The website runs independently and uses the saved championship and historical snapshots. Some terminal summaries have no direct web equivalent.

| Terminal options | Website equivalent | Scope |
| --- | --- | --- |
| 1–3, 6 · Driver list, search, sorting and teams | Drivers | Uses the championship roster and team at last appearance. Filters include team, nationality and world champions. |
| 4–5, 7 · Leader, champions and summaries | Overview, Drivers and Driver standings | The standings supply championship order. Driver profiles show title counts and season records with their own cutoffs. |
| 8–11 · Circuit directory, search, country and length | Circuits | Includes archive venues, circuit type and calendar order. |
| 12–13 · Length extremes and summaries | Circuits | Use longest or shortest first. The browser shows a filtered count and venue cards. The aggregate terminal summary remains available in C++. |
| 14 · Refresh season data | Data management | Read-only. Use the terminal or Python updater for changes. Check derived profile data before rebuilding the website. |
| 15–16 · Driver and constructor standings | Driver standings and Constructor standings | Search, filter and sort the saved championship tables. |
| 17 · Completed races | Calendar and Results | The browser uses the multi-season Grand Prix archive. Season profiles retain the earlier round files. |
| 18 · Update metadata | Data management | Shows the standings timestamp separately from archive and feature generation dates. |
| 19 · Exit | Close the tab | No browser exit command is required. |

The website also provides field analytics, driver comparison and a [race archive](RACE_ARCHIVE.md). The What-if Predictor is a placeholder with no prediction engine. See the [website guide](README.md) for routes, checks and data boundaries.
