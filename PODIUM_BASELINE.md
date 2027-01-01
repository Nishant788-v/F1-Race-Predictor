# V0.7.1 • Historical podium baseline

Run from the repository root in a virtual environment with Python 3.11+.

```sh
python -m pip install -r requirements-ml.txt
python scripts/podium_baseline.py --prepare-only
python scripts/podium_baseline.py
python -m unittest discover -s scripts -p "test_podium_baseline.py" -v
```

The full command also prepares the data. It writes three split CSVs, validation and retrospective predictions, and metrics under `build/podium_baseline/`. The preparation command only refreshes the splits. Existing scores remain until the next full run.

Each archived driver entry is one observation. Match the combined features to official results by season, round and driver, verifying team, circuit and date. P1 through P3 count as podiums. All other entries including non-starters are negatives. The historical entry list is a proxy for a pre-start roster. Publication times and later corrections remain uncertain.

The model uses six historical variables from the 68 available. Driver points, podiums, team points and starting grid averages describe recent form over up to five races, alongside the driver's ten-start DNF rate and prior race count. The current grid and all current outcomes are excluded from inputs. Median imputation, scaling and logistic regression fit only on the 1,359 entries from 68 races in 2022–24. Earlier completed races in each evaluation season can inform later rolling features. Model weights stay fixed.

## First run

| Season | Entries | GPs | Prior Brier | Model Brier | Model hits | Recent points hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 validation | 479 | 24 | 0.1277 | 0.0753 | 45/72 | 45/72 |
| 2026 retrospective | 506 | 23 | 0.1180 | 0.0887 | 28/69 | 29/69 |

Brier score is mean squared probability error, lower is better. The constant prior is 204/1,359. A hit is a driver in both the predicted top three and the actual podium, regardless of order. The ranking benchmark sorts by five-race average driver points. Both rankings break ties by driver ID, with missing averages last. Blank metrics are inapplicable.

The model improves probability error over the constant prior but has no demonstrated ranking advantage over recent points. Individual probabilities need not sum to three per race. This is an offline experiment. The 2026 archive was already explored. Reserve future races with timestamped inputs for prospective testing.

Initial local run used pandas 2.2.3, NumPy 2.3.5 and scikit-learn 1.8.0. The installation file inherits the project's pandas and NumPy pins. The model test skips when scikit-learn is absent.
