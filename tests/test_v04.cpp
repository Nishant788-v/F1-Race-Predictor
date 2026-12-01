#include <cassert>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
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

std::vector<std::string> splitCsvRow(const std::string& line);
bool isValidSeasonInput(const std::string& rawSeason, std::string& normalizedSeason);
bool loadLiveDriverStandingsFromCsv(std::vector<LiveDriverStanding>& standings,
                                    const std::string& filename,
                                    std::ostream& out,
                                    std::ostream& err,
                                    bool quietIfMissing);
bool loadLiveConstructorStandingsFromCsv(std::vector<LiveConstructorStanding>& standings,
                                         const std::string& filename,
                                         std::ostream& out,
                                         std::ostream& err,
                                         bool quietIfMissing);
bool loadCompletedRacesFromCsv(std::vector<CompletedRaceSummary>& races,
                               const std::string& filename,
                               std::ostream& out,
                               std::ostream& err,
                               bool quietIfMissing);
bool loadStandingsMetadataFromJson(StandingsMetadata& metadata, const std::string& filename);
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

void testQuotedCsvAndSeasonValidation() {
    std::vector<std::string> fields = splitCsvRow("1,\"Red Bull, Inc\",\"Quote \"\"Test\"\"\",42.5");
    assert(fields.size() == 4);
    assert(fields[0] == "1");
    assert(fields[1] == "Red Bull, Inc");
    assert(fields[2] == "Quote \"Test\"");
    assert(fields[3] == "42.5");

    std::string normalized;
    assert(isValidSeasonInput("", normalized) && normalized == "current");
    assert(isValidSeasonInput(" CURRENT ", normalized) && normalized == "current");
    assert(isValidSeasonInput("2025", normalized) && normalized == "2025");
    assert(!isValidSeasonInput("2025;echo", normalized));
    assert(!isValidSeasonInput("1949", normalized));
    assert(!isValidSeasonInput("abc", normalized));
}

void testLiveStandingsAndInvalidRecords() {
    const std::string driverCsv = "test_v04_drivers.csv";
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
    assert(loadLiveDriverStandingsFromCsv(drivers, driverCsv, out, err, false));
    assert(drivers.size() == 2);
    assert(drivers[0].driverName == "Andrea Kimi Antonelli");
    assert(std::fabs(drivers[1].points - 18.5) < 1e-6);
    assert(err.str().find("Skipping line 4") != std::string::npos);
    assert(err.str().find("Skipping line 5") != std::string::npos);
    assert(err.str().find("Skipping line 6") != std::string::npos);
    assert(err.str().find("Skipping line 7") != std::string::npos);
    assert(err.str().find("Skipping line 8") != std::string::npos);
    std::remove(driverCsv.c_str());

    const std::string constructorCsv = "test_v04_constructors.csv";
    writeTempFile(
        constructorCsv,
        "position,constructor_id,team,nationality,points,wins,season,round\n"
        "1,mercedes,Mercedes,German,709,13,2026,22\n"
        "2,red_bull,Red Bull,Austrian,-5,4,2026,22\n"
        "3,ferrari,Ferrari,Italian,1,0,2026,not_a_round\n");

    std::vector<LiveConstructorStanding> constructors;
    out.str("");
    err.str("");
    assert(loadLiveConstructorStandingsFromCsv(constructors, constructorCsv, out, err, false));
    assert(constructors.size() == 1);
    assert(constructors[0].team == "Mercedes");
    assert(err.str().find("Skipping line 4") != std::string::npos);
    std::remove(constructorCsv.c_str());

    const std::string metaJson = "test_v04_metadata.json";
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
    assert(loadStandingsMetadataFromJson(meta, metaJson));
    assert(meta.season == "2026");
    assert(meta.round == "22");
    assert(meta.driverCount == 25);
    assert(meta.constructorCount == 11);
    assert(meta.lastUpdatedUtc == "2026-12-01T07:25:22Z");
    std::remove(metaJson.c_str());
}

void testGeneratedRealDataFilesReadable() {
    std::vector<LiveDriverStanding> drivers;
    std::vector<LiveConstructorStanding> constructors;
    std::vector<CompletedRaceSummary> races;
    StandingsMetadata meta;
    std::ostringstream out;
    std::ostringstream err;

    assert(loadLiveDriverStandingsFromCsv(drivers, "data/live_driver_standings.csv", out, err, false));
    assert(loadLiveConstructorStandingsFromCsv(constructors, "data/live_constructor_standings.csv", out, err, false));
    assert(loadCompletedRacesFromCsv(races, "data/race_results/completed_races.csv", out, err, false));
    assert(loadStandingsMetadataFromJson(meta, "data/standings_metadata.json"));
    assert(err.str().empty());
    assert(!drivers.empty());
    assert(!constructors.empty());
    assert(!races.empty());
    assert(meta.loaded);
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
            assert(season == "2025");
            return 1;
        };

        int exitCode = runApplication(
            in, out, err, "drivers.csv", "circuits.csv", "missing_v04_data", failingRunner);
        assert(exitCode == 0);
        assert(runnerCalled);
        assert(out.str().find("No live driver standings loaded.") != std::string::npos);
        assert(out.str().find("No live constructor standings loaded.") != std::string::npos);
        assert(out.str().find("No completed race results loaded.") != std::string::npos);
        assert(out.str().find("No successful API update recorded yet.") != std::string::npos);
        assert(out.str().find("Invalid season.") != std::string::npos);
        assert(out.str().find("Failed to update championship data from the API. Existing local CSV data remains available.") != std::string::npos);
        // Existing V0.2 and V0.3 options still work cleanly!
        assert(out.str().find("Kimi Antonelli") != std::string::npos);
        assert(out.str().find("Circuit de Spa-Francorchamps") != std::string::npos);
    }

    // 2) Successful update reloads live standings and metadata, and options 15-18 display them.
    {
        std::istringstream in("14\n2026\n15\n16\n17\n18\n19\n");
        std::ostringstream out;
        std::ostringstream err;

        UpdateRunner successRunner = [](const std::string& season, const std::string&) {
            assert(season == "2026");
            return 0;
        };

        int exitCode = runApplication(
            in, out, err, "drivers.csv", "circuits.csv", "data", successRunner);
        assert(exitCode == 0);
        assert(out.str().find("Successfully updated season") != std::string::npos);
        assert(out.str().find("Current Driver Standings") != std::string::npos);
        assert(out.str().find("Current Constructor Standings") != std::string::npos);
        assert(out.str().find("Completed Race Results") != std::string::npos);
        assert(out.str().find("Last Successful API Update:") != std::string::npos);
        assert(out.str().find("https://api.jolpi.ca/ergast/f1/") != std::string::npos);
    }
}

} // namespace

int main() {
    testQuotedCsvAndSeasonValidation();
    testLiveStandingsAndInvalidRecords();
    testGeneratedRealDataFilesReadable();
    testMenuFallbackAndUpdateFlow();

    std::cout << "All V0.4 C++ automated tests passed!\n";
    return 0;
}
