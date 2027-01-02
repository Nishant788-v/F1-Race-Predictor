#pragma once

#include <string>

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
