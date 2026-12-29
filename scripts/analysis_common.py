"""Staged publication for the analysis CSVs and metadata."""

import os
import shutil
from uuid import uuid4


def publish_reports(folder, files):
    """Replace named reports in order and restore old bytes if a replacement fails."""
    if folder.resolve() != folder.absolute():
        raise ValueError("Use a direct analysis directory")
    folder.mkdir(parents=True, exist_ok=True)
    previous = {}
    # Inherit the project directory's permissions on Windows.
    stage = folder / f".analysis-{uuid4().hex}"
    stage.mkdir()
    try:
        for name, raw in files.items():
            target = folder / name
            if target.is_symlink():
                raise ValueError(f"Refusing to replace symbolic link {target}")
            previous[name] = target.read_bytes() if target.exists() else None
            (stage / name).write_bytes(raw)
            if (stage / name).read_bytes() != raw:
                raise ValueError(f"Staging failed for {name}")
        replaced = []
        try:
            for name in files:
                os.replace(stage / name, folder / name)
                replaced.append(name)
        except OSError:
            for name in reversed(replaced):
                if previous[name] is None:
                    (folder / name).unlink()
                else:
                    (stage / name).write_bytes(previous[name])
                    os.replace(stage / name, folder / name)
            raise
    finally:
        shutil.rmtree(stage)
