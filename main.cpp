#include "Driver.h"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

bool loadDriversFromCsv(std::vector<Driver>& drivers) {
    std::ifstream inputFile("drivers.csv");
    if (!inputFile) {
        std::cerr << "Could not open drivers.csv. Run the program from a folder that contains it.\n";
        return false;
    }

    std::string line;
    std::getline(inputFile, line); // Skip the CSV column-name row.

    while (std::getline(inputFile, line)) {
        if (line.empty()) {
            continue;
        }

        std::stringstream row(line);
        std::string numberText;
        std::string name;
        std::string team;
        std::string nationality;
        std::string pointsText;
        std::string winsText;
        std::string podiumsText;
        std::string titlesText;

        if (!std::getline(row, numberText, ',') ||
            !std::getline(row, name, ',') ||
            !std::getline(row, team, ',') ||
            !std::getline(row, nationality, ',') ||
            !std::getline(row, pointsText, ',') ||
            !std::getline(row, winsText, ',') ||
            !std::getline(row, podiumsText, ',') ||
            !std::getline(row, titlesText)) {
            std::cerr << "Skipping an incomplete row in drivers.csv.\n";
            continue;
        }

        try {
            drivers.emplace_back(std::stoi(numberText), name, team, nationality,
                                 std::stoi(pointsText), std::stoi(winsText),
                                 std::stoi(podiumsText), std::stoi(titlesText));
        } catch (const std::invalid_argument&) {
            std::cerr << "Skipping a row with a non-number value in a numeric column.\n";
        } catch (const std::out_of_range&) {
            std::cerr << "Skipping a row with a number outside the supported range.\n";
        }
    }

    std::cout << "Loaded " << drivers.size() << " drivers from drivers.csv.\n";
    return true;
}

void showAllDrivers(const std::vector<Driver>& drivers) {
    for (const Driver& driver : drivers) {
        driver.display();
    }
}

std::string toLowercase(const std::string& text) {
    std::string lowercaseText = text;
    std::transform(lowercaseText.begin(), lowercaseText.end(), lowercaseText.begin(),
                   [](unsigned char character) {
                       return static_cast<char>(std::tolower(character));
                   });
    return lowercaseText;
}

void searchDriversByName(const std::vector<Driver>& drivers) {
    std::string searchText;
    std::cout << "Enter a full or partial driver name: ";
    std::getline(std::cin, searchText);
    searchText = toLowercase(searchText);

    if (searchText.empty()) {
        std::cout << "Please enter at least one letter.\n";
        return;
    }

    bool found = false;
    for (const Driver& driver : drivers) {
        if (toLowercase(driver.getName()).find(searchText) != std::string::npos) {
            driver.display();
            found = true;
        }
    }

    if (!found) {
        std::cout << "No driver name matched that search.\n";
    }
}

void sortDriversBySeasonPoints(std::vector<Driver>& drivers) {
    std::sort(drivers.begin(), drivers.end(),
              [](const Driver& first, const Driver& second) {
                  return first.getSeasonPoints() > second.getSeasonPoints();
              });
    std::cout << "Drivers sorted from most season points to fewest.\n";
    showAllDrivers(drivers);
}

const Driver* findPointsLeader(const std::vector<Driver>& drivers) {
    if (drivers.empty()) {
        return nullptr;
    }

    const Driver* leader = &drivers[0];
    for (const Driver& driver : drivers) {
        if (driver.getSeasonPoints() > leader->getSeasonPoints()) {
            leader = &driver;
        }
    }
    return leader;
}

void showSeasonPointsLeader(const std::vector<Driver>& drivers) {
    const Driver* leader = findPointsLeader(drivers);
    if (leader == nullptr) {
        std::cout << "There are no drivers to show.\n";
        return;
    }

    std::cout << "2026 season points leader:\n";
    leader->display();
}

void showWorldChampions(const std::vector<Driver>& drivers) {
    int championCount = 0;
    int titleCount = 0;

    std::cout << "World Champions on the current grid:\n";
    for (const Driver& driver : drivers) {
        if (driver.getWorldChampionships() > 0) {
            ++championCount;
            titleCount += driver.getWorldChampionships();
            std::cout << driver.getName() << " | " << driver.getTeam()
                      << " | Titles: " << driver.getWorldChampionships() << '\n';
        }
    }

    std::cout << "Current drivers with at least one title: " << championCount << '\n'
              << "Total World Drivers' Championship titles represented: " << titleCount << '\n';
}

void showDriversForTeam(const std::vector<Driver>& drivers) {
    std::string teamSearch;
    std::cout << "Enter a team name (for example, Mercedes): ";
    std::getline(std::cin, teamSearch);
    teamSearch = toLowercase(teamSearch);

    bool found = false;
    for (const Driver& driver : drivers) {
        if (toLowercase(driver.getTeam()) == teamSearch) {
            driver.display();
            found = true;
        }
    }

    if (!found) {
        std::cout << "No team matched that name. Enter the team's full name.\n";
    }
}

void showCurrentGridSummary(const std::vector<Driver>& drivers) {
    int totalPoints = 0;
    int totalWins = 0;
    int totalPodiums = 0;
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

    std::cout << "Current-grid summary (2026 snapshot):\n"
              << "Active drivers: " << drivers.size() << '\n'
              << "Teams: " << teams.size() << '\n'
              << "Season points: " << totalPoints << '\n'
              << "Season wins: " << totalWins << '\n'
              << "Season podiums: " << totalPodiums << '\n'
              << "World Champions: " << championCount << '\n';

    const Driver* leader = findPointsLeader(drivers);
    if (leader != nullptr) {
        std::cout << "Points leader: " << leader->getName()
                  << " (" << leader->getSeasonPoints() << " points)\n";
    }
}

void showMenu() {
    std::cout << "\n=== F1 Race Analysis System (Version 0.2) ===\n"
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

int main() {
    std::vector<Driver> drivers;
    if (!loadDriversFromCsv(drivers)) {
        return 1;
    }

    std::string choice;
    bool running = true;

    while (running) {
        showMenu();
        if (!std::getline(std::cin, choice)) {
            break;
        }

        if (choice == "1") {
            showAllDrivers(drivers);
        } else if (choice == "2") {
            searchDriversByName(drivers);
        } else if (choice == "3") {
            sortDriversBySeasonPoints(drivers);
        } else if (choice == "4") {
            showSeasonPointsLeader(drivers);
        } else if (choice == "5") {
            showWorldChampions(drivers);
        } else if (choice == "6") {
            showDriversForTeam(drivers);
        } else if (choice == "7") {
            showCurrentGridSummary(drivers);
        } else if (choice == "8") {
            running = false;
            std::cout << "Goodbye!\n";
        } else {
            std::cout << "Please enter a number from 1 to 8.\n";
        }
    }

    return 0;
}
