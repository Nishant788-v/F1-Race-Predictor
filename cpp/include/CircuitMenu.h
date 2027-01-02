#pragma once

#include "Circuit.h"
#include <iostream>
#include <vector>

void showAllCircuits(const std::vector<Circuit>& circuits, std::ostream& out = std::cout);
void searchCircuitsByName(const std::vector<Circuit>& circuits,
                          std::istream& in = std::cin,
                          std::ostream& out = std::cout);
void showCircuitsForCountry(const std::vector<Circuit>& circuits,
                            std::istream& in = std::cin,
                            std::ostream& out = std::cout);
void sortCircuitsByLength(std::vector<Circuit>& circuits,
                          std::istream& in = std::cin,
                          std::ostream& out = std::cout);
const Circuit* findLongestCircuit(const std::vector<Circuit>& circuits);
const Circuit* findShortestCircuit(const std::vector<Circuit>& circuits);
void showLongestAndShortestCircuits(const std::vector<Circuit>& circuits,
                                    std::ostream& out = std::cout);
void showCircuitSummary(const std::vector<Circuit>& circuits, std::ostream& out = std::cout);
