#include "Application.h"
#include "Catalogue.h"
#include "CircuitMenu.h"
#include "DriverMenu.h"
#include "StandingsLoader.h"
#include "StandingsMenu.h"
#include "Validation.h"

namespace {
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

} // namespace

int runApplication(std::istream& in,
                   std::ostream& out,
                   std::ostream& err,
                   const std::string& driversFilename,
                   const std::string& circuitsFilename,
                   const std::string& dataDir,
                   const UpdateRunner& updateRunner) {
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
