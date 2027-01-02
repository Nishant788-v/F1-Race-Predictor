# PodiumPredict V0.7.2 · Podium benchmarks

## Decision

Use **driver history** as the probability benchmark for V0.7.3. Use **recent form** as a separate ranking benchmark. On the 24 validation races the driver baseline reduced race-average log loss by 0.1324 relative to equal field. Recent form selected 0.229 more podium drivers per GP than driver history, but that interval includes zero.

All results use the [retrospective roster proxy](ML_DATASET.md). Upcoming races need timestamped entrants, scheduled starts, publication records and revisions to establish actual T−60 availability. The analysis makes no prospective accuracy claim. No 2026 event was scored or used to choose settings.

## Run from the repository root

Use the existing feature environment. A new checkout also needs the local V0.7.1 build.

```sh
python -m pip install -r requirements-features.txt
python scripts/build_ml_dataset.py
python scripts/verify_ml_dataset.py
python scripts/evaluate_baselines.py
python scripts/evaluate_baselines.py --validate
python scripts/baseline_charts.py
python scripts/test_baselines.py -v
python -m pip install -r requirements-models.txt
python -m unittest discover -s scripts -p "test_*.py" -v
```

Open `build/baselines-v0.7.2/gallery/index.html` in a browser. No server or external chart service is required. Charts are also standalone SVGs. Generated datasets, experiments and forecasts stay in ignored directories pending redistribution review.

The first evaluation command writes `development/`. Review `frozen.json` before running validation. The second command reproduces and byte-checks all development files before loading validation events. A missing or changed run blocks validation. Rerun development intentionally after investigating a mismatch. Use the same Python, NumPy and pandas environment for both. The validation command writes `validation/` separately. Neither command has a locked evaluation switch.

| Artifact per stage | Contents |
| --- | --- |
| `experiment.json` | Dataset, sources, script and artifact digests, package versions, grid, random seed and scoring settings |
| `frozen.json` | All development candidate losses, selection rule and chosen strengths |
| `folds.json` | Event identity, GP name, date, prior event list, prior population totals and eligible field size |
| `predictions.csv` | One pre-result row per driver and GP, including denominators, prior, raw probabilities and form |
| `outcomes_and_losses.csv` | Separately joined targets, coverage flags and individual log-loss and Brier contributions |
| `per_race.csv` | Scores, raw probability sums and expected ranking metrics per method and race |
| `metrics.json` | Overall and annual summaries, reliability bins, sensitivity and paired intervals |

The development ledger preserves **all** fixed candidate forecasts for every GP. Its selected columns are identified retrospectively. Do not treat the development winner's loss as an independent estimate of its future performance.

## Information boundary

1. [baseline_engine.py](../scripts/podium/evaluation/baseline_engine.py) runs the full V0.7.1 integrity verifier and checks the approved manifest digest, including source and artifact checksums. Only contract verification spans the full snapshot. The evaluator projects allowed events before constructing race objects. Its calendar check requires exact, contiguous season and round boundaries.
2. Seed with 22 GPs and 439 eligible driver entries from 2022. Expand by one GP for every round of 2023 and 2024. Save 46 complete forecast fields covering 918 entries. The first 2025 validation prefix contains 68 GPs and 1,357 eligible entries. Expand with each earlier validation GP under frozen settings.
3. The forecasting function receives only historical counters and a roster. It saves the whole field in memory before resolving results, then advances driver and constructor histories together. The evaluation pass joins labels after the ledger closes. Files are staged after validation. Driver identity follows transfers, while the constructor lookup always uses the current assignment.
4. No random split, normalization, post-race input or target-event grid is used. The two documented pre-cutoff withdrawals remain excluded. Retain eligible non-starters and retirements. Uncertain DNS flags are reserved for sensitivity analysis.

## Fixed methods and development selection

Let `N` denote eligible entrants, `q` the cumulative podium fraction across all earlier eligible driver entries, `h` a group's earlier podiums and `n` its earlier entries. The historical prior is entry-weighted. A 19-driver field contributes 19 observations. Nothing is inferred from the number of actual starters.

- **A · Equal field** assigns `3/N`. All entrants tie.
- **B · Driver history** uses `(h + kq)/(n + k)` for the driver across teams.
- **C · Constructor history** uses the same formula for the constructor ID, counting each eligible driver once. A one-car team adds one observation. No manual backfilling across renamed constructor IDs occurs. Both teammates see identical pre-GP history.
- **D · Recent form** ranks `avg_points_last_5` descending. A first appearance ranks below every observed value, including zero. Equal scores share rank. Stable input ordering is by driver ID, with expected tie credit for scoring. There is no probability conversion.

For B and C the strength `k` is the number of population-rate pseudo-entries. An unseen identity falls back to `q`. A new driver can therefore receive a different estimate from a well-established constructor. The grid covers short, medium and longer histories. Select the smallest mean race log loss per family over the 46 GPs, breaking exact ties toward smaller `k`.

| Strength | Driver log loss | Constructor log loss |
| ---: | ---: | ---: |
| **5** | **0.30399** | **0.32219** |
| 20 | 0.31814 | 0.32652 |
| 60 | 0.34585 | 0.34121 |

Both winners sit at the lower grid boundary. These experiments establish a reproducible benchmark. They do not prove that 5 is globally optimal.

**Form reconciliation.** The original feature includes recorded withdrawals in prior rolling windows. Replaying the last five eligible entries changes only Lance Stroll's 2023 R17 and R18 inputs, respectively 0.4 to 0.6 and 0.0 to 0.4. The engine verifies both exceptions and fails on any additional difference. It saves the archived and eligible versions separately. Scoring the archived version gives the same aggregate correct-pick and perfect-podium results. No historical file changes.

## How scores are computed

[baseline_metrics.py](../scripts/podium/evaluation/baseline_metrics.py) evaluates full races. For each probability method, average driver losses within a race and then average races equally. Rankings and probability sums are also averaged by GP.

| Metric | Definition and interpretation |
| --- | --- |
| Binary log loss | Mean of `−log(p)` for a podium or `−log(1−p)` otherwise. Natural logarithm, floor of `1e−15` for scoring only. Lower is better. |
| Brier score | Mean squared error `(p−y)²`. Lower is better. |
| Brier skill | `1 − Brier / Brier(equal)` on the identical GPs. Positive means improvement relative to equal field. |
| PR area | Pooled non-interpolated average precision, summing precision times recall increments at distinct descending thresholds. Equal scores enter together. Higher is better. |
| Calibration intercept and slope | Joint diagnostic on pooled held-out probabilities, solving the two residual moment equations on the log-odds scale. Ideal values are 0 and 1. A slope below 1 suggests excessive spread. Singular cases are undefined. No fitted diagnostic is applied to predictions. |
| Reliability | Within each nonempty 10-percentage-point bin, compare mean forecast with observed frequency. Bins are left-closed with 1 included in the last bin. Sample sizes matter. |
| Mean probability and field sum | Pooled mean per entry and raw sum per GP. Compare the latter with three podium places. No rescaling. |
| Correct out of three | Expected number of official podium drivers among the three highest scores. Higher is better. |
| Hit rate / precision@3 | Correct out of three divided by three. With exactly three podium places, precision and recall here are identical. This is another scale for the same evidence. |
| Perfect selection | Fraction of races with all three podium drivers selected in any order, averaging over ties. |

If `s` places remain among `t` tied entrants containing `h` actual podium drivers, credit `s × h / t` expected additional hits. For perfect selection all picks above the boundary must be podium drivers and `h = s`. Then credit `1 / C(t,s)`. Equal field therefore scores `9/N` expected hits and `1/C(N,3)` perfect selections. No alphabetical advantage or random tie-breaking enters the results.

## Results

Development has 138 positives across 918 entries. Frozen validation has 72 across 479. The probability diagnostics below use raw estimates. AP means average precision. The sum column gives the mean and observed range across races.

| Period | Method | Log loss ↓ | Brier ↓ | Skill | AP | Intercept | Slope | Mean p | Sum per GP |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 2023–24 | Equal | .42329 | .12774 | 0 | .1507 | 0 | 1 | .1503 | 3.000 |
| 2023–24 | Driver | **.30399** | **.09560** | 25.16% | .4922 | −.095 | .983 | .1575 | 3.144 [2.948, 3.424] |
| 2023–24 | Constructor | .32219 | .10292 | 19.43% | .4304 | −.218 | .827 | .1538 | 3.069 [2.900, 3.572] |
| 2025 | Equal | .42327 | .12773 | 0 | .1506 | 0 | 1 | .1503 | 3.000 |
| 2025 | Driver | **.29087** | **.09229** | 27.74% | .4749 | +.177 | 1.204 | .1545 | 3.084 [3.008, 3.399] |
| 2025 | Constructor | .33053 | .10803 | 15.42% | .3024 | −.206 | .817 | .1519 | 3.031 [2.969, 3.045] |

Equal field's nominal calibration is mechanical because each field has exactly three positives. It has no ability to distinguish drivers within a field. Driver history's 2025 slope suggests insufficient overall spread, yet the mean sum exceeds three. At 30–40% the 43 driver estimates averaged about 36% against 65% observed. At 70–80% only nine estimates averaged 71% against 44% observed. Constructor estimates at 50–60% averaged 52% against 21% observed across 24 entries. These local discrepancies are reasons to check calibration separately on later data.

| Method | Development hits / 3 | Precision@3 | Perfect | 2025 hits / 3 | Precision@3 | Perfect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Equal | .451 | 15.03% | .088% | .451 | 15.03% | .088% |
| Driver | 1.424 | 47.46% | 7.61% | 1.625 | 54.17% | 8.33% |
| Constructor | 1.370 | 45.65% | 7.61% | .896 | 29.86% | 0% |
| Form | **1.587** | **52.90%** | 6.52% | **1.854** | **61.81%** | 12.50% |

| Year | GPs | Entries | Driver loss | Constructor loss | Driver hits | Form hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 | 22 | 439 | .30020 | .32092 | 1.568 | 1.659 |
| 2024 | 24 | 479 | .30746 | .32335 | 1.292 | 1.521 |
| 2025 | 24 | 479 | .29087 | .33053 | 1.625 | 1.854 |

### Uncertainty

Paired percentile intervals use 10,000 resamples of complete GPs with replacement within period, NumPy seed 72017, and the same sampled indices for each method. Values are first method minus second. Negative loss differences favour the first method. Positive hits differences favour the first method.

| Contrast | Development difference [95% interval] | Frozen validation difference [95% interval] |
| --- | --- | --- |
| Driver − equal, loss | −.1193 [−.1432, −.0949] | −.1324 [−.1576, −.1040] |
| Constructor − equal, loss | −.1011 [−.1264, −.0751] | −.0927 [−.1205, −.0599] |
| Constructor − driver, loss | +.0182 [.0083, .0280] | +.0397 [.0155, .0696] |
| Driver − equal, Brier | −.0321 [−.0403, −.0239] | −.0354 [−.0443, −.0261] |
| Form − driver, hits | +.163 [−.065, .402] | +.229 [−.146, .563] |

All method pairs for loss, Brier and hits are saved. Intervals condition on the realized predictions. They omit hyperparameter selection uncertainty and may understate serial dependence between nearby GPs. Small samples, rule changes and repeated entrants constrain generalization. Treat development intervals as descriptive.

### Robustness

These subsets overlap. Scores average over GPs represented in each subset. Here an archive debut means no earlier eligible entry since 2022. This operational rookie proxy can include a returning driver. A constructor transfer means the ID differs from the driver's last eligible appearance, which can also capture rebranding.

| Subset | Development entries / GPs | Driver loss | Validation entries / GPs | Driver loss |
| --- | ---: | ---: | ---: | ---: |
| Archive debut | 6 / 5 | .1629 | 3 / 1 | .1629 |
| 1–4 previous entries | 25 / 14 | .1078 | 18 / 5 | .1059 |
| 5+ previous entries | 887 / 46 | .3120 | 458 / 24 | .3019 |
| First after constructor change | 11 / 5 | .2443 | 8 / 3 | .0802 |
| New constructor ID | 4 / 1 | .0172 | 0 / 0 | — |
| 19 recorded results | 19 / 1 | .3868 | 19 / 1 | .3025 |
| Uncertain DNS | 1 / 1 | .0111 | 0 / 0 | — |

No entrant with fewer than five previous entries reached the podium in these two periods. Low losses there give little evidence about identifying a rookie podium. The historical rate can lag transfers and sudden team improvements.

Masking the two short archive fields from scoring leaves 45 development GPs and 23 validation GPs with driver losses .30215 and .29037. Keeping earlier histories intact while masking the uncertain DNS event gives .29897 for development. A separate replay removes Albon's uncertain 2024 São Paulo DNS from the roster and subsequent histories. With settings held fixed, driver losses move to .30458 and .29088. The latter shift comes only from prior history. No uncertain DNS falls in the validation roster.

## Next benchmark

For V0.7.3 compare challengers against a **paired** driver-history reference on identical fields. Development targets are log loss .30399 and Brier .09560, with 1.587 correct picks as the independent form ranking reference. Freeze preprocessing and selection before validation. Aim to improve on .29087 and .09229 in 2025 while assessing calibration and a paired race interval. A small apparent gain alone is insufficient. Keep the locked evaluation closed. Repeated reuse of 2025 reduces its value as independent evidence. Reserve new races for prospective testing.
