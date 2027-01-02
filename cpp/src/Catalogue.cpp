#include "Catalogue.h"
#include "Csv.h"
#include "Validation.h"

bool loadDriversFromCsv(std::vector<Driver>& drivers,
                        const std::string& filename,
                        std::ostream& out,
                        std::ostream& err) {
    static const std::vector<std::string> expectedDriverColumns = {
        "number", "name", "team", "nationality",
        "season_points", "season_wins", "season_podiums", "world_championships"
    };

    drivers.clear();

    std::ifstream inputFile;
    int lineNumber = 0;
    CsvHeaderStatus status = openCsvAndValidateHeader(
        inputFile, filename, expectedDriverColumns, "drivers", lineNumber, out, err);

    if (status == CsvHeaderStatus::OpenFailed || status == CsvHeaderStatus::InvalidHeader) {
        return false;
    }
    if (status == CsvHeaderStatus::EmptyFile) {
        return true;
    }

    std::string line;
    while (std::getline(inputFile, line)) {
        ++lineNumber;
        if (trim(line).empty()) {
            continue;
        }

        std::vector<std::string> fields = splitCsvRow(line);
        if (fields.size() != expectedDriverColumns.size()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": expected 8 columns, found " << fields.size() << ".\n";
            continue;
        }

        const std::string& name = fields[1];
        const std::string& team = fields[2];
        const std::string& nationality = fields[3];

        if (name.empty() || team.empty() || nationality.empty()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": driver name, team, and nationality must not be empty.\n";
            continue;
        }

        int number = 0;
        int seasonPoints = 0;
        int seasonWins = 0;
        int seasonPodiums = 0;
        int worldChampionships = 0;

        if (!parseNonNegativeInt(fields[0], number) ||
            !parseNonNegativeInt(fields[4], seasonPoints) ||
            !parseNonNegativeInt(fields[5], seasonWins) ||
            !parseNonNegativeInt(fields[6], seasonPodiums) ||
            !parseNonNegativeInt(fields[7], worldChampionships)) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": invalid numeric value.\n";
            continue;
        }

        drivers.emplace_back(number, name, team, nationality,
                             seasonPoints, seasonWins, seasonPodiums, worldChampionships);
    }

    out << "Loaded " << drivers.size() << " drivers from " << filename << ".\n";
    return true;
}

bool loadCircuitsFromCsv(std::vector<Circuit>& circuits,
                         const std::string& filename,
                         std::ostream& out,
                         std::ostream& err) {
    static const std::vector<std::string> expectedCircuitColumns = {
        "circuit_id", "circuit_name", "location", "country",
        "track_length_km", "number_of_laps", "race_distance_km", "first_grand_prix"
    };

    circuits.clear();

    std::ifstream inputFile;
    int lineNumber = 0;
    CsvHeaderStatus status = openCsvAndValidateHeader(
        inputFile, filename, expectedCircuitColumns, "circuits", lineNumber, out, err);

    if (status == CsvHeaderStatus::OpenFailed || status == CsvHeaderStatus::InvalidHeader) {
        return false;
    }
    if (status == CsvHeaderStatus::EmptyFile) {
        return true;
    }

    std::string line;
    while (std::getline(inputFile, line)) {
        ++lineNumber;
        if (trim(line).empty()) {
            continue;
        }

        std::vector<std::string> fields = splitCsvRow(line);
        if (fields.size() != expectedCircuitColumns.size()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": expected 8 columns, found " << fields.size() << ".\n";
            continue;
        }

        const std::string& circuitName = fields[1];
        const std::string& location = fields[2];
        const std::string& country = fields[3];

        if (circuitName.empty() || location.empty() || country.empty()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": circuit name, location, and country must not be empty.\n";
            continue;
        }

        int circuitId = 0;
        double trackLengthKm = 0.0;
        int numberOfLaps = 0;
        double raceDistanceKm = 0.0;
        int firstGrandPrix = 0;

        if (!parsePositiveInt(fields[0], circuitId) ||
            !parsePositiveDouble(fields[4], trackLengthKm) ||
            !parsePositiveInt(fields[5], numberOfLaps) ||
            !parsePositiveDouble(fields[6], raceDistanceKm) ||
            !parsePositiveInt(fields[7], firstGrandPrix)) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": invalid numeric value.\n";
            continue;
        }

        circuits.emplace_back(circuitId, circuitName, location, country,
                              trackLengthKm, numberOfLaps, raceDistanceKm, firstGrandPrix);
    }

    out << "Loaded " << circuits.size() << " circuits from " << filename << ".\n";
    return true;
}
