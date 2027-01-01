# Circuits and race archive

## What a link represents

- `#/results/6` preserves the current-season route. `#/results/2022/6` always points to the 2022 event.
- `#/calendar/2024` opens one season. Dates follow the source in UTC. For example, Las Vegas on 22 November 2026 UTC is a Saturday night race on 21 November locally.
- `#/circuits/17/2022` opens the 2022 Singapore race and course. Append `/history` to focus its podium history. The all-season comparison always includes every recorded visit.

The 115 recorded races comprise 22 each in 2022 and 2023, 24 each in 2024 and 2025, and 23 in 2026. There are 2,344 driver results. Australia 2024 and Spain 2025 each contain 19 records. Missing entries are never reconstructed. Current championship standings and season profile totals stop after Qatar, round 22. The race archive includes Abu Dhabi, round 23. Grand Prix points exclude sprint scores and cannot reconstruct official standings.

The results and circuit features join on season, round and stable driver ID. The integration checks the event date, name, circuit, driver and constructor before attaching pre-race values. Historical numbers stay on the result row. Current profile links use the matching entity ID even if the driver's number changed. Historical entrants without a matching profile remain plain text. The event, season, circuit, driver and constructor associations are available from `raceSubjects`.

## Calendar and classification checks

The 2026 calendar and archive agree on round, race name, date and circuit ID. The first 22 winners, their teams and lap counts agree with the completed-race list. The following distinctions matter.

- [Formula 1 confirmed Sepang as host of the 2026 Bahrain Grand Prix in Malaysia](https://www.formula1.com/en/latest/article/formula-1-and-fia-confirm-malaysia-will-join-2026-calendar-as-host-venue-for-bahrain-grand-prix.6lL7vjFEM2VVynRHvg1TCf). Sakhir hosts the earlier Bahrain races. The Malaysian race was scheduled for 56 laps and the winner recorded 55.
- The 2026 Barcelona and Spanish Grands Prix use different circuits. Earlier Spanish rounds at Barcelona belong to Catalunya history. Country abbreviations and spelling differences are display aliases only.
- Where the source calendar has a date but no result, only a future date is labelled scheduled. Past entries without results are labelled unavailable.
- Three 2026 grid slots differ between the archive and the profile snapshots. Each archive value is outside the recorded field of 22. The results page reports the discrepancy and omits the invalid slot from gains. No historical grid is filled from another dataset.

| Race | Driver | Archive grid | Season profile grid | Recorded finish |
| --- | --- | ---: | ---: | ---: |
| [R6 Monaco](../data/race_results/round_06_results.csv) | Gabriel Bortoleto | 23 | 16 | 11 |
| [R9 Britain](../data/race_results/round_09_results.csv) | Fernando Alonso | 23 | 21 | 18 |
| [R21 Las Vegas](../data/race_results/round_21_results.csv) | Liam Lawson | 23 | 7 | 14 |

Matching round and car number across the 484 shared entries finds exactly these three grid differences. The season files entered Git on 1 December 2026 (`fd1ca2f`). The [2026 archive](../data/historical/seasons/2026/driver_race_results.csv) entered Git on 27 December (`6457360`) and agrees with the combined archive. Each earlier slot is vacant in the later results.

Both the [season fetcher](../scripts/fetch_race_results.py) and the [historical builder](../scripts/build_historical_dataset.py) read Jolpica’s grid field directly. The snapshots already differ before the website reads them.

Formula 1's race-day accounts confirm pit-lane starts in all three cases. [Bortoleto at Monaco](https://www.formula1.com/en/latest/article/antonelli-secures-brilliant-victory-in-chaotic-monaco-grand-prix-amid-multiple-shock-retirements.27e644586K83z0NZd6efsz) could not take up P16. [Alonso at Silverstone](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-great-britain-2026.5jSmNfGQuYUf6SCtU5iJnR) had a systems issue on the way to the grid. [Lawson at Las Vegas](https://www.formula1.com/en/latest/article/2026-las-vegas-grand-prix-race-report-and-highlights-verstappen-wins-exhilarating-las-vegas-grand-prix-from-norris-and-piastri.2eeBWqekZdir9mdDVK9YVX) had a fuel leak before the start.

These reports establish what happened to each car. Jolpica’s revision times and the reason it recorded 23 remain unverified. Do not generalize 23 or zero to a pit-lane indicator, infer a penalty, overwrite either value or feed race-day reports into pre-race features. There are no qualifying classifications in this archive.

Lance Stroll in Australia and Alex Albon in Barcelona in 2026 have a lapped status alongside a nonnumeric classification. The display retains the source order and lapped status. Both are ineligible for position changes.

## Reading the numbers

The pre-race panel reads the circuit columns from the combined feature table. Regression tests compare them against the independent circuit feature file. Its observation count excludes the selected event. A separate all-season summary describes recorded outcomes through 2026. The mean result uses all recorded positions, including retirement order, consistent with the original circuit calculations. The best finish uses finished or lapped rows. A constructor's points are summed per race and its driver positions averaged per race before averaging across appearances.

Net places are grid minus finish for a numeric finished or lapped classification with a grid slot between one and the recorded field size. Zero does not identify a pit-lane start. The retirement denominator excludes withdrawals and non-starters. Disqualifications count as starts but do not count as retirements. Gaps to the winner use only same-lap finishers with parseable relative times. No intermediate race positions are inferred.

## Maps and technical data

The local outlines project [Tomislav Bacinger’s circuit geometry](https://github.com/bacinger/f1-circuits) using longitude scaled by the cosine of the mid-latitude, then a uniform scale for both axes. The SVG view box adds padding around the full line. Coordinates are schematic and unsuitable for timing or distance measurement. The MIT licence is included in `public/licenses/circuit-geometry.txt`.

| Configuration | Geometry revision |
| --- | --- |
| Main outlines | [d867d33](https://github.com/bacinger/f1-circuits/tree/d867d33bac040cb10f22f23d64f022e297bead8e) |
| Barcelona with the final chicane | [1edb4ed](https://github.com/bacinger/f1-circuits/tree/1edb4edfea5a18fc060ff9d226d5d0b84eea738a) |
| Singapore before the waterfront change | [c92ffc1](https://github.com/bacinger/f1-circuits/tree/c92ffc17725bd1439334db8159ba547b83d681b9) |

The original annotated diagrams remain available in the corner guide. Use the markings in the source illustration for turns, start/finish and any shown sectors. Diagrams may differ in orientation. The diagrams do not establish every year's timing lines, minor resurfacing changes or technical zones. Season selection switches the major 2022 layout variants in Barcelona and Singapore. Other years share a representative outline.

The specification panel refers to the latest race guide listed for the circuit. [Formula 1’s Austria guide](https://www.formula1.com/en/racing/2026/austria) gives 4.326 km and 307.026 km, while the local circuit catalogue has 4.318 km and 306.452 km. The official guides also differ from the stored race distances for Spa, Zandvoort, Baku, Sepang and Yas Marina. The original catalogue remains unchanged. Photos illustrate the circuit or host location and can predate the displayed event. See the page credits and `src/data/venues.json` for individual sources and licences.

Run `node --test frontend/tests/archive.test.mjs` from the project root to check all archived events, profile associations, performance calculations and layouts.
