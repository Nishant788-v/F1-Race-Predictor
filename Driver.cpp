#include "Driver.h"

#include <iostream>

Driver::Driver(int id, const std::string& name, const std::string& team,
               int points, int wins, int podiums)
    : id(id), name(name), team(team), points(points), wins(wins), podiums(podiums) {}

int Driver::getId() const {
    return id;
}

const std::string& Driver::getName() const {
    return name;
}

const std::string& Driver::getTeam() const {
    return team;
}

int Driver::getPoints() const {
    return points;
}

int Driver::getWins() const {
    return wins;
}

int Driver::getPodiums() const {
    return podiums;
}

void Driver::display() const {
    std::cout << "ID: " << id
              << " | Name: " << name
              << " | Team: " << team
              << " | Points: " << points
              << " | Wins: " << wins
              << " | Podiums: " << podiums << '\n';
}
