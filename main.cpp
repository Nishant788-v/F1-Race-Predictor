#include "Circuit.h"
#include "Driver.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

struct LiveDriverStanding {
    int position;
    int number;
    std::string code;
    std::string driverName;
    std::string team;
    std::string nationality;
    double points;
    int wins;
    std::string season;
    std::string round;
};

struct LiveConstructorStanding {
    int position;
    std::string constructorId;
    std::string team;
    std::string nationality;
    double points;
    int wins;
    std::string season;
    std::string round;
};

struct CompletedRaceSummary {
    std::string season;
    int round;
    std::string raceName;
    std::string circuitName;
    std::string date;
    std::string winner;
    std::string winningTeam;
    int laps;
    int totalFinishers;
};

struct StandingsMetadata {
    bool loaded = false;
    std::string apiSource;
    std::string requestedSeason;
    std::string season;
    std::string round;
    std::string lastUpdatedUtc;
    int driverCount = 0;
    int constructorCount = 0;
    int calendarRaceCount = 0;
    int completedRacesCount = 0;
};

using UpdateRunner = std::function<int(const std::string& season, const std::string& dataDir)>;

namespace {

enum class CsvHeaderStatus {
    OpenFailed,
    EmptyFile,
    InvalidHeader,
    Ready
};

std::string joinExpectedColumns(const std::vector<std::string>& columns) {
    std::string result;
    for (std::size_t i = 0; i < columns.size(); ++i) {
        if (i > 0) {
            result += ',';
        }
        result += columns[i];
    }
    return result;
}

std::string formatPointsText(double points) {
    std::ostringstream oss;
    double rounded = std::round(points);
    if (std::fabs(points - rounded) < 1e-9) {
        oss << static_cast<long long>(rounded);
    } else {
        oss << std::fixed << std::setprecision(2) << points;
        std::string text = oss.str();
        while (!text.empty() && text.back() == '0') {
            text.pop_back();
        }
        if (!text.empty() && text.back() == '.') {
            text.pop_back();
        }
        return text;
    }
    return oss.str();
}

bool fileExists(const std::string& path) {
    std::ifstream f(path);
    return f.good();
}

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

std::string resolveUpdateScriptPath() {
    if (fileExists("scripts/update_standings.py")) {
        return "scripts/update_standings.py";
    }
    if (fileExists("../scripts/update_standings.py")) {
        return "../scripts/update_standings.py";
    }
    return "";
}

} // namespace

std::string trim(const std::string& text) {
    std::size_t start = 0;
    while (start < text.size() && std::isspace(static_cast<unsigned char>(text[start]))) {
        ++start;
    }

    std::size_t end = text.size();
    while (end > start && std::isspace(static_cast<unsigned char>(text[end - 1]))) {
        --end;
    }

    return text.substr(start, end - start);
}

std::string toLowercase(const std::string& text) {
    std::string lowercaseText = text;
    std::transform(lowercaseText.begin(), lowercaseText.end(), lowercaseText.begin(),
                   [](unsigned char character) {
                       return static_cast<char>(std::tolower(character));
                   });
    return lowercaseText;
}

bool trySplitCsvRow(const std::string& line, std::vector<std::string>& fields) {
    fields.clear();
    std::string current;
    bool inQuotes = false;
    bool quotedFieldClosed = false;

    for (std::size_t i = 0; i < line.size(); ++i) {
        char ch = line[i];
        if (inQuotes) {
            if (ch == '"') {
                if (i + 1 < line.size() && line[i + 1] == '"') {
                    current.push_back('"');
                    ++i;
                } else {
                    inQuotes = false;
                    quotedFieldClosed = true;
                }
            } else {
                current.push_back(ch);
            }
        } else if (quotedFieldClosed) {
            if (ch == ',') {
                fields.push_back(trim(current));
                current.clear();
                quotedFieldClosed = false;
            } else if (!std::isspace(static_cast<unsigned char>(ch))) {
                return false;
            }
        } else {
            if (ch == '"' && trim(current).empty()) {
                current.clear();
                inQuotes = true;
            } else if (ch == '"') {
                return false;
            } else if (ch == ',') {
                fields.push_back(trim(current));
                current.clear();
            } else {
                current.push_back(ch);
            }
        }
    }

    if (inQuotes) {
        fields.clear();
        return false;
    }
    fields.push_back(trim(current));
    return true;
}

std::vector<std::string> splitCsvRow(const std::string& line) {
    std::vector<std::string> fields;
    if (!trySplitCsvRow(line, fields)) {
        fields.clear();
    }
    return fields;
}

bool parseNonNegativeInt(const std::string& text, int& value) {
    std::string trimmed = trim(text);
    if (trimmed.empty()) {
        return false;
    }

    for (unsigned char ch : trimmed) {
        if (!std::isdigit(ch)) {
            return false;
        }
    }

    try {
        value = std::stoi(trimmed);
        return true;
    } catch (const std::out_of_range&) {
        return false;
    }
}

bool parsePositiveInt(const std::string& text, int& value) {
    return parseNonNegativeInt(text, value) && value > 0;
}

bool parseNonNegativeDouble(const std::string& text, double& value) {
    std::string trimmed = trim(text);
    if (trimmed.empty()) {
        return false;
    }

    bool hasDigit = false;
    bool hasDecimalPoint = false;
    for (unsigned char ch : trimmed) {
        if (std::isdigit(ch)) {
            hasDigit = true;
        } else if (ch == '.' && !hasDecimalPoint) {
            hasDecimalPoint = true;
        } else {
            return false;
        }
    }

    if (!hasDigit) {
        return false;
    }

    try {
        std::size_t parsedChars = 0;
        double parsed = std::stod(trimmed, &parsedChars);
        if (parsedChars != trimmed.size() || !std::isfinite(parsed) || parsed < 0.0) {
            return false;
        }
        value = parsed;
        return true;
    } catch (const std::invalid_argument&) {
        return false;
    } catch (const std::out_of_range&) {
        return false;
    }
}

bool parsePositiveDouble(const std::string& text, double& value) {
    return parseNonNegativeDouble(text, value) && value > 0.0;
}

bool isValidSeasonInput(const std::string& rawSeason, std::string& normalizedSeason) {
    std::string cleaned = toLowercase(trim(rawSeason));
    if (cleaned.empty() || cleaned == "current") {
        normalizedSeason = "current";
        return true;
    }

    if (cleaned.size() != 4) {
        return false;
    }
    int year = 0;
    if (!parsePositiveInt(cleaned, year)) {
        return false;
    }
    if (year < 1950 || year > 2100) {
        return false;
    }
    normalizedSeason = cleaned;
    return true;
}

bool matchesExpectedHeader(const std::vector<std::string>& columns,
                           const std::vector<std::string>& expectedColumns) {
    if (columns.size() != expectedColumns.size()) {
        return false;
    }

    for (std::size_t i = 0; i < expectedColumns.size(); ++i) {
        if (toLowercase(columns[i]) != expectedColumns[i]) {
            return false;
        }
    }

    return true;
}

static CsvHeaderStatus openCsvAndValidateHeader(
    std::ifstream& inputFile,
    const std::string& filename,
    const std::vector<std::string>& expectedColumns,
    const std::string& recordLabel,
    int& lineNumber,
    std::ostream& out,
    std::ostream& err,
    bool suppressMissingError = false) {
    inputFile.open(filename);
    if (!inputFile) {
        if (!suppressMissingError) {
            err << "Could not open " << filename
                << ". Run the program from a folder that contains it.\n";
        }
        return CsvHeaderStatus::OpenFailed;
    }

    std::string headerLine;
    if (!std::getline(inputFile, headerLine)) {
        out << filename << " is empty. Loaded 0 " << recordLabel << ".\n";
        return CsvHeaderStatus::EmptyFile;
    }

    // Strip UTF-8 BOM if present at the start of the file.
    if (headerLine.size() >= 3 &&
        static_cast<unsigned char>(headerLine[0]) == 0xEF &&
        static_cast<unsigned char>(headerLine[1]) == 0xBB &&
        static_cast<unsigned char>(headerLine[2]) == 0xBF) {
        headerLine.erase(0, 3);
    }

    lineNumber = 1;
    while (trim(headerLine).empty()) {
        if (!std::getline(inputFile, headerLine)) {
            out << filename << " is empty. Loaded 0 " << recordLabel << ".\n";
            return CsvHeaderStatus::EmptyFile;
        }
        ++lineNumber;
    }

    std::vector<std::string> headerColumns = splitCsvRow(headerLine);
    if (!matchesExpectedHeader(headerColumns, expectedColumns)) {
        err << "Invalid CSV header format in " << filename
            << ". Expected: " << joinExpectedColumns(expectedColumns) << '\n';
        return CsvHeaderStatus::InvalidHeader;
    }

    return CsvHeaderStatus::Ready;
}

bool compareDriversByStandings(const Driver& first, const Driver& second) {
    if (first.getSeasonPoints() != second.getSeasonPoints()) {
        return first.getSeasonPoints() > second.getSeasonPoints();
    }
    if (first.getSeasonWins() != second.getSeasonWins()) {
        return first.getSeasonWins() > second.getSeasonWins();
    }
    if (first.getSeasonPodiums() != second.getSeasonPodiums()) {
        return first.getSeasonPodiums() > second.getSeasonPodiums();
    }
    return first.getName() < second.getName();
}

bool loadDriversFromCsv(std::vector<Driver>& drivers,
                        const std::string& filename = "drivers.csv",
                        std::ostream& out = std::cout,
                        std::ostream& err = std::cerr) {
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
                         const std::string& filename = "circuits.csv",
                         std::ostream& out = std::cout,
                         std::ostream& err = std::cerr) {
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

bool loadLiveDriverStandingsFromCsv(std::vector<LiveDriverStanding>& standings,
                                    const std::string& filename,
                                    std::ostream& out,
                                    std::ostream& err,
                                    bool quietIfMissing = false) {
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
                                         bool quietIfMissing = false) {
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
                               bool quietIfMissing = false) {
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

void showAllDrivers(const std::vector<Driver>& drivers, std::ostream& out = std::cout) {
    if (drivers.empty()) {
        out << "No drivers loaded.\n";
        return;
    }

    for (const Driver& driver : drivers) {
        driver.display(out);
    }
}

void searchDriversByName(const std::vector<Driver>& drivers,
                         std::istream& in = std::cin,
                         std::ostream& out = std::cout) {
    if (drivers.empty()) {
        out << "No drivers loaded to search.\n";
        return;
    }

    std::string searchText;
    out << "Enter a full or partial driver name: ";
    if (!std::getline(in, searchText)) {
        return;
    }
    searchText = toLowercase(trim(searchText));

    if (searchText.empty()) {
        out << "Please enter at least one letter.\n";
        return;
    }

    bool found = false;
    for (const Driver& driver : drivers) {
        if (toLowercase(driver.getName()).find(searchText) != std::string::npos) {
            driver.display(out);
            found = true;
        }
    }

    if (!found) {
        out << "No driver name matched that search.\n";
    }
}

void sortDriversBySeasonPoints(std::vector<Driver>& drivers, std::ostream& out = std::cout) {
    if (drivers.empty()) {
        out << "No drivers loaded to sort.\n";
        return;
    }

    std::sort(drivers.begin(), drivers.end(), compareDriversByStandings);
    out << "Drivers sorted from most season points to fewest.\n";
    showAllDrivers(drivers, out);
}

const Driver* findPointsLeader(const std::vector<Driver>& drivers) {
    if (drivers.empty()) {
        return nullptr;
    }

    const Driver* leader = &drivers[0];
    for (const Driver& driver : drivers) {
        if (compareDriversByStandings(driver, *leader)) {
            leader = &driver;
        }
    }
    return leader;
}

void showSeasonPointsLeader(const std::vector<Driver>& drivers, std::ostream& out = std::cout) {
    const Driver* leader = findPointsLeader(drivers);
    if (leader == nullptr) {
        out << "There are no drivers to show.\n";
        return;
    }

    out << "2026 season points leader:\n";
    leader->display(out);
}

void showWorldChampions(const std::vector<Driver>& drivers, std::ostream& out = std::cout) {
    if (drivers.empty()) {
        out << "No drivers loaded.\n";
        return;
    }

    int championCount = 0;
    long long titleCount = 0;

    out << "World Champions on the current grid:\n";
    for (const Driver& driver : drivers) {
        if (driver.getWorldChampionships() > 0) {
            ++championCount;
            titleCount += driver.getWorldChampionships();
            out << driver.getName() << " | " << driver.getTeam()
                << " | Titles: " << driver.getWorldChampionships() << '\n';
        }
    }

    if (championCount == 0) {
        out << "No World Champions found in the current dataset.\n";
    }

    out << "Current drivers with at least one title: " << championCount << '\n'
        << "Total World Drivers' Championship titles represented: " << titleCount << '\n';
}

void showDriversForTeam(const std::vector<Driver>& drivers,
                        std::istream& in = std::cin,
                        std::ostream& out = std::cout) {
    if (drivers.empty()) {
        out << "No drivers loaded to filter.\n";
        return;
    }

    std::string teamSearch;
    out << "Enter a team name (for example, Mercedes): ";
    if (!std::getline(in, teamSearch)) {
        return;
    }
    teamSearch = toLowercase(trim(teamSearch));

    if (teamSearch.empty()) {
        out << "Please enter a team name.\n";
        return;
    }

    bool found = false;
    for (const Driver& driver : drivers) {
        if (toLowercase(driver.getTeam()) == teamSearch) {
            driver.display(out);
            found = true;
        }
    }

    if (!found) {
        out << "No team matched that name. Enter the team's full name.\n";
    }
}

void showCurrentGridSummary(const std::vector<Driver>& drivers, std::ostream& out = std::cout) {
    if (drivers.empty()) {
        out << "No drivers loaded. Summary is unavailable.\n";
        return;
    }

    long long totalPoints = 0;
    long long totalWins = 0;
    long long totalPodiums = 0;
    int championCount = 0;
    std::vector<std::string> teams;

    for (const Driver& driver : drivers) {
        totalPoints += driver.getSeasonPoints();
        totalWins += driver.getSeasonWins();
        totalPodiums += driver.getSeasonPodiums();

        if (driver.getWorldChampionships() > 0) {
            ++championCount;
        }

        if (std::find(teams.begin(), teams.end(), driver.getTeam()) == teams.end()) {
            teams.push_back(driver.getTeam());
        }
    }

    out << "Current-grid summary (2026 snapshot):\n"
        << "Active drivers: " << drivers.size() << '\n'
        << "Teams: " << teams.size() << '\n'
        << "Season points: " << totalPoints << '\n'
        << "Season wins: " << totalWins << '\n'
        << "Season podiums: " << totalPodiums << '\n'
        << "World Champions: " << championCount << '\n';

    const Driver* leader = findPointsLeader(drivers);
    if (leader != nullptr) {
        out << "Points leader: " << leader->getName()
            << " (" << leader->getSeasonPoints() << " points)\n";
    }
}

void showAllCircuits(const std::vector<Circuit>& circuits, std::ostream& out = std::cout) {
    if (circuits.empty()) {
        out << "No circuits loaded.\n";
        return;
    }

    for (const Circuit& circuit : circuits) {
        circuit.display(out);
    }
}

void searchCircuitsByName(const std::vector<Circuit>& circuits,
                          std::istream& in = std::cin,
                          std::ostream& out = std::cout) {
    if (circuits.empty()) {
        out << "No circuits loaded to search.\n";
        return;
    }

    std::string searchText;
    out << "Enter a full or partial circuit name: ";
    if (!std::getline(in, searchText)) {
        return;
    }
    searchText = toLowercase(trim(searchText));

    if (searchText.empty()) {
        out << "Please enter at least one letter.\n";
        return;
    }

    bool found = false;
    for (const Circuit& circuit : circuits) {
        if (toLowercase(circuit.getCircuitName()).find(searchText) != std::string::npos) {
            circuit.display(out);
            found = true;
        }
    }

    if (!found) {
        out << "No circuit name matched that search.\n";
    }
}

void showCircuitsForCountry(const std::vector<Circuit>& circuits,
                            std::istream& in = std::cin,
                            std::ostream& out = std::cout) {
    if (circuits.empty()) {
        out << "No circuits loaded to filter.\n";
        return;
    }

    std::string countrySearch;
    out << "Enter a country name (for example, Italy or United States): ";
    if (!std::getline(in, countrySearch)) {
        return;
    }
    countrySearch = toLowercase(trim(countrySearch));

    if (countrySearch.empty()) {
        out << "Please enter a country name.\n";
        return;
    }

    bool found = false;
    for (const Circuit& circuit : circuits) {
        if (toLowercase(circuit.getCountry()) == countrySearch) {
            circuit.display(out);
            found = true;
        }
    }

    if (!found) {
        out << "No circuits matched that country. Enter the country's full name.\n";
    }
}

void sortCircuitsByLength(std::vector<Circuit>& circuits,
                          std::istream& in = std::cin,
                          std::ostream& out = std::cout) {
    if (circuits.empty()) {
        out << "No circuits loaded to sort.\n";
        return;
    }

    std::string orderInput;
    out << "Choose sort order (1 = ascending, 2 = descending): ";
    if (!std::getline(in, orderInput)) {
        return;
    }
    std::string normalizedOrder = toLowercase(trim(orderInput));

    bool ascending = false;
    if (normalizedOrder == "1" || normalizedOrder == "asc" || normalizedOrder == "ascending") {
        ascending = true;
    } else if (normalizedOrder == "2" || normalizedOrder == "desc" || normalizedOrder == "descending") {
        ascending = false;
    } else {
        out << "Invalid sort order. Enter 1 (ascending) or 2 (descending).\n";
        return;
    }

    std::sort(circuits.begin(), circuits.end(),
              [ascending](const Circuit& first, const Circuit& second) {
                  if (first.getTrackLengthKm() != second.getTrackLengthKm()) {
                      return ascending ? (first.getTrackLengthKm() < second.getTrackLengthKm())
                                       : (first.getTrackLengthKm() > second.getTrackLengthKm());
                  }
                  return first.getCircuitName() < second.getCircuitName();
              });

    out << "Circuits sorted by track length (" << (ascending ? "shortest to longest" : "longest to shortest") << "):\n";
    showAllCircuits(circuits, out);
}

const Circuit* findLongestCircuit(const std::vector<Circuit>& circuits) {
    if (circuits.empty()) {
        return nullptr;
    }

    const Circuit* longest = &circuits[0];
    for (const Circuit& circuit : circuits) {
        if (circuit.getTrackLengthKm() > longest->getTrackLengthKm() ||
            (circuit.getTrackLengthKm() == longest->getTrackLengthKm() &&
             circuit.getCircuitName() < longest->getCircuitName())) {
            longest = &circuit;
        }
    }
    return longest;
}

const Circuit* findShortestCircuit(const std::vector<Circuit>& circuits) {
    if (circuits.empty()) {
        return nullptr;
    }

    const Circuit* shortest = &circuits[0];
    for (const Circuit& circuit : circuits) {
        if (circuit.getTrackLengthKm() < shortest->getTrackLengthKm() ||
            (circuit.getTrackLengthKm() == shortest->getTrackLengthKm() &&
             circuit.getCircuitName() < shortest->getCircuitName())) {
            shortest = &circuit;
        }
    }
    return shortest;
}

void showLongestAndShortestCircuits(const std::vector<Circuit>& circuits,
                                    std::ostream& out = std::cout) {
    if (circuits.empty()) {
        out << "No circuits loaded.\n";
        return;
    }

    const Circuit* longest = findLongestCircuit(circuits);
    const Circuit* shortest = findShortestCircuit(circuits);

    out << "Longest circuit:\n";
    longest->display(out);
    out << "Shortest circuit:\n";
    shortest->display(out);
}

void showCircuitSummary(const std::vector<Circuit>& circuits, std::ostream& out = std::cout) {
    if (circuits.empty()) {
        out << "No circuits loaded. Summary is unavailable.\n";
        return;
    }

    double totalLengthKm = 0.0;
    std::vector<std::string> countries;

    for (const Circuit& circuit : circuits) {
        totalLengthKm += circuit.getTrackLengthKm();

        std::string countryKey = toLowercase(circuit.getCountry());
        if (std::find(countries.begin(), countries.end(), countryKey) == countries.end()) {
            countries.push_back(countryKey);
        }
    }

    double averageLengthKm = totalLengthKm / static_cast<double>(circuits.size());
    const Circuit* longest = findLongestCircuit(circuits);
    const Circuit* shortest = findShortestCircuit(circuits);

    std::ios::fmtflags oldFlags = out.flags();
    std::streamsize oldPrecision = out.precision();

    out << std::fixed << std::setprecision(3)
        << "Circuit summary (2026 F1 calendar):\n"
        << "Total circuits: " << circuits.size() << '\n'
        << "Countries represented: " << countries.size() << '\n'
        << "Average track length: " << averageLengthKm << " km\n"
        << "Longest circuit: " << longest->getCircuitName()
        << " (" << longest->getTrackLengthKm() << " km)\n"
        << "Shortest circuit: " << shortest->getCircuitName()
        << " (" << shortest->getTrackLengthKm() << " km)\n";

    out.flags(oldFlags);
    out.precision(oldPrecision);
}

int defaultPythonUpdateRunner(const std::string& season, const std::string& dataDir) {
    std::string scriptPath = resolveUpdateScriptPath();
    if (scriptPath.empty()) {
        return 1;
    }

    std::string command = "python \"" + scriptPath + "\" --season " + season +
                          " --output-dir \"" + dataDir + "\"";
    return std::system(command.c_str());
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

void updateChampionshipData(const std::string& dataDir,
                            std::vector<LiveDriverStanding>& liveDrivers,
                            std::vector<LiveConstructorStanding>& liveConstructors,
                            std::vector<CompletedRaceSummary>& completedRaces,
                            StandingsMetadata& metadata,
                            std::istream& in,
                            std::ostream& out,
                            std::ostream& err,
                            const UpdateRunner& runner) {
    std::string rawSeason;
    out << "Enter season (e.g. 2026, 2025, or 'current'; press Enter for 'current'): ";
    if (!std::getline(in, rawSeason)) {
        return;
    }

    std::string normalizedSeason;
    if (!isValidSeasonInput(rawSeason, normalizedSeason)) {
        out << "Invalid season. Enter 'current' or a 4-digit year (1950-2100).\n";
        return;
    }

    out << "Fetching F1 data from Jolpica API for season '" << normalizedSeason << "'...\n";
    int statusCode = runner(normalizedSeason, dataDir);
    if (statusCode != 0) {
        out << "Failed to update championship data from the API. Existing local CSV data remains available.\n";
        return;
    }

    loadAllLiveData(dataDir, liveDrivers, liveConstructors, completedRaces, metadata, out, err, false);
    if (metadata.loaded) {
        out << "Successfully updated season " << metadata.season
            << " (Round " << metadata.round << ") at " << metadata.lastUpdatedUtc << ".\n";
    } else {
        out << "Live standings files reloaded.\n";
    }
}

void showLiveDriverStandings(const std::vector<LiveDriverStanding>& standings,
                             const StandingsMetadata& metadata,
                             std::ostream& out = std::cout) {
    if (standings.empty()) {
        out << "No live driver standings loaded. Run option 14 to fetch data from the Jolpica API.\n";
        return;
    }

    out << "Current Driver Standings";
    if (!standings.front().season.empty()) {
        out << " (Season " << standings.front().season;
        if (!standings.front().round.empty()) {
            out << ", Round " << standings.front().round;
        }
        out << ")";
    } else if (metadata.loaded) {
        out << " (Season " << metadata.season << ", Round " << metadata.round << ")";
    }
    out << ":\n";

    for (const LiveDriverStanding& entry : standings) {
        out << "P" << entry.position
            << " | #" << entry.number << " [" << entry.code << "]"
            << " | " << entry.driverName
            << " | " << entry.team
            << " | " << entry.nationality
            << " | Points: " << formatPointsText(entry.points)
            << " | Wins: " << entry.wins << '\n';
    }
}

void showLiveConstructorStandings(const std::vector<LiveConstructorStanding>& standings,
                                  const StandingsMetadata& metadata,
                                  std::ostream& out = std::cout) {
    if (standings.empty()) {
        out << "No live constructor standings loaded. Run option 14 to fetch data from the Jolpica API.\n";
        return;
    }

    out << "Current Constructor Standings";
    if (!standings.front().season.empty()) {
        out << " (Season " << standings.front().season;
        if (!standings.front().round.empty()) {
            out << ", Round " << standings.front().round;
        }
        out << ")";
    } else if (metadata.loaded) {
        out << " (Season " << metadata.season << ", Round " << metadata.round << ")";
    }
    out << ":\n";

    for (const LiveConstructorStanding& entry : standings) {
        out << "P" << entry.position
            << " | " << entry.team
            << " | " << entry.nationality
            << " | Points: " << formatPointsText(entry.points)
            << " | Wins: " << entry.wins << '\n';
    }
}

void showCompletedRaceResults(const std::vector<CompletedRaceSummary>& races,
                              std::ostream& out = std::cout) {
    if (races.empty()) {
        out << "No completed race results loaded. Run option 14 to fetch race results.\n";
        return;
    }

    out << "Completed Race Results (Season " << races.front().season << "):\n";
    for (const CompletedRaceSummary& race : races) {
        out << "Round " << race.round
            << " | " << race.date
            << " | " << race.raceName
            << " (" << race.circuitName << ")"
            << " | Winner: " << race.winner << " (" << race.winningTeam << ")"
            << " | Laps: " << race.laps << '\n';
    }
}

void showLastUpdateInfo(const StandingsMetadata& metadata, std::ostream& out = std::cout) {
    if (!metadata.loaded) {
        out << "No successful API update recorded yet. Run option 14 to fetch live standings.\n";
        return;
    }

    out << "Last Successful API Update:\n"
        << "API Source: " << metadata.apiSource << '\n'
        << "Season: " << metadata.season << " (requested: " << metadata.requestedSeason << ")\n"
        << "Latest Standings Round: " << metadata.round << '\n'
        << "Drivers: " << metadata.driverCount << '\n'
        << "Constructors: " << metadata.constructorCount << '\n'
        << "Scheduled Races: " << metadata.calendarRaceCount << '\n'
        << "Completed Races: " << metadata.completedRacesCount << '\n'
        << "Last Updated (UTC): " << metadata.lastUpdatedUtc << '\n';
}

void showMenu(std::ostream& out = std::cout) {
    out << "\n=== F1 RACE ANALYSIS SYSTEM V0.4 ===\n\n"
        << "DRIVER MANAGEMENT (LOCAL CSV)\n"
        << "1. Show all drivers\n"
        << "2. Search driver\n"
        << "3. Sort drivers by points\n"
        << "4. Show championship leader\n"
        << "5. Show World Champions\n"
        << "6. Filter drivers by team\n"
        << "7. Driver championship summary\n\n"
        << "CIRCUIT MANAGEMENT (LOCAL CSV)\n"
        << "8. Show all circuits\n"
        << "9. Search circuit\n"
        << "10. Filter circuits by country\n"
        << "11. Sort circuits by track length\n"
        << "12. Show longest and shortest circuits\n"
        << "13. Circuit summary\n\n"
        << "LIVE DATA & STANDINGS (JOLPICA API)\n"
        << "14. Update championship data\n"
        << "15. Show current driver standings\n"
        << "16. Show constructor standings\n"
        << "17. Show completed race results\n"
        << "18. Show last successful update time\n\n"
        << "19. Exit\n"
        << "Choose an option: ";
}

int runApplication(std::istream& in = std::cin,
                   std::ostream& out = std::cout,
                   std::ostream& err = std::cerr,
                   const std::string& driversFilename = "drivers.csv",
                   const std::string& circuitsFilename = "circuits.csv",
                   const std::string& dataDir = "data",
                   const UpdateRunner& updateRunner = defaultPythonUpdateRunner) {
    std::vector<Driver> drivers;
    if (!loadDriversFromCsv(drivers, driversFilename, out, err)) {
        return 1;
    }

    std::vector<Circuit> circuits;
    if (!loadCircuitsFromCsv(circuits, circuitsFilename, out, err)) {
        return 1;
    }

    std::vector<LiveDriverStanding> liveDrivers;
    std::vector<LiveConstructorStanding> liveConstructors;
    std::vector<CompletedRaceSummary> completedRaces;
    StandingsMetadata metadata;
    loadAllLiveData(dataDir, liveDrivers, liveConstructors, completedRaces, metadata, out, err, true);
    if (metadata.loaded) {
        out << "Loaded cached Jolpica standings for season " << metadata.season
            << " (Round " << metadata.round << ", updated " << metadata.lastUpdatedUtc << ").\n";
    }

    std::string choice;
    bool running = true;

    while (running) {
        showMenu(out);
        if (!std::getline(in, choice)) {
            break;
        }
        choice = trim(choice);

        if (choice == "1") {
            showAllDrivers(drivers, out);
        } else if (choice == "2") {
            searchDriversByName(drivers, in, out);
        } else if (choice == "3") {
            sortDriversBySeasonPoints(drivers, out);
        } else if (choice == "4") {
            showSeasonPointsLeader(drivers, out);
        } else if (choice == "5") {
            showWorldChampions(drivers, out);
        } else if (choice == "6") {
            showDriversForTeam(drivers, in, out);
        } else if (choice == "7") {
            showCurrentGridSummary(drivers, out);
        } else if (choice == "8") {
            showAllCircuits(circuits, out);
        } else if (choice == "9") {
            searchCircuitsByName(circuits, in, out);
        } else if (choice == "10") {
            showCircuitsForCountry(circuits, in, out);
        } else if (choice == "11") {
            sortCircuitsByLength(circuits, in, out);
        } else if (choice == "12") {
            showLongestAndShortestCircuits(circuits, out);
        } else if (choice == "13") {
            showCircuitSummary(circuits, out);
        } else if (choice == "14") {
            updateChampionshipData(
                dataDir, liveDrivers, liveConstructors, completedRaces,
                metadata, in, out, err, updateRunner);
        } else if (choice == "15") {
            showLiveDriverStandings(liveDrivers, metadata, out);
        } else if (choice == "16") {
            showLiveConstructorStandings(liveConstructors, metadata, out);
        } else if (choice == "17") {
            showCompletedRaceResults(completedRaces, out);
        } else if (choice == "18") {
            showLastUpdateInfo(metadata, out);
        } else if (choice == "19") {
            running = false;
            out << "Goodbye!\n";
        } else {
            out << "Please enter a number from 1 to 19.\n";
        }
    }

    return 0;
}

#ifndef F1_NO_MAIN
int main() {
    return runApplication();
}
#endif
