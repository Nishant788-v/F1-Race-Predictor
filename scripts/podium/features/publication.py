"""Stage a CSV and sidecar on the same volume, replacing the manifest last."""

import json
import os
import shutil
from uuid import uuid4


def publish_pair(folder, csv_name, meta_name, raw, meta, *, validate=None):
    """Write only this builder's two files. Keep the backup if rollback fails."""
    if folder.resolve() != folder.absolute():
        raise ValueError("Use a direct output directory")
    folder.mkdir(parents=True, exist_ok=True)
    target, manifest = folder / csv_name, folder / meta_name
    if target.is_symlink() or manifest.is_symlink():
        raise ValueError("Refusing to replace a symbolic link")
    if validate and (target.exists() or manifest.exists()):
        validate(folder)
    stage = folder / f".features-{uuid4().hex}"
    stage.mkdir()
    backup = stage / "previous.csv"
    try:
        (stage / csv_name).write_bytes(raw)
        (stage / meta_name).write_text(json.dumps(meta, indent=2) + "\n",
                                       encoding="utf-8", newline="\n")
        if (stage / csv_name).read_bytes() != raw:
            raise ValueError("Staged feature bytes changed")
        saved = validate(stage) if validate else json.loads((stage / meta_name).read_bytes())
        if saved != meta:
            raise ValueError("Staged metadata mismatch")
        if target.exists():
            shutil.copyfile(target, backup)
        try:
            os.replace(stage / csv_name, target)
        except OSError:
            backup.unlink(missing_ok=True)
            raise
        try:
            os.replace(stage / meta_name, manifest)
        except OSError:
            if backup.exists():
                os.replace(backup, target)
            else:
                target.unlink()
            raise
        backup.unlink(missing_ok=True)
    finally:
        if not backup.exists():
            shutil.rmtree(stage)
