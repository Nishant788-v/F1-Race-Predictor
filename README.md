# PodiumPredict

**Formula 1 results, interactive analytics and retrospective podium probability models**

[Changelog](CHANGELOG.md) · [V0.7 roadmap](V0.7_ROADMAP.md) · [V0.7.3 model comparison](ML_MODEL_DEVELOPMENT.md)

PodiumPredict lets you reconstruct a driver's form immediately before a Grand Prix and compare it with their team's results and circuit history. Before Miami 2025, Lando Norris averaged **17.6 points** over his last five races and **8.33 points** over three earlier visits to Miami. You can inspect both figures on the same row without using the Miami 2025 result.

[Website guide](frontend/README.md) · [Combined dataset](data/features/combined_features.csv) · [Feature guide](FEATURE_ENGINEERING.md) · [Analysis reports](data/analysis/README.md) · [Offline explorer](data/visualizations/correlation_explorer.html)

## Compare podium probability models offline

The [dataset builder](ML_DATASET.md) verifies 2,342 eligible driver entries across 115 Grands Prix. The [baseline engine](BASELINE_EVALUATION.md) replays complete race fields. The [local ML study](ML_MODEL_DEVELOPMENT.md) compares Logistic Regression, Random Forest and XGBoost on 46 development races in 2023–24 and 24 validation races in 2025. Each fit uses only earlier races. The 2026 evaluation remains locked.

Logistic Regression had the lowest 2025 log loss (0.23804 against driver history at 0.29087). XGBoost averaged 2.00 correct podium picks against 1.85 for recent form. The ranking lead is uncertain. These are retrospective results. Incomplete entrant and publication records prevent us from verifying exactly what was available 60 minutes before each scheduled start. Follow the [PowerShell instructions](ML_MODEL_DEVELOPMENT.md#reproduce-in-powershell) to rebuild the experiments and offline gallery. Keep derived data and forecasts local.

## Run the website

Use a current Node.js LTS release with npm. From the repository root, run the following commands.

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. Start with **Results** for individual classifications, **Driver comparison** for head-to-head records, or **Analytics** for season and circuit trends. **Data management** explains coverage, missing values and validation. The What-if Predictor is a placeholder. Training and evaluation run separately in local Python scripts.

The React and TypeScript application loads pages on demand. Vite bundles local CSV and JSON snapshots, so the analysis works without a running Python process, terminal executable or API server. See the [route map and frontend tests](frontend/README.md) for details.

### Reading the snapshots

The Jolpica Grand Prix archive ends at **2026 round 23**. Standings and season profiles use a separate **round 22** snapshot. Earlier years have GP results and points totals, without official historical championship tables. Sprint scores and championship adjustments can affect standings. The archive has no qualifying classifications. [Three conflicting grid entries](frontend/RACE_ARCHIVE.md#calendar-and-classification-checks) are preserved and excluded from archive position changes. Race-day reports confirm pit-lane starts in those cases.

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

An [independent replay](data/analysis/leakage_by_feature.csv) reconstructed all 159,392 cells within tolerance, including the blanks. Changing current and future results left earlier features unchanged in the tested cases. Historical publication times and later corrections remain uncertain. See the [integration guide](FEATURE_ENGINEERING.md#v069-integration-and-validation) for the full audit and evaluation plan.

## Refresh data

The verification commands above read saved files. Regeneration writes new files. Use a separate working copy to review changes before replacing a known snapshot.

1. Stage a season update with `python scripts/update_standings.py --season 2026 --output-dir build/season-review`. This requires network access. Review the standings, round files, calendar and metadata as a set. Confirm that drivers, teams and circuit IDs resolve and the archive covers the new cutoff.
2. For historical updates follow the [archive procedure](HISTORICAL_DATA.md). Compare per-season rows, dates and classifications before accepting revised results. Keep the two snapshots separate. Record new discrepancies and never backfill one from the other.
3. After changing history, regenerate all eight families using the [feature guide](FEATURE_ENGINEERING.md), then follow [integration and report regeneration](FEATURE_ENGINEERING.md#inspect-or-regenerate) in order. A fresh `python scripts/audit_data_leakage.py --full` rewrites leakage reports. Summary and failures modes only inspect saved results.
4. After accepting a changed cutoff or changed features, run `node frontend/scripts/profile-form.mjs`, review the generated extract and run it again with `--check`. Review manually maintained biographies, car seasons, credits, cutoff labels and mapping tests before serving a new season. Rebuild and rerun [website verification](frontend/README.md#verification).
5. [Paddock refresh](frontend/PADDOCK.md) is independent. The default build ships saved headlines. No job or remote feed is required to browse the site.

## Other ways to use the project

- **C++ terminal.** Browse local driver and circuit snapshots, search standings or inspect completed races. Option 14 refreshes one season and requires Python on PATH and network access. The terminal retains its V0.4 menu.
- **Offline explorer.** Open the standalone correlation HTML file locally to compare feature pairs without starting the website.

To compile and launch the terminal with a C++17 compiler on Windows, run the following from the repository root.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
g++ -std=c++17 main.cpp Driver.cpp Circuit.cpp -o build/PodiumPredict.exe
.\build\PodiumPredict.exe
```

[GitHub Actions](.github/workflows/ci.yml) runs Python and three C++ suites plus a separate website job for the profile extract, type checks, tests and production build. Run the [website checks](frontend/README.md#verification) and [terminal regression checks](FEATURE_ENGINEERING.md#local-regression-checks) locally before submitting changes.

## Data rights and attribution

The project reformats and aggregates [Jolpica F1 data](https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The source terms address commercial licensing separately. Photos, circuit graphics, fonts, flags, marks and publisher content have separate sources and conditions. See the [public deployment review](CHANGELOG.md#public-deployment-review). No project-wide software licence has been selected. This independent project has no affiliation with Formula 1, the FIA or the teams.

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
- **Implemented in V0.6.10** — responsive website, searchable profiles, race archive, driver comparison, field analytics and dataset health reports.
- **V0.7.1 and V0.7.2** — verified podium dataset, eligibility policy and chronological statistical benchmarks.
- **V0.7.3** — fold-local model training, paired race comparisons and offline model diagnostics. Prospective evaluation requires timestamped entrants and inputs.
