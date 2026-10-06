cmake_minimum_required(VERSION 3.10)
project(F1RacePredictor)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(F1RacePredictor main.cpp Driver.cpp)

configure_file(drivers.csv drivers.csv COPYONLY)
