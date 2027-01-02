#pragma once

#include <fstream>
#include <string>
#include <vector>

enum class CsvHeaderStatus {
    OpenFailed,
    EmptyFile,
    InvalidHeader,
    Ready
};

bool trySplitCsvRow(const std::string& line, std::vector<std::string>& fields);
std::vector<std::string> splitCsvRow(const std::string& line);
CsvHeaderStatus openCsvAndValidateHeader(
    std::ifstream& inputFile,
    const std::string& filename,
    const std::vector<std::string>& expectedColumns,
    const std::string& recordLabel,
    int& lineNumber,
    std::ostream& out,
    std::ostream& err,
    bool suppressMissingError = false);
