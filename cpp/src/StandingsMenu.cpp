#include "StandingsMenu.h"
#include "StandingsLoader.h"
#include "Validation.h"
#include <cmath>
#include <iomanip>
#include <sstream>

namespace {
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

} // namespace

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
                             std::ostream& out) {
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
                                  std::ostream& out) {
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
                              std::ostream& out) {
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

void showLastUpdateInfo(const StandingsMetadata& metadata, std::ostream& out) {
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
