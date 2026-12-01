#include <cassert>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "../Circuit.h"

using UpdateRunner = std::function<int(const std::string& season, const std::string& dataDir)>;

bool loadCircuitsFromCsv(std::vector<Circuit>& circuits,
                         const std::string& filename,
                         std::ostream& out,
                         std::ostream& err);
void showAllCircuits(const std::vector<Circuit>& circuits, std::ostream& out);
void searchCircuitsByName(const std::vector<Circuit>& circuits,
                          std::istream& in,
                          std::ostream& out);
void showCircuitsForCountry(const std::vector<Circuit>& circuits,
                            std::istream& in,
                            std::ostream& out);
void sortCircuitsByLength(std::vector<Circuit>& circuits,
                          std::istream& in,
                          std::ostream& out);
const Circuit* findLongestCircuit(const std::vector<Circuit>& circuits);
const Circuit* findShortestCircuit(const std::vector<Circuit>& circuits);
void showLongestAndShortestCircuits(const std::vector<Circuit>& circuits,
                                    std::ostream& out);
void showCircuitSummary(const std::vector<Circuit>& circuits, std::ostream& out);
int runApplication(std::istream& in,
                   std::ostream& out,
                   std::ostream& err,
                   const std::string& driversFilename,
                   const std::string& circuitsFilename,
                   const std::string& dataDir,
                   const UpdateRunner& updateRunner);

namespace {

void writeTempFile(const std::string& path, const std::string& content) {
    std::ofstream file(path, std::ios::binary);
    assert(file.is_open());
    file << content;
}

void testCircuitCsvLoadingRealDataset() {
    std::vector<Circuit> circuits;
    std::ostringstream out;
    std::ostringstream err;

    assert(loadCircuitsFromCsv(circuits, "circuits.csv", out, err));
    assert(err.str().empty());
    assert(circuits.size() == 23);
    assert(out.str().find("Loaded 23 circuits") != std::string::npos);

    const Circuit* longest = findLongestCircuit(circuits);
    const Circuit* shortest = findShortestCircuit(circuits);
    assert(longest != nullptr);
    assert(shortest != nullptr);
    assert(longest->getCircuitName() == "Circuit de Spa-Francorchamps");
    assert(std::fabs(longest->getTrackLengthKm() - 7.004) < 1e-6);
    assert(shortest->getCircuitName() == "Circuit de Monaco");
    assert(std::fabs(shortest->getTrackLengthKm() - 3.337) < 1e-6);
}

void testInvalidCircuitRecordsAndMissingFile() {
    std::vector<Circuit> circuits;
    std::ostringstream out;
    std::ostringstream err;

    assert(!loadCircuitsFromCsv(circuits, "missing_circuits.csv", out, err));
    assert(err.str().find("Could not open") != std::string::npos);

    const std::string badHeaderPath = "test_bad_circuit_header.csv";
    writeTempFile(badHeaderPath, "id,name,country\n1,Monza,Italy\n");
    out.str("");
    err.str("");
    assert(!loadCircuitsFromCsv(circuits, badHeaderPath, out, err));
    assert(err.str().find("Invalid CSV header format") != std::string::npos);
    std::remove(badHeaderPath.c_str());

    const std::string invalidRowsPath = "test_invalid_circuits.csv";
    writeTempFile(
        invalidRowsPath,
        "circuit_id,circuit_name,location,country,track_length_km,number_of_laps,race_distance_km,first_grand_prix\n"
        "1,Silverstone Circuit,Silverstone,United Kingdom,5.891,52,306.198,1950\n"
        "2,Incomplete Circuit,Monza\n"
        "3,Extra Col,Monza,Italy,5.793,53,306.720,1950,extra\n"
        "4,,Monza,Italy,5.793,53,306.720,1950\n"
        "5,Bad Length,Monza,Italy,5.793abc,53,306.720,1950\n"
        "6,Negative Length,Monza,Italy,-5.793,53,306.720,1950\n"
        "7,Zero Laps,Monza,Italy,5.793,0,306.720,1950\n"
        "8,Overflow Id,Monza,Italy,5.793,53,306.720,999999999999999\n"
        " 9 , Red Bull Ring , Spielberg , Austria , 4.318 , 71 , 306.452 , 1970 \n"
        "10,\"Unterminated Circuit,Monza,Italy,5.793,53,306.720,1950\n");

    out.str("");
    err.str("");
    assert(loadCircuitsFromCsv(circuits, invalidRowsPath, out, err));
    assert(circuits.size() == 2);
    assert(circuits[0].getCircuitName() == "Silverstone Circuit");
    assert(circuits[1].getCircuitName() == "Red Bull Ring");
    assert(err.str().find("Skipping line 3") != std::string::npos);
    assert(err.str().find("Skipping line 9") != std::string::npos);
    assert(err.str().find("Skipping line 10") == std::string::npos);
    assert(err.str().find("Skipping line 11") != std::string::npos);

    std::remove(invalidRowsPath.c_str());
}

void testCircuitSearchAndCountryFilter() {
    std::vector<Circuit> circuits;
    std::ostringstream out;
    std::ostringstream err;
    assert(loadCircuitsFromCsv(circuits, "circuits.csv", out, err));

    {
        std::istringstream in("mon\n");
        std::ostringstream searchOut;
        searchCircuitsByName(circuits, in, searchOut);
        assert(searchOut.str().find("Circuit de Monaco") != std::string::npos);
        assert(searchOut.str().find("Autodromo Nazionale Monza") != std::string::npos);
    }

    {
        std::istringstream in("   \n");
        std::ostringstream searchOut;
        searchCircuitsByName(circuits, in, searchOut);
        assert(searchOut.str().find("Please enter at least one letter.") != std::string::npos);
    }

    {
        std::istringstream in("Atlantis\n");
        std::ostringstream searchOut;
        searchCircuitsByName(circuits, in, searchOut);
        assert(searchOut.str().find("No circuit name matched") != std::string::npos);
    }

    {
        std::istringstream in("  united states \n");
        std::ostringstream filterOut;
        showCircuitsForCountry(circuits, in, filterOut);
        assert(filterOut.str().find("Miami International Autodrome") != std::string::npos);
        assert(filterOut.str().find("Circuit of The Americas") != std::string::npos);
        assert(filterOut.str().find("Las Vegas Strip Circuit") != std::string::npos);
        assert(filterOut.str().find("Silverstone Circuit") == std::string::npos);
    }

    {
        std::istringstream in("   \n");
        std::ostringstream filterOut;
        showCircuitsForCountry(circuits, in, filterOut);
        assert(filterOut.str().find("Please enter a country name.") != std::string::npos);
    }

    {
        std::istringstream in("Narnia\n");
        std::ostringstream filterOut;
        showCircuitsForCountry(circuits, in, filterOut);
        assert(filterOut.str().find("No circuits matched that country") != std::string::npos);
    }
}

void testCircuitSortingExtremesAndSummary() {
    std::vector<Circuit> circuits;
    std::ostringstream out;
    std::ostringstream err;
    assert(loadCircuitsFromCsv(circuits, "circuits.csv", out, err));

    {
        std::istringstream in("1\n");
        std::ostringstream sortOut;
        sortCircuitsByLength(circuits, in, sortOut);
        assert(circuits.front().getCircuitName() == "Circuit de Monaco");
        assert(circuits.back().getCircuitName() == "Circuit de Spa-Francorchamps");
        assert(sortOut.str().find("shortest to longest") != std::string::npos);
    }

    {
        std::istringstream in("desc\n");
        std::ostringstream sortOut;
        sortCircuitsByLength(circuits, in, sortOut);
        assert(circuits.front().getCircuitName() == "Circuit de Spa-Francorchamps");
        assert(circuits.back().getCircuitName() == "Circuit de Monaco");
        assert(sortOut.str().find("longest to shortest") != std::string::npos);
    }

    {
        std::istringstream in("invalid\n");
        std::ostringstream sortOut;
        sortCircuitsByLength(circuits, in, sortOut);
        assert(sortOut.str().find("Invalid sort order") != std::string::npos);
    }

    {
        std::ostringstream extremesOut;
        showLongestAndShortestCircuits(circuits, extremesOut);
        assert(extremesOut.str().find("Longest circuit:") != std::string::npos);
        assert(extremesOut.str().find("Circuit de Spa-Francorchamps") != std::string::npos);
        assert(extremesOut.str().find("Shortest circuit:") != std::string::npos);
        assert(extremesOut.str().find("Circuit de Monaco") != std::string::npos);
    }

    {
        // Sum of 23 verified track lengths = 118.863 km; average = 5.16795... -> 5.168 km.
        // Unique countries = 20 (3 in USA, 2 in Spain).
        std::ostringstream summaryOut;
        showCircuitSummary(circuits, summaryOut);
        assert(summaryOut.str().find("Total circuits: 23") != std::string::npos);
        assert(summaryOut.str().find("Countries represented: 20") != std::string::npos);
        assert(summaryOut.str().find("Average track length: 5.168 km") != std::string::npos);
        assert(summaryOut.str().find("Longest circuit: Circuit de Spa-Francorchamps (7.004 km)") != std::string::npos);
        assert(summaryOut.str().find("Shortest circuit: Circuit de Monaco (3.337 km)") != std::string::npos);
    }
}

void testEmptyCircuitDatasetAndIntegratedMenu() {
    const std::string emptyCircuitsPath = "test_empty_circuits.csv";
    writeTempFile(emptyCircuitsPath, "");

    std::istringstream in("8\n9\n10\n11\n12\n13\n0\n99\nnotanumber\n  4  \n19\n");
    std::ostringstream out;
    std::ostringstream err;

    int exitCode = runApplication(
        in, out, err, "drivers.csv", emptyCircuitsPath, "nonexistent_data_dir",
        [](const std::string&, const std::string&) { return 1; });
    assert(exitCode == 0);
    assert(out.str().find("Loaded 22 drivers") != std::string::npos);
    assert(out.str().find("Loaded 0 circuits.") != std::string::npos);
    assert(out.str().find("No circuits loaded.") != std::string::npos);
    assert(out.str().find("No circuits loaded to search.") != std::string::npos);
    assert(out.str().find("No circuits loaded to filter.") != std::string::npos);
    assert(out.str().find("No circuits loaded to sort.") != std::string::npos);
    assert(out.str().find("No circuits loaded. Summary is unavailable.") != std::string::npos);
    assert(out.str().find("Please enter a number from 1 to 19.") != std::string::npos);
    assert(out.str().find("Kimi Antonelli") != std::string::npos);
    assert(out.str().find("Goodbye!") != std::string::npos);

    std::remove(emptyCircuitsPath.c_str());
}

} // namespace

int main() {
    testCircuitCsvLoadingRealDataset();
    testInvalidCircuitRecordsAndMissingFile();
    testCircuitSearchAndCountryFilter();
    testCircuitSortingExtremesAndSummary();
    testEmptyCircuitDatasetAndIntegratedMenu();

    std::cout << "All V0.3 automated tests passed!\n";
    return 0;
}
