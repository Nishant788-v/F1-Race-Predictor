# PodiumPredict V0.7.3 · Comparing pre-race podium models

**Offline retrospective evaluation.** Logistic Regression scored best on 2025 probability quality. XGBoost made the most correct top-three selections. Keep Logistic Regression as the probability benchmark and recent form as the simple ranking benchmark. The 24 validation races leave considerable uncertainty about differences between fitted models.

## Interview explanation

The question is whether each eligible driver will finish in the official Grand Prix top three. A model can get the three names right while still being far too confident. I therefore score the probability given to every entrant, including unlikely podiums, and assess the three highest rankings separately.

I replay the calendar in order. Before each GP I build the training set from completed races, learn the preprocessing and fit a new model. I save one prediction per eligible entrant before adding that race to history. Racing teammates share a car design, and drivers compete for the same three places. Keeping whole races together prevents an outcome from one driver in the test race influencing a teammate's training data.

- **Logistic Regression** adds weighted, standardized inputs to an intercept and converts the resulting log odds to a probability with the sigmoid function. L2 regularization discourages large weights, particularly useful with overlapping measures of pace.
- **Random Forest** trains many trees using bootstrap samples of past entrants and random subsets of predictors at each split. It averages their leaf probabilities. Shallow depth and a minimum leaf size limit dependence on tiny historical groups. Tree bootstrapping happens inside the earlier training window only.
- **XGBoost** builds shallow trees in sequence. Each step uses the gradient and curvature of logistic loss to improve current estimates. A small learning rate limits each correction. It can learn interactions such as good driver form coinciding with a strong constructor.
- **An example of failure** is a surprise podium. A model can put a driver outside its top three with a 15% or a 1% chance. Both miss the pick, but the second incurs much greater log loss when the driver finishes on the podium. This is why we keep raw probabilities and inspect both scoring tasks.

## Data and boundaries

The [dataset contract](ML_DATASET.md) retains 2,342 of 2,344 recorded driver entries in 115 GPs, with 345 positives, 1,997 negatives and 9,314 missing predictor cells. The primary key is `season, round, driver_id`. Only official GP podiums are positive. The two verified pre-cutoff withdrawals were excluded. The eligible roster is a retrospective proxy for scheduled start minus 60 minutes. A delay does not move that cutoff. Historical publication times, some non-starters and later revisions remain unresolved.

The V0.7.1 manifest digest is `701bb403335a5d5905f2f205ab4fe40882c5ce16b9f4dc36cfba5025b118243b`. The verifier checks source hashes, decisions, alignment, schema and partitions before modeling. Full-snapshot integrity checks are separate from the experiment. The engine only constructs permitted events. There is no locked scoring mode.

| Period | Role | GPs | Entries | Podiums | Missing cells in model inputs |
| --- | --- | ---: | ---: | ---: | ---: |
| 2022 | Initial history | 22 | 439 | 66 | 5,394 |
| 2023–24 | Expanding development | 46 | 918 | 138 | 1,911 |
| 2025 | Frozen rolling validation | 24 | 479 | 72 | 846 |
| 2026 | Integrity only | 23 | 506 | — | — |

All 68 historical predictors were audited. The archived rolling windows count two withdrawals as recorded appearances. This explains the Stroll discrepancy at 2023 rounds 17 and 18. The separate `eligible-history-0.7.3` variant rebuilds the eight families without those appearances. It changes 346 cells across 38 rows and 43 columns, with the same missing locations. Schumacher accounts for 53 cells and Stroll for 293. Independent replay matched both definitions within 1e−12. See the [eligibility audit](LOGISTIC_REGRESSION.md#audit-of-the-68-features). A mutation audit across 92 unlocked GPs found zero changed current-event cells in 124,848 comparisons and zero changes across 1,839,944 earlier cells tested at 15 future cutoffs. Original CSVs stay untouched.

## Architecture

| Component | Responsibility |
| --- | --- |
| `build_ml_dataset.py` and `verify_ml_dataset.py` | Build and check the versioned local dataset |
| [baseline_engine.py](../scripts/podium/evaluation/baseline_engine.py) and [baseline_metrics.py](../scripts/podium/evaluation/baseline_metrics.py) | Enforce chronology, replay baselines, score whole races, handle ties and resample GPs |
| `logistic_inputs.py` | Rebuild and reconcile eligible pre-race inputs |
| [logistic_model.py](../scripts/podium/evaluation/logistic_model.py) and `evaluate_logistic.py` | Define feature order, perform the L2 search and save its two family finalists |
| [ml_models.py](../scripts/podium/evaluation/ml_models.py) | Define the forest and boosting registry, train each complete earlier prefix, time fits and record feature effects |
| `compare_models.py` | Verify the prior studies, replay the selected Logistic Regression and tree candidates, check coverage, select on development and save reports |
| `model_gallery.py` | Check both stages and build a standalone HTML review with 16 SVGs, score tables and a block sensitivity CSV |

Development starts at 2023 round one. Validation starts at 2025 round one with all 1,357 prior entries. Each later validation GP may use earlier resolved validation events, following the same fixed expanding-window policy. All methods use identical eligible fields. Each replay checks the V0.7.2 baselines against the saved experiments. The comparison checks entrant order and every reference and selected Logistic Regression score against the preceding experiment within 1e−12. The earlier study had already reported the 2025 baseline and Logistic Regression scores before the tree comparison. This is a reused validation period. The new tree settings were frozen using 2023–24, without adjusting them after seeing 2025 tree results.

### Predictors

The compact set was defined using domain reasoning before validation.

| Predictor | Information |
| --- | --- |
| `avg_points_last_5` | Recent scoring form |
| `team_avg_points_last_5` | Constructor strength across its entrants |
| `avg_grid_last_5` | Typical recent starting position |
| `driver_dnf_rate_last_10` | Recent retirement risk |
| `podiums_last_5` | Recent conversion of starts into podiums |
| `reliability_prior_starts` | Experience in available history |
| `circuit_avg_points` | Prior performance at the venue |
| `team_circuit_avg_points` | Venue-specific constructor history, useful for transfers |

Full uses the exact V0.7.1 allowlist in order. The additional measures cover different histories, position changes, reliability causes, performance relative to a teammate and variability. [Feature engineering](FEATURE_ENGINEERING.md) defines the windows.

- **Driver form (5)**  `avg_points_last_5`, `avg_finish_last_5`, `wins_last_5`, `podiums_last_5`, `prior_races_count`.
- **Constructor strength (6)**  `team_avg_points_last_5`, `team_avg_finish_last_5`, `team_wins_last_5`, `team_podiums_last_5`, `team_dnf_rate_last_5`, `team_prior_races_count`.
- **Circuit performance (11)**  `circuit_avg_finish`, `circuit_avg_points`, `circuit_wins`, `circuit_podiums`, `circuit_prior_races_count`, `circuit_avg_positions_gained`, `team_circuit_avg_points`, `team_circuit_avg_finish`, `team_circuit_wins`, `team_circuit_podiums`, `team_circuit_prior_races_count`.
- **Reliability (9)**  `driver_dnf_rate_last_5`, `driver_dnf_rate_last_10`, `driver_finish_rate_last_10`, `consecutive_finishes`, `races_since_last_dnf`, `driver_mechanical_dnf_rate`, `driver_incident_dnf_rate`, `team_mechanical_dnf_rate_last_10`, `reliability_prior_starts`.
- **Historical grid (9)**  `avg_grid_last_5`, `avg_grid_last_10`, `best_grid_last_5`, `grid_std_last_10`, `front_row_rate_last_10`, `top_5_grid_rate_last_10`, `top_10_grid_rate_last_10`, `pole_start_count_last_10`, `grid_prior_valid_count`.
- **Racecraft (10)**  `avg_positions_gained_last_5`, `avg_positions_gained_last_10`, `median_positions_gained_last_10`, `position_gain_rate_last_10`, `position_loss_rate_last_10`, `position_retention_rate_last_10`, `best_recovery_last_10`, `worst_position_change_last_10`, `positions_gained_std_last_10`, `racecraft_prior_valid_count`.
- **Teammate comparisons (8)**  `teammate_win_rate_last_10`, `teammate_avg_finish_gap_last_10`, `teammate_avg_points_gap_last_10`, `teammate_grid_win_rate_last_10`, `teammate_avg_grid_gap_last_10`, `teammate_points_share_last_10`, `teammate_comparison_count`, `teammate_grid_comparison_count`.
- **Consistency (10)**  `finish_std_last_5`, `finish_std_last_10`, `points_std_last_5`, `points_std_last_10`, `median_finish_last_10`, `best_finish_last_10`, `worst_finish_last_10`, `finish_range_last_10`, `avg_absolute_finish_deviation_last_10`, `consistency_prior_valid_count`.

No identity, race context, current grid, outcome, standings, editorial or target fields enter the matrix. Both sets use a fresh scikit-learn pipeline on each training prefix. Median imputation preserves real zeros. Entirely absent training columns drop for that fold. A variance filter removes constants. The first full fold omits nine empty circuit features and two invariant counts. Logistic Regression standardizes using the training mean and population SD, with a separate development experiment for indicators learned from training missingness. Tree models split on unscaled, median-filled values. Every eligible entrant receives a prediction, even with sparse history. All fits use natural prevalence.

The last development training prefix shows correlation 0.961 between five- and ten-race mean grid and 0.927 between five-race driver and constructor mean points. This describes redundancy. No correlation filter was fitted to all seasons. The same instructions apply to later folds even when the available history changes.

## Predefined search

- **Logistic Regression** used L2, LBFGS, tolerance 1e−8 and a 2,000 iteration cap. Compare C in {0.001, 0.01, 0.1, 1, 10} on both feature sets, with and without training-derived missingness flags. The [20-row development table](LOGISTIC_REGRESSION.md#all-development-candidates) documents the full search. All 920 development fits converged.
- **Random Forest** used 100 Gini trees. Compare depth 4, minimum 12 samples per leaf and square-root feature sampling with depth 6, minimum 6 and half the features per split. Repeat each with seeds 73018 and 73019 to quantify sensitivity. Only seed 73017 can select or represent the model.
- **XGBoost 3.1.2** used 80 CPU histogram trees of depth 2 or 3, binary logistic objective, learning rate 0.05, minimum child weight 4, L1 0.1, L2 5, row fraction 0.9, column fraction 0.8, 64 bins and seed 73017. The iteration count was fixed without using validation for early stopping.

One numerical thread is used. Select a finalist per family by lowest mean race log loss on exactly 46 development folds. Break ties by Brier, compact first and shallower first for trees. Logistic ties similarly prefer compact, no indicators and lower C. Do not pick a forest seed from its performance. All three winners used the full set. The table uses the primary seed. The compact Logistic finalist includes indicators.

| Configuration | Compact loss | Full loss | Compact Brier | Full Brier |
| --- | ---: | ---: | ---: | ---: |
| Logistic best of each set | .28628 | **.28165** | .09016 | .08896 |
| Forest depth 4 | .28467 | **.27840** | .08974 | .08797 |
| Forest depth 6 | .32129 | .28109 | .09026 | .08891 |
| XGBoost depth 2 | .28675 | **.27822** | .09060 | .08833 |
| XGBoost depth 3 | .28712 | .28165 | .09060 | .08953 |

Frozen choices are `full_0.01` without indicators, `forest_full_4` and `boost_full_2`. Validation used only those choices plus two forest seed checks. The earlier Logistic study also retained its predefined compact comparison. The comparison ran 828 development and 120 validation fits, including seed repeats and Logistic replays.

Forest stability matters. Across the three seeds the selected forest spanned .27704–.27840 in development and .24663–.24881 in validation. The depth-six full forest ranged from .27975 to .31482 in development. One seed assigned zero probability to a real podium, which carries a large log penalty. The compact depth-six forest also did this for two seeds. The selected shallower forest avoided exact zeros in both periods. No probability adjustment was applied.

## Results

Each GP contributes equally to the mean of its driver binary log losses and squared errors (Brier). Only the logarithm uses a floor of 1e−15. Skill is 1 − Brier / equal-field Brier. The [V0.7.2 definitions](BASELINE_EVALUATION.md) use 3 divided by field size, driver or constructor podium rates shrunk with five prior entries, and recent points for ranking only.

Hits count the expected number of true podiums in the top three, sharing boundary ties uniformly. Precision@3 is hits divided by three, so these report the same information. Perfect is the probability of getting all three under that tie rule. AP is pooled non-interpolated average precision. ROC-AUC is the pooled positive-negative ordering probability with half credit for ties. These pooled measures weight entries and may reflect field size. For example, equal field has no within-race discrimination and a pooled AUC close to 0.5. A dash indicates a ranking-only method.

### Development · 2023–24

| Method | Log loss | Brier | Skill | AP | AUC | Hits / 3 | P@3 | Perfect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Equal field | 0.42329 | 0.12774 | 0.00% | 0.1507 | 0.5012 | 0.451 | 15.03% | 0.09% |
| Driver history | 0.30399 | 0.09560 | 25.16% | 0.4922 | 0.8515 | 1.424 | 47.46% | 7.61% |
| Constructor history | 0.32219 | 0.10292 | 19.43% | 0.4304 | 0.8391 | 1.370 | 45.65% | 7.61% |
| Recent form | — | — | — | — | — | 1.587 | 52.90% | 6.52% |
| Logistic | 0.28165 | 0.08896 | 30.36% | 0.5627 | 0.8861 | 1.543 | 51.45% | 8.70% |
| Forest | 0.27840 | 0.08797 | 31.13% | 0.5575 | 0.8831 | 1.543 | 51.45% | 6.52% |
| XGBoost | 0.27822 | 0.08833 | 30.85% | 0.5670 | 0.8849 | 1.565 | 52.17% | 6.52% |

| Method | Intercept | Slope | Mean p | Mean field sum | Minimum–maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Equal field | 0.0000 | 1.0000 | 0.1503 | 3.0000 | 3.000–3.000 |
| Driver history | -0.0947 | 0.9831 | 0.1575 | 3.1441 | 2.948–3.424 |
| Constructor history | -0.2184 | 0.8274 | 0.1538 | 3.0692 | 2.900–3.572 |
| Logistic | 0.0240 | 1.0081 | 0.1490 | 2.9744 | 1.905–3.463 |
| Forest | -0.0666 | 0.9303 | 0.1507 | 3.0081 | 2.666–3.454 |
| XGBoost | -0.0081 | 1.0037 | 0.1513 | 3.0200 | 2.464–3.590 |

### Validation · 2025

| Method | Log loss | Brier | Skill | AP | AUC | Hits / 3 | P@3 | Perfect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Equal field | 0.42327 | 0.12773 | 0.00% | 0.1506 | 0.5012 | 0.451 | 15.03% | 0.09% |
| Driver history | 0.29087 | 0.09229 | 27.74% | 0.4749 | 0.8748 | 1.625 | 54.17% | 8.33% |
| Constructor history | 0.33053 | 0.10803 | 15.42% | 0.3024 | 0.7840 | 0.896 | 29.86% | 0.00% |
| Recent form | — | — | — | — | — | 1.854 | 61.81% | 12.50% |
| Logistic | 0.23804 | 0.07180 | 43.78% | 0.6640 | 0.9167 | 1.875 | 62.50% | 12.50% |
| Forest | 0.24881 | 0.07551 | 40.88% | 0.6251 | 0.9047 | 1.875 | 62.50% | 8.33% |
| XGBoost | 0.24303 | 0.07420 | 41.91% | 0.6341 | 0.9108 | 2.000 | 66.67% | 25.00% |

| Method | Intercept | Slope | Mean p | Mean field sum | Minimum–maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Equal field | 0.0000 | 1.0000 | 0.1503 | 3.0000 | 3.000–3.000 |
| Driver history | 0.1774 | 1.2037 | 0.1545 | 3.0843 | 3.008–3.399 |
| Constructor history | -0.2062 | 0.8175 | 0.1519 | 3.0314 | 2.969–3.045 |
| Logistic | 0.0205 | 1.1104 | 0.1559 | 3.1116 | 2.575–3.610 |
| Forest | 0.1035 | 1.1347 | 0.1503 | 2.9995 | 2.641–3.176 |
| XGBoost | 0.1497 | 1.1843 | 0.1503 | 3.0004 | 2.664–3.250 |

A calibration intercept of zero and slope of one would match the joint logistic diagnostic. Both parameters are estimated from saved forecasts for interpretation only. A slope above one suggests too little spread on the log-odds scale. All three ML slopes exceeded one on validation. Logistic averaged 3.112 expected podiums per GP. The overall mean therefore slightly overstates prevalence even as some higher probability bins understate the observed frequency. For example, its 60–70% bin averaged 64% and saw 10 podiums among 12 entries. Its 50–60% bin averaged 54% with only 7 podiums in 20 entries. Small bins are noisy. Equal-field calibration is largely mechanical with only two field sizes. No recalibration or field normalization was applied.

The two tree models' mean field sums both round to 3.000 at three decimal places. The unrounded forecasts yield means of 2.999508 for Random Forest and 3.000357 for XGBoost to six decimal places. The ranges above show how much individual races vary. No constraint forces a sum of three.

### Paired comparisons

Differences are the model minus driver history for losses and the model minus recent form for hits. Brackets contain the 95% percentile interval from 10,000 paired resamples of complete races, seed 72017. A negative loss difference favours the model. A positive hit difference favours it. The same race indices apply to every method. The intervals describe these forecasts conditional on settings, with no multiplicity adjustment or refitting inside resamples.

| Period and model | Δ log loss [95%] | Δ Brier [95%] | Δ hits [95%] |
| --- | --- | --- | --- |
| Development Logistic | −.02234 [−.04249, −.00189] | −.00665 [−.01413, +.00098] | −.043 [−.174, +.087] |
| Development forest | −.02559 [−.04367, −.00740] | −.00763 [−.01394, −.00148] | −.043 [−.174, +.087] |
| Development XGBoost | −.02576 [−.04532, −.00627] | −.00728 [−.01433, −.00042] | −.022 [−.196, +.152] |
| Validation Logistic | −.05283 [−.09725, −.00604] | −.02049 [−.03748, −.00317] | +.021 [−.125, +.167] |
| Validation forest | −.04206 [−.07974, −.00003] | −.01679 [−.03086, −.00225] | +.021 [−.167, +.208] |
| Validation XGBoost | −.04785 [−.08608, −.00622] | −.01810 [−.03355, −.00236] | +.146 [−.104, +.396] |

Relative validation log loss fell 18.2% for Logistic, 14.5% for the forest and 16.4% for XGBoost against driver history. Forest minus Logistic was +.01076 [−.00430, +.02504]. XGBoost minus Logistic was +.00498 [−.00729, +.01632]. These races cannot reliably separate the three fitted models. The 4.86 percentage point increase in XGBoost precision over recent form is also inconclusive. Recent form led the frozen finalists on development ranking. Development scores informed selection and are optimistic estimates of new-race performance.

As a sensitivity check, the gallery reruns the same comparisons using overlapping four-race blocks sampled with replacement and cut to the original length. Validation log-loss intervals against driver history were [−.10255, −.00315] for Logistic, [−.08528, +.00071] for the forest and [−.08951, −.00737] for XGBoost. The forest result is sensitive to serial dependence. Only 24 validation GPs are available.

### Robustness

Values are within-group mean race log loss, with equal weight on events containing the subgroup. Each triple gives **Logistic / forest / XGBoost**. Group membership can overlap. Archive debut measures absence of earlier eligible rows, which can differ from real career rookie status. A transfer covers the first race after a constructor ID change. New IDs can include rebranding.

| Slice | Development entries / GPs | Development loss | Validation entries / GPs | Validation loss |
| --- | ---: | --- | ---: | --- |
| Archive debut | 6 / 5 | .054 / .086 / .045 | 3 / 1 | .053 / .084 / .040 |
| 1–4 previous entries | 25 / 14 | .028 / .011 / .019 | 18 / 5 | .043 / .067 / .049 |
| 5+ previous entries | 887 / 46 | .291 / .289 / .288 | 458 / 24 | .247 / .258 / .253 |
| First after transfer | 11 / 5 | .165 / .290 / .220 | 8 / 3 | .041 / .068 / .053 |
| New constructor ID | 4 / 1 | .034 / .023 / .015 | 0 / 0 | — |
| 19 eligible entrants | 38 / 2 | .446 / .412 / .387 | 19 / 1 | .153 / .165 / .159 |
| 20 eligible entrants | 880 / 44 | .274 / .272 / .273 | 460 / 23 | .242 / .253 / .247 |

No driver with fewer than five earlier eligible observations took a podium in these two periods. Low losses here tell us little about detecting a successful rookie. The 19-entry group combines an excluded withdrawal and incomplete source rosters. One uncertain DNS row is flagged in development. These samples cannot quantify the missing entrants' outcomes or support a field-size effect.

In 2023 the finalists scored .2781 / .2796 / .2767, in 2024 .2849 / .2773 / .2796 and in 2025 .2380 / .2488 / .2430. A change in competitive conditions can change difficulty. The strongest development model did not have the best validation loss.

### Generalization, cost and feature associations

| Model | Development train → held out | Validation train → held out | Development fit / field ms | Validation fit / field ms |
| --- | --- | --- | --- | --- |
| Logistic | .25025 → .28165 | .25344 → .23804 | 8.19 / 1.13 | 13.55 / 1.31 |
| Forest | .21538 → .27840 | .22805 → .24881 | 127.34 / 5.12 | 180.74 / 5.41 |
| XGBoost | .22240 → .27822 | .23600 → .24303 | 27.98 / 1.83 | 49.98 / 2.03 |

Each training loss averages the in-sample race losses within one earlier prefix, then averages folds. The forest and boosting gaps exceed Logistic's in development, indicating a greater risk of fitting noise. The different validation fields and longer histories can also change the gap. Timing is the mean local wall time per GP, first for pipeline fitting and then for one whole-field probability call. It excludes feature building, logging and training diagnostics. Hardware and load affect these measurements.

- Logistic's development mean coefficients include `points_std_last_10` +.127, `median_finish_last_10` −.126 and `avg_grid_last_10` −.123. Per one training SD these imply approximately 1.14×, 0.88× and 0.88× odds respectively, holding other terms fixed. Lower numeric finishing and grid positions are better. Variable points can identify drivers who often score while others nearly always score zero.
- Forest mean normalized Gini reductions were highest for five-race driver points (11.0%), ten-race median finish (10.4%) and worst ten-race finish (7.7%). XGBoost mean normalized split gain emphasized five-race team points (18.5%), median finish (14.6%) and team podiums (7.8%). In validation, five-race driver points led both tree measures. These within-model summaries average folds that retained each feature.
- Correlated inputs share or compete for credit. Impurity measures can favour predictors with many possible splits. Coefficients and tree shares have different units. None establishes an independent causal effect. The [Logistic study](LOGISTIC_REGRESSION.md) includes coefficient stability, missing indicator effects and individual log-odds decompositions.

## Reproduce in PowerShell

From the repository root, use an isolated Python 3.11 or 3.12 environment. Local verification used 64-bit Windows, Python 3.12.14, NumPy 2.4.6, pandas 3.0.3, scikit-learn 1.8.0, SciPy 1.17.1, joblib 1.5.3, threadpoolctl 3.6.0 and XGBoost 3.1.2. `requirements-models.txt` extends the existing pinned requirements. Linux x86-64 CI uses the CPU wheel. On Linux, use `.venv/bin/python` in place of the Windows interpreter. No network connection is needed for evaluation after package installation.

Use a fresh source copy to keep previous experiments intact. Code digests are part of the freeze. After a source change, regenerate development and validation in order. See [snapshot and experiment policy](ARCHITECTURE.md#frozen-experiments).

### Development and freeze

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-models.txt
& $py -m pip check
& $py scripts/build_ml_dataset.py
& $py scripts/verify_ml_dataset.py
& $py scripts/evaluate_baselines.py
& $py scripts/logistic_inputs.py
& $py scripts/evaluate_logistic.py
& $py scripts/compare_models.py
Get-Content build/model-comparison-v0.7.3/development/frozen.json
Get-FileHash build/model-comparison-v0.7.3/development/frozen.json
```

Check the selected settings before continuing. The local comparison freeze SHA-256 was `06ea566f2a0e2800b8f4ef5aeabbc1827785bf584664f77405df3a7ab6b9639e`. It includes environment and code information. Numeric libraries and platform differences can change exact bytes. Build both stages in one environment. Investigate any unexpected selection change before validation.

### Frozen 2025 validation and reports

```powershell
& $py scripts/evaluate_baselines.py --validate
& $py scripts/evaluate_logistic.py --validate
& $py scripts/compare_models.py --validate
& $py scripts/logistic_gallery.py
& $py scripts/model_gallery.py
Invoke-Item build/model-comparison-v0.7.3/gallery/index.html
```

The comparison validates development file hashes, policy, environment and recomputed choices before constructing validation races. Keep `data/ml/` and `build/` local pending redistribution review. No model binary is serialized. The separate Logistic gallery includes six detailed historical race tables.

In `build/model-comparison-v0.7.3/`, each stage stores the experiment inputs and diagnostics together.

- `conditions.json` with versions, code digests, preprocessing, search space, seed and bootstrap settings. The linked Logistic `experiment.json` records the complete numerical stack.
- `frozen.json` with the development scores, selected configurations and Logistic selection hash. `folds.json` lists each train/test boundary.
- `predictions.csv` with one pre-outcome row per entrant. `per_race.csv` stores event scores and probability sums. `metrics.json` contains all pairwise intervals, calibration bins, pooled diagnostics, seasons, roster sizes and subgroups.
- `fits.csv` with column counts and training loss. `importance.csv` stores per-fold coefficients or importance weights. `wall_clock.csv` is a nondeterministic timing sidecar outside the reproducibility checks.
- `manifest.json` with source, input, baseline, Logistic and output SHA-256 digests. Repeating both stages in the same environment reproduced all 18 deterministic files including the manifests.

To compare the saved run with a second independent generation, use this local check.

```powershell
@'
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
import compare_models as c
out = Path("build/comparison-checks/repeat")
for stage in ("development", "validation"):
    c.run(stage == "validation", out)
    for name in sorted(c.DETERMINISTIC | {"manifest.json"}):
        if (out / stage / name).read_bytes() != (c.OUTPUT / stage / name).read_bytes():
            raise ValueError(f"Mismatch in {stage}/{name}")
    print("Identical", stage)
'@ | & $py -
```

### Regression and leakage checks

The suite builds its own temporary datasets. These checks need no saved experiments. Use CMake, a C++17 compiler and Node.js with npm for the other suites. Run `npm.cmd ci` when preparing a fresh frontend checkout.

```powershell
& $py -m unittest discover -s scripts -p "test_*.py" -v
cmake -S . -B build/terminal -DCMAKE_BUILD_TYPE=Release
cmake --build build/terminal --config Release
ctest --test-dir build/terminal -C Release --output-on-failure
Push-Location frontend
try {
    node scripts/profile-form.mjs --check
    npm.cmd run typecheck
    npm.cmd test
    npm.cmd run build
} finally { Pop-Location }
```

To repeat the extended temporal audit after dataset generation, run the following additional check.

```powershell
@'
import sys
sys.path.insert(0, "scripts")
import logistic_inputs as inputs
from podium.ml_dataset import audit
rows = inputs.filtered(inputs.source(inputs.ml.OUTPUT, 2025)[0], inputs.EXCLUDED)
matrix, _ = inputs.rebuild(rows)
for ids in audit.races(rows):
    if audit.compare(matrix[ids], audit.current_probe(rows, ids))["mismatches"]:
        raise ValueError("Current GP changed its own inputs")
count = 0
for end in audit.future_cutoffs(rows):
    for probe in audit.future_probe(rows, end):
        if audit.compare(matrix[:end], probe)["mismatches"]:
            raise ValueError("Future results changed earlier inputs")
        count += probe.size
print("Passed", matrix.size, "current cells and", count, "earlier comparisons")
'@ | & $py -
```

## Limitations and next decision

The archive represents a short period with changing constructors, regulations and drivers. We cannot fully reconstruct contemporaneous entry lists, corrections or event publication times. The individual estimates can sum above or below three. Rare outcomes, including unexpected retirements and low-probability podiums, can materially change a 24-race comparison. No live prediction claim follows from these results. Neither the website nor the What-if preview uses these runs.

For V0.7.4, preregister a limited calibration and robustness study using training-prefix out-of-fold predictions. Compare any transformation against the raw Logistic benchmark and keep XGBoost as a ranking challenger. Check field sums, stability under race blocks and calibration uncertainty. Retain recent form as a low-cost ranking reference. Keep the final period locked pending a separate decision on the evaluation protocol. Begin documenting point-in-time capture requirements for truly prospective testing.
