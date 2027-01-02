# From historical form to a timestamped forecast

## Evidence available today

The [dataset policy](ML_DATASET.md) defines scheduled start less 60 minutes. The [cutoff helper](../scripts/podium/ml_dataset.py) rejects naive datetimes, converts aware times to UTC, subtracts 60 minutes and passes through missing values. Only tests call it. The builder writes empty `scheduled_start_utc` and `cutoff_utc` for every event. All 115 event records have dates and no usable issue clock. The archive export date only dates a snapshot.

Historical form uses prior GP records and a proxy entrant list. Even past results may reflect later corrections. A **post-qualifying** forecast needs the latest available GP qualifying classification at an explicit issue time. It can precede penalties and grid publication. A **verified T−60** forecast needs evidence that the entire feature set, schedule and roster were knowable at the issue boundary for that schedule version. A final grid can differ from qualifying, the published grid and the order at the start. The [recorded grid diagnostic](CALIBRATION.md) cannot establish any of those timestamps.

The archive contains no qualifying session classification, timestamped grid publications, sanction ledger or schedule revision chain. [Archived discrepancies](../frontend/RACE_ARCHIVE.md) show the risk of a grid changing across extracts. Race-day narratives do not date the source correction. Preserve both originals. No duplicate or zero convention can resolve whether a driver started from the pit lane, took a penalty, withdrew or changed cars.

## Proposed V0.7.5 contract

Make an append-only versioned observation store. Use UTC instants with offsets on input and normalized UTC on disk. Store missing values as null with a reason, never as midnight or zero. Keep the following relations separate from features and labels.

| Relation and key | Payload and validation |
| --- | --- |
| Source revision · source ID, document ID, revision ID | Source URL, issuer, license, document digest, predecessor, observed event time, effective time, publication time, first successful capture time, ingestion time and evidence for timestamp precision. Preserve withdrawn revisions and corrections. Unknown publication excludes verified use. |
| Schedule · stable GP ID, schedule revision | Season, round, session type, local venue zone, scheduled start UTC and announcement revision. Keep actual start and delays in adjudication only. Store chosen schedule ID, issue ID, cutoff UTC and actual forecast creation time. |
| Entry · GP ID, car entry ID, revision | Driver ID, constructor ID, car number, entry state, confirmation, withdrawal or substitution effective time, prior driver and source revision. Require one active driver per entry and no duplicated driver. Record conflicting states and coverage separately. |
| Qualifying · GP qualifying session ID, segment, driver ID, revision | Session status, classification position, timed lap in integer milliseconds, deleted-lap flag, no-time reason, penalty basis and classification status. Separate GP qualifying from sprint sessions. Missing times and valid positions may coexist. |
| Pole comparison · session, segment, driver, reference revision | Store the pole reference driver and valid reference time, units and derivation. Gap in ms equals driver time minus pole time on a comparable session basis. A Q1-only time cannot be compared as if set in Q3. Leave gap missing when no comparable time exists. Keep the pole driver distinct from the eventual P1 starter. |
| Grid · GP ID, grid kind, document revision, entry | Provisional and published grids stay distinct. Position is nullable positive integer. Store explicit pit-lane designation, vacant slots, authorization to start, effective status and superseding publication. Flag duplicates, unexplained gaps and positions exceeding nominal slots. |
| Decision · GP ID, decision ID, revision | Driver or car, penalty type, slot count if applicable, applicability to GP or sprint, issue and effective times, appeal, reversal and evidence. Apply only known decisions. Prefer the authoritative published grid and avoid double counting penalties already incorporated. |
| Forecast input · issue ID, entry | Record all selected revision IDs, eligibility reason, missingness flags, availability tier, model and preprocessing version, feature digest, prior result resolution watermark and probability. Store labels and later adjudication in a different relation. |

### As-of replay and failure policy

1. Find the schedule announced and captured when scheduling the issue. Freeze the cutoff at scheduled start minus 60 minutes. A race-day delay cannot shift it. An earlier announced change may create a fresh schedule version. Keep an already issued forecast immutable and label any approved reissue separately. A revised boundary already in the past is a missed issue.
2. Require the relevant fact to have occurred or been issued and published by cutoff. For operational replay also require capture and availability to the pipeline by then. The future race itself need not have occurred. Record schedule announcements separately from scheduled times. An authenticated archive retrieved later may support a documented public-availability study only. Reject ambiguous time zones, timestamps spanning the boundary, contradictory clocks or unverified revisions.
3. Select the latest eligible revision per key and resolve supersessions as of that instant. An outcome correction arriving tomorrow may update labels and future history, never yesterday’s features. Train only on earlier resolved labels. Persist a watermark for unresolved GPs.
4. Resolve replacements using the incoming driver's own history and the current constructor. Freeze the outgoing entry if a switch happens after issue. Follow [target adjudication](ML_DATASET.md#target-adjudication) for DNS, missing labels and uncovered podiums. Reconcile against original entry notices, including late withdrawals. A short or ambiguous roster blocks the field constraint and verified complete-field claims.
5. If qualifying is cancelled, postponed, incomplete, or lacks a comparable time, record the reason. Use only the validated fallback tier, such as historical form with an available roster. If the grid is unpublished, do not reconstruct it from later results. Abstain if schedule or entrant coverage is missing. Report abstentions and paired coverage before comparing tiers.

## Proposed delivery sequence

1. Review redistribution and access terms, source precision and correction logs with a human reviewer. Approve sources and define stable identities before collecting data. Start with offline fixtures for reissues, penalties, absent sessions and substitutions.
2. Implement revision ingestion and deterministic as-of joins in a separate snapshot version. Test boundary equality, timezone conversion, conflicting entries, a later grid correction, delayed starts, sprint separation and an unseen constructor. Mutating any later revision must leave earlier inputs byte-identical.
3. Audit missingness by season and source. Publish a local coverage matrix, exception log and two independent replays. Review evidence for each unresolved field and require an approved allowlist change before using new predictors.
4. Preregister comparisons of historical form, qualifying alone, grid alone and incremental combined features on common eligible races. Include cold-start, calibration and abstention checks. Keep a genuinely prospective shadow period for confirmation. Any decision on the locked evaluation requires separate governance.

This is a design proposal. No collection, new integration or evaluation access is enabled.
