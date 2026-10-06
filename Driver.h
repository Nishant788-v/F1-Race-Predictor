#ifndef DRIVER_H
#define DRIVER_H

#include <string>

class Driver {
private:
    int id;
    std::string name;
    std::string team;
    int points;
    int wins;
    int podiums;

public:
    Driver(int id, const std::string& name, const std::string& team,
           int points, int wins, int podiums);

    int getId() const;
    const std::string& getName() const;
    const std::string& getTeam() const;
    int getPoints() const;
    int getWins() const;
    int getPodiums() const;

    void display() const;
};

#endif
