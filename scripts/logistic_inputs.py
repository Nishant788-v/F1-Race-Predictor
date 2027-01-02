"""Reconcile the recorded and eligible-history definitions without editing the source."""


import numpy as np
import pandas as pd

from podium.evaluation import baseline_engine as engine
from podium.snapshots import v071
import evaluate_baselines as baselines
from podium import ml_dataset as ml
from podium.validation import dataset as verifier
from analysis_common import publish_reports

OUTPUT = ml.DATA.parent / "build" / "logistic-v0.7.3"
VERSION = "eligible-history-0.7.3"
AUDIT = OUTPUT / "audit"
EXCLUDED = v071.EXCLUDED


def source(directory, end):
    tables, _, raw = verifier.read_tables(directory)
    if ml.common.digest(raw) != engine.MANIFEST:
        raise ValueError("Unapproved snapshot")
    frame, digest = ml.inputs.read_source(ml.DATA / ml.inputs.SOURCE)
    if digest != ml.PINS[ml.inputs.SOURCE.as_posix()]:
        raise ValueError("Archive changed")
    frame = frame[frame.season.astype(int) <= end].reset_index(drop=True)
    recorded = [tuple(r) for r in frame[ml.KEY].values]
    included = [tuple(row[k] for k in ml.KEY) for row in tables["context.csv"] if int(row["season"]) <= end]
    if set(recorded) - set(included) != EXCLUDED or [k for k in recorded if k not in EXCLUDED] != included:
        raise ValueError("Review eligibility or ordering")
    archived = np.array([[float(r[name] or "nan") for name in ml.FEATURES]
                         for r in tables["features.csv"] if int(r["season"]) <= end])
    return frame, archived


def filtered(frame, exclude):
    return frame[[tuple(k) not in exclude for k in frame[ml.KEY].values]].reset_index(drop=True)


def rebuild(frame):
    values = ml.audit.production(frame)
    check = ml.audit.compare(ml.audit.reconstruct(frame), values)
    if check["mismatches"]:
        raise ValueError(f"Independent replay mismatch: {check}")
    return values, check


def reconcile(directory=ml.OUTPUT):
    """Full archive integrity only. Never return a locked row to a model."""
    verifier.verify(directory)
    frame, original = source(directory, 2026)
    eligible = filtered(frame, EXCLUDED)
    variant, replay = rebuild(eligible)
    keep = [tuple(k) not in EXCLUDED for k in frame[ml.KEY].values]
    full, original_replay = rebuild(frame)
    if ml.audit.compare(full[keep], original)["mismatches"]:
        raise ValueError("Original feature definition changed")
    blanks, _, changed = ml.audit.differences(original, variant)
    if blanks.any():
        raise ValueError("Unexpected missingness changes")
    # Attribute effects by removing each withdrawal separately and aligning common keys.
    owners = np.zeros_like(changed, dtype=int)
    attribution = {}
    for i, key in enumerate(sorted(EXCLUDED), 1):
        partial = filtered(frame, {key})
        aligned = [tuple(k) not in EXCLUDED for k in partial[ml.KEY].values]
        values = ml.audit.production(partial)[aligned]
        effect = ml.audit.differences(original, values)[2]
        day = frame.loc[(frame.season == key[0]) & (frame["round"] == key[1]), "race_date"].iloc[0]
        if (effect[eligible.race_date <= day].any() or (effect & (owners != 0)).any()
                or ml.audit.differences(variant, values)[2][effect].any()):
            raise ValueError("Non-historical or interacting withdrawal effect")
        owners[effect] = i
        attribution[key[-1]] = int(effect.sum())
    if not np.array_equal(owners != 0, changed):
        raise ValueError("Unexplained difference")
    records = []
    for i, j in zip(*np.where(changed)):
        records.append(dict(eligible.iloc[i][ml.KEY], feature=ml.FEATURES[j],
                            recorded=original[i, j], eligible=variant[i, j],
                            withdrawal=sorted(EXCLUDED)[owners[i, j] - 1][-1]))
    if {(r["season"], r["round"], r["driver_id"]) for r in records
            if r["feature"] == "avg_points_last_5"} != engine.FORM_EXCEPTIONS:
        raise ValueError("Baseline form exceptions differ")

    def counts(mask):
        return dict(cells=int(mask.sum()), rows=int(mask.any(axis=1).sum()), columns=int(mask.any(axis=0).sum()))

    metadata = dict(version=VERSION, manifest=engine.MANIFEST, original_replay=original_replay,
                    eligible_replay=replay, differences=counts(changed), by_withdrawal=attribution,
                    by_feature=dict(zip(ml.FEATURES, changed.sum(axis=0).tolist())),
                    by_season={s: counts(changed[eligible.season == s]) for s in ml.SPLITS})
    changes = baselines.csv_bytes(records)
    metadata["changes_sha256"] = ml.common.digest(changes)
    publish_reports(AUDIT, {"changes.csv": changes, "audit.json": ml.json_bytes(metadata)})
    return metadata


def modeling_inputs(races, validation, directory=ml.OUTPUT):
    engine.validate_calendar(races, validation)
    frame, _ = source(directory, 2025 if validation else 2024)
    eligible = filtered(frame, EXCLUDED)
    values, _ = rebuild(eligible)
    ids = [(str(r.season), str(r.number), e.driver) for r in races for e in r.roster]
    if ids != list(map(tuple, eligible[ml.KEY].values)):
        raise ValueError("Race and predictor order differ")
    index = pd.MultiIndex.from_tuples(ids, names=ml.KEY)
    return pd.DataFrame(values, columns=ml.FEATURES, index=index), eligible


if __name__ == "__main__":
    report = reconcile()
    for name in ("differences", "by_season", "by_withdrawal", "eligible_replay"):
        print(name, report[name])
