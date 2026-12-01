#include "Circuit.h"
#include "Driver.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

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

std::vector<std::string> splitCsvRow(const std::string& line) {
    std::vector<std::string> fields;
    std::size_t start = 0;

    while (true) {
        std::size_t commaPos = line.find(',', start);
        if (commaPos == std::string::npos) {
            fields.push_back(trim(line.substr(start)));
            break;
        }
        fields.push_back(trim(line.substr(start, commaPos - start)));
        start = commaPos + 1;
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

bool parsePositiveDouble(const std::string& text, double& value) {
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
        if (parsedChars != trimmed.size() || !std::isfinite(parsed) || parsed <= 0.0) {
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
    std::ostream& err) {
    inputFile.open(filename);
    if (!inputFile) {
        err << "Could not open " << filename
            << ". Run the program from a folder that contains it.\n";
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

void showMenu(std::ostream& out = std::cout) {
    out << "\n=== F1 RACE ANALYSIS SYSTEM V0.3 ===\n\n"
        << "DRIVER MANAGEMENT\n"
        << "1. Show all drivers\n"
        << "2. Search driver\n"
        << "3. Sort drivers by points\n"
        << "4. Show championship leader\n"
        << "5. Show World Champions\n"
        << "6. Filter drivers by team\n"
        << "7. Driver championship summary\n\n"
        << "CIRCUIT MANAGEMENT\n"
        << "8. Show all circuits\n"
        << "9. Search circuit\n"
        << "10. Filter circuits by country\n"
        << "11. Sort circuits by track length\n"
        << "12. Show longest and shortest circuits\n"
        << "13. Circuit summary\n\n"
        << "14. Exit\n"
        << "Choose an option: ";
}

int runApplication(std::istream& in = std::cin,
                   std::ostream& out = std::cout,
                   std::ostream& err = std::cerr,
                   const std::string& driversFilename = "drivers.csv",
                   const std::string& circuitsFilename = "circuits.csv") {
    std::vector<Driver> drivers;
    if (!loadDriversFromCsv(drivers, driversFilename, out, err)) {
        return 1;
    }

    std::vector<Circuit> circuits;
    if (!loadCircuitsFromCsv(circuits, circuitsFilename, out, err)) {
        return 1;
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
            running = false;
            out << "Goodbye!\n";
        } else {
            out << "Please enter a number from 1 to 14.\n";
        }
    }

    return 0;
}

#ifndef F1_NO_MAIN
int main() {
    return runApplication();
}
#endif