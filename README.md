# PodiumPredict

Explore Formula 1 race history and test how well previous results predict a driver's chance of finishing on the podium.

[![CI](https://github.com/Nishant788-v/F1-Race-Predictor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Nishant788-v/F1-Race-Predictor/actions/workflows/ci.yml)

![PodiumPredict Analytics showing cumulative GP points for five drivers in 2025 and Lando Norris's points per race across seasons](docs/assets/analytics-2025.png)

*Analytics · 2025 season. The chart uses [Jolpica F1 race results](docs/OPERATIONS.md#data-rights-and-attribution) and excludes sprint points.*

## What you can explore

- **Race history.** Browse 115 Grands Prix from 2022–2026, inspect official classifications and compare teammates at the same circuit.
- **Driver and constructor form.** Follow points, finishes and starting positions across a season. Select a race to compare drivers using only their earlier Grand Prix results.
- **Podium probabilities.** Reproduce an offline study using 2,342 eligible driver entries and 68 engineered predictors, including recent form, reliability, grid history and previous visits to each circuit.

## How well did the models perform?

The V0.7.3 study evaluated three model families on the same 24 races in 2025. Before each Grand Prix, we refit each model using only earlier races. Logistic Regression reduced average race log loss by **18.16%** compared with the historical driver rate. XGBoost selected **two of the three podium finishers per race** on average.

| Method | Log loss ↓ | Precision@3 ↑ |
| --- | ---: | ---: |
| Driver history | 0.29087 | 54.17% |
| Logistic Regression | **0.23804** | 62.50% |
| Random Forest | 0.24881 | 62.50% |
| XGBoost | 0.24303 | **66.67%** |

Log loss rewards accurate probabilities across the entire field. Precision@3 measures the share of the three highest-ranked drivers who reached the podium. The sample is too small to establish a clear winner among the trained models. [See the paired confidence intervals](docs/ML_MODEL_DEVELOPMENT.md#paired-comparisons).

The [V0.7.4 calibration study](docs/CALIBRATION.md) revisited the same season. Adjusting Logistic probabilities to sum to three on complete fields reduced log loss to **0.23653** without changing the picks. Ranking by recorded starting grid reached **75%** precision, but the grid comes from final results and its publication time is unknown.

## Run locally

The **React and TypeScript** website uses Vite and bundled data. With Node.js LTS and npm installed, run these commands from the repository root on Windows, macOS or Linux.

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. Choose **More → Analytics** and select 2025 to reproduce the preview. In PowerShell, use `npm.cmd` if script execution is restricted.

The website runs independently of the [C++17 terminal](docs/OPERATIONS.md#c-terminal) and the [Python evaluation pipeline](docs/ML_MODEL_DEVELOPMENT.md#reproduce-in-powershell), which uses pandas, NumPy, scikit-learn and XGBoost.

## Limitations

This is a retrospective evaluation. The website provides no live forecasts. Incomplete entry lists and publication timestamps prevent verification of exactly what was known one hour before each scheduled start. The 2026 results are available for browsing and remain locked for model evaluation.

[Documentation](docs/README.md) · [Dataset](docs/ML_DATASET.md) · [Benchmarks](docs/BASELINE_EVALUATION.md) · [Model study](docs/ML_MODEL_DEVELOPMENT.md) · [Changelog](CHANGELOG.md)
