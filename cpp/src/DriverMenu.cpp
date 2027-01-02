#include "DriverMenu.h"
#include "Validation.h"
#include <algorithm>

namespace {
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

} // namespace

void showAllDrivers(const std::vector<Driver>& drivers, std::ostream& out) {
    if (drivers.empty()) {
        out << "No drivers loaded.\n";
        return;
    }

    for (const Driver& driver : drivers) {
        driver.display(out);
    }
}

void searchDriversByName(const std::vector<Driver>& drivers,
                         std::istream& in,
                         std::ostream& out) {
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

void sortDriversBySeasonPoints(std::vector<Driver>& drivers, std::ostream& out) {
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

void showSeasonPointsLeader(const std::vector<Driver>& drivers, std::ostream& out) {
    const Driver* leader = findPointsLeader(drivers);
    if (leader == nullptr) {
        out << "There are no drivers to show.\n";
        return;
    }

    out << "2026 season points leader:\n";
    leader->display(out);
}

void showWorldChampions(const std::vector<Driver>& drivers, std::ostream& out) {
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
                        std::istream& in,
                        std::ostream& out) {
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

void showCurrentGridSummary(const std::vector<Driver>& drivers, std::ostream& out) {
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
