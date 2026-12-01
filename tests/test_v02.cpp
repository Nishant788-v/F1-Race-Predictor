#include <cassert>
#include <cstdio>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "../Driver.h"

using UpdateRunner = std::function<int(const std::string& season, const std::string& dataDir)>;

std::string trim(const std::string& text);
std::string toLowercase(const std::string& text);
std::vector<std::string> splitCsvRow(const std::string& line);
bool parseNonNegativeInt(const std::string& text, int& value);
bool loadDriversFromCsv(std::vector<Driver>& drivers,
                        const std::string& filename,
                        std::ostream& out,
                        std::ostream& err);
void showAllDrivers(const std::vector<Driver>& drivers, std::ostream& out);
void searchDriversByName(const std::vector<Driver>& drivers,
                         std::istream& in,
                         std::ostream& out);
void sortDriversBySeasonPoints(std::vector<Driver>& drivers, std::ostream& out);
const Driver* findPointsLeader(const std::vector<Driver>& drivers);
void showSeasonPointsLeader(const std::vector<Driver>& drivers, std::ostream& out);
void showWorldChampions(const std::vector<Driver>& drivers, std::ostream& out);
void showDriversForTeam(const std::vector<Driver>& drivers,
                        std::istream& in,
                        std::ostream& out);
void showCurrentGridSummary(const std::vector<Driver>& drivers, std::ostream& out);
int runApplication(std::istream& in,
                   std::ostream& out,
                   std::ostream& err,
                   const std::string& driversFilename,
                   const std::string& circuitsFilename,
                   const std::string& dataDir,
                   const UpdateRunner& updateRunner);

namespace {

void writeTempFile(const std::string& path, const std::string& content) {
    std::ofstream file(path, std::ios::binary);
    assert(file.is_open());
    file << content;
}

void testCsvLoadingRealDataset() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;

    assert(loadDriversFromCsv(drivers, "drivers.csv", out, err));
    assert(err.str().empty());
    assert(drivers.size() == 22);
    assert(out.str().find("Loaded 22 drivers") != std::string::npos);

    const Driver* leader = findPointsLeader(drivers);
    assert(leader != nullptr);
    assert(leader->getName() == "Kimi Antonelli");
    assert(leader->getSeasonPoints() == 320);
}

void testInvalidCsvRecords() {
    const std::string tempPath = "test_invalid_drivers.csv";
    writeTempFile(
        tempPath,
        "number,name,team,nationality,season_points,season_wins,season_podiums,world_championships\n"
        "63,George Russell,Mercedes,British,236,3,8,0\n"
        "12,Kimi Antonelli,Mercedes\n"
        "16,Charles Leclerc,Ferrari,Monegasque,191,1,4,0,extra\n"
        "44,Lewis Hamilton,Ferrari,British,214,1,6,7,\n"
        "1,,McLaren,British,188,2,5,1\n"
        "81,Oscar Piastri,McLaren,Australian,128abc,0,2,0\n"
        "3,Max Verstappen,Red Bull Racing,Dutch,188.5,1,8,4\n"
        "6,Isack Hadjar,Red Bull Racing,French,-96,0,2,0\n"
        "30,Liam Lawson,Racing Bulls,New Zealander,999999999999999,0,0,0\n"
        "  14 , Fernando Alonso , Aston Martin , Spanish , 7 , 0 , 0 , 2 \n"
        "4,\"Unterminated Driver,McLaren,British,10,0,0,0\n");

    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;
    assert(loadDriversFromCsv(drivers, tempPath, out, err));
    assert(drivers.size() == 2);
    assert(drivers[0].getName() == "George Russell");
    assert(drivers[1].getName() == "Fernando Alonso");
    assert(err.str().find("Skipping line 3") != std::string::npos);
    assert(err.str().find("Skipping line 10") != std::string::npos);
    assert(err.str().find("Skipping line 11") == std::string::npos);
    assert(err.str().find("Skipping line 12") != std::string::npos);

    std::remove(tempPath.c_str());
}

void testInvalidCsvHeaderAndMissingFile() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;

    assert(!loadDriversFromCsv(drivers, "nonexistent_drivers_file.csv", out, err));
    assert(err.str().find("Could not open") != std::string::npos);

    const std::string badHeaderPath = "test_bad_header.csv";
    writeTempFile(badHeaderPath, "a,b,c\n1,2,3\n");
    out.str("");
    err.str("");
    assert(!loadDriversFromCsv(drivers, badHeaderPath, out, err));
    assert(err.str().find("Invalid CSV header format") != std::string::npos);
    std::remove(badHeaderPath.c_str());
}

void testDriverSearchAndTeamFilter() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;
    assert(loadDriversFromCsv(drivers, "drivers.csv", out, err));

    {
        std::istringstream in("ver\n");
        std::ostringstream searchOut;
        searchDriversByName(drivers, in, searchOut);
        assert(searchOut.str().find("Max Verstappen") != std::string::npos);
        assert(searchOut.str().find("Oliver Bearman") != std::string::npos);
    }

    {
        std::istringstream in("   \n");
        std::ostringstream searchOut;
        searchDriversByName(drivers, in, searchOut);
        assert(searchOut.str().find("Please enter at least one letter.") != std::string::npos);
    }

    {
        std::istringstream in("Senna\n");
        std::ostringstream searchOut;
        searchDriversByName(drivers, in, searchOut);
        assert(searchOut.str().find("No driver name matched") != std::string::npos);
    }

    {
        std::istringstream in("  ferrari \n");
        std::ostringstream teamOut;
        showDriversForTeam(drivers, in, teamOut);
        assert(teamOut.str().find("Charles Leclerc") != std::string::npos);
        assert(teamOut.str().find("Lewis Hamilton") != std::string::npos);
        assert(teamOut.str().find("George Russell") == std::string::npos);
    }

    {
        std::istringstream in("   \n");
        std::ostringstream teamOut;
        showDriversForTeam(drivers, in, teamOut);
        assert(teamOut.str().find("Please enter a team name.") != std::string::npos);
    }

    {
        std::istringstream in("Toyota\n");
        std::ostringstream teamOut;
        showDriversForTeam(drivers, in, teamOut);
        assert(teamOut.str().find("No team matched") != std::string::npos);
    }
}

void testSortingLeaderAndSummary() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;
    assert(loadDriversFromCsv(drivers, "drivers.csv", out, err));

    std::ostringstream sortOut;
    sortDriversBySeasonPoints(drivers, sortOut);
    assert(drivers.front().getName() == "Kimi Antonelli");
    // Tied at 188 pts: Norris (2 wins) must rank ahead of Verstappen (1 win).
    assert(drivers[4].getName() == "Lando Norris");
    assert(drivers[5].getName() == "Max Verstappen");

    std::ostringstream leaderOut;
    showSeasonPointsLeader(drivers, leaderOut);
    assert(leaderOut.str().find("Kimi Antonelli") != std::string::npos);

    std::ostringstream summaryOut;
    showCurrentGridSummary(drivers, summaryOut);
    assert(summaryOut.str().find("Active drivers: 22") != std::string::npos);
    assert(summaryOut.str().find("Teams: 11") != std::string::npos);
    assert(summaryOut.str().find("Season points: 1795") != std::string::npos);
    assert(summaryOut.str().find("Season wins: 16") != std::string::npos);
    assert(summaryOut.str().find("Season podiums: 48") != std::string::npos);
    assert(summaryOut.str().find("World Champions: 4") != std::string::npos);
    assert(summaryOut.str().find("Points leader: Kimi Antonelli (320 points)") != std::string::npos);

    // Overflow-safe summary calculation check with INT_MAX-scale values.
    std::vector<Driver> largeDrivers = {
        Driver(1, "Driver One", "Team A", "Country A", 2000000000, 2000000000, 2000000000, 2000000000),
        Driver(2, "Driver Two", "Team B", "Country B", 2000000000, 2000000000, 2000000000, 2000000000)
    };
    std::ostringstream largeSummary;
    showCurrentGridSummary(largeDrivers, largeSummary);
    assert(largeSummary.str().find("Season points: 4000000000") != std::string::npos);
}

void testEmptyDatasetAndInvalidMenuInput() {
    const std::string emptyCsvPath = "test_empty_drivers.csv";
    writeTempFile(emptyCsvPath, "");

    std::istringstream in("1\n2\n3\n4\n5\n6\n7\n0\n20\nabc\n19\n");
    std::ostringstream out;
    std::ostringstream err;

    int exitCode = runApplication(
        in, out, err, emptyCsvPath, "circuits.csv", "nonexistent_data_dir",
        [](const std::string&, const std::string&) { return 1; });
    assert(exitCode == 0);
    assert(out.str().find("Loaded 0 drivers.") != std::string::npos);
    assert(out.str().find("No drivers loaded.") != std::string::npos);
    assert(out.str().find("There are no drivers to show.") != std::string::npos);
    assert(out.str().find("No drivers loaded. Summary is unavailable.") != std::string::npos);
    assert(out.str().find("Please enter a number from 1 to 19.") != std::string::npos);
    assert(out.str().find("Goodbye!") != std::string::npos);

    std::remove(emptyCsvPath.c_str());
}

} // namespace

int main() {
    testCsvLoadingRealDataset();
    testInvalidCsvRecords();
    testInvalidCsvHeaderAndMissingFile();
    testDriverSearchAndTeamFilter();
    testSortingLeaderAndSummary();
    testEmptyDatasetAndInvalidMenuInput();

    std::cout << "All V0.2 automated tests passed!\n";
    return 0;
}
