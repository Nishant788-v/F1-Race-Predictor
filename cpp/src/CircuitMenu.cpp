#include "CircuitMenu.h"
#include "Validation.h"
#include <algorithm>
#include <iomanip>

void showAllCircuits(const std::vector<Circuit>& circuits, std::ostream& out) {
    if (circuits.empty()) {
        out << "No circuits loaded.\n";
        return;
    }

    for (const Circuit& circuit : circuits) {
        circuit.display(out);
    }
}

void searchCircuitsByName(const std::vector<Circuit>& circuits,
                          std::istream& in,
                          std::ostream& out) {
    if (circuits.empty()) {
        out << "No circuits loaded to search.\n";
        return;
    }

    std::string searchText;
    out << "Enter a full or partial circuit name: ";
    if (!std::getline(in, searchText)) {
        return;
    }
    searchText = toLowercase(trim(searchText));

    if (searchText.empty()) {
        out << "Please enter at least one letter.\n";
        return;
    }

    bool found = false;
    for (const Circuit& circuit : circuits) {
        if (toLowercase(circuit.getCircuitName()).find(searchText) != std::string::npos) {
            circuit.display(out);
            found = true;
        }
    }

    if (!found) {
        out << "No circuit name matched that search.\n";
    }
}

void showCircuitsForCountry(const std::vector<Circuit>& circuits,
                            std::istream& in,
                            std::ostream& out) {
    if (circuits.empty()) {
        out << "No circuits loaded to filter.\n";
        return;
    }

    std::string countrySearch;
    out << "Enter a country name (for example, Italy or United States): ";
    if (!std::getline(in, countrySearch)) {
        return;
    }
    countrySearch = toLowercase(trim(countrySearch));

    if (countrySearch.empty()) {
        out << "Please enter a country name.\n";
        return;
    }

    bool found = false;
    for (const Circuit& circuit : circuits) {
        if (toLowercase(circuit.getCountry()) == countrySearch) {
            circuit.display(out);
            found = true;
        }
    }

    if (!found) {
        out << "No circuits matched that country. Enter the country's full name.\n";
    }
}

void sortCircuitsByLength(std::vector<Circuit>& circuits,
                          std::istream& in,
                          std::ostream& out) {
    if (circuits.empty()) {
        out << "No circuits loaded to sort.\n";
        return;
    }

    std::string orderInput;
    out << "Choose sort order (1 = ascending, 2 = descending): ";
    if (!std::getline(in, orderInput)) {
        return;
    }
    std::string normalizedOrder = toLowercase(trim(orderInput));

    bool ascending = false;
    if (normalizedOrder == "1" || normalizedOrder == "asc" || normalizedOrder == "ascending") {
        ascending = true;
    } else if (normalizedOrder == "2" || normalizedOrder == "desc" || normalizedOrder == "descending") {
        ascending = false;
    } else {
        out << "Invalid sort order. Enter 1 (ascending) or 2 (descending).\n";
        return;
    }

    std::sort(circuits.begin(), circuits.end(),
              [ascending](const Circuit& first, const Circuit& second) {
                  if (first.getTrackLengthKm() != second.getTrackLengthKm()) {
                      return ascending ? (first.getTrackLengthKm() < second.getTrackLengthKm())
                                       : (first.getTrackLengthKm() > second.getTrackLengthKm());
                  }
                  return first.getCircuitName() < second.getCircuitName();
              });

    out << "Circuits sorted by track length (" << (ascending ? "shortest to longest" : "longest to shortest") << "):\n";
    showAllCircuits(circuits, out);
}

const Circuit* findLongestCircuit(const std::vector<Circuit>& circuits) {
    if (circuits.empty()) {
        return nullptr;
    }

    const Circuit* longest = &circuits[0];
    for (const Circuit& circuit : circuits) {
        if (circuit.getTrackLengthKm() > longest->getTrackLengthKm() ||
            (circuit.getTrackLengthKm() == longest->getTrackLengthKm() &&
             circuit.getCircuitName() < longest->getCircuitName())) {
            longest = &circuit;
        }
    }
    return longest;
}

const Circuit* findShortestCircuit(const std::vector<Circuit>& circuits) {
    if (circuits.empty()) {
        return nullptr;
    }

    const Circuit* shortest = &circuits[0];
    for (const Circuit& circuit : circuits) {
        if (circuit.getTrackLengthKm() < shortest->getTrackLengthKm() ||
            (circuit.getTrackLengthKm() == shortest->getTrackLengthKm() &&
             circuit.getCircuitName() < shortest->getCircuitName())) {
            shortest = &circuit;
        }
    }
    return shortest;
}

void showLongestAndShortestCircuits(const std::vector<Circuit>& circuits,
                                    std::ostream& out) {
    if (circuits.empty()) {
        out << "No circuits loaded.\n";
        return;
    }

    const Circuit* longest = findLongestCircuit(circuits);
    const Circuit* shortest = findShortestCircuit(circuits);

    out << "Longest circuit:\n";
    longest->display(out);
    out << "Shortest circuit:\n";
    shortest->display(out);
}

void showCircuitSummary(const std::vector<Circuit>& circuits, std::ostream& out) {
    if (circuits.empty()) {
        out << "No circuits loaded. Summary is unavailable.\n";
        return;
    }

    double totalLengthKm = 0.0;
    std::vector<std::string> countries;

    for (const Circuit& circuit : circuits) {
        totalLengthKm += circuit.getTrackLengthKm();

        std::string countryKey = toLowercase(circuit.getCountry());
        if (std::find(countries.begin(), countries.end(), countryKey) == countries.end()) {
            countries.push_back(countryKey);
        }
    }

    double averageLengthKm = totalLengthKm / static_cast<double>(circuits.size());
    const Circuit* longest = findLongestCircuit(circuits);
    const Circuit* shortest = findShortestCircuit(circuits);

    std::ios::fmtflags oldFlags = out.flags();
    std::streamsize oldPrecision = out.precision();

    out << std::fixed << std::setprecision(3)
        << "Circuit summary (2026 F1 calendar):\n"
        << "Total circuits: " << circuits.size() << '\n'
        << "Countries represented: " << countries.size() << '\n'
        << "Average track length: " << averageLengthKm << " km\n"
        << "Longest circuit: " << longest->getCircuitName()
        << " (" << longest->getTrackLengthKm() << " km)\n"
        << "Shortest circuit: " << shortest->getCircuitName()
        << " (" << shortest->getTrackLengthKm() << " km)\n";

    out.flags(oldFlags);
    out.precision(oldPrecision);
}
