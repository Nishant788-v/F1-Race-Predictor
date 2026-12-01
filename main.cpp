#include "Driver.h"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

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

bool isExpectedDriverHeader(const std::vector<std::string>& columns) {
    static const std::vector<std::string> expectedColumns = {
        "number", "name", "team", "nationality",
        "season_points", "season_wins", "season_podiums", "world_championships"
    };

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
    drivers.clear();

    std::ifstream inputFile(filename);
    if (!inputFile) {
        err << "Could not open " << filename
            << ". Run the program from a folder that contains it.\n";
        return false;
    }

    std::string headerLine;
    if (!std::getline(inputFile, headerLine)) {
        out << filename << " is empty. Loaded 0 drivers.\n";
        return true;
    }

    // Strip UTF-8 BOM if present at the start of the file.
    if (headerLine.size() >= 3 &&
        static_cast<unsigned char>(headerLine[0]) == 0xEF &&
        static_cast<unsigned char>(headerLine[1]) == 0xBB &&
        static_cast<unsigned char>(headerLine[2]) == 0xBF) {
        headerLine.erase(0, 3);
    }

    int lineNumber = 1;
    while (trim(headerLine).empty()) {
        if (!std::getline(inputFile, headerLine)) {
            out << filename << " is empty. Loaded 0 drivers.\n";
            return true;
        }
        ++lineNumber;
    }

    std::vector<std::string> headerColumns = splitCsvRow(headerLine);
    if (!isExpectedDriverHeader(headerColumns)) {
        err << "Invalid CSV header format in " << filename
            << ". Expected: number,name,team,nationality,season_points,season_wins,season_podiums,world_championships\n";
        return false;
    }

    std::string line;
    while (std::getline(inputFile, line)) {
        ++lineNumber;
        if (trim(line).empty()) {
            continue;
        }

        std::vector<std::string> fields = splitCsvRow(line);
        if (fields.size() != 8) {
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

void showMenu(std::ostream& out = std::cout) {
    out << "\n=== F1 Race Analysis System (Version 0.2) ===\n"
        << "1. Show all current-grid drivers\n"
        << "2. Search by full or partial driver name\n"
        << "3. Sort drivers by season points\n"
        << "4. Show season points leader\n"
        << "5. Show World Champions in the current grid\n"
        << "6. Show drivers for a selected team\n"
        << "7. Show current-grid summary\n"
        << "8. Exit\n"
        << "Choose an option: ";
}

int runApplication(std::istream& in = std::cin,
                   std::ostream& out = std::cout,
                   std::ostream& err = std::cerr,
                   const std::string& driversFilename = "drivers.csv") {
    std::vector<Driver> drivers;
    if (!loadDriversFromCsv(drivers, driversFilename, out, err)) {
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
            running = false;
            out << "Goodbye!\n";
        } else {
            out << "Please enter a number from 1 to 8.\n";
        }
    }

    return 0;
}

#ifndef F1_NO_MAIN
int main() {
    return runApplication();
}
#endif