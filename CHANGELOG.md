# PodiumPredict changelog

## V0.7.4 · Offline calibration and benchmarking

- Compare historical models with a retrospective starting-grid diagnostic on matched fields. Grid publication times remain unverified.
- Replay chronological calibration, constrain marginal probabilities on eligible complete fields and report paired race and block intervals. See [results and reproduction](docs/CALIBRATION.md).
- Document [qualifying and timestamp requirements](docs/QUALIFYING_READINESS.md). The website remains a preview and 2026 predictive evaluation stays locked.

## V0.7.3 · Retrospective offline model evaluation

- Compare L2 Logistic Regression, Random Forest and CPU XGBoost on the same expanding race windows. Select settings on 2023–24 and freeze them before the 2025 replay. The 2026 evaluation remains locked.
- Historical entrant lists and publication times are incomplete. The replay cannot establish availability one hour before each scheduled start.
- Reconcile two pre-cutoff withdrawals in a separately versioned feature history. Preserve the historical archive and V0.7.1 artifacts.
- Add training-only preprocessing, seed checks, per-GP ledgers, paired intervals, fold diagnostics and an offline review gallery. See [methodology, results and limitations](docs/ML_MODEL_DEVELOPMENT.md).
- Keep all predictions, derived datasets and experiment outputs local. The website and its What-if preview remain unchanged.

## V0.7.2 · Chronological benchmarks

Added [equal-field, driver, constructor and recent-form references](docs/BASELINE_EVALUATION.md), tie-aware podium selection, whole-race bootstrap comparisons and separate development and validation runs.

## V0.7.1 · Retrospective dataset

Added a [versioned podium dataset builder and verifier](docs/ML_DATASET.md) with eligibility decisions, chronological partitions, a 68-feature allowlist and checksummed local artifacts.

## V0.6.10 · 1 January 2027

V0.6.10 brought the 2022–2026 Grand Prix archive, the standings snapshot and pre-race analysis into a read-only web interface. The C++ terminal, Python builders and offline correlation explorer remained available. The What-if page was a control preview without a probability service.

### Ten phases

| Phase | Delivered work |
| --- | --- |
| 1 | Reviewed the existing interface, information architecture and desktop and mobile layouts. |
| 2 | Reworked the dashboard, navigation, direct race links, editorial photography and season overview. |
| 3 | Added championship gaps, ordering, race classification and performance calculations with regression tests. |
| 4 | Built the driver directory, profiles, biographies, season results and pre-race form. |
| 5 | Built constructor profiles, race-by-race line-ups, team trends and season-specific car history. |
| 6 | Connected circuit profiles, layouts, calendars and historical race results across five seasons. |
| 7 | Added The Paddock, attributed briefs, headline validation, related stories and a gated refresh workflow. |
| 8 | Added head-to-head comparison, shared races, trends, circuit history and shareable pre-race cutoffs. |
| 9 | Added field analytics, season comparisons, missing-value coverage and data status. |
| 10 | Split page and chart code, projected the feature table at build time, hardened hash routes, imports and recovery, reconciled sources and completed release checks. |

### Changes since Phase 9

- The default site reads the packaged news snapshot. Remote feed checks require an explicit build URL. No scheduled publication was enabled.
- The browser loads only 16 of the 68 measurements and eight identity fields for views that use pre-race data. Integration checks cover all 68. Duplicate identities, mismatched joins, truncated rows, duplicate CSV headers and unclosed quotes fail explicitly.
- Dashboard and placeholder driver lists use the championship roster. The terminal retains its separate catalogue. Race reports annotate three grid conflicts without changing source data. Calendar dates display in UTC.
- The application and lockfile identify version 0.6.10. Vite 6.4.6 replaces 5.4.21 following a [development server advisory](https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7). A website job joins the existing Python and C++ CI checks.

### Data limits and maintenance

The 115 GP results cover 2,344 recorded entries. Australia 2024 and Spain 2025 each have 19. Historical GP points exclude sprint and championship adjustments. The official tables and season profile results stop at Qatar 2026, round 22. The archive includes Abu Dhabi, round 23. Some biographies and career totals cover the finale. The editorial material is unsuitable as a historical feature source.

Keep the [grid evidence and classification rules](frontend/RACE_ARCHIVE.md) with the data. Missing values are meaningful. A successful replay cannot establish historical data availability without publication, correction and entry-list records. See [refresh instructions](docs/OPERATIONS.md#refresh-data), the [terminal map](frontend/TERMINAL_MIGRATION.md) and the [original V0.7 proposal](docs/V0.7_ROADMAP.md).

### Public deployment review

**Hold public deployment.** The local production build is suitable for review. The following items need an owner decision or recorded evidence before distribution.

1. **Repository and data.** There is no root software licence. Decide what reuse of original code to permit. Keep data terms separate. [Jolpica terms](https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md) identify [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) for data. Retain attribution, indicate transformations, review share-alike obligations on redistributed adaptations and obtain permission for commercial use.
2. **Marks and illustration.** [Comparison metadata](frontend/src/data/comparisonAssets.json) identifies copyrighted AlphaTauri and Racing Bulls logos. Obtain rights or replace them and remove the binaries from the public build. Hiding the UI alone still ships the files. Check all team marks, likenesses, the provenance of the optional intro concept PNG and any sponsor branding. A file's copyright label does not settle trademark use. Review [Formula 1 guidelines](https://www.formula1.com/en/information/guidelines.4EOKE9RRqevL4niTK9kWyt), the independent-project disclaimer and permitted headline reuse.
3. **Attribution.** Reconcile authors, source URLs, licence versions and changes for photos, maps, crops and conversions. Check the [profile](frontend/src/data/profileAssets.json), [car](frontend/src/data/carAssets.json), [competition](frontend/src/data/competitionCredits.json), [venue](frontend/src/data/venues.json), [circuit](frontend/src/data/circuitProfiles.ts) and [footer](frontend/src/layouts/SiteFooter.tsx) credits against original files. Preserve per-file [share-alike conditions](https://creativecommons.org/licenses/by-sa/4.0/), Twemoji attribution, [font notices](frontend/public/fonts) and the [geometry licence](frontend/public/licenses/circuit-geometry.txt). Compile notices for redistributed dependencies. Presence of a credit is only a mechanical check.
4. **Hosting.** Serve only the built `frontend/dist` from an origin root. Verify HTTPS, security headers, compression, cache invalidation, MIME types and a rollback build in staging. Retain old hashed chunks during deployments. Test on Safari, Firefox, real phones, assistive technology and slow connections. Check external article and licence links. Keep [remote news delivery](frontend/PADDOCK.md) off pending separate approval and an end-to-end delivery test.

### Remaining technical debt

- Upgrade deprecated Recharts 2 in a separately tested change. Preserve chart keyboard access, data tables and missing-value behavior. Measure field performance on a real host before deciding on more image variants or splitting the historical archive.
- Move repeatable browser checks into a portable test harness. Review route titles, focus order and contrast with assistive technology. Keep dependency checks and the new website job green on Linux.
- Version input snapshots, entrants and correction times before prospective predictions. Automate validation of manually maintained roster, car and biography metadata as the season changes.
