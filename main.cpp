#include "Driver.h"

#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

void showAllDrivers(const std::vector<Driver>& drivers) {
    for (const Driver& driver : drivers) {
        driver.display();
    }
}

void searchDriver(const std::vector<Driver>& drivers) {
    std::string searchName;
    std::cout << "Enter the driver's full name: ";
    std::getline(std::cin, searchName);

    bool found = false;
    for (const Driver& driver : drivers) {
        if (driver.getName() == searchName) {
            driver.display();
            found = true;
            break;
        }
    }

    if (!found) {
        std::cout << "No driver found with that exact name.\n";
    }
}

void sortDriversByPoints(std::vector<Driver>& drivers) {
    std::sort(drivers.begin(), drivers.end(),
              [](const Driver& first, const Driver& second) {
                  return first.getPoints() > second.getPoints();
              });
    std::cout << "Drivers sorted from most points to fewest.\n";
    showAllDrivers(drivers);
}

void showChampionshipLeader(const std::vector<Driver>& drivers) {
    if (drivers.empty()) {
        std::cout << "There are no drivers to show.\n";
        return;
    }

    const Driver* leader = &drivers[0];
    for (const Driver& driver : drivers) {
        if (driver.getPoints() > leader->getPoints()) {
            leader = &driver;
        }
    }

    std::cout << "Championship leader:\n";
    leader->display();
}

void showMenu() {
    std::cout << "\n=== F1 Race Analysis System (Version 0.1) ===\n"
              << "1. Show all drivers\n"
              << "2. Search driver\n"
              << "3. Sort drivers by points\n"
              << "4. Show championship leader\n"
              << "5. Exit\n"
              << "Choose an option: ";
}

int main() {
    std::vector<Driver> drivers = {
        Driver(1, "Max Verstappen", "Red Bull Racing", 575, 19, 21),
        Driver(2, "Sergio Perez", "Red Bull Racing", 285, 2, 9),
        Driver(3, "Lewis Hamilton", "Mercedes", 234, 1, 6),
        Driver(4, "Fernando Alonso", "Aston Martin", 206, 0, 8),
        Driver(5, "Charles Leclerc", "Ferrari", 206, 3, 6)
    };

    std::string choice;
    bool running = true;

    while (running) {
        showMenu();
        if (!std::getline(std::cin, choice)) {
            break;
        }

        if (choice == "1") {
            showAllDrivers(drivers);
        } else if (choice == "2") {
            searchDriver(drivers);
        } else if (choice == "3") {
            sortDriversByPoints(drivers);
        } else if (choice == "4") {
            showChampionshipLeader(drivers);
        } else if (choice == "5") {
            running = false;
            std::cout << "Goodbye!\n";
        } else {
            std::cout << "Please enter a number from 1 to 5.\n";
        }
    }

    return 0;
}
