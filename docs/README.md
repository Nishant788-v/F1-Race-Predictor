# PodiumPredict documentation

[Project overview](../README.md) · [Changelog](../CHANGELOG.md)

## Explore the project

| Goal | Guide |
| --- | --- |
| Understand the code and run regressions | [Architecture, snapshot policy and checks](ARCHITECTURE.md) |
| Run the website or find a page | [Setup and routes](../frontend/README.md) · [Terminal equivalents](../frontend/TERMINAL_MIGRATION.md) |
| Run the C++ application or check a snapshot | [Local operations](OPERATIONS.md) · [Refresh procedure](OPERATIONS.md#refresh-data) |
| Understand the archive | [Historical data](HISTORICAL_DATA.md) · [Classification and grid exceptions](../frontend/RACE_ARCHIVE.md) |
| Inspect individual predictors | [Feature engineering](FEATURE_ENGINEERING.md) · [Missingness and leakage](../data/analysis/README.md) · [Correlation atlas](../data/visualizations/README.md) |
| Check sources and reuse conditions | [Credits and data rights](OPERATIONS.md#data-rights-and-attribution) · [Deployment review](../CHANGELOG.md#public-deployment-review) |

## Reproduce the offline study

Start with the [V0.7.3 results](ML_MODEL_DEVELOPMENT.md#results) or follow the [reproduction commands](ML_MODEL_DEVELOPMENT.md#reproduce-in-powershell) from the repository root.

1. [V0.7.1 dataset](ML_DATASET.md) explains eligibility, podium labels, missing values and the historical roster proxy.
2. [V0.7.2 benchmarks](BASELINE_EVALUATION.md) define the reference methods, scoring rules and expanding windows.
3. [Logistic Regression](LOGISTIC_REGRESSION.md) traces feature corrections, regularization and coefficient interpretation.
4. [Model comparison](ML_MODEL_DEVELOPMENT.md) evaluates all three model families and reports uncertainty.
5. [Calibration and benchmarks](CALIBRATION.md) tests the recorded grid, probability transforms and race-level uncertainty.
6. [Qualifying readiness](QUALIFYING_READINESS.md) describes the evidence needed for a timestamped forecast.

The [original V0.7 proposal](V0.7_ROADMAP.md) records the initial plan. The study above documents the implementation.
