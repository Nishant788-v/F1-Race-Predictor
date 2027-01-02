#include "Csv.h"
#include "Validation.h"
#include <cctype>

namespace {
std::string joinExpectedColumns(const std::vector<std::string>& columns) {
    std::string result;
    for (std::size_t i = 0; i < columns.size(); ++i) {
        if (i > 0) {
            result += ',';
        }
        result += columns[i];
    }
    return result;
}

bool matchesExpectedHeader(const std::vector<std::string>& columns,
                           const std::vector<std::string>& expectedColumns) {
    if (columns.size() != expectedColumns.size()) {
        return false;
    }

    for (std::size_t i = 0; i < expectedColumns.size(); ++i) {
        if (toLowercase(columns[i]) != expectedColumns[i]) {
            return false;
        }
    }

    return true;
}

} // namespace

bool trySplitCsvRow(const std::string& line, std::vector<std::string>& fields) {
    fields.clear();
    std::string current;
    bool inQuotes = false;
    bool quotedFieldClosed = false;

    for (std::size_t i = 0; i < line.size(); ++i) {
        char ch = line[i];
        if (inQuotes) {
            if (ch == '"') {
                if (i + 1 < line.size() && line[i + 1] == '"') {
                    current.push_back('"');
                    ++i;
                } else {
                    inQuotes = false;
                    quotedFieldClosed = true;
                }
            } else {
                current.push_back(ch);
            }
        } else if (quotedFieldClosed) {
            if (ch == ',') {
                fields.push_back(trim(current));
                current.clear();
                quotedFieldClosed = false;
            } else if (!std::isspace(static_cast<unsigned char>(ch))) {
                return false;
            }
        } else {
            if (ch == '"' && trim(current).empty()) {
                current.clear();
                inQuotes = true;
            } else if (ch == '"') {
                return false;
            } else if (ch == ',') {
                fields.push_back(trim(current));
                current.clear();
            } else {
                current.push_back(ch);
            }
        }
    }

    if (inQuotes) {
        fields.clear();
        return false;
    }
    fields.push_back(trim(current));
    return true;
}

std::vector<std::string> splitCsvRow(const std::string& line) {
    std::vector<std::string> fields;
    if (!trySplitCsvRow(line, fields)) {
        fields.clear();
    }
    return fields;
}

CsvHeaderStatus openCsvAndValidateHeader(
    std::ifstream& inputFile,
    const std::string& filename,
    const std::vector<std::string>& expectedColumns,
    const std::string& recordLabel,
    int& lineNumber,
    std::ostream& out,
    std::ostream& err,
    bool suppressMissingError) {
    inputFile.open(filename);
    if (!inputFile) {
        if (!suppressMissingError) {
            err << "Could not open " << filename
                << ". Run the program from a folder that contains it.\n";
        }
        return CsvHeaderStatus::OpenFailed;
    }

    std::string headerLine;
    if (!std::getline(inputFile, headerLine)) {
        out << filename << " is empty. Loaded 0 " << recordLabel << ".\n";
        return CsvHeaderStatus::EmptyFile;
    }

    // Strip UTF-8 BOM if present at the start of the file.
    if (headerLine.size() >= 3 &&
        static_cast<unsigned char>(headerLine[0]) == 0xEF &&
        static_cast<unsigned char>(headerLine[1]) == 0xBB &&
        static_cast<unsigned char>(headerLine[2]) == 0xBF) {
        headerLine.erase(0, 3);
    }

    lineNumber = 1;
    while (trim(headerLine).empty()) {
        if (!std::getline(inputFile, headerLine)) {
            out << filename << " is empty. Loaded 0 " << recordLabel << ".\n";
            return CsvHeaderStatus::EmptyFile;
        }
        ++lineNumber;
    }

    std::vector<std::string> headerColumns = splitCsvRow(headerLine);
    if (!matchesExpectedHeader(headerColumns, expectedColumns)) {
        err << "Invalid CSV header format in " << filename
            << ". Expected: " << joinExpectedColumns(expectedColumns) << '\n';
        return CsvHeaderStatus::InvalidHeader;
    }

    return CsvHeaderStatus::Ready;
}
