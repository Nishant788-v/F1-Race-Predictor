# PodiumPredict V0.7.4 · Benchmarking and calibration

**Offline research on a previously examined validation season.** Keep Logistic Regression with a field offset where the proxy roster supports three places. Keep its raw probabilities everywhere else. XGBoost leads historical ranking in 2025. The recorded grid leads both tasks but its exact availability at issue time is unverified.

## What was compared

The [dataset](ML_DATASET.md) passes integrity checks for 115 GPs, 2,344 records, 2,342 eligible observations, 345 podiums and 68 predictors. All performance estimates use earlier eligible GPs as history. The 22 GPs of 2022 initialize history. Development covers 46 GPs in 2023–24 with 918 entries and 138 positives. Validation covers 24 GPs in 2025 with 479 entries and 72 positives. The [previous study](ML_MODEL_DEVELOPMENT.md) and the proposed grid benchmark had already exposed 2025 results. This comparison cannot provide a fresh final test. **2026 remains locked** beyond dataset integrity.

### Matched validation fields

All methods score exactly the same eligible entrants. A dash indicates a ranking method without probability forecasts. Raw ML controls reproduce V0.7.3. The field variants were selected in development.

| Method | Log loss | Brier | Skill | AP | AUC | Hits | P@3 | Perfect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Equal field | .423270 | .127728 | 0% | .1506 | .5012 | .451 | 15.03% | .09% |
| Driver history | .290872 | .092295 | 27.74% | .4749 | .8748 | 1.625 | 54.17% | 8.33% |
| Constructor history | .330534 | .108035 | 15.42% | .3024 | .7840 | .896 | 29.86% | 0% |
| Recent form | — | — | — | — | — | 1.854 | 61.81% | 12.50% |
| Logistic | .238044 | .071803 | 43.78% | .6640 | .9167 | 1.875 | 62.50% | 12.50% |
| Logistic + field | **.236535** | .071424 | 44.08% | .6682 | .9184 | 1.875 | 62.50% | 12.50% |
| Random Forest | .248809 | .075507 | 40.88% | .6251 | .9047 | 1.875 | 62.50% | 8.33% |
| Forest + field | .248423 | .075298 | 41.05% | .6186 | .9069 | 1.875 | 62.50% | 8.33% |
| XGBoost | .243025 | .074198 | 41.91% | .6341 | .9108 | 2.000 | 66.67% | 25.00% |
| XGBoost + field | .242609 | .074042 | 42.03% | .6273 | .9131 | 2.000 | 66.67% | 25.00% |
| Recorded grid order · diagnostic | — | — | — | — | — | 2.250 | 75.00% | 33.33% |
| Smoothed recorded grid · diagnostic | **.206268** | .059929 | 53.08% | .7106 | .9352 | 2.250 | 75.00% | 33.33% |

### Grid reproduction and quality

[Grid replay](../scripts/podium/evaluation/grid_diagnostic.py) joins current slots by season, round and driver only after the historical forecast ledger closes. No current slot enters the approved design matrix. Prior rolling grid features remain historical. The [existing exclusions and DNS rules](ML_DATASET.md#eligibility-evidence) apply throughout. Count earlier eligible podiums H and entries N for each exact recorded slot, including zero. Set π to earlier eligible podiums divided by earlier eligible entries over all slots. Predict (H + kπ)/(N + k), using π for an unseen slot. Forecast everyone before adding any results. Direct ranking prefers lower positive numbers, with zeros tied last. It makes no probability claim.

| Development method | Log loss | Mean hits |
| --- | ---: | ---: |
| Direct ordering | — | 1.956522 |
| k = 0.5 | .257880 | 1.956522 |
| k = 1 | .254312 | 1.956522 |
| k = 2 | .251745 | 1.956522 |
| k = 5 reference | .251796 | 1.956522 |
| k = 5 with questionable slots masked | .251917 | 1.956522 |

Only k = 5 advanced. The k = 2 loss difference is −.000051 with 95% race interval [−.004934, +.006101]. The original reference and a separate grouped-CSV replay agree to six decimals on both periods.

* From 2022 through 2025 there are 13 zeros, 11 eligible. Schumacher at 2022 R2 and Stroll at 2023 R15 were excluded. Ten eligible zeros belong to 2022 and one to Magnussen at 2023 R13. Repeated zeros occur at 2022 R5 and R14. There are no repeated positive slots or positions above recorded field size in these years. Zero has no established pit-lane meaning.
* The sensitivity replaces zero, duplicate or out-of-field slots with π, leaving them out of slot-specific updates but retaining all eligible outcomes in π. This changes one development forecast and no validation probability. It cannot detect plausible positive slots revised after cutoff.
* Bearman replaced Sainz before qualifying at 2024 R2. Later DNS records stay eligible, including the uncertain Albon boundary at 2024 R21. Australia 2024 and Spain 2025 have 19 recorded rows. No absent entrant was invented. There is no unresolved podium classification in the approved dataset. A missing or contradictory classification blocks dataset verification.
* No qualifying-to-grid comparison, reliable penalty attribution, pit-lane flag or timestamped revision chain is available here. A grid recorded with final results can incorporate information unavailable earlier. The [readiness plan](QUALIFYING_READINESS.md) defines how to test that boundary. The historical methods can be evaluated without a current grid, although they also depend on a retrospective roster and revised prior results.

## Calibration and selection

[Held-out replay](../scripts/podium/evaluation/held_out.py) verifies pinned forecast bytes, recomputes every fold boundary and checks baseline fields, identities, order and bounds. It reuses V0.7.3 training-prefix preprocessing and forecasts. No full-data imputation, scaling, in-sample fitted score or current label feeds a calibrator.

For each development GP choose a candidate **before** revealing outcomes using only previous development race losses. Break ties by Brier, then compact inputs, then no missingness flags and lower C for Logistic or shallower depth for trees. Use registry order for the first race. Only the primary tree seed participates. Store the outer forecast produced by that decision. After predicting the full GP, append its labels and update all candidate loss histories. Thus the calibration bank represents the evolving selection policy, not an artificially backfilled series of the eventual winner. This costs some stability when candidates change. The raw nested development losses differ from those reported for winners chosen using all 46 GPs.

At the end of 2024 freeze `full_0.01`, `forest_full_4` and `boost_full_2`. Validation uses their original earlier-prefix refits. Each calibration bank starts with its 46 outer forecasts and adds only earlier resolved validation races. The base settings and transformation choices stay fixed. This assumes prior outcomes resolved before the next event under the archive convention.

[Probability transforms](../scripts/podium/evaluation/calibration.py) refit once per GP using all earlier held-out entries. The first 16 races use identity, giving at least 48 prior positives for a fitted transform. Singular inputs or single-class history also use identity. Failed optimization stops the run. Clip only logit inputs at 10⁻¹² and 1 − 10⁻¹². Stored raw controls remain unchanged.

* Platt uses sigmoid(a + b logit(p)) with intercept between −10 and 10 and positive slope between 0.05 and 10. Temperature fixes a = 0 and estimates b = 1/T with the same bounds. Minimize pooled binary negative log likelihood with bounded L-BFGS using stable log-add-exp.
* Defer isotonic regression. Even the full development period falls below the study gate of 1,000 entries and 200 positives. The effective sample is smaller because teammates and podium places are dependent. Flexible steps risk noisy tails, exact zeros and ranking ties. This gate is a conservative design choice.
* Compare raw, each calibration and all three with a field offset. Promotion over raw requires lower development Brier and a negative upper 95% endpoint for log-loss differences under both bootstrap schemes. Choose the lowest development race loss among qualifying variants, then Brier. The uncalibrated field adjustment won all three families. This exploratory gate does not correct for multiple comparisons.

### Why a common log-odds offset

The expected podium count equals the sum of marginal probabilities by linearity of expectation. For complete proxy fields, find δ such that Σ sigmoid(logit(pᵢ) + δ) = 3. The sum increases continuously from zero to field size. Each derivative is qᵢ(1 − qᵢ), so a finite unique root exists for more than three bounded inputs. Bisection on [−80, 80] stops at absolute mass error ≤ 10⁻¹⁰ or fails after 100 iterations. The common odds multiplier preserves ordering and odds ratios on the bounded scale. Clipping can merge numerical extremes. No observed top-three ranking changed. Proportional probability scaling can exceed one.

Only 20 unique eligible entries with no known short roster or uncertain DNS qualify on this snapshot. The count is a proxy for coverage. Skip 2023 R15, 2024 R3 and R21, and 2025 R9. A future system must independently establish attendance and conventional event conditions before imposing this constraint. No branch consults the current podium identities to choose an offset. This gives coherent first moments. It leaves correlations, podium order and probabilities of specific triples unspecified.

For a field with exactly three positives, the derivative of the summed binary log loss along this common shift is Σ(qᵢ − yᵢ) = Σqᵢ − 3. Its derivative in turn is positive. The constraint therefore **minimizes log loss along the common-shift direction** regardless of which three entrants take the podium. This holds on the bounded logit scale before the scoring floor. The improvement is mechanical under that roster assumption. The intervals quantify its size across these races, without establishing any extra discrimination or a guaranteed Brier improvement.

### Score definitions

Use [whole-race metrics and boundary ties](BASELINE_EVALUATION.md#how-scores-are-computed). Average binary negative log probability of the realized class (floor 10⁻¹⁵) and squared probability error within each GP, then equally over GPs. Brier skill is 1 − Brier / equal-field Brier. Share boundary ties uniformly for expected hits and perfect selections. Precision is hits divided by three. Average precision and ROC-AUC pool entrants across GPs. They may change when within-race ordering is fixed. The joint logistic diagnostic regresses labels on predicted log odds. Ideal intercept and slope are 0 and 1. ECE sums absolute bin gaps weighted by entry count over ten equal-width bins. It depends on bin choice and can be noisy.

| Family and validation metric | Raw | Platt | Temperature | Raw + field | Platt + field | Temp + field |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic loss | .238044 | .238346 | .238129 | .236535 | .236651 | .236634 |
| Logistic Brier | .071803 | .071894 | .071840 | .071424 | .071421 | .071416 |
| Logistic ECE | .03794 | .03079 | .03893 | .02965 | .03488 | .03410 |
| Forest loss | .248809 | .250403 | .249860 | .248423 | .250008 | .249459 |
| Forest Brier | .075507 | .075893 | .075620 | .075298 | .075664 | .075507 |
| Forest ECE | .02557 | .02954 | .02722 | .02889 | .02722 | .02649 |
| XGBoost loss | .243025 | .243021 | .243028 | .242609 | .242554 | .242554 |
| XGBoost Brier | .074198 | .074106 | .074138 | .074042 | .073931 | .073967 |
| XGBoost ECE | .03097 | .02108 | .02862 | .02441 | .01663 | .01821 |

The tiny XGBoost loss and Logistic Brier differences do not justify switching on validation. Learned calibration offered no consistent additional value. Logistic Platt slopes varied from .991 to 1.135 in development and 1.005 to 1.075 in validation. Those fitted coefficients describe past data. On 2025 outcomes the separate Logistic intercept/slope diagnostic went from .021/1.110 to .107/1.131 after field adjustment. Lower ECE can coexist with a less ideal slope. The adjusted 60–70% bin contained just 12 entries, of which 10 reached the podium.

| Validation | Raw mean sum | Raw range | Adjusted mean | Top three share · raw → adjusted | Extreme errors / extreme entries · raw → adjusted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic | 3.111582 | 2.575–3.610 | 3.014233 | 60.4% → 61.1% | 4/285 → 5/285 |
| Forest | 2.999508 | 2.641–3.176 | 3.007084 | 56.1% → 56.0% | 4/280 → 4/280 |
| XGBoost | 3.000357 | 2.664–3.250 | 3.008370 | 57.9% → 57.9% | 4/286 → 4/286 |

The adjusted mean includes Spain unchanged. Each of the other 23 sums is three to tolerance. Concentration averages the fraction of each field’s mass held by the three largest estimates. Extreme means p ≤ .05 or p ≥ .95, with an error when the opposite class occurs. Better mean loss can still include more extreme misses.

## Uncertainty and robustness

[Paired analysis](../scripts/podium/evaluation/robustness.py) uses 10,000 percentile resamples, seed 72017. Reuse the same sampled whole GPs for both methods. Sensitivity draws overlapping contiguous four-GP blocks with replacement and trims the last block. Endpoints receive less weight. Intervals condition on the realized forecasts and selected policies without retraining or multiplicity correction. Negative loss differences and positive hit differences favor the first method.

| 2025 contrast | Difference | Race 95% | Block 95% |
| --- | ---: | ---: | ---: |
| Logistic − driver history, log loss | −.05283 | [−.09725, −.00604] | [−.10255, −.00315] |
| Recorded grid − Logistic, log loss | −.03178 | [−.08235, +.01535] | [−.07732, +.00892] |
| Forest − Logistic, log loss | +.01076 | [−.00430, +.02504] | [−.00438, +.02286] |
| XGBoost − Logistic, log loss | +.00498 | [−.00729, +.01632] | [−.00916, +.01605] |
| Logistic + field − raw, log loss | −.00151 | [−.00226, −.00085] | [−.00286, −.00065] |
| Logistic + field − raw, Brier | −.00038 | [−.00091, +.00006] | [−.00115, +.00017] |
| Platt − raw Logistic, log loss | +.00030 | [−.00187, +.00293] | [−.00158, +.00253] |
| Temperature − raw Logistic, log loss | +.00008 | [−.00173, +.00225] | [−.00155, +.00190] |
| Recorded grid − XGBoost, hits | +.250 | [−.125, +.583] | [−.083, +.417] |
| XGBoost − recent form, hits | +.146 | [−.104, +.396] | [−.021, +.333] |

Grid minus nested Logistic in development was −.03223 [−.05807, −.00477]. The validation gap is directionally similar but compatible with zero. The constraint's small log-loss gain is better supported than its Brier gain. Historical ML improves on driver history here and remains a fallback or earlier information tier. Incremental value given a contemporaneous grid is untested.

| Season | Raw Logistic | Logistic + field | Forest | XGBoost | Grid k = 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2023 · 22 GPs | .28247 | .28097 | .28160 | .27941 | .26662 |
| 2024 · 24 GPs | .28545 | .28466 | .27731 | .27961 | .23820 |
| 2025 · 24 GPs | .23804 | .23653 | .24881 | .24303 | .20627 |

Group losses average within each represented race. Slices overlap and never change fitted history. Missingness uses the verified 68-column blank mask, identical across archived and eligible-history variants.

| 2025 group | Entries / races | Positives | Raw Logistic | Logistic + field | Grid |
| --- | ---: | ---: | ---: | ---: | ---: |
| Archive debut | 3 / 1 | 0 | .05269 | .04806 | .02435 |
| 1–4 earlier eligible | 18 / 5 | 0 | .04277 | .03461 | .05879 |
| First after constructor change | 8 / 3 | 0 | .04062 | .03590 | .02026 |
| Any missing | 132 / 24 | 4 | .12931 | .12962 | .11921 |
| At least ten missing | 10 / 3 | 0 | .02889 | .02607 | .03772 |
| No missing | 347 / 24 | 68 | .28389 | .28201 | .24792 |
| Short field | 19 / 1 | 3 | .15310 | .15310 | .26697 |
| Complete proxy fields | 460 / 23 | 69 | .24174 | .24016 | .20363 |

Debut is archive-relative. Neither period contains a podium among drivers with fewer than five earlier eligible entries. Missingness groups have very different podium prevalence. These comparisons cannot establish performance for a competitive rookie or a causal impact of imputation. The single short validation field reverses the grid advantage. The uncertain 2024 R21 field produced .709 raw Logistic loss and .700 grid loss.

There were no new constructor IDs in validation. In development four entries across one GP introduced `sauber` and `rb` with no podiums. Five of 11 first-after-change cases follow the candidate transitions `alfa → sauber` and `alphatauri → rb`, including Lawson's later return. Those five span two races and zero positives. They may reflect identity changes. No constructor histories were merged. Require a dated, independently reviewed lineage map before testing continuity.

## Reproduce in PowerShell

Run from the repository root with the [pinned dependencies](../requirements-dev.txt) and existing verified V0.7.1 and V0.7.3 artifacts. For a clean checkout first follow the [earlier reproduction sequence](ML_MODEL_DEVELOPMENT.md#reproduce-in-powershell) in a separate copy. The reviewed Windows forecast and fold hashes are in [v074.py](../scripts/podium/snapshots/v074.py). If another platform produces different bytes, independently reconcile identities, preprocessing, folds and scores before reviewing new pins. Do not replace the original artifacts.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py scripts/verify_ml_dataset.py
& $py scripts/evaluate_calibration.py
Get-FileHash build/calibration-v0.7.4/development/frozen.json
& $py scripts/evaluate_calibration.py --validate
& $py scripts/calibration_gallery.py
Invoke-Item build/calibration-v0.7.4/gallery/index.html
```

On macOS or Linux, use `.venv/bin/python` for each Python command and open the HTML file locally. The [runner](../scripts/evaluate_calibration.py) recreates development in memory and requires byte agreement before loading validation. The original pre-validation freeze was `1a8176c1702c996e510908eeea229dddf1157e3234d7b76c954f513efed0aa74`. After the Linux package-version lookup fix, the clean Windows replay with LF source files produced `a846940265798e2772fb25183d5b072ab03472cbec9c0626741dd86c71e3f0d7`. All folds, probabilities and scores matched the original. Only source provenance and dependent checksums changed.

The freeze covers the versioned rules, selected policies, environment, source hashes and upstream pins. Source line endings also affect provenance. Existing experiment directories must match exactly. If a previous run is present, reproduce in a separate checkout to keep both versions intact.

Each stage under ignored `build/calibration-v0.7.4/` contains a manifest, freeze, fold and calibration history, grid audit through that stage, scored observation ledger, per-race metrics and full JSON analysis. The joined observation ledger contains outcomes for evaluation only. Never train from it. The [gallery](../scripts/calibration_gallery.py) uses local HTML and inline SVG. [Architecture checks](ARCHITECTURE.md#local-checks) cover source-only regressions. Keep all generated artifacts local.
