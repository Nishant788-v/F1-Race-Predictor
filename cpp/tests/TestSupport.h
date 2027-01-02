#pragma once

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>

// Always evaluate the expression, including calls that set up a test fixture.
#define CHECK(expression) do { \
    if (!(expression)) { \
        std::cerr << __FILE__ << ':' << __LINE__ << ": failed: " #expression << '\n'; \
        std::exit(EXIT_FAILURE); \
    } \
} while (false)

inline void writeTempFile(const std::string& path, const std::string& content) {
    std::ofstream file(path, std::ios::binary);
    CHECK(file.is_open());
    file << content;
    CHECK(file.good());
}
