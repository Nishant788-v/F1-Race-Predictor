"""Pre-start reference calculations. Standard library only, no access to saved features."""

import re
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import groupby
from statistics import fmean, median, pstdev

MECHANICAL = {
    "Cooling system", "Differential", "Engine", "Fuel leak", "Fuel pressure", "Fuel pump",
    "Gearbox", "Hydraulics", "Mechanical", "Oil leak", "Power Unit", "Turbo", "Water leak",
    "Water pressure", "Water pump",
}
INCIDENT = {"Accident", "Collision", "Collision damage", "Spun off"}
OTHER_DNF = {"Retired", "Vibrations", "Power loss", "Suspension", "Front wing", "Undertray"}


def mean(values):
    return fmean(values) if values else None


def spread(values):
    return pstdev(values) if len(values) >= 2 else None


def fraction(numerator, denominator):
    return numerator / denominator if denominator else None


@dataclass(frozen=True)
class Entry:
    """The complete interface exposed to the predictor for a target race."""
    driver: str
    team: str
    circuit: str


@dataclass(frozen=True)
class Result:
    position: int
    points: float
    started: bool
    finished: bool
    dnf: bool
    mechanical: bool
    incident: bool
    grid: int | None
    finish: int | None
    finish_gap: int | None = None
    grid_gap: int | None = None
    partner_points: float | None = None

    @classmethod
    def read(cls, row, size):
        status = row["status"]
        start = status not in ("Did not start", "Withdrew")
        finished = status in ("Finished", "Lapped") or bool(re.fullmatch(r"\+[1-9]\d* Laps?", status))
        dnf = status in MECHANICAL | INCIDENT | OTHER_DNF
        if start and not (finished or dnf or status == "Disqualified"):
            raise ValueError(f"Unknown race status {status}")
        grid, pos = int(row["grid"]), int(row["finish_position"])
        return cls(pos, float(row["points"]), start, finished, dnf,
                   status in MECHANICAL, status in INCIDENT,
                   grid if start and 1 <= grid <= size else None,
                   pos if finished and str(row["position_text"]).isdigit() else None)


def gains(rows):
    return [r.grid - r.finish for r in rows if r.grid is not None and r.finish is not None]


def performance(rows, prefix, suffix):
    return {
        prefix + "avg_points" + suffix: mean([r.points for r in rows]),
        prefix + "avg_finish" + suffix: mean([r.position for r in rows]),
        prefix + "wins" + suffix: sum(r.position == 1 for r in rows) if rows else None,
        prefix + "podiums" + suffix: sum(r.position <= 3 for r in rows) if rows else None,
        prefix + "prior_races_count": len(rows),
    }


def team_performance(races, prefix, suffix):
    # Each appearance contributes one points total and one mean finish.
    drivers = [r for race in races for r in race]
    return {
        prefix + "avg_points" + suffix: mean([sum(r.points for r in race) for race in races]),
        prefix + "avg_finish" + suffix: mean([fmean(r.position for r in race) for race in races]),
        prefix + "wins" + suffix: sum(r.position == 1 for r in drivers) if races else None,
        prefix + "podiums" + suffix: sum(r.position <= 3 for r in drivers) if races else None,
        prefix + "prior_races_count": len(races),
    }


def rate(rows, field):
    return fraction(sum(getattr(r, field) for r in rows), sum(r.started for r in rows))


def reliability(past, teams, starts):
    streak = 0
    for result in reversed(starts):
        if not result.finished:
            break
        streak += 1
    since = next((i for i, r in enumerate(reversed(starts)) if r.dnf), None)
    return {
        "driver_dnf_rate_last_5": rate(past[-5:], "dnf"),
        "driver_dnf_rate_last_10": rate(past[-10:], "dnf"),
        "driver_finish_rate_last_10": rate(past[-10:], "finished"),
        "consecutive_finishes": streak, "races_since_last_dnf": since,
        "driver_mechanical_dnf_rate": rate(starts, "mechanical"),
        "driver_incident_dnf_rate": rate(starts, "incident"),
        "team_mechanical_dnf_rate_last_10": rate([r for t in teams[-10:] for r in t], "mechanical"),
        "reliability_prior_starts": len(starts),
    }


def grid_and_racecraft(recent):
    grids = [r.grid for r in recent if r.grid is not None]
    short = [r.grid for r in recent[-5:] if r.grid is not None]
    changes = gains(recent)
    return {
        "avg_grid_last_5": mean(short), "avg_grid_last_10": mean(grids),
        "best_grid_last_5": min(short, default=None), "grid_std_last_10": spread(grids),
        "front_row_rate_last_10": mean([g <= 2 for g in grids]),
        "top_5_grid_rate_last_10": mean([g <= 5 for g in grids]),
        "top_10_grid_rate_last_10": mean([g <= 10 for g in grids]),
        "pole_start_count_last_10": grids.count(1) if grids else None,
        "grid_prior_valid_count": len(grids),
        "avg_positions_gained_last_5": mean(gains(recent[-5:])),
        "avg_positions_gained_last_10": mean(changes),
        "median_positions_gained_last_10": median(changes) if changes else None,
        "position_gain_rate_last_10": mean([g > 0 for g in changes]),
        "position_loss_rate_last_10": mean([g < 0 for g in changes]),
        "position_retention_rate_last_10": mean([g == 0 for g in changes]),
        "best_recovery_last_10": max((g for g in changes if g > 0), default=None),
        "worst_position_change_last_10": min(changes, default=None),
        "positions_gained_std_last_10": spread(changes),
        "racecraft_prior_valid_count": len(changes),
    }


def comparisons(recent):
    pairs = [r for r in recent if r.finish_gap is not None]
    grids = [r.grid_gap for r in recent if r.grid_gap is not None]
    return {
        "teammate_win_rate_last_10": mean([r.finish_gap > 0 for r in pairs]),
        "teammate_avg_finish_gap_last_10": mean([r.finish_gap for r in pairs]),
        "teammate_avg_points_gap_last_10": mean([r.points - r.partner_points for r in pairs]),
        "teammate_grid_win_rate_last_10": mean([g > 0 for g in grids]),
        "teammate_avg_grid_gap_last_10": mean(grids),
        "teammate_points_share_last_10": fraction(sum(r.points for r in pairs),
                                                 sum(r.points + r.partner_points for r in pairs)),
        "teammate_comparison_count": len(pairs), "teammate_grid_comparison_count": len(grids),
    }


def consistency(recent, starts):
    finishes = [r.finish for r in recent if r.finish is not None]
    centre = mean(finishes)
    return {
        "finish_std_last_5": spread([r.finish for r in recent[-5:] if r.finish is not None]),
        "finish_std_last_10": spread(finishes),
        "points_std_last_5": spread([r.points for r in starts[-5:]]),
        "points_std_last_10": spread([r.points for r in starts[-10:]]),
        "median_finish_last_10": median(finishes) if finishes else None,
        "best_finish_last_10": min(finishes, default=None),
        "worst_finish_last_10": max(finishes, default=None),
        "finish_range_last_10": max(finishes) - min(finishes) if len(finishes) >= 2 else None,
        "avg_absolute_finish_deviation_last_10": (
            fmean(abs(p - centre) for p in finishes) if len(finishes) >= 2 else None),
        "consistency_prior_valid_count": len(finishes),
    }


class History:
    def __init__(self):
        self.drivers = defaultdict(list)
        self.teams = defaultdict(list)
        self.visits = defaultdict(list)
        self.team_visits = defaultdict(list)

    def predict(self, entry):
        past = self.drivers[entry.driver]
        starts = [r for r in past if r.started]
        team = self.teams[entry.team]
        here = self.visits[entry.driver, entry.circuit]
        return {
            **performance(past[-5:], "", "_last_5"),
            **team_performance(team[-5:], "team_", "_last_5"),
            "team_dnf_rate_last_5": rate([r for t in team[-5:] for r in t], "dnf"),
            **performance(here, "circuit_", ""),
            "circuit_avg_positions_gained": mean(gains(here)),
            **team_performance(self.team_visits[entry.team, entry.circuit], "team_circuit_", ""),
            **reliability(past, team, starts), **grid_and_racecraft(past[-10:]),
            **comparisons(past[-10:]), **consistency(past[-10:], starts),
        }

    def record(self, race):
        teams = defaultdict(dict)
        track = race[0]["circuit_id"]
        for row in race:
            teams[row["constructor_id"]][row["driver_id"]] = Result.read(row, len(race))
        for team, results in teams.items():
            members = list(results.values())
            self.teams[team].append(members)
            self.team_visits[team, track].append(members)
            for driver, result in results.items():
                marked = result
                for field in ("finish", "grid"):
                    eligible = [r for r in members if getattr(r, field) is not None]
                    if getattr(result, field) is not None and len(eligible) == 2:
                        other = next(r for r in eligible if r is not result)
                        gap = getattr(other, field) - getattr(result, field)
                        if field == "grid":
                            marked = replace(marked, grid_gap=gap)
                        else:
                            marked = replace(marked, finish_gap=gap, partner_points=other.points)
                self.drivers[driver].append(marked)
                self.visits[driver, track].append(marked)


def identity(row):
    return int(row["season"]), int(row["round"]), row["driver_id"]


def replay(rows):
    """Release a whole race to history only after scoring every entrant."""
    history = History()
    predictions = {}
    last_date = ""
    for _, group in groupby(sorted(rows, key=identity), lambda r: identity(r)[:2]):
        race = list(group)
        if len({(r["race_date"], r["circuit_id"]) for r in race}) != 1 or race[0]["race_date"] <= last_date:
            raise ValueError("Inconsistent race chronology")
        last_date = race[0]["race_date"]
        for row in race:
            key = identity(row)
            if key in predictions:
                raise ValueError(f"Duplicate driver-race identity {key}")
            predictions[key] = history.predict(Entry(row["driver_id"], row["constructor_id"], row["circuit_id"]))
        history.record(race)
    return predictions
