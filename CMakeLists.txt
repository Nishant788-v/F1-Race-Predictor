cmake_minimum_required(VERSION 3.16)
project(F1RacePredictor LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(terminal_core STATIC
    cpp/src/Application.cpp
    cpp/src/Catalogue.cpp
    cpp/src/Circuit.cpp
    cpp/src/CircuitMenu.cpp
    cpp/src/Csv.cpp
    cpp/src/Driver.cpp
    cpp/src/DriverMenu.cpp
    cpp/src/StandingsLoader.cpp
    cpp/src/StandingsMenu.cpp
    cpp/src/Updater.cpp
    cpp/src/Validation.cpp
)
target_include_directories(terminal_core PUBLIC cpp/include)
add_executable(F1RacePredictor cpp/src/main.cpp)
target_link_libraries(F1RacePredictor PRIVATE terminal_core)

foreach(file drivers.csv circuits.csv)
    configure_file(${file} ${file} COPYONLY)
endforeach()

include(CTest)
if(BUILD_TESTING)
    # Isolate temporary CSV files from the source tree and user snapshots.
    foreach(file drivers.csv circuits.csv data/live_driver_standings.csv
                 data/live_constructor_standings.csv data/standings_metadata.json
                 data/race_results/completed_races.csv)
        configure_file(${file} fixtures/${file} COPYONLY)
    endforeach()
    foreach(suite drivers circuits standings)
        add_executable(test_${suite} cpp/tests/${suite}.cpp)
        target_link_libraries(test_${suite} PRIVATE terminal_core)
        add_test(NAME ${suite} COMMAND test_${suite}
                 WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/fixtures")
    endforeach()

    # Keep the three native suites independent of Python. When available,
    # exercise the real process boundary against an offline stand-in.
    find_package(Python3 QUIET COMPONENTS Interpreter)
    if(Python3_Interpreter_FOUND)
        add_test(NAME update_runner
                 COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/cpp/tests/update_runner.py"
                         "$<TARGET_FILE:F1RacePredictor>" "${CMAKE_CURRENT_BINARY_DIR}/fixtures")
    endif()
endif()
