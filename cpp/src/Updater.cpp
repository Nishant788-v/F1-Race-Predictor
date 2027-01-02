#include "Updater.h"
#include "Validation.h"

#include <fstream>

#ifdef _WIN32
#include <process.h>
#else
#include <cerrno>
#include <spawn.h>
#include <sys/wait.h>

extern char** environ;
#endif

namespace {
bool fileExists(const std::string& path) {
    std::ifstream f(path);
    return f.good();
}

std::string resolveUpdateScriptPath() {
    if (fileExists("scripts/update_standings.py")) {
        return "scripts/update_standings.py";
    }
    if (fileExists("../scripts/update_standings.py")) {
        return "../scripts/update_standings.py";
    }
    return "";
}

} // namespace

int defaultPythonUpdateRunner(const std::string& season, const std::string& dataDir) {
    std::string normalized;
    std::string script = resolveUpdateScriptPath();
    if (script.empty() || !isValidSeasonInput(season, normalized) ||
        dataDir.empty() || dataDir.find('\0') != std::string::npos) {
        return 1;
    }

    // Pass arguments directly to Python. No command interpreter or shell expansion.
#ifdef _WIN32
    // _spawn joins argv into a Windows command line. Preserve spaces and
    // escape trailing separators before the closing quote for the Python CRT.
    if (dataDir.find('"') != std::string::npos) {
        return 1;
    }
    std::string directory = "\"" + dataDir;
    for (auto it = dataDir.rbegin(); it != dataDir.rend() && *it == '\\'; ++it) {
        directory += '\\';
    }
    directory += '"';
    const char* args[] = {"python.exe", script.c_str(), "--season", normalized.c_str(),
                          "--output-dir", directory.c_str(), nullptr};
    return static_cast<int>(_spawnvp(_P_WAIT, args[0], args));
#else
    std::string interpreter = "python", option = "--season", output = "--output-dir", directory = dataDir;
    char* args[] = {interpreter.data(), script.data(), option.data(), normalized.data(),
                    output.data(), directory.data(), nullptr};
    pid_t child;
    int error = posix_spawnp(&child, args[0], nullptr, nullptr, args, environ);
    if (error == ENOENT) {
        interpreter = "python3";
        args[0] = interpreter.data();
        error = posix_spawnp(&child, args[0], nullptr, nullptr, args, environ);
    }
    if (error != 0) {
        return 1;
    }
    int status;
    while (waitpid(child, &status, 0) == -1) {
        if (errno != EINTR) {
            return 1;
        }
    }
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
#endif
}
