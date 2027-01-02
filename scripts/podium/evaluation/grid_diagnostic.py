"""Retrospective only. Current-event slots never enter the historical design matrix."""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from podium.evaluation.baseline_engine import rate, validate_calendar
from podium.features.inputs import SOURCE
from podium.snapshots.v074 import DEV_K, GRID_K


def inspect(slots):
    if not slots or any(type(x) is not int or x < 0 for x in slots):
        raise ValueError("Missing or invalid grid")
    counts = Counter(slots)
    return [dict(zero=x == 0, duplicate=counts[x] > 1, outside=x > len(slots))
            for x in slots]


def read_grid(races):
    allowed = {r.key for r in races}
    records = defaultdict(dict)
    with SOURCE.open(encoding="utf8", newline="") as file:
        for row in csv.DictReader(file):
            event = f"{row['season']}-{int(row['round']):02}"
            if event not in allowed:
                continue
            driver = row["driver_id"]
            if driver in records[event] or not row["grid"].isascii() or not row["grid"].isdigit():
                raise ValueError(f"Invalid grid observation at {event}")
            records[event][driver] = int(row["grid"])
    return records


@dataclass
class Slots:
    counts: Counter = field(default_factory=Counter)
    hits: Counter = field(default_factory=Counter)
    clean_counts: Counter = field(default_factory=Counter)
    clean_hits: Counter = field(default_factory=Counter)

    def forecast(self, slot, suspect, strengths):
        prior = self.hits.total() / self.counts.total()
        result = {f"grid_{k}": rate(self.hits[slot], self.counts[slot], prior, k)
                  for k in strengths}
        # The clean variant also removes questionable slots from slot-specific history.
        clean = prior if suspect else rate(self.clean_hits[slot], self.clean_counts[slot],
                                           prior, GRID_K)
        return dict(result, grid_clean=clean, direct=-slot if slot else None)

    def resolve(self, slot, suspect, y):
        self.counts[slot] += 1
        self.hits[slot] += y
        if not suspect:
            self.clean_counts[slot] += 1
            self.clean_hits[slot] += y


def replay(races, validation):
    validate_calendar(races, validation)
    records = read_grid(races)
    state, quality, saved = Slots(), [], {}
    for race in races:
        slots = records[race.key]
        flags = dict(zip(slots, inspect(list(slots.values())), strict=True))
        for driver, reasons in flags.items():
            if any(reasons.values()):
                quality.append(dict(event=race.key, driver=driver, slot=slots[driver],
                                    eligible=driver in race.outcomes, **reasons))
        eligible = {e.driver: (slots[e.driver], any(flags[e.driver].values()))
                    for e in race.roster}
        if len(eligible) != len(race.roster) or eligible.keys() != race.outcomes.keys():
            raise ValueError("Duplicate or incomplete grid coverage")
        if race.season > 2022 and (race.season == 2025) == validation:
            strengths = (GRID_K,) if validation else (GRID_K, *DEV_K)
            saved[race.key] = {
                driver: dict(slot=slot, suspect=suspect,
                             **state.forecast(slot, suspect, strengths))
                for driver, (slot, suspect) in eligible.items()
            }
        for driver, (slot, suspect) in eligible.items():
            state.resolve(slot, suspect, race.outcomes[driver][0])
    return saved, quality
