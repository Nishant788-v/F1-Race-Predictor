# Working with PodiumPredict locally

[Documentation](README.md) · [Project overview](../README.md)

Run commands from the repository root. The website, terminal and offline evaluation can run independently. See [model reproduction](ML_MODEL_DEVELOPMENT.md#reproduce-in-powershell) for training and validation.

## Reading the snapshots

The Jolpica Grand Prix archive ends at **2026 round 23**. Standings and season profiles use a separate **round 22** snapshot. See the [snapshot provenance](ARCHITECTURE.md#why-the-two-2026-cutoffs-differ) for the capture dates. Earlier years have GP results and points totals, without official historical championship tables. Sprint scores and championship adjustments can affect standings. The archive has no qualifying classifications. [Three conflicting grid entries](../frontend/RACE_ARCHIVE.md#calendar-and-classification-checks) are preserved and excluded from archive position changes. Race-day reports confirm pit-lane starts in those cases.

## Explore a race

The repository includes the data and reports. Use Python 3.11+ and run PowerShell from the repository root. In a fresh environment, install the [pinned dependencies](../requirements-features.txt) with `python -m pip install -r requirements-features.txt`. See [PowerShell setup](FEATURE_ENGINEERING.md#powershell-setup) for an isolated environment.

With Pandas and NumPy available, try these read-only commands.

```powershell
python scripts/build_combined_features.py --summary
python scripts/build_combined_features.py --driver norris --season 2025 --round 6
python scripts/audit_data_leakage.py --summary
```

The second command displays one entry in eight sections. A dash means the statistic is unavailable. These commands work offline and leave the saved files unchanged.

## From results to pre-race features

The [historical builder](HISTORICAL_DATA.md) collects season calendars and completed Grand Prix results from Jolpica, validates them and saves a [multi-season archive](../data/historical/driver_race_results.csv). The archive is separate from the single-season standings used by the terminal and web interface.

The **2022–2026 snapshot** contains **2,344 driver-race records** from **115 Grands Prix**, covering **34 drivers**, **14 constructor IDs** and **27 circuits**. Eight Python builders calculate histories before each race. The integration script checks that each family has exactly one matching row for every season, round and driver ID.

| Feature group | Count | What it measures before the start |
| --- | ---: | --- |
| [Driver form](../data/features/driver_form_features.csv) | 5 | Points, finishes, wins and podiums over up to five appearances |
| [Constructor strength](../data/features/constructor_features.csv) | 6 | Team points, finishing positions, wins, podiums and retirement rate over five team races |
| [Circuit performance](../data/features/circuit_features.csv) | 11 | Driver and team records on previous visits to the same circuit |
| [Reliability](../data/features/reliability_features.csv) | 9 | Finishes, retirement rates, streaks and recorded causes |
| [Starting grid](../data/features/grid_features.csv) | 9 | Starting positions, variation and frequency of starts near the front |
| [Racecraft](../data/features/racecraft_features.csv) | 10 | Net positions gained, lost or retained from grid to finish |
| [Teammate comparison](../data/features/teammate_features.csv) | 8 | Grid, finish and points differences against earlier teammates |
| [Consistency](../data/features/consistency_features.csv) | 10 | Typical finish and variation in finishing positions and points |

The [combined CSV](../data/features/combined_features.csv) has eight context columns and **68 calculated features**. Of **159,392 feature cells**, **9,332** are legitimately blank (5.85%). For example, a first visit has no previous circuit average. Removing every incomplete row would discard 1,117 entries, including the entire 2022 season.

## Explore the relationships

Open the [correlation atlas](../data/visualizations/README.md) for signed matrices, coverage charts and a downloadable [interactive explorer](../data/visualizations/correlation_explorer.html). The HTML includes all data and runs offline. It is generated from the [source template](../scripts/correlation_explorer.html) by the [visualization builder](../scripts/visualize_correlations.py).

Of 2,278 unique pairs, [24 warrant review](../data/analysis/highly_correlated_features.csv) at an absolute correlation of at least 0.90 under either method. All features remain available. Correlation alone cannot establish predictive value.

## Verify the snapshot

For the complete test suite, install `python -m pip install -r requirements-models.txt` in your isolated environment. Feature-only checks still use the smaller feature requirements.

```powershell
python scripts/validate_feature_inputs.py
python scripts/verify_combined_features.py
python scripts/verify_feature_correlations.py
python scripts/audit_data_leakage.py --failures
python scripts/analyze_missing_data.py --summary
python scripts/analyze_feature_correlations.py --summary
python -m unittest discover -s scripts -p "test_*.py"
```

An [independent replay](../data/analysis/leakage_by_feature.csv) reconstructed all 159,392 cells within tolerance, including the blanks. Changing current and future results left earlier features unchanged in the tested cases. Historical publication times and later corrections remain uncertain. See the [integration guide](FEATURE_ENGINEERING.md#v069-integration-and-validation) for the full audit and evaluation plan.

## Refresh data

The verification commands above read saved files. Regeneration writes new files. Use a separate working copy to review changes before replacing a known snapshot.

1. Stage a season update with `python scripts/update_standings.py --season 2026 --output-dir build/season-review`. This requires network access. Review the standings, round files, calendar and metadata as a set. Confirm that drivers, teams and circuit IDs resolve and the archive covers the new cutoff.
2. For historical updates follow the [archive procedure](HISTORICAL_DATA.md). Compare per-season rows, dates and classifications before accepting revised results. Keep the two snapshots separate. Record new discrepancies and never backfill one from the other.
3. After changing history, regenerate all eight families using the [feature guide](FEATURE_ENGINEERING.md), then follow [integration and report regeneration](FEATURE_ENGINEERING.md#inspect-or-regenerate) in order. A fresh `python scripts/audit_data_leakage.py --full` rewrites leakage reports. Summary and failures modes only inspect saved results.
4. After accepting a changed cutoff or changed features, run `node frontend/scripts/profile-form.mjs`, review the generated extract and run it again with `--check`. Review manually maintained biographies, car seasons, credits, cutoff labels and mapping tests before serving a new season. Rebuild and rerun [website verification](../frontend/README.md#verification).
5. [Paddock refresh](../frontend/PADDOCK.md) is independent. The default build ships saved headlines. No job or remote feed is required to browse the site.

## C++ terminal

Browse local driver and circuit snapshots, search standings or inspect completed races. Option 14 refreshes one season and requires Python on PATH and network access. The terminal retains its V0.4 menu.

Use CMake 3.20 or newer for these commands and a C++17 compiler. Run from the repository root so relative paths resolve to the original catalogues and standings. The commands work in PowerShell and a POSIX shell with a single-configuration generator such as Ninja.

```sh
cmake -S . -B build/terminal -DCMAKE_BUILD_TYPE=Release
cmake --build build/terminal --config Release
ctest --test-dir build/terminal -C Release --output-on-failure
./build/terminal/F1RacePredictor
```

With Visual Studio's multi-configuration generator run `./build/terminal/Release/F1RacePredictor.exe`. For standalone builds without test fixtures configure with `-DBUILD_TESTING=OFF`. See [architecture and checks](ARCHITECTURE.md) for both build modes and the updater's trust boundary.

[GitHub Actions](../.github/workflows/ci.yml) runs Python and three C++ suites in both build modes, an offline updater smoke test when Python is available and a separate website job for linting, the profile extract, type checks, tests, production build and browser checks. Run the [website checks](../frontend/README.md#verification) and [terminal regression checks](FEATURE_ENGINEERING.md#local-regression-checks) locally before submitting changes.

## Data rights and attribution

The project reformats and aggregates [Jolpica F1 data](https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The source terms address commercial licensing separately. Photos, circuit graphics, fonts, flags, marks and publisher content have separate sources and conditions. See the [public deployment review](../CHANGELOG.md#public-deployment-review). No project-wide software licence has been selected. This independent project has no affiliation with Formula 1, the FIA or the teams.

The [Analytics preview](assets/analytics-2025.png) is a screenshot of the local website using Jolpica F1 race results aggregated into cumulative GP points and season averages. The data attribution and licence above apply to the chart. The circuit SVGs retain the [original map credits](../frontend/src/data/circuitProfiles.ts). Local export paths were stripped from the Inkscape metadata without changing the drawings.

## Repository layout

| Location | Contents |
| --- | --- |
| [scripts/](../scripts/) | API clients, command-line tools and Python tests |
| [scripts/podium/](../scripts/podium/) | Shared feature, snapshot, validation and evaluation modules |
| [data/historical/](../data/historical/) | Season calendars, classifications and combined results |
| [data/features/](../data/features/) | Eight feature families, combined CSV and metadata |
| [data/analysis/](../data/analysis/) | Missing values, correlations and leakage reports |
| [data/visualizations/](../data/visualizations/) | Charts, feature labels and standalone HTML |
| [cpp/src/main.cpp](../cpp/src/main.cpp) and [cpp/tests/](../cpp/tests/) | C++ terminal entry point and regression suites |
| [frontend/](../frontend/) | React, TypeScript and Vite interface |
