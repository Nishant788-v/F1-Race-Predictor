# Pre-race features for PodiumPredict

## Driver form before a Grand Prix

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

## Constructor strength (V0.6.2)

How strong were the cars and drivers entered by this constructor recently? Start with
one row per driver. Use `groupby(["season", "round", "constructor_id"])` to turn
each team's results into **one row per GP**. Two teammates can earn two podiums,
but together they take only one slot in the five-race window. A window over five
driver rows would usually cover just part of three races.

For a team at one race, let P be the sum of GP points, F the mean recorded
finish position, W the indicator of any P1, B the number of top-three finishes,
D the number of retirements and S the number of starts. As in driver form, the
positive source finish order is used even for DNS, retirements and DSQ. This
measures recorded ordering and can penalize a team for a non-start.

Group these race rows by constructor ID in date order. Use `shift(1)` within
each group before `rolling(5, min_periods=1)`. Keep the same ID across seasons.
A new ID starts fresh even if a team was renamed. Join the results back on the
three grouping columns with `validate="many_to_one"`. This ensures that each
teammate gets one identical pre-race estimate. No standings are involved.

| Feature | Formula over the previous n team appearances |
| --- | --- |
| team_prior_races_count | n = min(5, earlier team races) |
| team_avg_points_last_5 | sum(P) / n |
| team_avg_finish_last_5 | sum(F) / n |
| team_wins_last_5 | sum(W) |
| team_podiums_last_5 | sum(B) |
| team_dnf_rate_last_5 | sum(D) / sum(S), blank when there were no starts |

The 1,173 team races include two single-driver records, Williams in Australia
2024 and Aston Martin in Spain 2025. Each contributes its recorded points and
finish once. No second result is inferred. This can depress team totals.
Across 2,344 driver rows, 28 have zero history and blank metrics, 112 have
one to four races and 2,204 have five.

### Reading all 33 source statuses

| Source status | Rows | Starts | DNFs |
| --- | ---: | ---: | ---: |
| Finished | 1,464 | 1,464 | 0 |
| Lapped, +1 Lap, +2 Laps, +6 Laps | 530 | 530 | 0 |
| Did not start, Withdrew | 18 + 2 | 0 | 0 |
| Disqualified | 10 | 10 | 0 |
| Retired and the specific incident or failure statuses below | 320 | 320 | 320 |

The other retirement labels are Accident, Collision, Collision damage, Cooling
system, Differential, Engine, Front wing, Fuel leak, Fuel pressure, Fuel pump,
Gearbox, Hydraulics, Mechanical, Oil leak, Power Unit, Power loss, Spun off,
Suspension, Turbo, Undertray, Vibrations, Water leak, Water pressure and Water pump.
Unknown labels stop generation for review.

This is a status-based retirement estimate. Both Red Bulls in Bahrain 2022
had numeric classifications and Fuel pressure status. Both count as DNFs.
Stroll in Australia and Albon in Barcelona in 2026 have Lapped with an R marker.
Both count as lapped finishers. The withdrawals have W and zero laps. The
disqualified Ferraris in China 2025 also show zero laps, so laps alone cannot
identify a non-starter. We assume DSQs started. In total there are 2,324 starts.

### Before Miami 2025

| Constructor | GP points in rounds 1–5 | Avg points | Avg finish | Wins | Podiums | DNF rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| McLaren | 27, 43, 33, 40, 37 | 36.0 | 2.7 | 4 | 8 | 0/10 |
| Ferrari | 5, 0, 18, 22, 21 | 13.2 | 8.5 | 0 | 1 | 0/10 |
| Mercedes | 27, 23, 18, 18, 18 | 20.8 | 5.1 | 0 | 3 | 0/10 |
| Red Bull | 18, 12, 25, 10, 18 | 16.6 | 8.2 | 1 | 3 | 2/10 |

McLaren scored 180 / 5 = 36 points per GP. Its finish means were 5, 1.5,
2.5, 2 and 2.5, averaging 2.7. In China a 1–2 earned one win and two podiums.
The Miami results first enter the window at Imola.


## Circuit history (V0.6.3)

General form answers how a driver has been doing lately. Circuit history asks
how previous visits to this track went, even if the most recent one was a year
ago. Use stable IDs. A race can change its name. In this archive the 2026
Bahrain Grand Prix in Malaysia has circuit ID `sepang`, so it shares no history
with `bahrain`.

Group the sorted driver rows by `(driver_id, circuit_id)`. Separately, aggregate
the team races as above and group those by `(constructor_id, circuit_id)`.
Within each group, shift outcomes down one visit, then apply
`expanding(min_periods=1)` within that same group. An expanding window grows
with every visit. A rolling window drops the oldest values once full. In both
cases, shifting first keeps the race being predicted out of its own features.
Pandas adds group keys to the result index. Removing those levels and restoring
the original row order keeps each estimate with the right appearance.

Let n and m be the driver and team visit counts before today. Each sum below
uses only those previous visits. A first visit gives a zero count and blank
performance fields for that group. Driver and team can have different counts.

| Driver feature | Calculation |
| --- | --- |
| circuit_prior_races_count | n, including recorded non-starts |
| circuit_avg_finish | sum of recorded finish positions / n |
| circuit_avg_points | sum of GP points / n |
| circuit_wins | count of P1 finishes |
| circuit_podiums | count of top-three finishes |
| circuit_avg_positions_gained | sum(grid − finish) / number of eligible visits |

| Constructor feature | Calculation using the race totals and means defined above |
| --- | --- |
| team_circuit_prior_races_count | m |
| team_circuit_avg_points | sum(P) / m |
| team_circuit_avg_finish | sum(F) / m |
| team_circuit_wins | sum(W) |
| team_circuit_podiums | sum(B) |

### When is a grid comparison meaningful?

Going from P7 to P4 is +3. A zero grid could indicate a pit-lane start or a
missing slot. The archive has no explicit pit-lane flag. Require a positive
grid no larger than the recorded field, numeric `position_text` and Finished,
Lapped or a +N Lap(s) status. This excludes DNS, withdrawals, DSQ, retirements
(even with numeric classifications) and unclassified results. Reject negative,
fractional or malformed grids. Ignore 13 zero slots and three P23 slots in
22-driver fields for this metric. A positive pit-lane code inside the field
could still slip through. Incomplete coverage could exclude a genuine slot.

Keep other metrics and counts for all recorded visits. Leave gain blank if
none qualify. There are 790 rows without driver history and 720 without team
history across 27 circuit IDs. Another 124 have driver history but no eligible
gain, giving 914 blank gain values.

### Four pre-race examples from 2025

The lists run from 2022 through 2024. The 2025 result never enters the calculation.

| Circuit and driver | Previous finishes | Previous points | Pre-race interpretation |
| --- | --- | --- | --- |
| Monaco, Leclerc | 4, 6, 1 | 12, 8, 25 | 45 / 3 = 15 points per visit and one win. From grids 1, 6, 1 his average change was (−3 + 0 + 0) / 3 = −1. |
| Silverstone, Hamilton | 3, 3, 1 | 16, 15, 25 | 7 / 3 = 2.33 average finish and three podiums. His Mercedes results follow him to Ferrari. The team columns use Ferrari's history. |
| Monza, Norris | 7, 8, 3 | 6, 4, 16 | 18 / 3 = 6 average finish. Grids 3, 9, 1 give (−4 + 1 − 2) / 3 = −1.67 positions gained. |
| Suzuka, Verstappen | 1, 1, 1 | 25, 26, 26 | 77 / 3 = 25.67 points per visit and three wins. |

At Suzuka, Pérez added 18, 0 and 18 points. Red Bull's totals were 43, 26
and 44, averaging 37.67. The race finish means were 1.5, 10 and 1.5,
averaging 4.33. There were three wins and five individual podiums.

## Using and checking the new builders

Run from the repository root in PowerShell. On this Windows installation the
existing Store interpreter was visible through the user PATH outside the sandbox.
Use the absolute executable if the terminal cannot resolve `python`.

```powershell
$py = "$env:LOCALAPPDATA\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe"
& $py -c "import sys, pandas, numpy; print(sys.version, pandas.__version__, numpy.__version__)"
& $py scripts/build_constructor_features.py
& $py scripts/build_constructor_features.py --preview
& $py scripts/build_constructor_features.py --team mclaren --season 2025
& $py scripts/build_constructor_features.py --all
& $py scripts/test_constructor_features.py -v
& $py scripts/build_circuit_features.py
& $py scripts/build_circuit_features.py --preview
& $py scripts/build_circuit_features.py --driver norris --season 2025
& $py scripts/build_circuit_features.py --circuit monaco
& $py scripts/build_circuit_features.py --driver max_verstappen --circuit suzuka
& $py scripts/build_circuit_features.py --all
& $py scripts/test_circuit_features.py -v
Get-Content data/features/constructor_metadata.json, data/features/circuit_metadata.json
```

Both builders accept `--team`, `--driver`, `--season` and `--circuit` together.
Any preview or filter reads the saved pair and verifies its checksum.
A team or driver filter shows all matches. Otherwise the limit is 20 unless
you add `--all`. Dashes mean missing. The D and T prefixes mean driver and team.
Read fin as average finish, pts as average points, w as wins, pod as podiums,
n as earlier visits and Gain as average positions gained. A DNF rate of 0.20
means 20 percent of starts.

[Constructor metadata](data/features/constructor_metadata.json) and
[circuit metadata](data/features/circuit_metadata.json) record the source and CSV
hashes, generation time, definitions and checks. Each CSV has the same eight
context fields as driver form. The builders check exact alignment and stage
each pair on the destination volume. Only the named files are replaced. Run
one writer at a time. A failed metadata rename restores the old CSV. A hard
interruption can still leave a mismatched pair. Preserve both files and any
`.features-*` recovery directory for inspection, then move the affected pair
aside before rebuilding from verified history. A mismatched pair blocks overwrites.

The tests build twice in temporary directories, compare the bytes with the saved
files, and simulate failed publication. Independent Python checks read the CSVs
directly. A bounded queue per constructor keeps the five earlier races. Lists
per driver or team and track retain every earlier visit. The checks compare
each feature, including blanks, before adding new outcomes.

### Local regression checks

The full suite below includes both independent checks. The frontend command
uses existing dependencies and directs output into the ignored build folder.

```powershell
& $py -m unittest discover -s scripts -p "test_*.py" -v
New-Item -ItemType Directory -Force build | Out-Null
foreach ($v in '02','03','04') {
    g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN "tests/test_v$v.cpp" main.cpp Driver.cpp Circuit.cpp -o "build/v063-test$v.exe"
    if ($LASTEXITCODE) { throw "Compile failed for $v" }
    & ".\build\v063-test$v.exe"
    if ($LASTEXITCODE) { throw "Test failed for $v" }
}
npm.cmd --prefix frontend run build -- --outDir ../build/v063-frontend-check
git diff --check
git status --short --branch
```

### Interpreting features and interview practice

The archive begins in 2022. A driver with one excellent result may look better
than one with four consistent finishes. A fast car, weather, reliability or
one unusual race can dominate a small sample. You cannot isolate driver skill
from these averages. A future model could use the counts alongside the estimates
to distinguish sparse evidence from an established pattern. Join the three
tables by driver-race key and verify context before attaching outcomes separately.
Keep races together when splitting chronologically.

- **Why use a deque for constructor form?** Appending to a full bounded queue
  discards the oldest race in constant time.
- **Why divide total DNFs by total starts?** A race with two starts supplies
  twice the evidence of a race with one. Averaging the two rates weights them equally.
- **How can a teammate leak the answer?** Shifting individual driver rows can
  put the first teammate's result into the second's window at the same GP.
  Aggregate the race before shifting.
- **Why keep blanks?** Zero wins after three visits is evidence. With no visits
  we have no sample from which to calculate performance.
- **Why keep driver and team IDs separate?** Drivers change teams. Combining
  the IDs into one history would lose earlier driver results after a transfer.
