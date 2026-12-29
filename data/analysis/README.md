# Analyzing the combined pre-race features

## Step 3. Missing data

Run `python scripts/analyze_missing_data.py` from the repository root to regenerate the seven CSV reports and JSON metadata. Use `--summary`, `--by-feature`, `--by-group`, `--by-season`, `--by-driver`, `--by-constructor`, `--by-circuit`, `--by-record` or `--driver norris` for read-only views. Run the input validator and combined verifier first when refreshing the source archive.

## Reading the reports

Only an empty feature field counts as missing. The eight identifying fields are excluded. A recorded zero is an observation. The script checks every blank against a separate CSV reader using season, round and driver ID.

- `missing_data_summary.csv` gives the count and percentage for each feature. Divide its blanks by its number of driver-race records.
- The group and season reports divide blanks by the number of feature cells in that group or season. Driver, constructor and circuit reports count **all 68 features** on the corresponding rows. Constructor figures count driver records, so a team race can contribute multiple rows.
- `dropna_loss_pct` is the percentage of rows with at least one blank in the selected columns. A row may be incomplete in several groups. Never add those row counts across groups.
- The record report includes complete rows and a breakdown such as `invalid_grid=1`. Metadata contains per-feature explanations, overall totals, complete features and checksums.

## Why the blanks occur

The analysis replays the historical archive chronologically. It uses prior driver appearances and updates team history after the whole race. First means first **recorded since 2022**. A driver may have years of earlier experience.

Each blank gets one reason. Circuit metrics take precedence over general history. At a circuit the driver and constructor are checked separately. A missing DNF distance is classified under no recorded DNF even on a driver's first row. Other metrics check the relevant driver's or team's history before applying the window and eligibility rules.

For position changes, an eligible finish must exist before an unusable grid can explain a blank. A valid finish requires a numeric classification and finished or lapped status. A valid grid requires a start in positions 1 through the recorded field size. A grid of 0 alone cannot establish a pit-lane start. Dispersion metrics require two eligible observations. Zero eligible finishes and a single eligible finish have separate explanations. Points dispersion uses prior starts.

For teammate comparisons, two eligible finishes or two eligible grids are required for the corresponding measure. A points share needs a finish comparison first, then positive combined points. A blank that contradicts a known rule is unexpected. Unsupported rules remain unresolved.

## What the current archive shows

Of 159,392 cells, 9,332 are blank (5.85%). Deleting every incomplete row would remove 1,117 of 2,344 records (47.65%), including all of 2022. This would favor repeat visits, longer careers and established teams. In this snapshot, 6,830 blanks come from first recorded driver or constructor visits to a circuit.

- In Bahrain 2022, Norris finished P15 and Ricciardo P14. Both earned zero. Before Jeddah their points gap was zero, but the points share required dividing zero by zero.
- Stroll finished P10 at Miami in 2022 with grid 0. His 2023 Miami finish average was 10, while his average position change was blank. Using 0 as a real starting position would manufacture a loss of ten places.
- Leclerc started and finished P1 at Bahrain 2022. Before Jeddah his position change was known to be zero, but he had no positive recovery to report.

## Options for later modeling

Keep the original observations. Compare approaches on later races using only earlier races for training.

| Situation | Candidate handling and rationale |
|---|---|
| First driver, team or circuit history | Retain history counts and a missing indicator. Where units match, try the driver's or team's general pre-race average as a fallback for a circuit average. |
| Too few observations, no eligible finish, unusable grid or missing teammate | Retain the blank in a model that supports it. For numeric-only inputs, try a training-only median and an indicator. A zero spread would imply perfect consistency. |
| No starts or zero combined teammate points | Keep a denominator or availability flag. A share of zero would imply that the other driver scored. |
| No recorded DNF or no positive recovery | Use an event-observed indicator alongside the conditional value. Zero races since a DNF means the most recent start ended in a DNF. |
| Unexpected or unresolved | Investigate the source and rule before using a substitute. |

Fit medians separately inside each chronological training split. Using later races to estimate an earlier missing value would leak information. No report changes the dataset or performs imputation.

## Step 4. Correlations between features

Run these from the repository root. The first command publishes the correlation reports. The verifier and all display options are read-only.

```powershell
python scripts/analyze_feature_correlations.py
python scripts/verify_feature_correlations.py
python scripts/analyze_feature_correlations.py --summary
python scripts/analyze_feature_correlations.py --top 20
python scripts/analyze_feature_correlations.py --positive
python scripts/analyze_feature_correlations.py --negative
python scripts/analyze_feature_correlations.py --threshold 0.90
python scripts/analyze_feature_correlations.py --group reliability
python scripts/analyze_feature_correlations.py --feature avg_points_last_5
python scripts/analyze_feature_correlations.py --method spearman --top 20
python scripts/analyze_feature_correlations.py --summary --min-observations 100
```

Views recalculate from the combined CSV. Pearson is the default. Combine filters to narrow the results. A group matches either side of a pair. Tables sort by absolute strength and preserve the sign. A threshold or single-feature filter displays all matches unless limited by `--top`. The other lists default to ten. Using `--min-observations` alone regenerates the reports with that minimum.

### What is being measured?

Imagine three drivers with recent average grid positions of 2, 5 and 8, and average finishes of 3, 6 and 9. When grid position increases by three, finish position also increases by three. Pearson correlation is +1. Lower numbers are better for both. Average points usually move in the opposite direction to finish position, giving a negative correlation.

For two columns X and Y, keep just the rows where both have a value. Compute their means on those same rows. Pearson measures how closely the observations follow a straight line.

$$
r = \frac{\sum_i (x_i-\bar{x})(y_i-\bar{y})}
{\sqrt{\sum_i (x_i-\bar{x})^2\sum_i (y_i-\bar{y})^2}}
$$

The numerator is positive when both values tend to be above their own means together or below them together. The denominator accounts for how spread out the two columns are. A constant column makes that denominator zero, so the coefficient is undefined. Zero correlation means no linear trend and can coexist with a curved relationship.

Spearman measures how consistently the order of one column follows or reverses the other, even along a curve.

$$
\rho_s = r(\operatorname{rank}(X),\operatorname{rank}(Y))
$$

Rank after excluding missing observations for this pair. For podium counts of 0, 1, 1 and 3 the ranks are 1, 2.5, 2.5 and 4. Both drivers with one podium share the average of ranks 2 and 3. A formula assuming no ties would give misleading results for many F1 count features.

### How to read the reports

The eight identifiers are excluded. With 68 features there are 68 × 67 / 2 = 2,278 unordered pairs. The matrices include both directions and a diagonal. All pair and group reports count each pair once. Only defined diagonal entries are 1.

| File | Contents |
|---|---|
| `pearson_correlation_matrix.csv` and `spearman_correlation_matrix.csv` | Signed coefficients with row and column feature names |
| `correlation_observation_counts.csv` | Number of shared observations for each coefficient |
| `feature_correlation_pairs.csv` | Both methods, sign, magnitude, class, valid and missing counts, group labels and review flags |
| `highly_correlated_features.csv` | Pairs reaching absolute 0.90 with either method |
| `undefined_correlation_pairs.csv` | Pairs below the sample minimum or constant on the shared rows |
| `feature_group_correlations.csv` | All 36 within-group and between-group combinations. Mean, median and maximum use absolute values of defined pairs with equal weight per pair. |
| `correlation_metadata.json` | Parameters, input and report checksums, generation time, diagnostics and independent verification |

The default minimum of 30 shared rows avoids reporting estimates based on very few observations. It does not guarantee statistical significance. The minimum is checked before variation. A feature is near-constant if it varies but at least 95% of its observed values are identical. Perfect means within 1e-12 of either endpoint. Large method gaps use the absolute difference between the signed coefficients, with a cutoff of 0.20.

These descriptive bands use absolute coefficients. Below 0.30 is very weak, from 0.30 weak, from 0.50 moderate, from 0.70 strong, from 0.90 high and from 0.95 very high. They are exploratory choices. No features are removed.

### Findings in the 2022–2026 archive

| Feature relationship | Pearson | Spearman | Shared rows |
|---|---:|---:|---:|
| Eligible racecraft vs consistency counts | +0.9941 | +0.9874 | 2,344 |
| Ten-race DNF vs finish rates | −0.9875 | −0.9764 | 2,310 |
| Five-race driver average points vs average finish | −0.9105 | −0.9459 | 2,310 |
| Five-race driver vs constructor average points | +0.9096 | +0.9126 | 2,302 |
| Five-race average grid vs average finish | +0.8507 | +0.8488 | 2,310 |
| Five-race average grid vs average positions gained | +0.3509 | +0.3593 | 2,303 |
| Five-race wins vs podiums | +0.7399 | +0.6586 | 2,310 |
| Five-race vs ten-race average grid | +0.9617 | +0.9581 | 2,310 |
| Five-race average finish vs finish standard deviation | +0.1470 | +0.1515 | 2,250 |
| Driver vs constructor average circuit points | +0.7640 | +0.7205 | 1,383 |
| Driver vs constructor mechanical DNF rates | +0.7781 | +0.4044 | 2,302 |

Of 24 flagged pairs, 19 reach the cutoff with Pearson and 21 with Spearman, including 16 with both. No pair is perfect. No entire feature is constant, near-constant or below the minimum. Four pairs are undefined. On all 1,624 rows with previous team circuit results, `team_prior_races_count` has already reached its cap of five. This makes its correlations with team circuit average points, average finish, wins and podiums undefined.

The 29 large method gaps deserve inspection. The largest is for mechanical DNF rates. The driver measure uses career starts within the archive and the team measure covers ten previous team appearances. Repeated values, especially zeros, share ranks. Inspect ties and influential observations before interpreting the difference.

### What to review before fitting a model

- **Shared definitions.** Racecraft and consistency sample counts differ on only 110 rows. A usable grid is an additional requirement for racecraft. The DNF and finish rates move in opposite directions because they share a denominator. A disqualification counts as a start but as neither outcome. Strong negative association can therefore carry much the same information.
- **Mathematical dependencies.** On all 2,303 eligible rows the gain, loss and retention rates sum to one. On all 2,260 eligible rows finish range equals worst minus best finish. These are exact linear dependencies, even without a perfect pair. Multicollinearity means a predictor can be closely approximated by others. In a linear model it can make individual coefficients unstable or impossible to identify uniquely.
- **Shared windows.** The last five appearances are part of the last ten. A shorter window may still reveal recent changes. Standard deviation, range and mean absolute deviation also describe overlapping aspects of variation. Consistent P18 finishes have low variation, just as consistent P2 finishes do.
- **Dependence and causation.** There are 2,344 driver results from only 115 races. Drivers recur, teammates share team statistics, and adjacent rolling windows reuse many results. Car performance can affect both grid and finish. A correlation cannot establish that changing one measurement would cause another to change.
- **Different samples.** Shared counts range from 1,271 to 2,344. Circuit pairs favor repeat visitors. Coefficients may differ partly because they describe different drivers and races. Pairwise deletion keeps observations available to other comparisons.
- **Evaluation.** These full-archive numbers describe the past. They cannot demonstrate predictive value. For later evaluation, split chronologically by whole race, fit any selection rule only on each training split, and compare retained and reduced feature sets on later races.

## Step 6. Can we calculate these features before the race?

Data leakage happens when an evaluation gives a predictor information it would lack in real use. That shortcut can make accuracy look better than it will be on a new Grand Prix. Our cutoff is **immediately before the Grand Prix starts**.

| Information | Treatment |
| --- | --- |
| Earlier races | Only results of completed earlier GPs enter history, across season boundaries. |
| Current event | Season, round and date order the races. We assume the entered driver, constructor and circuit IDs are known. Names are display context. |
| Current grid and results | Even the current grid stays out of these historical measures. Finish, points, winner, podium, retirement, time and laps stay hidden until every driver has been evaluated. |
| Future information | Later entries, transfers, circuits, results and final season standings are unavailable. |
| Uncertain availability | The archive records retrospective entries and results. It lacks original publication times, entry-list snapshots and a history of corrections. |

**Lando Norris at Miami on 4 May 2025.** His previous five finishes were P1, P2, P2, P3 and P4, an average of 2.4. The points were 25, 18, 18, 15 and 12, giving 88 / 5 = 17.6. Including his Miami P2 and 18 points would replace the Australian victory and give 16.2 points. That would answer a different question, using a result still unknown at the cutoff.

- **Target leakage** would give away the answer, for example by including Miami finishing position or winner points in a feature used to predict that finish.
- **Temporal leakage** can hide inside a season mean, a global scaling factor or a blank filled from a later race.
- **Rolling-window leakage** occurs if the current result enters the window. Shift within each driver before rolling. For a team, aggregate the whole GP before shifting so Oscar Piastri's Miami win cannot enter Norris's pre-start team form.
- **Cross-driver contamination** can happen if a rolling window continues into the next driver. Only intentional team and teammate statistics should use a partner's earlier results. Driver history follows transfers. Constructor history stays with the constructor ID.

### How to run and read the audit

From the project root in PowerShell, the first command runs the full audit. `--full` is equivalent. The other commands inspect saved reports read-only and check input and report hashes.

```powershell
python scripts/audit_data_leakage.py
python scripts/audit_data_leakage.py --summary
python scripts/audit_data_leakage.py --by-feature
python scripts/audit_data_leakage.py --by-group
python scripts/audit_data_leakage.py --by-season
python scripts/audit_data_leakage.py --driver norris
python scripts/audit_data_leakage.py --season 2025
python scripts/audit_data_leakage.py --failures
```

1. The auditor validates the eight saved families, checks SHA-256 digests, and verifies the combined file by season, round and driver. It checks the exact schema and aligns all eight context columns. A plausible column name alone cannot establish when a statistic was calculated.
2. `scripts/historical_replay.py` uses Python lists and dictionaries to reconstruct each statistic independently. Its prediction function receives just three IDs. It scores everyone in the GP before adding any results from that GP to history. The last five **appearances**, last five **starts** and last five **team races** can contain different races. A DNS uses an appearance slot but contributes no start.
3. The auditor reruns all production builders and the combined join on copies. For each GP it rotates the result bundles, including the grid, winner and podium, and introduces an engine retirement. A separate Miami check swaps Piastri's P1 with George Russell's P3 while keeping Norris's P2 fixed. Both McLaren drivers still have 36.0 average team points. All 1,360 pre-start values for the 20 drivers stay unchanged.
4. Across 19 early, middle, late and year-end cutoffs, it changes later results, teams, teammate pairings and circuit visits. It also removes the later races entirely. Both experiments must preserve every earlier feature. There is no later race to remove after the final GP.
5. In a two-season example, one earlier finish becomes an engine retirement. The independent replay and production builders agree on all 249 changed cells, including effects that persist across a missed race, a DNS and a transfer. Some statistics can stay equal even when the inputs change. For example, both [0, 8, 8] and [0, 0, 8] have the same spread around their respective means. CI exercises the full archived replay and representative production mutations. The exhaustive production reruns are local.

### Results and limitations

The replay checked 115 GPs and 2,344 rows across all 68 features. Of 159,392 cells, 156,196 matched exactly, including all 9,332 blanks. The other 3,196 differed by at most 1.78 × 10⁻¹⁵, within the absolute tolerance of 10⁻¹². A blank versus zero always fails. Current-race mutations gave zero mismatches, as did the 2,947,664 earlier-cell comparisons across the overlapping future experiments. Those comparisons reuse rows.

- [Feature](leakage_by_feature.csv), [group](leakage_by_group.csv) and [season](leakage_by_season.csv) tables give replay totals, missing checks, numerical differences and separate mutation counts. The status covers replay and the current and future probes.
- [Test results](leakage_test_results.csv) list each check. For the seven deliberate errors, PASS means the auditor caught the injected problem. `detected_cells` counts the differences, and `mismatches` counts failed detection. The controls cover current and next points, season averages, a six-race window, a different driver, global scaling and future filling. Only disposable copies are affected.
- [Summary](leakage_audit_summary.json) records hashes, driver results, tolerance and partition boundaries. PASS applies to executed checks. FAIL flags a discrepancy. Original availability remains INCONCLUSIVE. Future model preprocessing is NOT TESTED. Finite experiments cannot rule out every possible leak or recover what was published on a particular day.

### Future evaluation by whole Grand Prix

| Role | Seasons | GPs | Driver rows |
| --- | --- | ---: | ---: |
| Training | 2022–2024 | 68 | 1,359 |
| Validation | 2025 | 24 | 479 |
| Final retrospective evaluation | 2026 | 23 | 506 |

The auditor checks unique identities and strict date boundaries. Each season belongs to one partition, keeping each GP together. Random row splits could put teammates from the same GP on opposite sides or train on future races to predict earlier ones. For a rolling evaluation, an earlier validation race can enter history once its result is known.

Fit imputation, scaling and feature selection on the training partition alone. Use validation for model choices. Full-archive correlations remain exploratory. The team has already inspected 2026, so it is a retrospective benchmark. Reserve genuinely unseen future races for a stronger prospective test. No training sets or fitted models are produced here.
