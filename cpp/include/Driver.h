#ifndef DRIVER_H
#define DRIVER_H

#include <iosfwd>
#include <string>

class Driver {
private:
    int number;
    std::string name;
    std::string team;
    std::string nationality;
    int seasonPoints;
    int seasonWins;
    int seasonPodiums;
    int worldChampionships;

public:
    Driver(int number, const std::string& name, const std::string& team,
           const std::string& nationality, int seasonPoints, int seasonWins,
           int seasonPodiums, int worldChampionships);

    int getNumber() const;
    const std::string& getName() const;
    const std::string& getTeam() const;
    const std::string& getNationality() const;
    int getSeasonPoints() const;
    int getSeasonWins() const;
    int getSeasonPodiums() const;
    int getWorldChampionships() const;

    void display() const;
    void display(std::ostream& out) const;
};

#endif
