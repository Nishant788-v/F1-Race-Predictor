# PodiumPredict V0.7.1 · Grand Prix podium dataset

**Review status — retrospective proxy.** The question is whether a driver entered one hour before a scheduled Grand Prix eventually occupied an official podium place. The frozen V0.6.10 archive supports historical experiments with important timing limitations. V0.7.1 builds data only. The [subsequent model study](ML_MODEL_DEVELOPMENT.md) handles fitted preprocessing and evaluation separately.

## Reproduce and inspect

Generated CSVs and JSON stay local in the ignored `data/ml/` directory. A fresh checkout contains the scripts and frozen source inputs. CI regenerates into temporary storage, checks the approved manifest digest and uploads no derived datasets.

The pipeline transforms [Jolpica F1 results](https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md) into prior-race aggregates, labels and eligibility decisions. The source terms specify [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Review attribution, change notices, noncommercial use, share-alike and applicable API restrictions before redistributing derived files. Publication of the scripts does not grant redistribution permission for the data.

From the repository root, use Python 3.11+ and the existing dependencies in `requirements-features.txt`. After dependency installation, the build and verification run offline.

```sh
python -m pip install -r requirements-features.txt
python scripts/build_ml_dataset.py
python scripts/verify_ml_dataset.py
python scripts/test_ml_dataset.py -v
python -m pip install -r requirements-models.txt
python -m unittest discover -s scripts -p "test_*.py" -v
```

To compare a second build, append `--output-dir build/ml071/repro` to both dataset commands. Compare the printed manifest SHA-256. For this revision it is `701bb403335a5d5905f2f205ab4fe40882c5ce16b9f4dc36cfba5025b118243b`. The `manifest.json` contains each CSV digest. It excludes its own digest and run time. UTF-8, LF endings, ordered CSV columns, deterministic ordering and sorted JSON keys keep outputs reproducible.

Inspect records in PowerShell without converting empty strings to zero.

```powershell
$dir = "data/ml/v0.7.1"
(Get-Content "$dir/manifest.json" -Raw | ConvertFrom-Json).eligible.by_partition
Import-Csv "$dir/events.csv" | Where-Object recorded -eq 19
Import-Csv "$dir/quality.csv" | Where-Object decision -eq exclude
Import-Csv "$dir/features.csv" | Where-Object driver_id -eq bearman | Select-Object -First 1
Get-FileHash "$dir/manifest.json" -Algorithm SHA256
```

## Contract

A driver observation has one key `(season, round, driver_id)`. Join one-to-one using all three fields. Verify team, circuit, race date and names against the same result. Join events many-to-one on season and round. Order by increasing calendar date and then driver ID. Round numbers restart each season. Constructor and car number can change.

| File in `data/ml/v0.7.1` | Rows | Use |
| --- | ---: | --- |
| `context.csv` | 2,342 | Season, round, race date, race name, circuit ID, driver ID, driver name and constructor ID |
| `features.csv` | 2,342 | Three join keys and exactly 68 nullable numerical measurements |
| `targets.csv` | 2,342 | Three join keys and binary `podium` |
| `events.csv` | 115 | Calendar, sequence, split, coverage, recorded and included counts, unknown clock fields |
| `quality.csv` | 2,344 | All recorded results, eligibility decisions, evidence codes, anomalies and counts by missing-value reason |
| `manifest.json` | 1 document | Version, source and artifact hashes, schemas, ordered predictors, groups, cohort statistics and exceptions |

**Input boundary.** Select only `manifest["predictors"]` in order. The positive allowlist comes from the eight existing builder declarations and must match the independently pinned combined metadata and the complete CSV header. The three keys in the feature file are strictly for joins. Never feed context, results, quality, event field sizes, coverage, partition, inclusion decisions or targets into the predictors. Actual current grid, laps, status, finishing position, points, standings, race reports and future information cannot enter this list. Historical grid summaries remain eligible. No new qualifying, weather or telemetry variables are present.

| Family | Measurements | Eligible blanks |
| --- | ---: | ---: |
| Driver form | 5 | 136 |
| Constructor | 6 | 140 |
| Circuit | 11 | 6,945 |
| Reliability | 9 | 366 |
| Historical grid | 9 | 305 |
| Racecraft | 10 | 445 |
| Teammate | 8 | 378 |
| Consistency | 10 | 599 |

[Dataset preparation](../scripts/podium/ml_dataset.py) applies the [reviewed V0.7.1 policy](../scripts/podium/snapshots/v071.py). `scripts/build_ml_dataset.py` projects exact source strings, including zeros and blanks, to a sibling staging directory. `scripts/verify_ml_dataset.py` runs the [independent verifier](../scripts/podium/validation/dataset.py). It requires the approved manifest digest and validates checksums, schemas, row order and all keys, independently derives podium membership from validated classification text, compares every eligible cell and checks splits against race dates. The CLI reloads the original archive. During staging it reuses the validated source and rechecks input hashes. `scripts/test_ml_dataset.py` includes fault injection and whole-archive tests.

## Time and entrants

The boundary is **60 minutes before scheduled GP start in UTC**, using the schedule known when issuing the forecast. Freeze it through rain delays, red flags and postponed starts. Preserve the original forecast if a later schedule revision warrants a separately versioned reissue. For live use, require both occurrence and publication by cutoff, revision and collection records, a timestamped roster and constructor assignments. Never infer a cutoff roster solely from who started or finished.

These calendars contain dates only. Both UTC time columns are empty. The input is the complete recorded GP result population, including non-starters, with the reviewed exceptions below. `recorded_only` is an assumption about entry, not evidence of publication. The source does not reconstruct historical corrections or every substitution. No missing driver row has been manufactured. The references below explain fixed decisions in code and are never fetched by the builder.

### Eligibility evidence

- **Exclude two recorded withdrawals.** [Haas announced Schumacher's absence after qualifying](https://www.haasf1team.com/news/saudi-arabian-grand-prix-qualifying-recap-0) for Saudi Arabia 2022 R2. [Stroll's Singapore withdrawal](https://www.formula1.com/en/latest/article/breaking-stroll-to-miss-singapore-grand-prix-following-qualifying-crash.4BlBX210EzxGI4jsr0kPtx) was announced hours before 2023 R15. Both remain in quality and archive counts. Neither contributes an eligible target. Later historical aggregates retain the original archive's treatment of these prior records.
- **Substitutions.** [Bearman took Sainz's place before qualifying at Jeddah](https://www.formula1.com/en/latest/article/ferrari-super-sub-bearman-says-missing-q3-in-quali-debut-hurts-as-leclerc.29XNHGiH4R3FaZfA1D2rHe) in 2024 R2. Use Bearman's history with Ferrari's team features. Keep transfers under the original driver ID. For a documented replacement after cutoff, exclude the incoming driver and retain the original entrant only with a resolved result such as DNS. Missing results require review. A podium outside the retained roster blocks this version for coverage review.
- **Eight late DNS negatives.** Reports place the failures or public confirmations near the start or on the formation lap. In 2023 these were [Tsunoda in Italy](https://www.formula1.com/en/latest/article/tsunoda-says-lots-of-positives-to-take-from-monza-despite-failing-to-start.4L6KyhiBYuj52yoAOGMJcV), [Sainz in Qatar](https://www.formula1.com/es-ES/latest/article/breaking-sainz-ruled-out-of-qatar-grand-prix-due-to-pre-race-technical-issue.31LMb3qvRyvp5w6x5Orv0o) and [Leclerc in Brazil](https://www.formula1.com/fr-FR/latest/article/why-am-i-so-unlucky-leclerc-left-devastated-by-formation-lap-failure-in.1SuZD1s3cJGgdnUuTkPLw9). In 2024 they were [Gasly in Britain](https://www.formula1.com/en/video/gasly-reveals-why-he-wasnt-able-to-start-the-race-at-silverstone.1803934435576335700) and [Stroll in Brazil](https://www.formula1.com/en/video/2024-sao-paulo-grand-prix-stroll-spins-out-on-the-formation-lap-as-the-race-start-is-aborted.1814718980889106837). In 2025 they were [Sainz in Austria](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-austria-2025.7inpE3O5kFlUaPMcI5dxx8), [Colapinto in Britain](https://www.formula1.com/it-IT/latest/article/gasly-proud-of-unreal-silverstone-race-as-he-bags-alpines-best-result-of-the.56EvAk8Nqlp2NvdGhWbYk5) and [Hülkenberg in Italy](https://www.formula1.com/en/video/2025-italian-grand-prix-hulkenberg-forced-to-retire-on-the-formation-lap.1842611125141941376).
- **Six probable late DNS negatives.** Grid or reconnaissance-lap reports support retaining [Hülkenberg and Piastri in Melbourne](https://www.formula1.com/en/latest/article/australia-lowdown-2026-all-the-key-moments-as-mercedes-enjoy-a-perfect-start.538A9JyEiem5LTfO4gkmr2), [Piastri in Shanghai](https://www.formula1.com/it-IT/latest/article/antonelli-beats-russell-for-maiden-f1-victory-in-china-as-hamilton-takes.5aJsWCPiRhp2euZctEwEYA), [Lindblad in Canada](https://www.formula1.com/it-IT/video/lindblad-explains-why-he-failed-to-start-the-canadian-grand-prix.1866105134759876470), [Bottas in Brazil](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-brazil-2026.6WRrgNQ7FDoFnwzxR9Vjw7) and [Albon in Las Vegas](https://www.formula1.com/en/latest/article/verstappen-wins-exhilarating-las-vegas-grand-prix-from-norris-and-piastri.2eeBWqekZdir9mdDVK9YVX) in 2026. These have a separate `dns_grid_report` code.
- **Four uncertain DNS negatives.** [Albon's São Paulo 2024 withdrawal](https://www.crash.net/f1/news/1059730/1/five-f1-drivers-participation-sao-paulo-gp-doubt-after-qualifying-shunts) was reported around the boundary. A rounded time relative to lights out cannot establish which side of scheduled T−60 applies. In [China 2026](https://www.formula1.com/it-IT/latest/article/antonelli-beats-russell-for-maiden-f1-victory-in-china-as-hamilton-takes.5aJsWCPiRhp2euZctEwEYA) the timing remains uncertain for Albon, Bortoleto and Norris. Retain these recorded entrants under the proxy rule.

### Two short fields

At **Australia 2024 R3** [Williams had one usable chassis and selected Albon](https://www.williamsf1.com/articles/bc29d1d1-8148-41e5-8c6e-59d452682be6/australian-grand-prix-update). Sargeant has no result row. At **Spain 2025 R9** [Stroll withdrew after qualifying](https://www.formula1.com/en/latest/article/breaking-aston-martin-announce-stroll-to-miss-spanish-grand-prix.4FI8kbD2YhaiuMDhXgW8KO) and [Aston Martin fielded Alonso alone](https://www.astonmartinf1.com/en-GB/news/on-track/the-debrief-by-aramco-2025-spanish-grand-prix). These explanations support keeping both GPs with their 19 records. Neither proves a complete timestamped entry list.

Removing both GPs leaves 113 races and 2,306 raw records. Among eligible rows this leaves 2,304 observations, 339 positives and 1,965 negatives. Prevalence changes from 14.731% to 14.714%. Separately removing the six grid reports and four uncertain DNS rows leaves 2,332 observations and 345 positives (14.794%). These are count sensitivities only. Neither scenario rewrites later feature histories or measures model performance.

## Target adjudication

The source is the project's [Jolpica GP results archive](../data/historical/driver_race_results.csv), reconciled to season calendars. Sprint sessions are outside scope. A complete GP requires a contiguous set of result ordinals and exactly one validated numeric text for each of P1, P2 and P3 before any roster filter.

| Result | Decision |
| --- | --- |
| Numeric classification, finished or lapped | 1 for positions 1–3, otherwise 0. All 345 positives in this snapshot have `Finished` status. |
| Retirement, accident or mechanical DNF | 0, including numeric non-podium classifications |
| Final DSQ | 0 for all ten cases, seven coded D and three with numeric non-podium text |
| W with confirmed or proxy entry at cutoff | 0 for DNS or later withdrawal |
| Confirmed non-podium unclassified result | 0. Preserve the original code and status. |
| Unknown, contradictory or missing label, cancelled GP, missing classification or conflicting podium | Quarantine the entire GP and abort before replacement. Resolve evidence and version a correction. |

Two `Lapped` rows have text `R`. The official tables list [Stroll at Melbourne 2026](https://www.formula1.com/en/results/2026/races/1279/australia/race-result) and [Albon at Barcelona 2026](https://www.formula1.com/en/results/2026/races/1287/barcelona/race-result) as unclassified. Only those reviewed keys are allowed with this combination. No ordinal alone produces a positive. The three grid values outside the observed field (2026 R6 Bortoleto, R9 Alonso, R21 Lawson) remain flagged. Existing builders already omit those positions from eligible historical grids. No original result is edited.

## Population and chronological validation

The archive spans 34 drivers, 14 constructor IDs and 27 circuits. All 115 GPs passed classification checks. Two records were excluded, zero events quarantined. Counts reproduce the reference before exclusions.

| Season | GPs | Raw rows | Eligible | Positive | Eligible negative | Raw blanks | Eligible blanks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2022 | 22 | 440 | 439 | 66 | 373 | 5,412 | 5,394 |
| 2023 | 22 | 440 | 439 | 66 | 373 | 1,003 | 1,003 |
| 2024 | 24 | 479 | 479 | 72 | 407 | 908 | 908 |
| 2025 | 24 | 479 | 479 | 72 | 407 | 846 | 846 |
| 2026 | 23 | 506 | 506 | 69 | 437 | 1,163 | 1,163 |
| Total | 115 | 2,344 | 2,342 | 345 | 1,997 | 9,332 | 9,314 |

| Partition | GPs | Raw rows | Eligible | Positive | Eligible negative | Eligible blanks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Train 2022–24 | 68 | 1,359 | 1,357 | 204 | 1,153 | 7,305 |
| Validation 2025 | 24 | 479 | 479 | 72 | 407 | 846 |
| Locked retrospective evaluation 2026 | 23 | 506 | 506 | 69 | 437 | 1,163 |

Raw negatives total 1,999. Filtering removes 136 of 159,392 feature cells, including 18 blanks on Schumacher's row and none on Stroll's. There are 159,256 eligible cells. All complete and incomplete observations keep their original values.

`walk_forward(events)` accepts verified chronological event records. Use 2022 as initial history, then expand by a complete race for each of 46 folds in 2023–24. Freeze all driver and constructor histories before each GP. Only use prior results available under the chosen policy. Never shuffle drivers or mix a race across splits. Reserve 2025 for selection. Keep 2026 locked until the procedure is frozen. Prior exploration means prospective evidence still requires genuinely unseen races.

## Missingness and leakage checks

The existing eight builders regenerate values from history. Literal blank locations must match. Every blank receives a reason using the same eligibility and window semantics as the missing-data audit. The 9,332 raw blanks include 6,830 first driver/team visits to a circuit, 1,394 absent driver histories, 168 constructor debuts, 327 insufficient samples and 613 other unavailable statistics. Those 613 include no qualifying historical finish, no recorded DNF, zero teammate points, no valid pair, no positive recovery or invalid prior grids. Unexpected blanks, nonfinite numbers and unexplained changes fail verification. A genuine zero remains zero.

There are 1,116 eligible incomplete rows, including all retained 2022 rows. Dropping them would remove the initial history. Preserve nulls. Fit any future imputation, encoding, scaling, feature selection and calibration inside training folds only. Define a training-only policy for all-missing columns.

The independent replay checked 159,392 values with zero mismatches at absolute tolerance `1e-12`. There were 156,196 exact matches and 3,196 floating differences up to `1.78e-15`. Current-GP mutations changed zero current cells. Nineteen future cutoffs covered 2,947,664 earlier comparisons with zero mismatches. Original publication timing remains inconclusive. Future fitted preprocessing has not been tested.

To repeat the full audit without replacing the saved reports, run this Python snippet from the root. The full audit writes its reports only to a temporary copy.

```python
import shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, "scripts")
import audit_data_leakage as audit

with tempfile.TemporaryDirectory() as tmp:
    for name in ("historical", "features", "analysis"):
        shutil.copytree(Path("data") / name, Path(tmp) / name)
    raise SystemExit(audit.main(["--full"], Path(tmp)))
```

## Six records to inspect

The two averages are `avg_points_last_5` and `team_avg_points_last_5` before the named GP. Visit counts use `circuit_prior_races_count`. The result column is for adjudication only. Except for the documented substitution, each inclusion assumes the recorded entrant was known at cutoff. Exact historical publication times are unavailable in all six cases.

| Driver and GP | Driver / team averages | Prior circuit visits | Result and partition | Eligibility and caveat |
| --- | --- | ---: | --- | --- |
| Carlos Sainz, Australia 2024 R3 | 8.6 / 20.2 | 2 | P1 → 1, train | Classified winner for Ferrari. The 19-row sensitivity removes this GP. |
| Fernando Alonso, Spain 2025 R9 | 0.0 / 0.0 | 3 | P9 → 0, validation | Classified Aston Martin driver. Both zeros are observed. No second Aston Martin entry is synthesized. |
| Max Verstappen, Australia 2024 R3 | 25.4 / 40.4 | 2 | Retired → 0, train | Started for Red Bull. A later retirement cannot remove an entrant. Same short field as Sainz. |
| Oliver Bearman, Saudi Arabia 2024 R2 | blank / 21.2 | 0 | P7 → 0, train | Pre-cutoff Ferrari replacement. No prior driver races in the archive, 47 blanks. No Sainz history is assigned to him. |
| Lewis Hamilton, Australia 2025 R1 | 8.6 / 27.4 | 3 | P10 → 0, validation | Classified after transferring from Mercedes. Personal form travels with the driver, team form comes from Ferrari. |
| Charles Leclerc, Spain 2026 R14 | 13.0 / 24.4 | 0 | P4 → 0, locked evaluation | Classified at Madring. Five driver and four team circuit values are absent. Earlier Barcelona races belong to a different circuit. |

## Revisions and next gate

A changed source requires a reviewed difference report, updated checksums, a fresh full audit and a new version. Keep the archived snapshot intact. Staging and a backup rename protect against failed validation or replacement. If an abrupt process or filesystem failure leaves a backup, inspect and restore a verified complete set before retrying. Run one publisher at a time. These are local derived artifacts. Review source redistribution terms before public publication.

For V0.7.2, establish equal-field and shrunk prior-history benchmarks on identical expanding windows. Define field-coverage sensitivity, race-averaged log loss and Brier score before evaluating. Keep the locked period closed and collect schedule, publication and roster evidence separately for future prospective validation. See [V0.7 roadmap](V0.7_ROADMAP.md).
