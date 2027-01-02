"""Build pre-race driver consistency statistics or preview saved rows."""

import sys

import numpy as np

from podium.features import common

VERSION = "0.6.8"
CSV = "consistency_features.csv"
META = "consistency_metadata.json"
DEFINITIONS = {
    "finish_std_last_5": "Population SD of eligible finishes in five prior appearances, minimum two",
    "finish_std_last_10": "Population SD of eligible finishes in ten prior appearances, minimum two",
    "points_std_last_5": "Population SD of GP points in five prior starts, minimum two",
    "points_std_last_10": "Population SD of GP points in ten prior starts, minimum two",
    "median_finish_last_10": "Median eligible finish in ten prior appearances",
    "best_finish_last_10": "Best eligible finish in ten prior appearances",
    "worst_finish_last_10": "Worst eligible finish in ten prior appearances",
    "finish_range_last_10": "Worst minus best eligible finish in ten prior appearances, minimum two",
    "avg_absolute_finish_deviation_last_10": "Mean absolute distance from mean eligible finish in prior ten, minimum two",
    "consistency_prior_valid_count": "Eligible finishes in ten prior appearances",
}
HEADERS = ["Fin5", "Fin10", "Pts5", "Pts10", "Med", "Best", "Worst", "Range", "MAD", "N"]


def mean_distance(values):
    valid = values[~np.isnan(values)]
    return np.mean(np.abs(valid - valid.mean()))


def prior_points_std(data, width):
    # Build the statistic after each start. A DNS leaves that state unchanged.
    # Shift the carried state by one appearance so even DNS rows see only the past.
    starts = data[data.started]
    window = starts.groupby("driver_id").points.rolling(width, min_periods=2)
    after = window.apply(common.population_std, raw=True).droplevel(0).reindex(data.index)
    carried = after.groupby(data.driver_id).ffill()
    return carried.groupby(data.driver_id).shift()


def compute_features(frame):
    data = common.prepare(frame, ["position_text"])
    finish = common.eligible_finish(data)
    drivers = data.driver_id
    count = common.valid_count(finish, drivers)
    best = common.prior_window(finish, drivers, 10, "min").astype("Int64")
    worst = common.prior_window(finish, drivers, 10, "max").astype("Int64")
    return common.feature_rows(data, DEFINITIONS, [
        common.prior_window(finish, drivers, 5, common.population_std, 2),
        common.prior_window(finish, drivers, 10, common.population_std, 2),
        prior_points_std(data, 5), prior_points_std(data, 10),
        common.prior_window(finish, drivers, 10, "median"), best, worst,
        (worst - best).where(count >= 2),
        common.prior_window(finish, drivers, 10, mean_distance, 2), count,
    ], eligible_finishes=finish.count(), excluded_finishes=finish.isna().sum(),
        points_starts=data.started.sum(), non_starters=(~data.started).sum())


def history(rows):
    return common.history_counts(rows.consistency_prior_valid_count)


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
