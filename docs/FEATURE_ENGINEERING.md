# Pre-race features for PodiumPredict

**V0.6.9** · [Integration and validation](#v069-integration-and-validation) · [Inspect or regenerate](#inspect-or-regenerate) · [Future evaluation](#future-evaluation)

## Driver form before a Grand Prix

Feature engineering turns raw observations into inputs a model could use. Here the question is “What did this driver achieve in their last five recorded appearances?” A five-result window gives recent races equal weight and drops older races. It reacts faster than a career average but can be noisy. Five is a design choice. Other windows may perform differently.

## PowerShell setup

Run from the repository root. Python 3.11 or newer is required for the pinned packages. Local verification used Python 3.13.14, pandas 3.0.3 and NumPy 2.4.6. NumPy checks for non-finite numbers. The older updaters remain standard-library scripts.

If the packages are already installed, use `python` directly. For an isolated setup on another machine, these optional commands create an environment under the ignored build directory and install the dependencies there.

```powershell
python -m venv build\.venv
.\build\.venv\Scripts\python.exe -m pip install -r requirements-features.txt
.\build\.venv\Scripts\Activate.ps1
```

Use the environment's python.exe directly if activation is restricted. For the full test suite below, install `python -m pip install -r requirements-models.txt` in that environment. Feature-only commands still need just the feature dependencies.

```powershell
python scripts/build_driver_form_features.py --preview
python scripts/build_driver_form_features.py --driver norris --season 2025
python scripts/build_driver_form_features.py --driver max_verstappen
python -m unittest discover -s scripts -p "test_*.py" -v
Get-Content data/features/driver_form_metadata.json
```

With no arguments the builder reads `data/historical/driver_race_results.csv` offline. Any filter or `--preview` reads the saved CSV and checks its hash against the manifest. A driver filter shows every matching appearance. Without a driver the preview shows up to 20 rows. A dash means missing. Only the preview rounds to two decimal places.

## What is available immediately before the start?

Imagine standing on the grid in Miami on 4 May 2025. Norris's result there is still unknown. These are his five most recent Grand Prix results from the [source CSV](../data/historical/driver_race_results.csv).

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

[driver_form_features.csv](../data/features/driver_form_features.csv) contains season, round, race_date, race_name, circuit_id, driver_id, driver_name, constructor_id and the five features above. It excludes current outcomes. UTF-8 and LF line endings keep bytes stable. [Metadata](../data/features/driver_form_metadata.json) records source and output SHA-256 hashes, schema version, UTC generation time, window size, counts and checks. Rebuilding changes the timestamp.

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

## Checking constructor and circuit history

Run these previews from the repository root in PowerShell. If you use a virtual environment, select its interpreter first.

```powershell
$py = (Get-Command python.exe).Source
& $py -c "import sys, pandas, numpy; print(sys.version, pandas.__version__, numpy.__version__)"
& $py scripts/build_constructor_features.py --preview
& $py scripts/build_constructor_features.py --team mclaren --season 2025
& $py scripts/build_constructor_features.py --all
& $py scripts/test_constructor_features.py -v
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

[Constructor metadata](../data/features/constructor_metadata.json) and
[circuit metadata](../data/features/circuit_metadata.json) record the source and CSV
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

Run these commands from the project root with the [full test dependencies](../requirements-models.txt), g++ and the [frontend dependencies](../frontend/README.md) already installed. Build outputs go under the ignored build directory.

```powershell
python -m unittest discover -s scripts -p "test_*.py" -v
New-Item -ItemType Directory -Force build | Out-Null
foreach ($v in '02','03','04') {
    g++ -std=c++17 -Wall -Wextra -Wpedantic -DF1_NO_MAIN "tests/test_v$v.cpp" main.cpp Driver.cpp Circuit.cpp -o "build/test-v$v.exe"
    if ($LASTEXITCODE) { throw "Compile failed for $v" }
    & ".\build\test-v$v.exe"
    if ($LASTEXITCODE) { throw "Test failed for $v" }
}
npm.cmd --prefix frontend run build -- --outDir ../build/frontend-production
git diff --check
git status --short --branch
```

### Interpreting features and interview practice

The archive begins in 2022. A driver with one excellent result may look better
than one with four consistent finishes. A fast car, weather, reliability or
one unusual race can dominate a small sample. You cannot isolate driver skill
from these averages. A future model could use the counts alongside the estimates
to distinguish sparse evidence from an established pattern. V0.6.9 joins all eight tables by driver-race key and verifies context. Any future labels belong in a separate table.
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

## Driver performance windows (V0.6.4–V0.6.8)

These five datasets share the eight driver-race context columns and keep their
46 measurements separate. Each has 2,344 rows for 115 GPs, 34 drivers, 14
constructor IDs and 27 circuits from 2022–2026. They use only the
[historical results](../data/historical/driver_race_results.csv).

Think of a window as a queue of race entries. For a driver about to race,
take the last five or ten recorded appearances, then apply the eligibility
rule inside that window. A withdrawal uses a slot. A missed race with no row
uses none. A short history uses what exists. A valid count can be zero.
An undefined rate or average is blank. The two points standard deviations
use a queue of starts instead, explained below.

In Pandas, sort by date, group by driver ID, use `shift(1)`, then group again
before `rolling`. This protects both ends of a window. Today's result is still
unknown, and yesterday's result from a different driver cannot enter it.
A driver keeps their history across years and transfers. For team rates
aggregate by GP and constructor first. For comparisons, establish both sides
of the pair before shifting. No current grid or race outcome is a feature.

For each eligible list x, the mean is sum(x) / n. The median is the middle
sorted value, or the average of the two middle values. Population standard
deviation (SD) is √(sum((x − mean(x))²) / n). We use `ddof=0` because we
describe the observed window. Across these builders, SD, range and mean
absolute deviation require at least two eligible observations. One observation
is enough for a minimum, maximum, median or mean.

### V0.6.4 — Reliability

The [reliability CSV](../data/features/reliability_features.csv) uses the 33 statuses
reviewed above. Of 2,324 starts, 1,994 were finished or lapped, 10 were DSQs
and 320 were retirements. Status takes precedence over the display marker for
reliability. A DSQ breaks a streak and counts toward starts since a DNF, but
adds neither a finish nor a DNF. Finish and DNF rates therefore need not sum
to one. The 20 non-starts never break or extend a streak.

| Retirement evidence | Count | Status labels |
| --- | ---: | --- |
| Mechanical | 35 | Cooling system, Differential, Engine, Fuel leak, Fuel pressure, Fuel pump, Gearbox, Hydraulics, Mechanical, Oil leak, Power Unit, Turbo, Water leak, Water pressure, Water pump |
| Incident | 34 | Accident, Collision, Collision damage, Spun off |
| Unspecified or ambiguous | 251 | Retired (244), Front wing, Power loss, Suspension, Undertray, Vibrations |

A damaged component can result from contact. Ambiguous causes count only in
total DNFs. These are observed rates. They establish neither driver fault nor
a calibrated probability for the next race.

| Feature | History and calculation |
| --- | --- |
| driver_dnf_rate_last_5, driver_dnf_rate_last_10 | All DNFs / starts in the prior 5 or 10 appearances |
| driver_finish_rate_last_10 | Finished and lapped results / starts in the prior 10 appearances |
| consecutive_finishes | Number of uninterrupted finishes looking back over starts, initially 0 |
| races_since_last_dnf | Count of starts strictly after the last DNF, initially blank, 0 directly after a DNF |
| driver_mechanical_dnf_rate, driver_incident_dnf_rate | Corresponding cause count / all earlier driver starts |
| team_mechanical_dnf_rate_last_10 | Mechanical retirements / summed starts across the constructor's previous 10 GPs |
| reliability_prior_starts | All earlier driver starts in this archive |

Before Spain 2022, Verstappen had Fuel pressure in Bahrain, a win in Saudi
Arabia, Fuel leak in Australia and two wins. His DNF rate was 2/5 = 0.40,
his finish streak was two, and Red Bull had three mechanical retirements in
ten starts (0.30). A driver with no known DNF has a blank distance even after
many finishes. There are 169 such rows.

### V0.6.5 — Starting grid

The [grid CSV](../data/features/grid_features.csv) uses 2,310 starts with slots
from 1 through the number of recorded drivers. It excludes 20 non-starts
and 14 starts with unusable slots. For example, Zhou's zero grid at Imola
2022 and Bortoleto's P23 in a 22-driver Monaco 2026 field are excluded.
A later retirement or DSQ leaves a usable start intact. Penalties can change
starting order, and the archive lacks a dedicated pit-lane flag. The grid
alone cannot establish qualifying pace.

| Feature | History and calculation |
| --- | --- |
| avg_grid_last_5, avg_grid_last_10 | Mean eligible slot in the prior 5 or 10 appearances |
| best_grid_last_5 | Smallest eligible slot in the prior 5 |
| grid_std_last_10 | Population SD of eligible slots in the prior 10 |
| front_row_rate_last_10, top_5_grid_rate_last_10, top_10_grid_rate_last_10 | Count of slots ≤ 2, 5 or 10 divided by valid slots in the prior 10 |
| pole_start_count_last_10 | Eligible P1 starts in the prior 10, blank when no grid is available |
| grid_prior_valid_count | Eligible slots in the prior 10 |

Before Spain 2022, Leclerc's grids were 1, 2, 1, 2, 1. He averaged 7/5 = 1.4,
started on the front row five times and took three P1 starts. His SD was 0.49.

### V0.6.6 — Racecraft

The [racecraft CSV](../data/features/racecraft_features.csv) reuses V0.6.3's
`positions_gained` function. Require an eligible grid, a finished or lapped
status and numeric classification. The change x = grid − finish is positive
for improvement. Of 1,979 eligible results, 1,075 gained, 582 lost and 322
held position. The other 365 have no usable change.

| Feature | History and calculation |
| --- | --- |
| avg_positions_gained_last_5, avg_positions_gained_last_10 | Mean x in the prior 5 or 10 appearances |
| median_positions_gained_last_10 | Median x in the prior 10 |
| position_gain_rate_last_10, position_loss_rate_last_10, position_retention_rate_last_10 | Counts of x > 0, x < 0 or x = 0 divided by eligible changes in the prior 10 |
| best_recovery_last_10 | Maximum positive x in the prior 10, blank without a gain |
| worst_position_change_last_10 | Minimum eligible x in the prior 10, even if positive |
| positions_gained_std_last_10 | Population SD of x in the prior 10 |
| racecraft_prior_valid_count | Eligible changes in the prior 10 |

Before Spain 2022, Hamilton's changes were +2, +5, +1, +1, 0. The mean was
9/5 = +1.8 and the gain rate was 4/5. Strategy, safety cars, other drivers'
retirements and car performance all affect these changes. A five-position
gain does not imply five on-track overtakes.

### V0.6.7 — Teammates

The [teammate CSV](../data/features/teammate_features.csv) compares drivers
within (season, round, constructor_id). There must be exactly two eligible
drivers for each type of comparison. Finish comparisons require two finished
or lapped results with numeric classification. Grid comparisons independently
require two eligible starts. An incomplete pair contributes no comparison.

With two eligible values, the pair total minus my value gives my teammate's
value. Pandas `transform` broadcasts this total to each row without creating
a many-to-many join. Only then do we shift and roll by driver. The last ten
appearances follow the driver through team changes and replacements. They
can include several previous teammates.

| Feature | Formula within those ten appearances |
| --- | --- |
| teammate_win_rate_last_10 | Count finishing ahead / eligible finish pairs |
| teammate_avg_finish_gap_last_10 | Mean of teammate finish − driver finish over finish pairs |
| teammate_avg_points_gap_last_10 | Mean of driver points − teammate points over finish pairs |
| teammate_grid_win_rate_last_10 | Count starting ahead / eligible grid pairs |
| teammate_avg_grid_gap_last_10 | Mean of teammate grid − driver grid over grid pairs |
| teammate_points_share_last_10 | Sum of driver points / sum of pair points over finish pairs, blank if zero denominator |
| teammate_comparison_count, teammate_grid_comparison_count | Number of eligible finish pairs and grid pairs respectively |

The snapshot has 858 comparable finish pairs, including 241 with zero combined
points, and 1,140 grid pairs. Here are individual observations that enter the
driver's history only at the next appearance. A positive gap favors the first driver.

| GP | Pair | Finishes | Finish gap | Points gap |
| --- | --- | --- | ---: | ---: |
| Bahrain 2024 | Norris / Piastri | 6 / 8 | +2 | +4 |
| Bahrain 2024 | Hamilton / Russell | 7 / 5 | −2 | −4 |
| Australia 2025 | Hamilton / Leclerc | 10 / 8 | −2 | −3 |
| Bahrain 2024 | Verstappen / Pérez | 1 / 2 | +1 | +8 |
| China 2025 | Verstappen / Lawson | 4 / 12 | +8 | +12 |
| Japan 2025 | Verstappen / Tsunoda | 1 / 12 | +11 | +25 |

Before Miami 2025, Norris finished ahead in six of ten comparisons with
Piastri. Their respective finish gaps averaged +1.4 and −1.4. The comparison
can favor races where both cars survived, so check how many pairs qualified.

### V0.6.8 — Consistency

The [consistency CSV](../data/features/consistency_features.csv) has two samples.
Use the same numeric finish rule as teammate comparisons (1,992 eligible,
352 excluded). Two Lapped rows with R markers count as finishes for reliability
but lack a usable classification here. Points use all 2,324 starts, including
recorded zeros, retirements and DSQs. DNS and withdrawals do not displace
earlier starts in the points window. Calculate that rolling statistic at
each start, carry it through non-starts, then shift by one driver appearance.

| Feature | History and calculation |
| --- | --- |
| finish_std_last_5, finish_std_last_10 | Population SD of eligible finishes in the prior 5 or 10 appearances |
| points_std_last_5, points_std_last_10 | Population SD of GP points in the prior 5 or 10 starts |
| median_finish_last_10 | Median eligible finish in the prior 10 appearances |
| best_finish_last_10, worst_finish_last_10 | Minimum and maximum eligible finishes in the prior 10 |
| finish_range_last_10 | Maximum minus minimum eligible finish in the prior 10 |
| avg_absolute_finish_deviation_last_10 | Mean of absolute distances from the mean eligible finish in the prior 10 |
| consistency_prior_valid_count | Eligible finishes in the prior 10 appearances |

Before Spain 2022, Verstappen's three eligible finishes were all P1. His
finish SD was zero, while his points of 0, 25, 0, 26, 26 had an SD of 12.58.
Repeated P18 finishes also produce zero finish SD. Read spread together with
typical performance, reliability and sample size. Before Miami 2025, Leclerc
had nine eligible finishes, a median of P4, and a range of 8 − 2 = 6.

### Preview reliability through consistency

Run from the repository root with Python on PATH. Each preview reads a saved
CSV after checking its manifest. The columns follow the feature tables in order.
N counts valid observations in ten appearances, GridN counts grid pairs, and
MAD here means mean absolute deviation from the mean. Rates are fractions.
Only previews round to two decimals.

```powershell
python scripts/build_reliability_features.py --driver norris --season 2025
python scripts/build_grid_features.py --driver max_verstappen --season 2025
python scripts/build_racecraft_features.py --driver hamilton --season 2025
python scripts/build_teammate_features.py --team mclaren --season 2025
python scripts/build_consistency_features.py --driver leclerc --season 2025
python scripts/build_grid_features.py --circuit monaco --all
python scripts/build_consistency_features.py --preview
```

Each builder writes its own pair when run without arguments. See [regeneration](#inspect-or-regenerate) before refreshing any files.

The source checksum is rechecked before publication. Each manifest records
sample counts, missing fields, definitions and hashes. Rebuilding updates the
timestamp. Tests compare two fresh CSVs with the saved one. A separate replay
uses dictionaries, lists and Python's statistics module. It compares each
race's identities, context, blanks and numeric values to 12 decimal places
before adding any of that GP's rows to history. This covers 107,824 feature
cells. The rollback and single-writer guidance above applies to all five pairs.

### Interview practice and interpretation

- **Why shift before rolling?** The row for a race must be calculated using
  what was known before the race. A current result would reveal the answer.
- **Why keep an ineligible appearance in the window?** Dropping it first would
  reach farther back than the stated five or ten appearances.
- **What does a hash map do here?** A dictionary looks up a driver's history
  by ID in average constant time. A bounded deque can discard the oldest entry
  in constant time for fixed windows.
- **Why use a ratio of point totals?** A 1–0 result and a 25–18 result have
  different point totals. Summing first gives 26/44 of the available points.
- **Why distinguish zero from missing?** No eligible starts give no evidence
  about a rate. Zero DNFs in ten starts is an observed result.
- **How might a future model use these measurements?** Starting order can
  help interpret net gains. Finish variation and retirement history can help
  interpret an average finish. Keep observation counts, evaluate in date
  order and fit missing-value handling only on the training period.

## V0.6.9 Integration and validation

The [combined dataset](../data/features/combined_features.csv) answers a question about one driver immediately before a particular Grand Prix. The eight builders supply different pieces of that answer. This section follows the row for Lando Norris at Miami 2025 from its identity through the final checks.

### 1. Validate the eight inputs

A driver ID alone matches many races. Season and round alone match every entrant in one race. Taken together, `(season, round, driver_id)` must identify exactly one entry. For Norris that key is `(2025, 6, norris)`. A team change leaves the driver ID intact.

[Input validation](../scripts/validate_feature_inputs.py) uses the historical results as the list of expected entries. It checks each CSV and its metadata against the schema and SHA-256 checksums. It rejects duplicate, missing or extra identities, conflicting context, invalid numeric values, unexpected blanks and overlapping feature names. A file can contain the right number of rows and still have a duplicate in place of another driver. Comparing the actual keys catches that error. A checksum detects changed bytes. It cannot establish that a formula is correct.

### 2. Join one row at a time

[Integration](../scripts/build_combined_features.py) starts with the eight context fields from history, sorted by race date and driver ID. Each merge adds only the matching feature columns with Pandas `validate="one_to_one"`. This prevents duplicate matches from multiplying rows. The [manifest](../data/features/combined_metadata.json) records column order, source files and hashes. A [separate CSV reader](../scripts/verify_combined_features.py) looks up every key and compares the original numeric text and empty fields.

| Snapshot measure | Verified value |
| --- | ---: |
| Driver-race records, 2022–2026 | 2,344 |
| Grands Prix | 115 |
| Drivers / constructor IDs / circuits | 34 / 14 / 27 |
| Context columns + calculated features | 8 + 68 = 76 |
| Feature cells | 2,344 × 68 = 159,392 |
| Legitimate missing values | 9,332 |

The columns follow release order from driver form through consistency. Read three fields on the same Miami row to see why the grouping matters.

| Feature | History available before round 6 | Value |
| --- | --- | ---: |
| `avg_points_last_5` | Norris's points in the five earlier GPs, 88 / 5 | 17.6 |
| `team_avg_points_last_5` | McLaren's combined totals in the same five GPs, 180 / 5 | 36.0 |
| `circuit_avg_points` | Norris's Miami points in 2022, 2023 and 2024, (0 + 0 + 25) / 3 | 8.33 |

A recent window moves forward with each appearance. The circuit average expands only on visits to Miami. The team total uses one observation per GP even when two drivers score. The combined file contains neither the current classification nor a prediction target.

### 3. Explain the blanks

The [missing-data analysis](../data/analysis/missing_data_metadata.json) assigns one reason to each blank using historical eligibility rules. All 9,332 were accounted for, with zero unresolved or unexpected blanks. First recorded driver and constructor visits to circuits account for 3,950 + 2,880 = 6,830 of them.

Before Bahrain 2022, Norris's recorded history count is zero and his average is blank. In contrast, his zero points at Miami in 2022 count toward the later Miami average. Replacing a blank with zero would turn missing evidence into an observed score.

The cell rate is 9,332 / 159,392 = **5.85%**. The share of rows with at least one blank is 1,117 / 2,344 = **47.65%**. Deleting these rows would leave only 1,227 entries and bias the sample toward established drivers and repeat visits. The snapshot retains every row and feature.

### 4. Compare relationships

Ignoring the diagonal and reversed duplicates gives 68 × 67 / 2 = **2,278 pairs**. For each pair, use only rows where both values exist. The minimum of 30 shared observations is an exploratory choice. Different pairs can therefore describe different groups of drivers and races.

- **Pearson** measures linear association. Subtract each column's mean to obtain deviations `dx` and `dy`. Compute `sum(dx × dy) / sqrt(sum(dx²) × sum(dy²))`. The numerator is negative when one value tends to be above its mean while the other is below. The denominator accounts for their different scales.
- **Spearman** applies Pearson to ranks within the same available rows. Ties share the average rank. Two drivers tied for second and third would each receive 2.5. Ranking captures a consistent direction even when the changes are uneven.

Across 2,310 shared entries, five-race average points and average finish have Pearson **−0.9105** and Spearman **−0.9459**. More points generally go with a smaller finish number. A strong negative relationship can still indicate overlapping information.

The [pair report](../data/analysis/feature_correlation_pairs.csv) flags 24 pairs at an absolute coefficient of 0.90 or higher under either method. Four pairs are undefined because one column is constant on the shared rows, making the denominator zero. Overlapping windows, repeated drivers and shared cars limit interpretation. The archive contains 115 races, so treating all 2,344 rows as independent races would overstate the evidence.

### 5. Read the visualizations

Open the downloaded [offline explorer](../data/visualizations/correlation_explorer.html) and search for `avg_points_last_5`. Select its intersection with `team_avg_points_last_5`. The two measures share 2,302 observations. Their Pearson correlation is +0.9096. A driver contributes directly to the team's total, so part of the association follows from the definition.

The [signed matrix](../data/visualizations/pearson_heatmap.svg) shows direction. The [group heatmap](../data/visualizations/pearson_group_heatmap.png) averages absolute coefficients across distinct feature pairs, including distinct pairs within a group on the diagonal. Check the [coverage chart](../data/visualizations/observation_coverage.png) for sample sizes. The [gallery](../data/visualizations/README.md) explains the scales, labels and optional Matplotlib exports.

### 6. Check the prediction cutoff

The [independent replay](../scripts/historical_replay.py) visits each GP chronologically. For the target race, it gives the calculation only the driver, constructor and circuit IDs. It records the GP's results after every entrant has been evaluated. That order prevents a teammate's current finish from entering the other driver's team history.

The [audit](../data/analysis/leakage_audit_summary.json) matched 156,196 cells exactly, including every blank. The largest of 3,196 rounding differences was 1.78 × 10⁻¹⁵, below the absolute tolerance of 10⁻¹². A missing value compared with a number always fails.

The [production checks](../data/analysis/leakage_test_results.csv) changed current results at all 115 GPs, then altered or removed future races at 19 cutoffs. Earlier features stayed unchanged. For instance, swapping Piastri's Miami win with Russell's third place left Norris's pre-race team average at 36.0. Seven deliberate errors in disposable copies confirmed the audit could detect examples of leakage and incorrect windows.

These tests assume the recorded entries were known before the start. The archive lacks dated entry-list snapshots, original publication times and correction histories. Replay cannot prove what a historical observer saw or rule out every possible leak. Model preprocessing has yet to be implemented or tested.

### Future evaluation

This V0.6.9 proposal counts all archived results. See the [eligible dataset](ML_DATASET.md) and [implemented evaluation](ML_MODEL_DEVELOPMENT.md) for the two exclusions and the final split policy.

| Proposed role | Seasons | Whole GPs | Rows |
| --- | --- | ---: | ---: |
| Training | 2022–2024 | 68 | 1,359 |
| Validation | 2025 | 24 | 479 |
| Retrospective evaluation | 2026 | 23 | 506 |

The auditor checks unique identities and strict date boundaries. Keep everyone from a GP together. Random row splits could place teammates on opposite sides or use a later race to predict an earlier one. As each race finishes, its result can enter the next race's historical window.

Learn any imputation, scaling and feature selection from training data alone. Use validation to compare choices. The full-archive correlations are exploratory and cannot determine the final inputs. Since 2026 has already been explored, reserve new, unseen races for a prospective evaluation. This plan creates no training sets or models.

### Inspect or regenerate

The following commands only read existing inputs. The [analysis notes](../data/analysis/README.md) cover the other filters and checks.

```powershell
python scripts/validate_feature_inputs.py
python scripts/verify_combined_features.py
python scripts/build_combined_features.py --driver norris --season 2025 --round 6
python scripts/analyze_missing_data.py --summary
python scripts/analyze_feature_correlations.py --summary
python scripts/verify_feature_correlations.py
python scripts/audit_data_leakage.py --by-group
python scripts/audit_data_leakage.py --failures
```

**Regeneration writes files.** Work in a separate checkout if you want to keep the published snapshot intact. Rebuilding even one family changes its metadata timestamp. Validate the eight families again and refresh downstream files in order. Stop if a check fails. Static chart generation requires Matplotlib. The full production mutation audit takes longer than the routine test suite.

```powershell
$steps = @(
    'validate_feature_inputs', 'build_combined_features', 'verify_combined_features',
    'analyze_missing_data', 'analyze_feature_correlations', 'verify_feature_correlations',
    'visualize_correlations', 'audit_data_leakage'
)
foreach ($step in $steps) {
    python "scripts/$step.py"
    if ($LASTEXITCODE) { throw "Failed at $step" }
}
```
