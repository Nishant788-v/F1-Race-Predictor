# PodiumPredict V0.7.3 · Pre-race Logistic Regression

This document records the original Logistic Regression experiment. The [expanded V0.7.3 comparison](ML_MODEL_DEVELOPMENT.md) includes both tree families and updates the next milestone recommendation.

## Decision

Use the **68-predictor L2 model with C = 0.01 and no missingness indicators** as the probability benchmark for the next milestone. Retain the driver-history comparison and keep recent form as the ranking benchmark. Both ordinary and contiguous-block paired intervals support improved probability losses in 2025. The difference in ranking hits is inconclusive. So is the margin over the compact model.

This is a retrospective experiment with a date-only archive and incomplete historical publication and roster records. The prediction contract is the official Grand Prix podium at scheduled start minus 60 minutes. The archive cannot establish strict availability at that time. The procedure uses the [V0.7.1 roster proxy](ML_DATASET.md), the [V0.7.2 chronological benchmarks](BASELINE_EVALUATION.md) and the [V0.7 roadmap](V0.7_ROADMAP.md). No 2026 evaluation, production estimator, service or website integration is included.

## Reproduce locally

Run from the repository root. Use a dedicated environment, including for the baseline run. On Windows PowerShell:

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-models.txt
& $py -m pip check
& $py scripts/build_ml_dataset.py
& $py scripts/verify_ml_dataset.py
& $py scripts/evaluate_baselines.py
& $py scripts/evaluate_baselines.py --validate
& $py scripts/logistic_inputs.py
& $py scripts/evaluate_logistic.py
```

Review `build/logistic-v0.7.3/development/frozen.json` before validation. The reviewed SHA-256 is `ae7f92c95dfdb468ba6bd3b1f9b7f76fdd4ec186f7ba79fd053e26d98a9019ad`. The choices were fixed before reading any 2025 Logistic Regression scores. The earlier milestone's 2025 baseline values were already known.

```powershell
& $py scripts/evaluate_logistic.py --validate
& $py scripts/logistic_gallery.py
& $py scripts/test_logistic.py -v
& $py -m unittest discover -s scripts -p "test_*.py" -v
Invoke-Item build/logistic-v0.7.3/gallery/index.html
```

On Linux use `python3 -m venv .venv` and run the same Python commands with `.venv/bin/python`. CI installs `requirements-models.txt`, which includes the Logistic Regression and feature dependencies. The tests build their own temporary dataset. Local execution used Python 3.12.14, scikit-learn 1.8.0, SciPy 1.17.1, NumPy 2.4.6, pandas 3.0.3, joblib 1.5.3 and threadpoolctl 3.6.0. Wheel resolution was also checked for Linux CPython 3.11. Low-order floating point differences can occur on other platforms. Reproduce both stages in the same environment.

## Outputs and controls

All derived files stay in ignored local directories under `build/logistic-v0.7.3/`. Keep the generated files local pending redistribution review.

- `audit/audit.json` and `changes.csv` give the source reconciliation, including every changed cell, original value, new value and responsible withdrawal.
- `development/` and `validation/` contain separate `experiment.json` records with package versions, source and dataset checksums, baseline ledger digest, code hashes and generated file hashes. `frozen.json` contains the grid, allowlists, selection, preprocessing and refit policy.
- `eligible_features.csv` holds the ordered versioned predictors for the unlocked prefix. `folds.json` records prior GPs, sample counts and test GP. `fits.json` captures dropped features, intercepts, iterations and warnings.
- `predictions.csv` stores raw forecasts before outcome joins. `forecasts.csv` adds names, results, rank and individual log loss for review. `per_race.csv` includes raw probability sums. `metrics.json` has calibration bins, scores, subgroup counts, sensitivity and confidence intervals.
- `coefficients.csv` records each retained standardized coefficient, odds ratio, median, center and scale by fit. `training_correlations.csv` uses the last development training prefix. `contributions.csv` records feature values and log-odds terms for the six example fields.
- `gallery/index.html` contains 14 standalone SVG charts and six expandable race tables. Select a driver to inspect the four largest terms. `gallery/race_tables.md` has the same 119 observations for text review. `gallery/development_diagnostics.csv` independently checks the pooled calibration equations.

The validation command checks development hashes and recomputes the selection from the 46 saved candidate score sets. Mismatches block validation. The model scripts also recompute and compare saved V0.7.2 experiment files before fitting. Repeating both stages on the same machine reproduced all 23 model experiment files byte for byte. No fitted model is serialized.

## Audit of the 68 features

The approved manifest matched `701bb403335a5d5905f2f205ab4fe40882c5ce16b9f4dc36cfba5025b118243b`. The contract remains 2,342 eligible observations, 115 GPs, 345 podiums, 1,997 negatives and 9,314 missing cells.

The existing archive computes history over recorded results, including two drivers already withdrawn at cutoff. That definition is reproducible. Using it unchanged would give some entrants a different prior window from the eligible population used by the baselines. In particular, Stroll's 2023 R17 and R18 five-race point means change from 0.4 to 0.6 and from 0.0 to 0.4.

`scripts/logistic_inputs.py` creates **eligible-history-0.7.3**. It reuses the eight existing builders after omitting the two pre-cutoff withdrawals, then reconciles every result with the independent pre-start replay. Every driver in a GP is scored before that event enters history. Both original and revised definitions matched independent replay within absolute tolerance 1e−12. No missing location changed. No original file was overwritten.

| Family | Columns affected | Cells changed |
| --- | ---: | ---: |
| Driver form | 3 | 16 |
| Constructor | 1 | 20 |
| Circuit | 4 | 21 |
| Reliability | 3 | 26 |
| Grid history | 7 | 60 |
| Racecraft | 9 | 74 |
| Teammate | 8 | 80 |
| Consistency | 8 | 49 |
| **Total** | **43 of 68** | **346 of 159,256** |

38 driver-race rows changed. Schumacher's 2022 Saudi withdrawal accounts for 53 cells, Stroll's 2023 Singapore withdrawal for 293. Removing each independently reproduced its changes with no overlap and no change at or before the withdrawal. Earlier window slots and team means explain effects on teammates and later constructor entrants. The year-by-year integrity counts are 47, 203, 84, 7 and 5 cells respectively across 2022–26. The last year was inspected solely for integrity. Only allowed years are rebuilt into model inputs.

A separate mutation replay of all 92 unlocked GPs changed zero of 124,848 current-event predictor cells. Changing future results and truncating future rows at 15 boundaries produced zero mismatches across 1,839,944 comparisons. These checks establish temporal ordering under the recorded snapshot. They cannot verify when historical corrections became public.

## Training policy

The initial prefix is 439 eligible entries at 22 GPs in 2022. The 46 development forecasts cover 918 entrants and 138 positives in 2023–24. The first validation forecast uses 1,357 previous entries. Validation covers 479 entrants and 72 positives across 24 GPs in 2025. The engine rejects missing or reordered GPs, partition errors and locked dates. Each candidate receives the same verified roster and training prefix. Save all entrant probabilities before releasing the current outcome vector to the next fit.

The scikit-learn pipeline is refitted from scratch for every event. Select a predefined numeric allowlist, impute training medians and optionally append indicators for fields missing during training. Omit all-missing training columns for that fold. Remove constant columns after imputation and scale retained terms by training mean and population standard deviation. No zero is treated as missing. Reject invalid types, duplicate keys, infinities, unexpected features and invalid probabilities. Nine all-missing circuit columns and two constant circuit counts dropped out of the first full fit. Later folds can use them as history accumulates.

The target is binary. L2 Logistic Regression uses LBFGS with `l1_ratio=0`, tolerance 1e−8, maximum 2,000 iterations, seed 73017 and a single numerical thread. Use natural prevalence. There is no oversampling, synthetic data, class balancing, normalization of the field probabilities or fitted post-processing. All 920 development and 48 validation fits converged with zero warnings. Maximum iteration counts were 794 and 43 respectively.

### Compact allowlist

| Predictor | Rationale |
| --- | --- |
| `avg_points_last_5` | Recent scoring form |
| `team_avg_points_last_5` | Recent constructor competitiveness |
| `avg_grid_last_5` | Historical starting position as a pace proxy |
| `driver_dnf_rate_last_10` | Recent failure to finish among starts |
| `podiums_last_5` | Recent conversion of appearances into podiums |
| `reliability_prior_starts` | Experience accumulated in the available archive |
| `circuit_avg_points` | Prior scoring record at the venue |
| `team_circuit_avg_points` | Team performance at that venue, including information for an incoming driver |

Full uses all 68 previously approved columns in manifest order. Context, IDs, names, flags, results and actual target grid are excluded. All four family/indicator combinations use the same five C values. Lower C means stronger regularization. Select by minimum race-mean log loss. Exact ties use Brier, smaller family, no flags and then lower C. Calibration and seasonal stability are review diagnostics. Freeze the winner and best candidate per family. The second family is a prespecified comparison, with no reselection on validation.

## All development candidates

| Family | Flags | C | Loss | Brier | 2023 loss | 2024 loss | Slope | Hits / 3 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| compact | no | 0.001 | 0.34586 | 0.10497 | 0.35564 | 0.33689 | 2.97828 | 1.56522 |
| compact | no | 0.01 | 0.29067 | 0.09018 | 0.29262 | 0.28889 | 1.30611 | 1.60870 |
| compact | no | 0.1 | 0.28638 | 0.09000 | 0.29385 | 0.27954 | 0.99914 | 1.54348 |
| compact | no | 1.0 | 0.29560 | 0.09057 | 0.31444 | 0.27833 | 0.88817 | 1.54348 |
| compact | no | 10.0 | 0.29751 | 0.09091 | 0.31834 | 0.27842 | 0.86891 | 1.54348 |
| compact | yes | 0.001 | 0.34583 | 0.10493 | 0.35549 | 0.33698 | 2.97983 | 1.56522 |
| compact | yes | 0.01 | 0.29049 | 0.09008 | 0.29184 | 0.28925 | 1.29882 | 1.60870 |
| compact | yes | 0.1 | 0.28628 | 0.09016 | 0.29180 | 0.28122 | 0.98340 | 1.56522 |
| compact | yes | 1.0 | 0.29691 | 0.09209 | 0.31198 | 0.28309 | 0.85305 | 1.56522 |
| compact | yes | 10.0 | 0.32095 | 0.09452 | 0.35380 | 0.29083 | 0.73043 | 1.54348 |
| full | no | 0.001 | 0.29836 | 0.09144 | 0.29814 | 0.29857 | 1.60281 | 1.58696 |
| full | no | 0.01 | 0.28165 | 0.08896 | 0.27813 | 0.28487 | 1.00808 | 1.54348 |
| full | no | 0.1 | 0.30355 | 0.09474 | 0.30996 | 0.29768 | 0.72819 | 1.50000 |
| full | no | 1.0 | 0.36200 | 0.10589 | 0.40265 | 0.32473 | 0.50373 | 1.34783 |
| full | no | 10.0 | 0.45557 | 0.11976 | 0.56256 | 0.35749 | 0.34045 | 1.28261 |
| full | yes | 0.001 | 0.29816 | 0.09139 | 0.29774 | 0.29854 | 1.59589 | 1.58696 |
| full | yes | 0.01 | 0.28179 | 0.08895 | 0.27824 | 0.28505 | 0.99622 | 1.54348 |
| full | yes | 0.1 | 0.30596 | 0.09530 | 0.31311 | 0.29941 | 0.69984 | 1.54348 |
| full | yes | 1.0 | 0.37716 | 0.10864 | 0.42746 | 0.33105 | 0.45437 | 1.34783 |
| full | yes | 10.0 | 0.50259 | 0.12471 | 0.65167 | 0.36594 | 0.28612 | 1.17391 |

The full winner scored .27813 and .28487 across the two development seasons. The compact finalist varied from .29180 to .28122. On the full set, C = 10 increased loss to .45557 without indicators and .50259 with them. The extreme slopes and poor out-of-fold losses suggest overfitting under weak regularization. The strongly regularized winner showed no comparable deterioration. The compact flags improved loss by only .00010 at C = .1. Adding flags to full at C = .01 worsened loss by .00015.

The two C = 10 full candidates saturated the original calibration diagnostic. Their original diagnostic fields remain null in the frozen metrics. The gallery checks the same two binomial residual equations from a neutral starting point and supplies the two flagged fallback slopes above. All other development estimates agreed within 1e−7. The estimates describe saved forecasts only. No probability was recalibrated.

## Comparison on identical fields

Follow the [baseline metrics](BASELINE_EVALUATION.md) exactly. Log loss uses natural logs and a 1e−15 scoring floor. Brier is squared probability error. Average within GP and then equally across GPs. Skill is one minus the Brier ratio to equal field. AP is pooled stepwise average precision with equal-score groups. Calibration uses the pooled intercept and slope of observed outcomes against the predicted log odds. The ideal pair is 0 and 1. Equal-field calibration follows mechanically from three positives per race. It has no within-race discrimination.

| Period | Method | Loss | Brier | Skill | AP | Intercept | Slope | Mean p | Mean sum [range] |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Dev | Equal | .42329 | .12774 | 0% | .1507 | 0 | 1 | .1503 | 3.000 |
| Dev | Driver | .30399 | .09560 | 25.16% | .4922 | −.095 | .983 | .1575 | 3.144 [2.948, 3.424] |
| Dev | Constructor | .32219 | .10292 | 19.43% | .4304 | −.218 | .827 | .1538 | 3.069 [2.900, 3.572] |
| Dev | Compact | .28628 | .09016 | 29.42% | .5595 | −.063 | .983 | .1542 | 3.078 [2.124, 3.776] |
| Dev | Full | .28165 | .08896 | 30.36% | .5627 | +.024 | 1.008 | .1490 | 2.974 [1.905, 3.463] |
| 2025 | Equal | .42327 | .12773 | 0% | .1506 | 0 | 1 | .1503 | 3.000 |
| 2025 | Driver | .29087 | .09229 | 27.74% | .4749 | +.177 | 1.204 | .1545 | 3.084 [3.008, 3.399] |
| 2025 | Constructor | .33053 | .10803 | 15.42% | .3024 | −.206 | .817 | .1519 | 3.031 [2.969, 3.045] |
| 2025 | Compact | .24348 | .07418 | 41.92% | .6446 | +.174 | 1.141 | .1478 | 2.949 [2.578, 3.293] |
| 2025 | Full | **.23804** | **.07180** | **43.78%** | **.6640** | +.021 | 1.110 | .1559 | 3.112 [2.575, 3.610] |

Relative to driver history, development loss fell .02234 (7.35%) and Brier .00665 (6.95%). In 2025 loss fell .05283 (18.16%) and Brier .02049 (22.20%). Relative to constructor history, validation loss fell .09249 (27.98%). Full improved on compact by .00544 (2.23%) in 2025, with little evidence of a stable difference.

### Top three

Boundary ties receive expected credit over equally likely selections. Precision@3 and the fraction of true podium drivers found are identical. Perfect means all three without regard to order. Recent form is ranking only.

| Method | Dev hits | Precision | Perfect | 2025 hits | Precision | Perfect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Equal | .451 | 15.03% | .088% | .451 | 15.03% | .088% |
| Driver | 1.424 | 47.46% | 7.61% | 1.625 | 54.17% | 8.33% |
| Constructor | 1.370 | 45.65% | 7.61% | .896 | 29.86% | 0% |
| Recent form | 1.587 | 52.90% | 6.52% | 1.854 | 61.81% | 12.50% |
| Compact | 1.565 | 52.17% | 6.52% | 1.875 | 62.50% | 8.33% |
| Full | 1.543 | 51.45% | 8.70% | 1.875 | 62.50% | 12.50% |

Full averaged 1.682 hits in 2023 and 1.417 in 2024. Against form the difference went from −.0435 hits in development to +.0208 hits in 2025. The latter is half an expected hit across 24 races.

### Paired uncertainty

The same race indices apply to each method in a comparison. Use 10,000 percentile resamples with seed 72017. The block check draws contiguous four-GP sequences with replacement and truncates the last block to the original length. This respects local dependence while giving endpoint races less representation. It is a sensitivity check. Results condition on the realized forecasts and omit selection uncertainty.

| Period and comparison | Difference | 95% whole GP | 95% four-GP blocks |
| --- | ---: | --- | --- |
| Dev full − driver loss | −.02234 | [−.04249, −.00189] | [−.04055, +.00104] |
| Dev full − driver Brier | −.00665 | [−.01413, +.00098] | [−.01308, +.00117] |
| Dev full − form hits | −.04348 | [−.17418, +.08696] | [−.18478, +.06522] |
| Dev compact − full loss | +.00463 | [−.00527, +.01595] | [−.00762, +.01552] |
| 2025 full − driver loss | −.05283 | [−.09725, −.00604] | [−.10255, −.00315] |
| 2025 full − driver Brier | −.02049 | [−.03748, −.00317] | [−.03960, −.00143] |
| 2025 full − form hits | +.02083 | [−.12500, +.16667] | [−.14583, +.14583] |
| 2025 compact − full loss | +.00544 | [−.00205, +.01294] | [−.00298, +.01168] |

### Calibration and error analysis

Validation mean probability was .1559 versus 72/479 = .1503 observed. The mean field sum exceeded three by .112. A slope of 1.110 suggests modest underdispersion, but specific bands differ in both directions. Among 326 estimates below 10%, the mean was 2.7% versus 1.5% observed. For 20 estimates in the 50–60% band, 54.2% was predicted versus 35% observed. For 12 estimates in the 60–70% band it was 64.1% versus 83.3%. Report these small bins cautiously. A global correction would need separate testing.

Unexpected podiums and missed podiums among strong contenders contributed some of the largest losses. These outcomes informed the review only. Individual forecasts and worked examples stay in the local reports.

| Group | Development entries / GPs | Full loss | Validation entries / GPs | Full loss |
| --- | ---: | ---: | ---: | ---: |
| No earlier eligible entry | 6 / 5 | .0539 | 3 / 1 | .0527 |
| 1–4 earlier entries | 25 / 14 | .0283 | 18 / 5 | .0428 |
| 5+ earlier entries | 887 / 46 | .2911 | 458 / 24 | .2465 |
| First entry after team ID change | 11 / 5 | .1647 | 8 / 3 | .0406 |
| No earlier driver visit here | 154 / 34 | .0734 | 122 / 24 | .1393 |
| At least ten missing predictors | 24 / 16 | .1188 | 10 / 3 | .0289 |
| Fewer than 20 eligible entrants | 38 / 2 | .4461 | 19 / 1 | .1531 |
| 19 recorded results | 19 / 1 | .3988 | 19 / 1 | .1531 |
| Uncertain DNS | 1 / 1 | .0184 | 0 / 0 | — |
| Podium with driver prior below 10% | 13 / 12 | 2.5338 | 4 / 4 | 3.2720 |
| Retirement with driver prior at least 40% | 7 / 7 | .7271 | 3 / 3 | .5695 |

Subsets overlap and use equal weights for represented GPs. The last two condition on outcomes and describe errors only. Debut is relative to this archive and constructor ID changes include rebranding. No driver with fewer than five earlier entries reached the podium here. Excluding short recorded fields from reporting changes full loss to .27904 and .24174. Masking the uncertain DNS race gives .27241 in development and leaves validation unchanged. These masks do not rewrite training history.

## Interpreting the model

For a standardized input z, the signed term in log odds is coefficient × z. The odds ratio below is exp(mean coefficient) for a one-training-SD increase holding all other standardized values fixed. Ranges describe the 46 overlapping development fits, not confidence intervals.

| Feature | Mean | Min to max | Odds ratio |
| --- | ---: | --- | ---: |
| Points standard deviation, last 10 | +.1270 | +.0887 to +.1614 | 1.135 |
| Median finish, last 10 | −.1264 | −.1440 to −.1148 | .881 |
| Mean grid, last 10 | −.1233 | −.1427 to −.1030 | .884 |
| Top-ten grid fraction, last 10 | +.1218 | +.0950 to +.1486 | 1.130 |
| Best finish, last 10 | −.1204 | −.1395 to −.0943 | .887 |
| Constructor mean finish, last 5 | −.1163 | −.1521 to −.1007 | .890 |
| Constructor mean points, last 5 | +.1133 | +.0998 to +.1445 | 1.120 |
| Driver mean points, last 5 | +.1053 | +.0971 to +.1143 | 1.111 |

Larger position numbers indicate worse performance, so negative grid and finish associations are plausible. A positive spread in points can reflect scoring opportunities among competitive drivers while frequent zero scorers show little variation. It does not imply that increasing inconsistency causes podiums. The last development training prefix had correlation .961 between the five- and ten-race grid means and .927 between driver and constructor five-race mean points. L2 can share weight across these predictors. Coefficients cannot establish causality or independent importance.

In the compact finalist the missing driver-circuit points indicator averaged −.116 and the missing constructor-form indicator +.144 per training SD. Several driver-history flags were identical or nearly so. A binary switch changes standardized input by 1/scale, not generally one SD. Those flags often identify archive boundaries and sparse history. The primary model omitted indicators.

## Review and next milestone

Inspect Bahrain 2023, Saudi Arabia, Australia and São Paulo 2024, and Australia and Britain 2025 in the local gallery. Ranks are determined before joining outcomes. Contributions reconstruct the raw probability from the fold intercept and all standardized terms. Only the largest four terms are displayed per driver in the interactive view.

The [expanded V0.7.3 comparison](ML_MODEL_DEVELOPMENT.md) evaluates Random Forest and XGBoost on the same prefixes and includes seed sensitivity, race-level and block intervals. The 2026 evaluation remains locked. Repeated use of 2025 weakens its status as independent evidence. Reserve genuinely new races for prospective assessment.
