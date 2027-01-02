#include "TestSupport.h"
#include "Application.h"
#include "Catalogue.h"
#include "DriverMenu.h"
#include "Csv.h"
#include "Validation.h"

#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace {

void testCsvLoadingRealDataset() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;

    CHECK(loadDriversFromCsv(drivers, "drivers.csv", out, err));
    CHECK(err.str().empty());
    CHECK(drivers.size() == 22);
    CHECK(out.str().find("Loaded 22 drivers") != std::string::npos);

    const Driver* leader = findPointsLeader(drivers);
    CHECK(leader != nullptr);
    CHECK(leader->getName() == "Kimi Antonelli");
    CHECK(leader->getSeasonPoints() == 320);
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
    CHECK(loadDriversFromCsv(drivers, tempPath, out, err));
    CHECK(drivers.size() == 2);
    CHECK(drivers[0].getName() == "George Russell");
    CHECK(drivers[1].getName() == "Fernando Alonso");
    CHECK(err.str().find("Skipping line 3") != std::string::npos);
    CHECK(err.str().find("Skipping line 10") != std::string::npos);
    CHECK(err.str().find("Skipping line 11") == std::string::npos);
    CHECK(err.str().find("Skipping line 12") != std::string::npos);

    std::remove(tempPath.c_str());
}

void testInvalidCsvHeaderAndMissingFile() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;

    CHECK(!loadDriversFromCsv(drivers, "nonexistent_drivers_file.csv", out, err));
    CHECK(err.str().find("Could not open") != std::string::npos);

    const std::string badHeaderPath = "test_bad_header.csv";
    writeTempFile(badHeaderPath, "a,b,c\n1,2,3\n");
    out.str("");
    err.str("");
    CHECK(!loadDriversFromCsv(drivers, badHeaderPath, out, err));
    CHECK(err.str().find("Invalid CSV header format") != std::string::npos);
    std::remove(badHeaderPath.c_str());
}

void testDriverSearchAndTeamFilter() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;
    CHECK(loadDriversFromCsv(drivers, "drivers.csv", out, err));

    {
        std::istringstream in("ver\n");
        std::ostringstream searchOut;
        searchDriversByName(drivers, in, searchOut);
        CHECK(searchOut.str().find("Max Verstappen") != std::string::npos);
        CHECK(searchOut.str().find("Oliver Bearman") != std::string::npos);
    }

    {
        std::istringstream in("   \n");
        std::ostringstream searchOut;
        searchDriversByName(drivers, in, searchOut);
        CHECK(searchOut.str().find("Please enter at least one letter.") != std::string::npos);
    }

    {
        std::istringstream in("Senna\n");
        std::ostringstream searchOut;
        searchDriversByName(drivers, in, searchOut);
        CHECK(searchOut.str().find("No driver name matched") != std::string::npos);
    }

    {
        std::istringstream in("  ferrari \n");
        std::ostringstream teamOut;
        showDriversForTeam(drivers, in, teamOut);
        CHECK(teamOut.str().find("Charles Leclerc") != std::string::npos);
        CHECK(teamOut.str().find("Lewis Hamilton") != std::string::npos);
        CHECK(teamOut.str().find("George Russell") == std::string::npos);
    }

    {
        std::istringstream in("   \n");
        std::ostringstream teamOut;
        showDriversForTeam(drivers, in, teamOut);
        CHECK(teamOut.str().find("Please enter a team name.") != std::string::npos);
    }

    {
        std::istringstream in("Toyota\n");
        std::ostringstream teamOut;
        showDriversForTeam(drivers, in, teamOut);
        CHECK(teamOut.str().find("No team matched") != std::string::npos);
    }
}

void testSortingLeaderAndSummary() {
    std::vector<Driver> drivers;
    std::ostringstream out;
    std::ostringstream err;
    CHECK(loadDriversFromCsv(drivers, "drivers.csv", out, err));

    std::ostringstream sortOut;
    sortDriversBySeasonPoints(drivers, sortOut);
    CHECK(drivers.front().getName() == "Kimi Antonelli");
    // Tied at 188 pts: Norris (2 wins) must rank ahead of Verstappen (1 win).
    CHECK(drivers[4].getName() == "Lando Norris");
    CHECK(drivers[5].getName() == "Max Verstappen");

    std::ostringstream leaderOut;
    showSeasonPointsLeader(drivers, leaderOut);
    CHECK(leaderOut.str().find("Kimi Antonelli") != std::string::npos);

    std::ostringstream summaryOut;
    showCurrentGridSummary(drivers, summaryOut);
    CHECK(summaryOut.str().find("Active drivers: 22") != std::string::npos);
    CHECK(summaryOut.str().find("Teams: 11") != std::string::npos);
    CHECK(summaryOut.str().find("Season points: 1795") != std::string::npos);
    CHECK(summaryOut.str().find("Season wins: 16") != std::string::npos);
    CHECK(summaryOut.str().find("Season podiums: 48") != std::string::npos);
    CHECK(summaryOut.str().find("World Champions: 4") != std::string::npos);
    CHECK(summaryOut.str().find("Points leader: Kimi Antonelli (320 points)") != std::string::npos);

    // Overflow-safe summary calculation check with INT_MAX-scale values.
    std::vector<Driver> largeDrivers = {
        Driver(1, "Driver One", "Team A", "Country A", 2000000000, 2000000000, 2000000000, 2000000000),
        Driver(2, "Driver Two", "Team B", "Country B", 2000000000, 2000000000, 2000000000, 2000000000)
    };
    std::ostringstream largeSummary;
    showCurrentGridSummary(largeDrivers, largeSummary);
    CHECK(largeSummary.str().find("Season points: 4000000000") != std::string::npos);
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
    CHECK(exitCode == 0);
    CHECK(out.str().find("Loaded 0 drivers.") != std::string::npos);
    CHECK(out.str().find("No drivers loaded.") != std::string::npos);
    CHECK(out.str().find("There are no drivers to show.") != std::string::npos);
    CHECK(out.str().find("No drivers loaded. Summary is unavailable.") != std::string::npos);
    CHECK(out.str().find("Please enter a number from 1 to 19.") != std::string::npos);
    CHECK(out.str().find("Goodbye!") != std::string::npos);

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

    std::cout << "All drivers tests passed!\n";
    return 0;
}
