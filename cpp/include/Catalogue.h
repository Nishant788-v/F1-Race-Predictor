#pragma once

#include "Circuit.h"
#include "Driver.h"
#include <iostream>
#include <vector>

bool loadDriversFromCsv(std::vector<Driver>& drivers,
                        const std::string& filename = "drivers.csv",
                        std::ostream& out = std::cout,
                        std::ostream& err = std::cerr);
bool loadCircuitsFromCsv(std::vector<Circuit>& circuits,
                         const std::string& filename = "circuits.csv",
                         std::ostream& out = std::cout,
                         std::ostream& err = std::cerr);
