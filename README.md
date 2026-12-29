# PodiumPredict

**V0.6.9 · Formula 1 historical data and pre-race analysis**

PodiumPredict lets you reconstruct a driver's form immediately before a Grand Prix and compare it with their team's results and circuit history. Before Miami 2025, Lando Norris averaged **17.6 points** over his last five races and **8.33 points** over three earlier visits to Miami. You can inspect both figures on the same row without using the Miami 2025 result.

[Combined dataset](data/features/combined_features.csv) · [Feature guide](FEATURE_ENGINEERING.md) · [Analysis reports](data/analysis/README.md) · [Offline explorer](data/visualizations/correlation_explorer.html)

## Explore a race

The repository includes the data and reports. Use Python 3.11+ and run PowerShell from the repository root. In a fresh environment, install the [pinned dependencies](requirements-features.txt) with `python -m pip install -r requirements-features.txt`. See [PowerShell setup](FEATURE_ENGINEERING.md#powershell-setup) for an isolated environment.

With Pandas and NumPy available, try these read-only commands.

```powershell
python scripts/build_combined_features.py --summary
python scripts/build_combined_features.py --driver norris --season 2025 --round 6
python scripts/audit_data_leakage.py --summary
```

The second command displays one entry in eight sections. A dash means the statistic is unavailable. These commands work offline and leave the saved files unchanged.

## From results to pre-race features

The [historical builder](HISTORICAL_DATA.md) collects season calendars and completed Grand Prix results from Jolpica, validates them and saves a [multi-season archive](data/historical/driver_race_results.csv). The archive is separate from the single-season standings used by the terminal and web interface.

The **2022–2026 snapshot** contains **2,344 driver-race records** from **115 Grands Prix**, covering **34 drivers**, **14 constructor IDs** and **27 circuits**. Eight Python builders calculate histories before each race. The integration script checks that each family has exactly one matching row for every season, round and driver ID.

| Feature group | Count | What it measures before the start |
| --- | ---: | --- |
| [Driver form](data/features/driver_form_features.csv) | 5 | Points, finishes, wins and podiums over up to five appearances |
| [Constructor strength](data/features/constructor_features.csv) | 6 | Team points, finishing positions, wins, podiums and retirement rate over five team races |
| [Circuit performance](data/features/circuit_features.csv) | 11 | Driver and team records on previous visits to the same circuit |
| [Reliability](data/features/reliability_features.csv) | 9 | Finishes, retirement rates, streaks and recorded causes |
| [Starting grid](data/features/grid_features.csv) | 9 | Starting positions, variation and frequency of starts near the front |
| [Racecraft](data/features/racecraft_features.csv) | 10 | Net positions gained, lost or retained from grid to finish |
| [Teammate comparison](data/features/teammate_features.csv) | 8 | Grid, finish and points differences against earlier teammates |
| [Consistency](data/features/consistency_features.csv) | 10 | Typical finish and variation in finishing positions and points |

The [combined CSV](data/features/combined_features.csv) has eight context columns and **68 calculated features**. Of **159,392 feature cells**, **9,332** are legitimately blank (5.85%). For example, a first visit has no previous circuit average. Removing every incomplete row would discard 1,117 entries, including the entire 2022 season.

## Explore the relationships

[Open the chart gallery](data/visualizations/README.md) or save the [interactive correlation explorer](data/visualizations/correlation_explorer.html) and open it locally in a browser. The HTML file works offline. Search for `avg_points_last_5` and switch between Pearson and Spearman to compare the two methods.

[![Mean absolute Pearson correlations within and between eight groups](data/visualizations/pearson_group_heatmap.png)](data/visualizations/pearson_group_heatmap.png)

The heatmap summarizes relationship strength. The diagonal compares different features in the same group. The chart below retains direction. Points and finishing position tend to move in opposite directions because P1 is better than P10.

[![Strongest feature pairs by absolute Pearson correlation with signed Spearman comparisons](data/visualizations/strongest_absolute_correlations.png)](data/visualizations/strongest_absolute_correlations.png)

Of 2,278 unique pairs, [24 warrant review](data/analysis/highly_correlated_features.csv) at an absolute correlation of at least 0.90 under either method. All features remain available. Correlation alone cannot establish predictive value.

## Verify the snapshot

```powershell
python scripts/validate_feature_inputs.py
python scripts/verify_combined_features.py
python scripts/analyze_missing_data.py --summary
python scripts/analyze_feature_correlations.py --summary
python -m unittest discover -s scripts -p "test_*.py"
```

An [independent replay](data/analysis/leakage_by_feature.csv) reconstructed all 159,392 cells within tolerance, including the blanks. Changing current and future results left earlier features unchanged in the tested cases. Historical publication times and later corrections remain uncertain. See the [integration guide](FEATURE_ENGINEERING.md#v069-integration-and-validation) for the full audit and evaluation plan.

## Other ways to use the project

- **C++ terminal.** Browse local driver and circuit snapshots, search standings or inspect completed races. Option 14 refreshes one season and requires Python on PATH and network access. The terminal retains its V0.4 menu.
- **React interface.** The [frontend guide](frontend/README.md) covers Node.js, local development and the production build. The interface reads project snapshots. The offline explorer runs independently.

To compile and launch the terminal with a C++17 compiler on Windows, run the following from the repository root.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
g++ -std=c++17 main.cpp Driver.cpp Circuit.cpp -o build/PodiumPredict.exe
.\build\PodiumPredict.exe
```

[GitHub Actions](.github/workflows/ci.yml) runs the Python suite and three C++ suites on pushes and pull requests. See [local regression checks](FEATURE_ENGINEERING.md#local-regression-checks) for the compiler and frontend commands.

## Repository layout

| Location | Contents |
| --- | --- |
| [scripts/](scripts/) | API clients, builders, validators, analyses, replay and Python tests |
| [data/historical/](data/historical/) | Season calendars, classifications and combined results |
| [data/features/](data/features/) | Eight feature families, combined CSV and metadata |
| [data/analysis/](data/analysis/) | Missing values, correlations and leakage reports |
| [data/visualizations/](data/visualizations/) | Charts, feature labels and standalone HTML |
| [main.cpp](main.cpp) and [tests/](tests/) | C++ terminal entry point and regression suites |
| [frontend/](frontend/) | React, TypeScript and Vite interface |

## Roadmap

- **Implemented through V0.5** — driver and circuit tools, standings updates, race results and the historical archive.
- **Implemented in V0.6.1–V0.6.9** — eight pre-race feature families, validated integration, exploratory analysis, visualizations and temporal leakage checks.
- **Planned** — define prediction targets, compare baselines on later races and evaluate models chronologically. Race prediction, machine learning and strategy simulation remain future work.
