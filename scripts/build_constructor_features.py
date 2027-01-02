"""Build five-race pre-GP constructor features, or inspect the saved results."""

import sys

from podium.features import common

VERSION = "0.6.2"
CSV = "constructor_features.csv"
META = "constructor_metadata.json"
WINDOW = 5
DEFINITIONS = {
    "team_avg_points_last_5": "Mean of constructor GP points totals over up to five prior races",
    "team_avg_finish_last_5": "Mean of race means of recorded finish positions in that window",
    "team_wins_last_5": "Races won in that window",
    "team_podiums_last_5": "Individual top-three finishes in that window",
    "team_dnf_rate_last_5": "Retirements / starts in that window. Exclude DNS and withdrawals. DSQ counts as a start.",
    "team_prior_races_count": "Earlier constructor appearances capped at five",
}
POINTS, FINISH, WINS, PODS, RATE, COUNT = DEFINITIONS
HEADERS = ["Avg pts", "Avg fin", "Wins", "Pods", "DNF rate", "Prior"]


def compute_features(frame):
    data = common.prepare(frame)
    races = common.team_races(data)
    teams = races.constructor_id
    operations = {"points": "mean", "finish_position": "mean", "win": "sum",
                  "podium": "sum", "dnfs": "sum", "starts": "sum"}
    prior = races[list(operations)].groupby(teams, sort=False).shift(1)
    stats = prior.groupby(teams, sort=False).rolling(WINDOW, min_periods=1).agg(operations)
    stats = stats.droplevel(0).reindex(races.index)
    stats.columns = [POINTS, FINISH, WINS, PODS, "dnfs", "starts"]
    starts = stats.pop("starts")
    stats[RATE] = stats.pop("dnfs") / starts.where(starts > 0)
    stats[COUNT] = races.groupby("constructor_id").cumcount().clip(upper=WINDOW)
    for field in (WINS, PODS):
        stats[field] = stats[field].astype("Int64")
    if not stats[[POINTS, FINISH, WINS, PODS]].isna().eq(stats[COUNT].eq(0), axis=0).all().all():
        raise ValueError("Inconsistent constructor history")
    by_team = races[common.TEAM_KEY].join(stats)
    return data[common.CONTEXT].merge(by_team, on=common.TEAM_KEY, validate="many_to_one")


def history(rows):
    counts = rows[COUNT]
    return {"none": int(counts.eq(0).sum()), "partial": int(counts.between(1, WINDOW-1).sum()),
            "full": int(counts.eq(WINDOW).sum()), "window_size": WINDOW}


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
