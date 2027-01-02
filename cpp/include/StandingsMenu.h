#pragma once

#include "Standings.h"
#include "Updater.h"
#include <iostream>
#include <vector>

void updateChampionshipData(const std::string& dataDir,
                            std::vector<LiveDriverStanding>& liveDrivers,
                            std::vector<LiveConstructorStanding>& liveConstructors,
                            std::vector<CompletedRaceSummary>& completedRaces,
                            StandingsMetadata& metadata,
                            std::istream& in,
                            std::ostream& out,
                            std::ostream& err,
                            const UpdateRunner& runner);
void showLiveDriverStandings(const std::vector<LiveDriverStanding>& standings,
                             const StandingsMetadata& metadata,
                             std::ostream& out = std::cout);
void showLiveConstructorStandings(const std::vector<LiveConstructorStanding>& standings,
                                  const StandingsMetadata& metadata,
                                  std::ostream& out = std::cout);
void showCompletedRaceResults(const std::vector<CompletedRaceSummary>& races,
                              std::ostream& out = std::cout);
void showLastUpdateInfo(const StandingsMetadata& metadata, std::ostream& out = std::cout);
