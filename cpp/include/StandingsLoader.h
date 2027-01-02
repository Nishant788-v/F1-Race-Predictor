#pragma once

#include "Standings.h"
#include <iostream>
#include <vector>

bool loadLiveDriverStandingsFromCsv(std::vector<LiveDriverStanding>& standings,
                                    const std::string& filename,
                                    std::ostream& out,
                                    std::ostream& err,
                                    bool quietIfMissing = false);
bool loadLiveConstructorStandingsFromCsv(std::vector<LiveConstructorStanding>& standings,
                                         const std::string& filename,
                                         std::ostream& out,
                                         std::ostream& err,
                                         bool quietIfMissing = false);
bool loadCompletedRacesFromCsv(std::vector<CompletedRaceSummary>& races,
                               const std::string& filename,
                               std::ostream& out,
                               std::ostream& err,
                               bool quietIfMissing = false);
bool loadStandingsMetadataFromJson(StandingsMetadata& metadata, const std::string& filename);
void loadAllLiveData(const std::string& dataDir,
                     std::vector<LiveDriverStanding>& liveDrivers,
                     std::vector<LiveConstructorStanding>& liveConstructors,
                     std::vector<CompletedRaceSummary>& completedRaces,
                     StandingsMetadata& metadata,
                     std::ostream& out,
                     std::ostream& err,
                     bool quietIfMissing);
