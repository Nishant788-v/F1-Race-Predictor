# Missing data in the combined pre-race features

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
