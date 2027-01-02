"""Exercise menu option 14 with a local stand-in, without contacting the API."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def check_update(executable, fixtures):
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    with tempfile.TemporaryDirectory(prefix="terminal test ") as temp:
        root = Path(temp)
        for name in ("drivers.csv", "circuits.csv"):
            shutil.copyfile(fixtures / name, root / name)
        (root / "scripts").mkdir()
        (root / "scripts/update_standings.py").write_text(
            'import json, sys\n'
            'with open("args.json", "a") as calls:\n'
            '    calls.write(json.dumps(sys.argv[1:]))\n'
            'sys.exit(7)\n', encoding="utf-8"
        )
        result = subprocess.run(
            [executable], cwd=root, env=env, timeout=15, check=True, capture_output=True,
            text=True, input="14\n2025 & echo unexpected\n14\n2025\n19\n"
        )
        if "Invalid season" not in result.stdout or "Failed to update" not in result.stdout:
            raise RuntimeError(result.stdout + result.stderr)
        # Appending makes a second invocation fail JSON decoding.
        if json.loads((root / "args.json").read_bytes()) != ["--season", "2025", "--output-dir", "data"]:
            raise RuntimeError("Unexpected updater arguments")


if __name__ == "__main__":
    check_update(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
