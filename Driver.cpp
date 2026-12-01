#include "Driver.h"

#include <iostream>

Driver::Driver(int number, const std::string& name, const std::string& team,
               const std::string& nationality, int seasonPoints, int seasonWins,
               int seasonPodiums, int worldChampionships)
    : number(number), name(name), team(team), nationality(nationality),
      seasonPoints(seasonPoints), seasonWins(seasonWins),
      seasonPodiums(seasonPodiums), worldChampionships(worldChampionships) {}

int Driver::getNumber() const {
    return number;
}

const std::string& Driver::getName() const {
    return name;
}

const std::string& Driver::getTeam() const {
    return team;
}

const std::string& Driver::getNationality() const {
    return nationality;
}

int Driver::getSeasonPoints() const {
    return seasonPoints;
}

int Driver::getSeasonWins() const {
    return seasonWins;
}

int Driver::getSeasonPodiums() const {
    return seasonPodiums;
}

int Driver::getWorldChampionships() const {
    return worldChampionships;
}

void Driver::display() const {
    display(std::cout);
}

void Driver::display(std::ostream& out) const {
    out << "#" << number
        << " | " << name
        << " | " << team
        << " | " << nationality
        << " | Season points: " << seasonPoints
        << " | Wins: " << seasonWins
        << " | Podiums: " << seasonPodiums
        << " | World titles: " << worldChampionships << '\n';
}
