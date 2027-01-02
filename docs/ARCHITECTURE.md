# Architecture and maintenance

[Documentation](README.md) · [Local operations](OPERATIONS.md) · [Offline ML study](ML_MODEL_DEVELOPMENT.md)

## Where changes belong

| Area | Entry point | Responsibility |
| --- | --- | --- |
| Terminal | [main.cpp](../cpp/src/main.cpp) | [Application.cpp](../cpp/src/Application.cpp) dispatches the existing menu. [Headers](../cpp/include/) define the data types and interfaces used by both the app and [tests](../cpp/tests/). |
| Feature generation | [Driver form](../scripts/build_driver_form_features.py) and the other family builders | [Shared feature code](../scripts/podium/features/) checks identities, sorts records, computes common statistics and publishes CSV/metadata pairs. |
| Dataset | [Build](../scripts/build_ml_dataset.py) and [verify](../scripts/verify_ml_dataset.py) | [Preparation](../scripts/podium/ml_dataset.py) joins source records and applies eligibility. [Verification](../scripts/podium/validation/dataset.py) reconciles the generated tables against the archive. |
| Experiments | [Baselines](../scripts/evaluate_baselines.py), [Logistic Regression](../scripts/evaluate_logistic.py) and [comparison](../scripts/compare_models.py) | [Evaluation modules](../scripts/podium/evaluation/) implement whole-race chronology, scores and fold-local model fitting. |
| Website | [React entry](../frontend/src/main.tsx) | Reads bundled snapshots. The What-if controls demonstrate the interface only. No predictions are served. |

Run Python commands from the repository root as `python scripts/<command>.py`. The scripts directory is on the import path for these commands and for unittest discovery. Internal imports moved under `podium`. Some established builders still expose both a computation function and a CLI. Keeping those together preserves the independent replay and existing command paths.

### Terminal boundary

CMake compiles the implementation once into `terminal_core`. CTest uses copies of the CSV fixtures under each build directory. Its checks always evaluate their operands, even when a Release compiler defines `NDEBUG`.

Option 14 is the only menu action that requests a refresh. Run from a trusted checkout with a trusted Python environment first on PATH. The runner locates `scripts/update_standings.py` in the working directory or its parent, validates the season and passes separate arguments to a child process. Windows uses `_spawnvp` with `python.exe`. POSIX uses `posix_spawnp` with `python` and falls back to `python3` if missing. A failed update leaves the loaded data available. An optional CTest integration check substitutes a local script and exercises failure handling without a network request.

### Why the two 2026 cutoffs differ

The [standings metadata](../data/standings_metadata.json) records a December 1 update with 23 scheduled races and 22 completed. [Qatar on November 29](../data/race_results/completed_races.csv) was the last completed race in that snapshot. The archive [calendar](../data/historical/seasons/2026/race_calendar.csv) includes Abu Dhabi on December 6. The separate [historical export](../data/historical/metadata.json) was generated on December 27 at 17:36:26 UTC and includes the result.

The standings, terminal summaries and current profiles remain at round 22. Historical results and archive-derived features cover round 23. Never reconstruct championship standings by adding GP classifications. Sprint scores and adjustments can affect those standings. Export timestamps do not establish when classifications, corrections or entrant lists were public.

## Frozen experiments

The [V0.7.1 configuration](../scripts/podium/snapshots/v071.py) holds the reviewed input pins, manifest digest, calendar, field sizes, eligibility evidence, coverage exceptions, counts and form-window differences. The manifest covers secondary inputs such as each season calendar. The verifier checks the final digest even if all row checks and recomputed checksums agree. The evaluator consumes the same verified tables without a second CSV parse.

The [dataset](ML_DATASET.md) is a retrospective proxy. The initial history is 2022. Selection uses 46 development races in 2023–24. The frozen settings are validated across 24 races in 2025. The 2026 lock is also enforced in the evaluator. Archive integrity checks may inspect its rows. Training and performance reporting stop in 2025.

Keep earlier experiment directories intact. Run the [full reproduction sequence](ML_MODEL_DEVELOPMENT.md#reproduce-in-powershell) in a fresh checkout to regenerate the freeze and both stages together. Source changes legitimately change provenance records. Compare the dataset manifest, ordered folds, probabilities, scores and coefficients separately from code digests and timings.

### Preparing a future snapshot

1. Keep the reviewed archive and approved configuration in place. Use the [historical builder](HISTORICAL_DATA.md) with a separate output directory or a disposable checkout. Record retrieval dates and source checksums.
2. Reconcile season coverage, substitutions, withdrawals, missing fields, classifications and grid conflicts. Document any unresolved evidence. Regenerate [features and audits](FEATURE_ENGINEERING.md#inspect-or-regenerate) only in the isolated copy.
3. Propose a new version and output directory. Independently review the new pins, roster evidence, split boundaries and manifest against the source diff. Keep the previous configuration and regression checks. A newly computed hash alone never authorizes replacement.
4. Require explicit approval of the new reference values and CI digest. Rebuild twice in isolation and compare every deterministic artifact before migrating a consumer. Revisit evaluation access in a separate review.

## Local checks

Use Python 3.11 or 3.12, a C++17 compiler, CMake 3.20+ for the commands below and Node 24. From the repository root in PowerShell run the following.

```powershell
python -m venv build/check-env
$py = (Resolve-Path build/check-env/Scripts/python.exe).Path
& $py -m pip install -r requirements-dev.txt
& $py -m ruff check scripts cpp/tests
& $py -m unittest discover -s scripts -p "test_*.py" -v
& $py scripts/verify_combined_features.py
& $py scripts/build_ml_dataset.py --output-dir build/check-dataset
& $py scripts/verify_ml_dataset.py --output-dir build/check-dataset
foreach ($config in "Debug", "Release") {
    $dir = "build/terminal-$config"
    cmake -S . -B $dir "-DCMAKE_BUILD_TYPE=$config" "-DPython3_EXECUTABLE=$py"
    cmake --build $dir --config $config --parallel
    ctest --test-dir $dir -C $config --output-on-failure
}
```

Run [website verification](../frontend/README.md#verification) after `npm.cmd ci` in `frontend`. Browser tests use a production preview. The analytics parity test recomputes historical rolling means from recorded results, including partial team fields. The model's eligible-history variant has different withdrawal rules.

For a new leakage replay, run `python scripts/audit_data_leakage.py --full` in a disposable copy. It writes analysis reports. Use `--summary` to inspect the saved audit without writing. The original feature audit covers historical calculations. The model regression tests separately check that preprocessing is fitted only on each training prefix.
