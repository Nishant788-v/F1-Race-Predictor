"""Reviewed V0.7.1 archive and roster. Changes require a new, separately reviewed snapshot."""

VERSION = "0.7.1"
MANIFEST = "701bb403335a5d5905f2f205ab4fe40882c5ce16b9f4dc36cfba5025b118243b"
MODE = "retrospective_proxy"
CUTOFF_MINUTES = 60
SPLITS = {"2022": "train", "2023": "train", "2024": "train", "2025": "validation",
          "2026": "locked_evaluation"}
# GPs, recorded rows, podiums, negatives, missing cells before eligibility filters.
REFERENCE = {
    "2022": (22, 440, 66, 374, 5412), "2023": (22, 440, 66, 374, 1003),
    "2024": (24, 479, 72, 407, 908), "2025": (24, 479, 72, 407, 846),
    "2026": (23, 506, 69, 437, 1163),
}
PINS = {
    "historical/driver_race_results.csv": "e77ed76aa8de81102094f5db7ab345054a423643537e4d36e88a24a76ccd2554",
    "features/combined_features.csv": "2fd7c44934744e41b01e1e8d58983857ff464b143f9e8f93200f2d209438c178",
    "features/combined_metadata.json": "bd900c558962fe1f2f02d8ecbdedaf45a8a6104caaa290fa394613d9f9d0d804",
    "analysis/leakage_audit_summary.json": "5850067deb79043ab9d6461a4c2cc73ec650ba96736edfc83129434a63d8f9e1",
}
# Reviewed event-specific evidence in docs/ML_DATASET.md. No imputed clock times.
COVERAGE = {("2024", "3"): "19_williams_one_car", ("2025", "9"): "19_aston_martin_one_car"}
EVIDENCE = {
    ("2022", "2", "mick_schumacher"): "withdrawn_by_cutoff",
    ("2023", "14", "tsunoda"): "dns_after_cutoff",
    ("2023", "15", "stroll"): "withdrawn_by_cutoff",
    ("2023", "17", "sainz"): "dns_after_cutoff",
    ("2023", "20", "leclerc"): "dns_after_cutoff",
    ("2024", "2", "bearman"): "replacement_by_cutoff",
    ("2024", "12", "gasly"): "dns_after_cutoff",
    ("2024", "21", "stroll"): "dns_after_cutoff",
    ("2024", "21", "albon"): "dns_boundary_uncertain",
    ("2025", "11", "sainz"): "dns_after_cutoff",
    ("2025", "12", "colapinto"): "dns_after_cutoff",
    ("2025", "16", "hulkenberg"): "dns_after_cutoff",
    ("2026", "1", "hulkenberg"): "dns_grid_report",
    ("2026", "1", "piastri"): "dns_grid_report",
    ("2026", "2", "piastri"): "dns_grid_report",
    ("2026", "5", "arvid_lindblad"): "dns_grid_report",
    ("2026", "20", "bottas"): "dns_grid_report",
    ("2026", "21", "albon"): "dns_grid_report",
}
LAPPED_R = {("2026", "1", "stroll"), ("2026", "7", "albon")}
# The source form window includes two excluded withdrawals. Only these two
# eligible-window means differ in 2022–25. Preserve the archived values too.
FORM_EXCEPTIONS = {("2023", "17", "stroll"), ("2023", "18", "stroll")}

FIELD_SIZE = {"2022": 20, "2023": 20, "2024": 20, "2025": 20, "2026": 22}
ARCHIVE = dict(total_records=2344, races=115, unique_drivers=34, unique_constructors=14,
               unique_circuits=27, feature_count=68, cells_checked=159392, missing_cells=9332)
ELIGIBLE = dict(events=115, rows=2342, positive=345, negative=1997, missing=9314)
PARTITION_ROWS = {"train": 1357, "validation": 479, "locked_evaluation": 506}
INITIAL = "2022"
EXCLUDED = {key for key, decision in EVIDENCE.items() if decision == "withdrawn_by_cutoff"}


def calendar(partition):
    """Return the reviewed sequence of whole events, independent of input row order."""
    return tuple((int(year), number) for year, split in SPLITS.items() if split == partition
                 for number in range(1, REFERENCE[year][0] + 1))


TRAIN = calendar("train")
VALIDATION = calendar("validation")
DEVELOPMENT = tuple(f"{year}-{number:02}" for year, number in TRAIN if str(year) != INITIAL)
