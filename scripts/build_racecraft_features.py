"""Build pre-race net position changes or preview saved rows."""

import sys

from build_circuit_features import positions_gained
from podium.features import common

VERSION = "0.6.6"
CSV = "racecraft_features.csv"
META = "racecraft_metadata.json"
DEFINITIONS = {
    "avg_positions_gained_last_5": "Mean eligible grid minus finish in five prior appearances",
    "avg_positions_gained_last_10": "Mean eligible grid minus finish in ten prior appearances",
    "median_positions_gained_last_10": "Median eligible change in ten prior appearances",
    "position_gain_rate_last_10": "Positive changes / eligible changes in ten prior appearances",
    "position_loss_rate_last_10": "Negative changes / eligible changes in ten prior appearances",
    "position_retention_rate_last_10": "Unchanged positions / eligible changes in ten prior appearances",
    "best_recovery_last_10": "Largest positive change in ten prior appearances, blank if none",
    "worst_position_change_last_10": "Minimum eligible change in ten prior appearances",
    "positions_gained_std_last_10": "Population SD of eligible changes in ten prior appearances, minimum two",
    "racecraft_prior_valid_count": "Eligible grid and finish pairs in ten prior appearances",
}
HEADERS = ["Avg5", "Avg10", "Med", "Gain", "Loss", "Hold", "Best", "Worst", "SD", "N"]


def compute_features(frame):
    data = common.prepare(frame, ["grid", "position_text"])
    gain = positions_gained(data)
    drivers = data.driver_id

    def rate(mask):
        flag = mask.astype(float).where(gain.notna())
        return common.prior_window(flag, drivers, 10, "mean")

    return common.feature_rows(data, DEFINITIONS, [
        common.prior_window(gain, drivers, 5, "mean"),
        common.prior_window(gain, drivers, 10, "mean"),
        common.prior_window(gain, drivers, 10, "median"),
        rate(gain > 0), rate(gain < 0), rate(gain == 0),
        common.prior_window(gain.where(gain > 0), drivers, 10, "max").astype("Int64"),
        common.prior_window(gain, drivers, 10, "min").astype("Int64"),
        common.prior_window(gain, drivers, 10, common.population_std, 2),
        common.valid_count(gain, drivers),
    ], eligible=gain.count(), excluded=gain.isna().sum(), gains=(gain > 0).sum(),
        losses=(gain < 0).sum(), unchanged=(gain == 0).sum())


def history(rows):
    return common.history_counts(rows.racecraft_prior_valid_count)


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
