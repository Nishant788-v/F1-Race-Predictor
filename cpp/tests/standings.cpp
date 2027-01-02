#include "TestSupport.h"
#include "Application.h"
#include "Csv.h"
#include "Validation.h"
#include "StandingsLoader.h"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace {

void testQuotedCsvAndSeasonValidation() {
    std::vector<std::string> fields = splitCsvRow("1,\"Red Bull, Inc\",\"Quote \"\"Test\"\"\",42.5");
    CHECK(fields.size() == 4);
    CHECK(fields[0] == "1");
    CHECK(fields[1] == "Red Bull, Inc");
    CHECK(fields[2] == "Quote \"Test\"");
    CHECK(fields[3] == "42.5");

    std::string normalized;
    CHECK(isValidSeasonInput("", normalized) && normalized == "current");
    CHECK(isValidSeasonInput(" CURRENT ", normalized) && normalized == "current");
    CHECK(isValidSeasonInput("2025", normalized) && normalized == "2025");
    CHECK(!isValidSeasonInput("2025;echo", normalized));
    CHECK(!isValidSeasonInput("1949", normalized));
    CHECK(!isValidSeasonInput("abc", normalized));
}

void testLiveStandingsAndInvalidRecords() {
    const std::string driverCsv = "test_standings_drivers.csv";
    writeTempFile(
        driverCsv,
        "position,number,code,driver_name,team,nationality,points,wins,season,round\n"
        "1,12,ANT,Andrea Kimi Antonelli,Mercedes,Italian,427,10,2026,22\n"
        "2,3,VER,Max Verstappen,Red Bull,Dutch,18.5,1,2021,12\n"
        "bad,10,GAS,Pierre Gasly,Alpine,French,52,0,2026,22\n"
        "3,10,GAS,,Alpine,French,52,0,2026,22\n"
        "4,10,GAS,Pierre Gasly,Alpine\n"
        "5,10,GAS,\"Pierre Gasly,Alpine,French,52,0,2026,22\n"
        "6,10,GAS,Pierre Gasly,Alpine,French,52,0,2026,not_a_round\n");

    std::vector<LiveDriverStanding> drivers;
    std::ostringstream out;
    std::ostringstream err;
    CHECK(loadLiveDriverStandingsFromCsv(drivers, driverCsv, out, err, false));
    CHECK(drivers.size() == 2);
    CHECK(drivers[0].driverName == "Andrea Kimi Antonelli");
    CHECK(std::fabs(drivers[1].points - 18.5) < 1e-6);
    CHECK(err.str().find("Skipping line 4") != std::string::npos);
    CHECK(err.str().find("Skipping line 5") != std::string::npos);
    CHECK(err.str().find("Skipping line 6") != std::string::npos);
    CHECK(err.str().find("Skipping line 7") != std::string::npos);
    CHECK(err.str().find("Skipping line 8") != std::string::npos);
    std::remove(driverCsv.c_str());

    const std::string constructorCsv = "test_standings_constructors.csv";
    writeTempFile(
        constructorCsv,
        "position,constructor_id,team,nationality,points,wins,season,round\n"
        "1,mercedes,Mercedes,German,709,13,2026,22\n"
        "2,red_bull,Red Bull,Austrian,-5,4,2026,22\n"
        "3,ferrari,Ferrari,Italian,1,0,2026,not_a_round\n");

    std::vector<LiveConstructorStanding> constructors;
    out.str("");
    err.str("");
    CHECK(loadLiveConstructorStandingsFromCsv(constructors, constructorCsv, out, err, false));
    CHECK(constructors.size() == 1);
    CHECK(constructors[0].team == "Mercedes");
    CHECK(err.str().find("Skipping line 4") != std::string::npos);
    std::remove(constructorCsv.c_str());

    const std::string metaJson = "test_standings_metadata.json";
    writeTempFile(
        metaJson,
        "{\n"
        "  \"api_source\": \"https://api.jolpi.ca/ergast/f1/\",\n"
        "  \"requested_season\": \"2026\",\n"
        "  \"season\": \"2026\",\n"
        "  \"round\": \"22\",\n"
        "  \"driver_count\": 25,\n"
        "  \"constructor_count\": 11,\n"
        "  \"calendar_race_count\": 23,\n"
        "  \"completed_races_count\": 22,\n"
        "  \"last_updated_utc\": \"2026-12-01T07:25:22Z\"\n"
        "}\n");

    StandingsMetadata meta;
    CHECK(loadStandingsMetadataFromJson(meta, metaJson));
    CHECK(meta.season == "2026");
    CHECK(meta.round == "22");
    CHECK(meta.driverCount == 25);
    CHECK(meta.constructorCount == 11);
    CHECK(meta.lastUpdatedUtc == "2026-12-01T07:25:22Z");
    std::remove(metaJson.c_str());
}

void testGeneratedRealDataFilesReadable() {
    std::vector<LiveDriverStanding> drivers;
    std::vector<LiveConstructorStanding> constructors;
    std::vector<CompletedRaceSummary> races;
    StandingsMetadata meta;
    std::ostringstream out;
    std::ostringstream err;

    CHECK(loadLiveDriverStandingsFromCsv(drivers, "data/live_driver_standings.csv", out, err, false));
    CHECK(loadLiveConstructorStandingsFromCsv(constructors, "data/live_constructor_standings.csv", out, err, false));
    CHECK(loadCompletedRacesFromCsv(races, "data/race_results/completed_races.csv", out, err, false));
    CHECK(loadStandingsMetadataFromJson(meta, "data/standings_metadata.json"));
    CHECK(err.str().empty());
    CHECK(!drivers.empty());
    CHECK(!constructors.empty());
    CHECK(!races.empty());
    CHECK(meta.loaded);
}

void testMenuFallbackAndUpdateFlow() {
    // 1) Missing live data + failed update still preserves local V0.2/V0.3 features.
    {
        std::istringstream in("15\n16\n17\n18\n14\nbad_season\n14\n2025\n4\n12\n19\n");
        std::ostringstream out;
        std::ostringstream err;

        bool runnerCalled = false;
        UpdateRunner failingRunner = [&runnerCalled](const std::string& season, const std::string&) {
            runnerCalled = true;
            CHECK(season == "2025");
            return 1;
        };

        int exitCode = runApplication(
            in, out, err, "drivers.csv", "circuits.csv", "missing_v04_data", failingRunner);
        CHECK(exitCode == 0);
        CHECK(runnerCalled);
        CHECK(out.str().find("No live driver standings loaded.") != std::string::npos);
        CHECK(out.str().find("No live constructor standings loaded.") != std::string::npos);
        CHECK(out.str().find("No completed race results loaded.") != std::string::npos);
        CHECK(out.str().find("No successful API update recorded yet.") != std::string::npos);
        CHECK(out.str().find("Invalid season.") != std::string::npos);
        CHECK(out.str().find("Failed to update championship data from the API. Existing local CSV data remains available.") != std::string::npos);
        // Existing V0.2 and V0.3 options still work cleanly!
        CHECK(out.str().find("Kimi Antonelli") != std::string::npos);
        CHECK(out.str().find("Circuit de Spa-Francorchamps") != std::string::npos);
    }

    // 2) Successful update reloads live standings and metadata, and options 15-18 display them.
    {
        std::istringstream in("14\n2026\n15\n16\n17\n18\n19\n");
        std::ostringstream out;
        std::ostringstream err;

        UpdateRunner successRunner = [](const std::string& season, const std::string&) {
            CHECK(season == "2026");
            return 0;
        };

        int exitCode = runApplication(
            in, out, err, "drivers.csv", "circuits.csv", "data", successRunner);
        CHECK(exitCode == 0);
        CHECK(out.str().find("Successfully updated season") != std::string::npos);
        CHECK(out.str().find("Current Driver Standings") != std::string::npos);
        CHECK(out.str().find("Current Constructor Standings") != std::string::npos);
        CHECK(out.str().find("Completed Race Results") != std::string::npos);
        CHECK(out.str().find("Last Successful API Update:") != std::string::npos);
        CHECK(out.str().find("https://api.jolpi.ca/ergast/f1/") != std::string::npos);
    }
}

} // namespace

int main() {
    testQuotedCsvAndSeasonValidation();
    testLiveStandingsAndInvalidRecords();
    testGeneratedRealDataFilesReadable();
    testMenuFallbackAndUpdateFlow();

    std::cout << "All standings tests passed!\n";
    return 0;
}
