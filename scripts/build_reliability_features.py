"""Build pre-race driver and team reliability histories or preview saved rows."""

import sys

from podium.features import common

VERSION = "0.6.4"
CSV = "reliability_features.csv"
META = "reliability_metadata.json"
DEFINITIONS = {
    "driver_dnf_rate_last_5": "DNFs / starts in five prior appearances",
    "driver_dnf_rate_last_10": "DNFs / starts in ten prior appearances",
    "driver_finish_rate_last_10": "Finished or lapped / starts in ten prior appearances",
    "consecutive_finishes": "Unbroken finish streak among earlier starts, skipping DNS",
    "races_since_last_dnf": "Starts after the latest prior DNF, blank if unknown",
    "driver_mechanical_dnf_rate": "Identified mechanical DNFs / all prior starts",
    "driver_incident_dnf_rate": "Identified incident DNFs / all prior starts",
    "team_mechanical_dnf_rate_last_10": "Mechanical DNFs / team starts in ten prior team races",
    "reliability_prior_starts": "All recorded earlier starts by the driver",
}
HEADERS = ["DNF5", "DNF10", "Fin10", "Streak", "Since", "Mech", "Inc", "TeamM", "Starts"]
MECHANICAL = {
    "Cooling system", "Differential", "Engine", "Fuel leak", "Fuel pressure",
    "Fuel pump", "Gearbox", "Hydraulics", "Mechanical", "Oil leak", "Power Unit",
    "Turbo", "Water leak", "Water pressure", "Water pump",
}
INCIDENT = {"Accident", "Collision", "Collision damage", "Spun off"}


def compute_features(frame):
    data = common.prepare(frame)
    drivers = data.driver_id
    data["mechanical"] = data.status.isin(MECHANICAL)
    incident = data.status.isin(INCIDENT)

    def total(flag, width):
        return common.prior_window(flag.astype(int), drivers, width, "sum")

    def earlier(flag):
        return flag.astype(int).groupby(drivers).cumsum() - flag.astype(int)

    starts = earlier(data.started)
    starts10 = total(data.started, 10)

    def since(flag):
        # Remember the start number of the last matching event before this row.
        event = (starts + data.started).where(flag).groupby(drivers).shift()
        return event.groupby(drivers).ffill()

    streak = starts - since(data.started & ~data.finished).fillna(0)
    distance = starts - since(data.dnf)
    races = data.groupby(common.TEAM_KEY, sort=False, as_index=False)[["mechanical", "started"]].sum()
    causes, attempts = [common.prior_window(races[k], races.constructor_id, 10, "sum")
                        for k in ("mechanical", "started")]
    races["rate"] = common.ratio(causes, attempts)
    team = data[common.TEAM_KEY].merge(races, on=common.TEAM_KEY, validate="many_to_one")
    return common.feature_rows(data, DEFINITIONS, [
        common.ratio(total(data.dnf, 5), total(data.started, 5)),
        common.ratio(total(data.dnf, 10), starts10),
        common.ratio(total(data.finished, 10), starts10),
        streak.astype(int), distance.astype("Int64"),
        common.ratio(earlier(data.mechanical), starts),
        common.ratio(earlier(incident), starts), team.rate, starts,
    ], starts=data.started.sum(), non_starters=(~data.started).sum(),
        finishes=data.finished.sum(), disqualified=data.status.eq("Disqualified").sum(),
        dnfs=data.dnf.sum(), mechanical=data.mechanical.sum(), incident=incident.sum(),
        unspecified_or_ambiguous=(data.dnf & ~incident & ~data.mechanical).sum())


def history(rows):
    return common.history_counts(rows.reliability_prior_starts)


if __name__ == "__main__":
    raise SystemExit(common.main(sys.modules[__name__]))
