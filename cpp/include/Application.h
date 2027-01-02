#pragma once

#include "Updater.h"
#include <iostream>

int runApplication(std::istream& in = std::cin,
                   std::ostream& out = std::cout,
                   std::ostream& err = std::cerr,
                   const std::string& driversFilename = "drivers.csv",
                   const std::string& circuitsFilename = "circuits.csv",
                   const std::string& dataDir = "data",
                   const UpdateRunner& updateRunner = defaultPythonUpdateRunner);
