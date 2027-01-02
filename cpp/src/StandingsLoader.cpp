#include "StandingsLoader.h"
#include "Csv.h"
#include "Validation.h"
#include <cctype>
#include <iterator>

namespace {
std::string joinPath(const std::string& dir, const std::string& child) {
    if (dir.empty()) {
        return child;
    }
    char last = dir.back();
    if (last == '/' || last == '\\') {
        return dir + child;
    }
    return dir + "/" + child;
}

} // namespace

bool loadLiveDriverStandingsFromCsv(std::vector<LiveDriverStanding>& standings,
                                    const std::string& filename,
                                    std::ostream& out,
                                    std::ostream& err,
                                    bool quietIfMissing) {
    static const std::vector<std::string> expectedColumns = {
        "position", "number", "code", "driver_name", "team",
        "nationality", "points", "wins", "season", "round"
    };

    standings.clear();

    std::ifstream inputFile;
    int lineNumber = 0;
    CsvHeaderStatus status = openCsvAndValidateHeader(
        inputFile, filename, expectedColumns, "driver standings",
        lineNumber, out, err, quietIfMissing);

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
        if (fields.size() != expectedColumns.size()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": expected 10 columns, found " << fields.size() << ".\n";
            continue;
        }

        int position = 0;
        int number = 0;
        double points = 0.0;
        int wins = 0;
        int roundNum = 0;

        if (!parsePositiveInt(fields[0], position) ||
            !parseNonNegativeInt(fields[1], number) ||
            !parseNonNegativeDouble(fields[6], points) ||
            !parseNonNegativeInt(fields[7], wins) ||
            !parseNonNegativeInt(fields[9], roundNum)) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": invalid numeric value.\n";
            continue;
        }

        if (fields[3].empty() || fields[4].empty() || fields[5].empty() || fields[8].empty()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": missing required driver standings fields.\n";
            continue;
        }

        standings.push_back(LiveDriverStanding{
            position,
            number,
            fields[2],
            fields[3],
            fields[4],
            fields[5],
            points,
            wins,
            fields[8],
            fields[9]
        });
    }

    return true;
}

bool loadLiveConstructorStandingsFromCsv(std::vector<LiveConstructorStanding>& standings,
                                         const std::string& filename,
                                         std::ostream& out,
                                         std::ostream& err,
                                         bool quietIfMissing) {
    static const std::vector<std::string> expectedColumns = {
        "position", "constructor_id", "team", "nationality",
        "points", "wins", "season", "round"
    };

    standings.clear();

    std::ifstream inputFile;
    int lineNumber = 0;
    CsvHeaderStatus status = openCsvAndValidateHeader(
        inputFile, filename, expectedColumns, "constructor standings",
        lineNumber, out, err, quietIfMissing);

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
        if (fields.size() != expectedColumns.size()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": expected 8 columns, found " << fields.size() << ".\n";
            continue;
        }

        int position = 0;
        double points = 0.0;
        int wins = 0;
        int roundNum = 0;

        if (!parsePositiveInt(fields[0], position) ||
            !parseNonNegativeDouble(fields[4], points) ||
            !parseNonNegativeInt(fields[5], wins) ||
            !parseNonNegativeInt(fields[7], roundNum)) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": invalid numeric value.\n";
            continue;
        }

        if (fields[1].empty() || fields[2].empty() || fields[3].empty() || fields[6].empty()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": missing required constructor standings fields.\n";
            continue;
        }

        standings.push_back(LiveConstructorStanding{
            position,
            fields[1],
            fields[2],
            fields[3],
            points,
            wins,
            fields[6],
            fields[7]
        });
    }

    return true;
}

bool loadCompletedRacesFromCsv(std::vector<CompletedRaceSummary>& races,
                               const std::string& filename,
                               std::ostream& out,
                               std::ostream& err,
                               bool quietIfMissing) {
    static const std::vector<std::string> expectedColumns = {
        "season", "round", "race_name", "circuit_name",
        "date", "winner", "winning_team", "laps", "total_finishers"
    };

    races.clear();

    std::ifstream inputFile;
    int lineNumber = 0;
    CsvHeaderStatus status = openCsvAndValidateHeader(
        inputFile, filename, expectedColumns, "completed races",
        lineNumber, out, err, quietIfMissing);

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
        if (fields.size() != expectedColumns.size()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": expected 9 columns, found " << fields.size() << ".\n";
            continue;
        }

        int roundNum = 0;
        int laps = 0;
        int totalFinishers = 0;
        if (!parsePositiveInt(fields[1], roundNum) ||
            !parseNonNegativeInt(fields[7], laps) ||
            !parseNonNegativeInt(fields[8], totalFinishers)) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": invalid numeric value.\n";
            continue;
        }

        if (fields[0].empty() || fields[2].empty()) {
            err << "Skipping line " << lineNumber << " in " << filename
                << ": missing season or race name.\n";
            continue;
        }

        races.push_back(CompletedRaceSummary{
            fields[0],
            roundNum,
            fields[2],
            fields[3],
            fields[4],
            fields[5],
            fields[6],
            laps,
            totalFinishers
        });
    }

    return true;
}

bool loadStandingsMetadataFromJson(StandingsMetadata& metadata, const std::string& filename) {
    metadata = StandingsMetadata{};

    std::ifstream inputFile(filename);
    if (!inputFile) {
        return false;
    }

    std::string content((std::istreambuf_iterator<char>(inputFile)),
                        std::istreambuf_iterator<char>());
    if (trim(content).empty()) {
        return false;
    }

    auto extractJsonString = [&content](const std::string& key, std::string& outVal) -> bool {
        std::string pattern = "\"" + key + "\"";
        std::size_t keyPos = content.find(pattern);
        if (keyPos == std::string::npos) {
            return false;
        }
        std::size_t colonPos = content.find(':', keyPos + pattern.size());
        if (colonPos == std::string::npos) {
            return false;
        }
        std::size_t firstQuote = content.find('"', colonPos + 1);
        if (firstQuote == std::string::npos) {
            return false;
        }
        std::size_t endQuote = content.find('"', firstQuote + 1);
        if (endQuote == std::string::npos) {
            return false;
        }
        outVal = content.substr(firstQuote + 1, endQuote - firstQuote - 1);
        return true;
    };

    auto extractJsonInt = [&content](const std::string& key, int& outVal) -> bool {
        std::string pattern = "\"" + key + "\"";
        std::size_t keyPos = content.find(pattern);
        if (keyPos == std::string::npos) {
            return false;
        }
        std::size_t colonPos = content.find(':', keyPos + pattern.size());
        if (colonPos == std::string::npos) {
            return false;
        }
        std::size_t pos = colonPos + 1;
        while (pos < content.size() && std::isspace(static_cast<unsigned char>(content[pos]))) {
            ++pos;
        }
        std::size_t end = pos;
        while (end < content.size() && std::isdigit(static_cast<unsigned char>(content[end]))) {
            ++end;
        }
        if (end == pos) {
            return false;
        }
        return parseNonNegativeInt(content.substr(pos, end - pos), outVal);
    };

    bool hasSeason = extractJsonString("season", metadata.season);
    bool hasTimestamp = extractJsonString("last_updated_utc", metadata.lastUpdatedUtc);
    extractJsonString("api_source", metadata.apiSource);
    extractJsonString("requested_season", metadata.requestedSeason);
    extractJsonString("round", metadata.round);
    extractJsonInt("driver_count", metadata.driverCount);
    extractJsonInt("constructor_count", metadata.constructorCount);
    extractJsonInt("calendar_race_count", metadata.calendarRaceCount);
    extractJsonInt("completed_races_count", metadata.completedRacesCount);

    metadata.loaded = hasSeason && hasTimestamp;
    return metadata.loaded;
}

void loadAllLiveData(const std::string& dataDir,
                     std::vector<LiveDriverStanding>& liveDrivers,
                     std::vector<LiveConstructorStanding>& liveConstructors,
                     std::vector<CompletedRaceSummary>& completedRaces,
                     StandingsMetadata& metadata,
                     std::ostream& out,
                     std::ostream& err,
                     bool quietIfMissing) {
    loadLiveDriverStandingsFromCsv(
        liveDrivers, joinPath(dataDir, "live_driver_standings.csv"), out, err, quietIfMissing);
    loadLiveConstructorStandingsFromCsv(
        liveConstructors, joinPath(dataDir, "live_constructor_standings.csv"), out, err, quietIfMissing);
    loadCompletedRacesFromCsv(
        completedRaces, joinPath(dataDir, "race_results/completed_races.csv"), out, err, quietIfMissing);
    loadStandingsMetadataFromJson(metadata, joinPath(dataDir, "standings_metadata.json"));
}
