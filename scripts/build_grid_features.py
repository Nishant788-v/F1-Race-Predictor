"""Build pre-race starting grid history or preview saved rows."""

import sys

from podium.features import common

VERSION = "0.6.5"
CSV = "grid_features.csv"
META = "grid_metadata.json"
DEFINITIONS = {
    "avg_grid_last_5": "Mean eligible grid in five prior appearances",
    "avg_grid_last_10": "Mean eligible grid in ten prior appearances",
    "best_grid_last_5": "Lowest eligible grid in five prior appearances",
    "grid_std_last_10": "Population SD of eligible grids in ten prior appearances, minimum two",
    "front_row_rate_last_10": "P1-2 / eligible grids in ten prior appearances",
    "top_5_grid_rate_last_10": "P1-5 / eligible grids in ten prior appearances",
    "top_10_grid_rate_last_10": "P1-10 / eligible grids in ten prior appearances",
    "pole_start_count_last_10": "Eligible P1 starts in ten prior appearances, blank without observations",
    "grid_prior_valid_count": "Starts with a positive in-field grid in ten prior appearances",
}
HEADERS = ["Avg5", "Avg10", "Best5", "SD10", "Row1", "Top5", "Top10", "Poles", "N"]


def compute_features(frame):
    data = common.prepare(frame, ["grid"])
    grid = common.eligible_grid(data)
    drivers = data.driver_id
    count = common.valid_count(grid, drivers)

    def rate(limit):
        flag = grid.le(limit).astype(float).where(grid.notna())
        return common.prior_window(flag, drivers, 10, "mean")

    poles = common.prior_window(grid.eq(1).astype(int), drivers, 10, "sum")
    return common.feature_rows(data, DEFINITIONS, [
        common.prior_window(grid, drivers, 5, "mean"),
        common.prior_window(grid, drivers, 10, "mean"),
        common.prior_window(grid, drivers, 5, "min").astype("Int64"),
        common.prior_window(grid, drivers, 10, common.population_std, 2),
        rate(2), rate(5), rate(10), poles.where(count > 0).astype("Int64"), count,
    ], valid_grids=grid.count(), non_starts=(~data.started).sum(),
        invalid_grid_starts=(data.started & grid.isna()).sum())


def history(rows):
    return common.history_counts(rows.grid_prior_valid_count)


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
