#pragma once

#include <string>

std::string trim(const std::string& text);
std::string toLowercase(const std::string& text);
bool parseNonNegativeInt(const std::string& text, int& value);
bool parsePositiveInt(const std::string& text, int& value);
bool parseNonNegativeDouble(const std::string& text, double& value);
bool parsePositiveDouble(const std::string& text, double& value);
bool isValidSeasonInput(const std::string& rawSeason, std::string& normalizedSeason);
