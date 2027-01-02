"""Build pre-race comparisons with past teammates or preview saved rows."""

import sys

from podium.features import common

VERSION = "0.6.7"
CSV = "teammate_features.csv"
META = "teammate_metadata.json"
DEFINITIONS = {
    "teammate_win_rate_last_10": "Finishes ahead / comparable finishes in ten prior appearances",
    "teammate_avg_finish_gap_last_10": "Mean teammate minus driver finish for comparable finishes in prior ten",
    "teammate_avg_points_gap_last_10": "Mean driver minus teammate GP points for comparable finishes in prior ten",
    "teammate_grid_win_rate_last_10": "Starts ahead / comparable grids in ten prior appearances",
    "teammate_avg_grid_gap_last_10": "Mean teammate minus driver grid for comparable starts in prior ten",
    "teammate_points_share_last_10": "Sum of driver points / pair points across comparable finishes in prior ten",
    "teammate_comparison_count": "Eligible finish pairs in ten prior appearances",
    "teammate_grid_comparison_count": "Eligible grid pairs in ten prior appearances",
}
HEADERS = ["Win", "FinGap", "PtsGap", "GWin", "GridGap", "Share", "N", "GridN"]


def comparisons(data):
    keys = [data[k] for k in common.TEAM_KEY]

    def gap(values):
        # Exactly two eligible entries: sum - own = teammate. No self-join.
        group = values.groupby(keys)
        return (group.transform("sum") - 2 * values).where(group.transform("count") == 2)

    finish = gap(common.eligible_finish(data))
    grid = gap(common.eligible_grid(data))
    points = data.points.where(finish.notna())
    total = points.groupby(keys).transform("sum").where(finish.notna())
    return finish, grid, points, total


def compute_features(frame):
    data = common.prepare(frame, ["grid", "position_text"])
    finish, grid, points, total = comparisons(data)
    drivers = data.driver_id

    def prior(values, op="mean"):
        return common.prior_window(values, drivers, 10, op)

    def win_rate(gap):
        return prior(gap.gt(0).astype(float).where(gap.notna()))

    return common.feature_rows(data, DEFINITIONS, [
        win_rate(finish), prior(finish), prior(2 * points - total),
        win_rate(grid), prior(grid), common.ratio(prior(points, "sum"), prior(total, "sum")),
        common.valid_count(finish, drivers), common.valid_count(grid, drivers),
    ], finish_pairs=finish.count() // 2, grid_pairs=grid.count() // 2,
        zero_point_pairs=total.eq(0).sum() // 2)


def history(rows):
    return {"finish": common.history_counts(rows.teammate_comparison_count),
            "grid": common.history_counts(rows.teammate_grid_comparison_count)}


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
