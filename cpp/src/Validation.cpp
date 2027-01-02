#include "Validation.h"
#include <algorithm>
#include <cctype>
#include <cmath>
#include <stdexcept>

std::string trim(const std::string& text) {
    std::size_t start = 0;
    while (start < text.size() && std::isspace(static_cast<unsigned char>(text[start]))) {
        ++start;
    }

    std::size_t end = text.size();
    while (end > start && std::isspace(static_cast<unsigned char>(text[end - 1]))) {
        --end;
    }

    return text.substr(start, end - start);
}

std::string toLowercase(const std::string& text) {
    std::string lowercaseText = text;
    std::transform(lowercaseText.begin(), lowercaseText.end(), lowercaseText.begin(),
                   [](unsigned char character) {
                       return static_cast<char>(std::tolower(character));
                   });
    return lowercaseText;
}

bool parseNonNegativeInt(const std::string& text, int& value) {
    std::string trimmed = trim(text);
    if (trimmed.empty()) {
        return false;
    }

    for (unsigned char ch : trimmed) {
        if (!std::isdigit(ch)) {
            return false;
        }
    }

    try {
        value = std::stoi(trimmed);
        return true;
    } catch (const std::out_of_range&) {
        return false;
    }
}

bool parsePositiveInt(const std::string& text, int& value) {
    return parseNonNegativeInt(text, value) && value > 0;
}

bool parseNonNegativeDouble(const std::string& text, double& value) {
    std::string trimmed = trim(text);
    if (trimmed.empty()) {
        return false;
    }

    bool hasDigit = false;
    bool hasDecimalPoint = false;
    for (unsigned char ch : trimmed) {
        if (std::isdigit(ch)) {
            hasDigit = true;
        } else if (ch == '.' && !hasDecimalPoint) {
            hasDecimalPoint = true;
        } else {
            return false;
        }
    }

    if (!hasDigit) {
        return false;
    }

    try {
        std::size_t parsedChars = 0;
        double parsed = std::stod(trimmed, &parsedChars);
        if (parsedChars != trimmed.size() || !std::isfinite(parsed) || parsed < 0.0) {
            return false;
        }
        value = parsed;
        return true;
    } catch (const std::invalid_argument&) {
        return false;
    } catch (const std::out_of_range&) {
        return false;
    }
}

bool parsePositiveDouble(const std::string& text, double& value) {
    return parseNonNegativeDouble(text, value) && value > 0.0;
}

bool isValidSeasonInput(const std::string& rawSeason, std::string& normalizedSeason) {
    std::string cleaned = toLowercase(trim(rawSeason));
    if (cleaned.empty() || cleaned == "current") {
        normalizedSeason = "current";
        return true;
    }

    if (cleaned.size() != 4) {
        return false;
    }
    int year = 0;
    if (!parsePositiveInt(cleaned, year)) {
        return false;
    }
    if (year < 1950 || year > 2100) {
        return false;
    }
    normalizedSeason = cleaned;
    return true;
}
