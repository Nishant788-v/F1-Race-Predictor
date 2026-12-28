# Driver form before a Grand Prix

Feature engineering turns raw observations into inputs a model could use. Here the question is “What did this driver achieve in their last five starts recorded in the dataset?” A five-result window gives recent races equal weight and drops older races. It reacts faster than a career average but can be noisy. Five is a design choice, not an experimentally proven best window.

## PowerShell setup

Run from the repository root. Python 3.11 or newer is required for the pinned packages. Local verification used Python 3.13.14, pandas 3.0.3 and NumPy 2.4.6. NumPy checks for non-finite numbers. The older updaters remain standard-library scripts.

If the packages are already installed, use `python` directly. For an isolated setup on another machine, these optional commands create an environment under the ignored build directory and install the dependencies there.

```powershell
python -m venv build\.venv
.\build\.venv\Scripts\python.exe -m pip install -r requirements-features.txt
.\build\.venv\Scripts\Activate.ps1
```

Use the environment's python.exe directly if activation is restricted.

```powershell
python scripts/build_driver_form_features.py
python scripts/build_driver_form_features.py --preview
python scripts/build_driver_form_features.py --driver norris --season 2025
python scripts/build_driver_form_features.py --driver max_verstappen
python -m unittest discover -s scripts -p "test_*.py" -v
Get-Content data/features/driver_form_metadata.json
```

With no arguments the builder reads `data/historical/driver_race_results.csv` offline. Any filter or `--preview` reads the saved CSV and checks its hash against the manifest. A driver filter shows every matching appearance. Without a driver the preview shows up to 20 rows. A dash means missing. Only the preview rounds to two decimal places.

## What is available before race day?

Imagine standing on the grid in Miami on 4 May 2025. Norris's result there is still unknown. These are his five most recent Grand Prix results from the [source CSV](data/historical/driver_race_results.csv).

| Earlier race | Points | Finish | Win | Podium |
| --- | ---: | ---: | ---: | ---: |
| Australia | 25 | 1 | 1 | 1 |
| China | 18 | 2 | 0 | 1 |
| Japan | 18 | 2 | 0 | 1 |
| Bahrain | 15 | 3 | 0 | 1 |
| Saudi Arabia | 12 | 4 | 0 | 0 |

Let H contain up to five earlier results for one driver, and let n be its size. Each indicator contributes 1 when the condition holds and 0 otherwise.

| Feature | Formula | Norris before Miami |
| --- | --- | ---: |
| prior_races_count | n = min(5, number of earlier appearances) | 5 |
| avg_points_last_5 | sum of points in H / n | 88 / 5 = 17.6 |
| avg_finish_last_5 | sum of finish positions in H / n | 12 / 5 = 2.4 |
| wins_last_5 | sum of indicators for finish = 1 | 1 |
| podiums_last_5 | sum of indicators for finish ≤ 3 | 4 |

When n is 1–4 the denominator is the actual number of prior results. When n is zero all four performance fields are empty, including the counts. A zero win count means we observed races and saw no wins. A blank means there is no evidence yet. The first appearance is relative to the archive, so even an experienced driver can start with missing history.

## How pandas prevents leakage

1. Validate the ten input columns used by the builder, numeric ranges, driver ID syntax, race identity and dates. Sort by date and then driver ID. Reject conflicting dates or duplicate (season, round, driver_id) keys.
2. Turn each result into points, position, a win flag and a podium flag. Group by stable driver ID alone. Hamilton's Ferrari appearances retain his earlier Mercedes form. A missed round adds no row or artificial zero.
3. Within each group, `shift(1)` moves each outcome to the following appearance. For Norris the Miami row now receives Saudi Arabia's 12 points. Miami's own 18 points first become eligible at his next race.
4. Group the shifted data again and use `rolling(5, min_periods=1)`. Means summarize points and position. Sums count wins and podiums. Grouping again keeps windows separate even when the input interleaves drivers. Restore original row indices before joining the results to race context.
5. `cumcount()` counts earlier rows per driver, starting at zero. Clipping at five gives the amount of evidence behind each estimate.

Including Miami's result in Miami's features would leak the answer and make offline evaluation look too good. Tests mutate current, future and other-driver results. A second implementation uses a queue per driver and checks each row before appending that race's result. Once full, the queue discards the oldest entry.

## Output and verification

[driver_form_features.csv](data/features/driver_form_features.csv) contains season, round, race_date, race_name, circuit_id, driver_id, driver_name, constructor_id and the five features above. It excludes current outcomes. UTF-8 and LF line endings keep bytes stable. [Metadata](data/features/driver_form_metadata.json) records source and output SHA-256 hashes, schema version, UTC generation time, window size, counts and checks. Rebuilding changes the timestamp.

The builder checks staged files, replaces the CSV, then publishes the manifest. If the manifest rename fails it restores the previous CSV. Run one writer at a time. A crash between renames can leave a mismatched pair. The preview refuses a checksum mismatch. Rebuild from the verified source to recover.

The verified snapshot contains 2,344 rows for 34 drivers. Each driver contributes one first appearance. Of the 34 drivers, 32 have at least five appearances, Rafael Câmara has four and Ryo Hirakawa has one. That gives 32 × 4 + 3 + 0 = 131 partial histories and 2,344 − 34 − 131 = 2,179 full windows.

## Interpretation and limits

- Lower mean finish is better. A retired driver still has a numeric classification. Mechanical problems, collisions and other non-finishes can make this average worse even if the driver was quick. The feature measures recorded outcomes, not pure pace.
- Grand Prix results exclude sprint points. Long absences do not age the window. Upstream corrections may differ from what was known on the original race day.
- For future evaluation, join labels separately on (season, round, driver_id), keep every driver in a race on the same side of a chronological split, and fit any missing-value treatment only on the training period. The archive only contains recorded entrants. A future forecast would need a separately confirmed entry list.
