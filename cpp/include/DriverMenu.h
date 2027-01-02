#pragma once

#include "Driver.h"
#include <iostream>
#include <vector>

void showAllDrivers(const std::vector<Driver>& drivers, std::ostream& out = std::cout);
void searchDriversByName(const std::vector<Driver>& drivers,
                         std::istream& in = std::cin,
                         std::ostream& out = std::cout);
void sortDriversBySeasonPoints(std::vector<Driver>& drivers, std::ostream& out = std::cout);
const Driver* findPointsLeader(const std::vector<Driver>& drivers);
void showSeasonPointsLeader(const std::vector<Driver>& drivers, std::ostream& out = std::cout);
void showWorldChampions(const std::vector<Driver>& drivers, std::ostream& out = std::cout);
void showDriversForTeam(const std::vector<Driver>& drivers,
                        std::istream& in = std::cin,
                        std::ostream& out = std::cout);
void showCurrentGridSummary(const std::vector<Driver>& drivers, std::ostream& out = std::cout);
