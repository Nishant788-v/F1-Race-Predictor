#include "Circuit.h"

#include <iomanip>
#include <iostream>

Circuit::Circuit(int circuitId, const std::string& circuitName,
                 const std::string& location, const std::string& country,
                 double trackLengthKm, int numberOfLaps, double raceDistanceKm,
                 int firstGrandPrix)
    : circuitId(circuitId), circuitName(circuitName), location(location),
      country(country), trackLengthKm(trackLengthKm), numberOfLaps(numberOfLaps),
      raceDistanceKm(raceDistanceKm), firstGrandPrix(firstGrandPrix) {}

int Circuit::getCircuitId() const {
    return circuitId;
}

const std::string& Circuit::getCircuitName() const {
    return circuitName;
}

const std::string& Circuit::getLocation() const {
    return location;
}

const std::string& Circuit::getCountry() const {
    return country;
}

double Circuit::getTrackLengthKm() const {
    return trackLengthKm;
}

int Circuit::getNumberOfLaps() const {
    return numberOfLaps;
}

double Circuit::getRaceDistanceKm() const {
    return raceDistanceKm;
}

int Circuit::getFirstGrandPrix() const {
    return firstGrandPrix;
}

void Circuit::display() const {
    display(std::cout);
}

void Circuit::display(std::ostream& out) const {
    std::ios::fmtflags oldFlags = out.flags();
    std::streamsize oldPrecision = out.precision();

    out << "#" << circuitId
        << " | " << circuitName
        << " | " << location << ", " << country
        << " | Length: " << std::fixed << std::setprecision(3) << trackLengthKm << " km"
        << " | Laps: " << numberOfLaps
        << " | Distance: " << raceDistanceKm << " km"
        << " | First GP: " << firstGrandPrix << '\n';

    out.flags(oldFlags);
    out.precision(oldPrecision);
}