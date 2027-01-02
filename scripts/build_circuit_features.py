"""Build pre-GP driver and constructor circuit histories, or preview saved rows."""

import sys

import pandas as pd

from podium.features import common

VERSION = "0.6.3"
CSV = "circuit_features.csv"
META = "circuit_metadata.json"
DEFINITIONS = {
    "circuit_avg_finish": "Mean recorded finish over prior driver appearances here",
    "circuit_avg_points": "Mean GP points over prior driver appearances here",
    "circuit_wins": "Prior driver victories here",
    "circuit_podiums": "Prior driver top-three finishes here",
    "circuit_prior_races_count": "All earlier driver appearances at this circuit",
    "circuit_avg_positions_gained": "Mean prior grid minus finish here for numeric finished/lapped classifications with grid in 1..recorded field size",
    "team_circuit_avg_points": "Mean constructor GP points total over earlier races here",
    "team_circuit_avg_finish": "Mean of constructor race mean finishes over earlier races here",
    "team_circuit_wins": "Prior constructor victories here",
    "team_circuit_podiums": "Prior individual podiums for this constructor here",
    "team_circuit_prior_races_count": "All earlier constructor races at this circuit",
}
HEADERS = ["Dfin", "Dpts", "Dw", "Dpod", "Dn", "Gain", "Tpts", "Tfin", "Tw", "Tpod", "Tn"]
DRIVER_COUNT = "circuit_prior_races_count"
TEAM_COUNT = "team_circuit_prior_races_count"
GAIN = "circuit_avg_positions_gained"


def positions_gained(data):
    grid = data.grid.astype(str)
    classification = data.position_text.astype(str)
    if not grid.str.fullmatch(r"[0-9]+").all():
        raise ValueError("Expected non-negative integer grid positions")
    if not classification.str.fullmatch(r"[1-9]\d*|R|D|W|N").all():
        raise ValueError("Invalid position_text")
    grid = pd.to_numeric(grid)
    size = data.groupby(["season", "round"]).driver_id.transform("size")
    eligible = grid.between(1, size) & data.finished & classification.str.isnumeric()
    return (grid.astype(float) - data.finish_position).where(eligible)


def expanding_history(rows, entity):
    keys = [rows[entity], rows.circuit_id]
    operations = {"finish_position": "mean", "points": "mean", "win": "sum", "podium": "sum"}
    if entity == "driver_id":
        operations["gain"] = "mean"
    prior = rows[list(operations)].groupby(keys, sort=False).shift(1)
    result = prior.groupby(keys, sort=False).expanding(min_periods=1).agg(operations)
    result = result.droplevel([0, 1]).reindex(rows.index)
    count = rows.groupby(keys).cumcount()
    if not result[["finish_position", "points", "win", "podium"]].isna().eq(count.eq(0), axis=0).all().all():
        raise ValueError("Inconsistent circuit history")
    prefix = "circuit_" if entity == "driver_id" else "team_circuit_"
    stats = pd.DataFrame({
        prefix + "avg_finish": result.finish_position,
        prefix + "avg_points": result.points,
        prefix + "wins": result.win.astype("Int64"),
        prefix + "podiums": result.podium.astype("Int64"),
        prefix + "prior_races_count": count,
    })
    if "gain" in result:
        stats[GAIN] = result.gain
    return stats


def compute_features(frame):
    data = common.prepare(frame, ["grid", "position_text"])
    data["gain"] = positions_gained(data)
    drivers = data[common.CONTEXT].join(expanding_history(data, "driver_id"))
    races = common.team_races(data)
    teams = races[common.TEAM_KEY].join(expanding_history(races, "constructor_id"))
    merged = drivers.merge(teams, on=common.TEAM_KEY, validate="many_to_one")
    return merged[common.CONTEXT + list(DEFINITIONS)]


def history(rows):
    return {
        "no_driver_history": int(rows[DRIVER_COUNT].eq(0).sum()),
        "no_constructor_history": int(rows[TEAM_COUNT].eq(0).sum()),
        "driver_history_without_eligible_gain": int((rows[DRIVER_COUNT].gt(0) & rows[GAIN].isna()).sum()),
    }


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
