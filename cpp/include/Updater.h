#pragma once

#include <functional>
#include <string>

using UpdateRunner = std::function<int(const std::string& season, const std::string& dataDir)>;
int defaultPythonUpdateRunner(const std::string& season, const std::string& dataDir);
