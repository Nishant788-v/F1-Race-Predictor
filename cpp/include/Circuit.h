#ifndef CIRCUIT_H
#define CIRCUIT_H

#include <iosfwd>
#include <string>

class Circuit {
private:
    int circuitId;
    std::string circuitName;
    std::string location;
    std::string country;
    double trackLengthKm;
    int numberOfLaps;
    double raceDistanceKm;
    int firstGrandPrix;

public:
    Circuit(int circuitId, const std::string& circuitName,
            const std::string& location, const std::string& country,
            double trackLengthKm, int numberOfLaps, double raceDistanceKm,
            int firstGrandPrix);

    int getCircuitId() const;
    const std::string& getCircuitName() const;
    const std::string& getLocation() const;
    const std::string& getCountry() const;
    double getTrackLengthKm() const;
    int getNumberOfLaps() const;
    double getRaceDistanceKm() const;
    int getFirstGrandPrix() const;

    void display() const;
    void display(std::ostream& out) const;
};

#endif