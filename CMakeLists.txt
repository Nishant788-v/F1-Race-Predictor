cmake_minimum_required(VERSION 3.10)
project(F1RacePredictor)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(F1RacePredictor main.cpp Driver.cpp Circuit.cpp)

configure_file(drivers.csv drivers.csv COPYONLY)
configure_file(circuits.csv circuits.csv COPYONLY)

enable_testing()

add_executable(F1V02Tests tests/test_v02.cpp main.cpp Driver.cpp Circuit.cpp)
target_compile_definitions(F1V02Tests PRIVATE F1_NO_MAIN)
add_test(NAME V02Tests COMMAND F1V02Tests WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})

add_executable(F1V03Tests tests/test_v03.cpp main.cpp Driver.cpp Circuit.cpp)
target_compile_definitions(F1V03Tests PRIVATE F1_NO_MAIN)
add_test(NAME V03Tests COMMAND F1V03Tests WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})

add_executable(F1V04Tests tests/test_v04.cpp main.cpp Driver.cpp Circuit.cpp)
target_compile_definitions(F1V04Tests PRIVATE F1_NO_MAIN)
add_test(NAME V04Tests COMMAND F1V04Tests WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})