"""Strictly chronological, whole-field benchmarks for the V0.7.1 proxy roster."""

import csv
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from statistics import mean

import ml_dataset as ml
import verify_ml_dataset as verifier

MANIFEST = "701bb403335a5d5905f2f205ab4fe40882c5ce16b9f4dc36cfba5025b118243b"
STRENGTHS = (5, 20, 60)
FAMILIES = ("driver", "constructor")
UNCERTAIN = {"dns_boundary_uncertain", "dns_timing_unknown", "dns_grid_report"}
# The source form window includes two excluded withdrawals. Only these two
# eligible-window means differ in 2022–25. Preserve the archived values too.
FORM_EXCEPTIONS = {("2023", "17", "stroll"), ("2023", "18", "stroll")}


@dataclass(frozen=True)
class Entrant:
    driver: str
    team: str
    archived_form: float | None


@dataclass(frozen=True)
class Race:
    season: int
    number: int
    day: str
    name: str
    partition: str
    roster: tuple[Entrant, ...]
    outcomes: dict  # driver -> (podium, points), withheld from forecast()
    uncertain: frozenset = frozenset()
    short: bool = False

    @property
    def key(self):
        return f"{self.season}-{self.number:02}"


def load_races(validation=False, directory=ml.OUTPUT):
    # Full integrity checks are the only operation involving the locked partition.
    manifest = verifier.verify(directory)
    tables, _, raw = verifier.read_tables(directory)
    if ml.common.digest(raw) != MANIFEST or raw != ml.json_bytes(manifest):
        raise ValueError("Unapproved V0.7.1 dataset")
    totals = manifest["eligible"]
    expected = dict(events=115, rows=2342, positive=345, negative=1997, missing=9314)
    if (any(totals["total"][k] != n for k, n in expected.items())
            or len(manifest["predictors"]) != 68
            or [totals["by_partition"][s]["rows"] for s in
                ("train", "validation", "locked_evaluation")] != [1357, 479, 506]):
        raise ValueError("Dataset contract changed")
    events = [e for e in tables["events.csv"] if e["partition"] == "train"
              or (validation and e["partition"] == "validation")]
    allowed = {(e["season"], e["round"]) for e in events}
    if any(int(year) > (2025 if validation else 2024) for year, _ in allowed):
        raise ValueError("Locked partition in evaluation")
    folds = list(ml.walk_forward(events))
    order = [(e["season"], e["round"]) for e in events]
    if folds != [(tuple(order[:i]), order[i]) for i in range(22, 68)]:
        raise ValueError("Unexpected development boundaries")

    def relevant(rows):
        return {tuple(r[c] for c in ml.KEY): r for r in rows if (r["season"], r["round"]) in allowed}

    features = relevant(tables["features.csv"])
    targets = relevant(tables["targets.csv"])
    quality = relevant(tables["quality.csv"])
    # Points are only used after scoring to maintain the eligible form window.
    with (ml.DATA / ml.inputs.SOURCE).open(encoding="utf-8", newline="") as stream:
        results = relevant(csv.DictReader(stream))
    rosters = defaultdict(list)
    outcomes = defaultdict(dict)
    uncertain = defaultdict(set)
    for key, row in relevant(tables["context.csv"]).items():
        event, driver = key[:2], key[2]
        form = features[key]["avg_points_last_5"]
        rosters[event].append(Entrant(driver, row["constructor_id"], float(form) if form else None))
        outcomes[event][driver] = int(targets[key]["podium"]), float(results[key]["points"])
        if quality[key]["evidence"] in UNCERTAIN:
            uncertain[event].add(driver)
    races = []
    for key, e in zip(order, events, strict=True):
        if len(rosters[key]) != int(e["included"]):
            raise ValueError(f"Roster mismatch at {key}")
        races.append(Race(int(key[0]), int(key[1]), e["race_date"], e["race_name"], e["partition"],
                          tuple(rosters[key]), outcomes[key], frozenset(uncertain[key]),
                          e["coverage"].startswith("19_")))
    validate_calendar(races, validation)
    return races, manifest


def validate_calendar(races, validation):
    expected = [(s, n) for s, count in [(2022, 22), (2023, 22), (2024, 24), (2025, 24)]
                if s < 2025 or validation for n in range(1, count + 1)]
    if [(r.season, r.number) for r in races] != expected:
        raise ValueError("Missing, unordered or locked GP")
    previous = ""
    for race in races:
        if (race.day <= previous or not race.day.startswith(str(race.season))
                or race.partition != ("validation" if race.season == 2025 else "train")):
            raise ValueError(f"Partition or chronology error at {race.key}")
        previous = race.day


@dataclass
class History:
    entries: int = 0
    podiums: int = 0
    starts: Counter = field(default_factory=Counter)
    hits: Counter = field(default_factory=Counter)
    points: dict = field(default_factory=lambda: defaultdict(list))
    previous_team: dict = field(default_factory=dict)
    through: str = ""

    def resolve(self, race):
        ids = {e.driver for e in race.roster}
        if (race.season >= 2026 or race.key <= self.through or len(ids) != len(race.roster)
                or ids != race.outcomes.keys() or len(ids) < 3
                or any(y not in (0, 1) or not math.isfinite(p) for y, p in race.outcomes.values())
                or sum(y for y, _ in race.outcomes.values()) != 3):
            raise ValueError(f"Incomplete, duplicate or invalid race {race.key}")
        for e in race.roster:
            y, points = race.outcomes[e.driver]
            self.entries += 1
            self.podiums += y
            self.points[e.driver].append(points)
            self.previous_team[e.driver] = e.team
            for key in (("driver", e.driver), ("constructor", e.team)):
                self.starts[key] += 1
                self.hits[key] += y
        self.through = race.key


def rate(hits, count, prior, k):
    if k <= 0 or not 0 <= hits <= count or not 0 <= prior <= 1:
        raise ValueError("Invalid smoothing inputs")
    return (hits + k * prior) / (count + k) if count else prior


def forecast(history, roster, settings):
    """No targets or event metadata are accepted here. All teammates see the same prefix."""
    if not history.entries or len(roster) < 3 or len({e.driver for e in roster}) != len(roster):
        raise ValueError("Require prior history and a unique, complete field")
    prior = history.podiums / history.entries
    rows = []
    for e in roster:
        points = history.points.get(e.driver, [])
        form = mean(points[-5:]) if points else None
        row = dict(driver=e.driver, constructor=e.team, prior=prior, field=len(roster),
                   previous_team=history.previous_team.get(e.driver, ""),
                   transfer=e.driver in history.previous_team and history.previous_team[e.driver] != e.team,
                   archived_form=e.archived_form, form=form, equal=3 / len(roster))
        for family, identity in (("driver", e.driver), ("constructor", e.team)):
            key = (family, identity)
            n, h = history.starts[key], history.hits[key]
            row[family + "_entries"] = n
            row[family + "_podiums"] = h
            for k in settings[family]:
                row[f"{family}_{k}"] = rate(h, n, prior, k)
        rows.append(row)
    return rows


def model_names(settings):
    return ["equal", *(f"{f}_{k}" for f in FAMILIES for k in settings[f]), "form"]


def validate_predictions(roster, rows, settings):
    if len(rows) != len(roster) or Counter(r["driver"] for r in rows) != Counter(e.driver for e in roster):
        raise ValueError("Missing, duplicate or unexpected prediction")
    for row in rows:
        for model in model_names(settings):
            value = row[model]
            if model == "form" and value is None:
                continue
            if not math.isfinite(value) or (model != "form" and not 0 <= value <= 1):
                raise ValueError(f"Invalid {model} value")


def replay(races, settings, validation=False, check_form=True):
    """Return immutable-by-construction forecast snapshots and explicit training prefixes."""
    validate_calendar(races, validation)
    history = History()
    prefix, folds, saved = [], [], {}
    for race in races:
        if (race.season == 2025) == validation and race.season > 2022:
            rows = forecast(history, race.roster, settings)
            validate_predictions(race.roster, rows, settings)
            for row in rows:
                key = (str(race.season), str(race.number), row["driver"])
                if (check_form and (row["form"] != row["archived_form"]) != (key in FORM_EXCEPTIONS)):
                    raise ValueError(f"Unexplained form mismatch at {key}")
            saved[race.key] = tuple(dict(event=race.key, **row) for row in rows)
            folds.append(dict(test=race.key, date=race.day, name=race.name, train=prefix.copy(),
                              entries=history.entries, positives=history.podiums, field=len(rows)))
        history.resolve(race)
        prefix.append(race.key)
    return saved, folds
