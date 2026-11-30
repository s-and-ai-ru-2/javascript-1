#!/usr/bin/env python3
"""Check that split-second-stopwatch metadata paths are safe and exist."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE = ROOT / "exercises/practice/split-second-stopwatch"
REQUIRED = ("solution", "test", "example")
OPTIONAL = ("editor",)


def check_config(exercise):
    """Return (resolved files by role, list of errors)."""
    exercise = Path(exercise).resolve()
    try:
        config = json.loads((exercise / ".meta/config.json").read_text(encoding="utf-8"))
        files = config["files"]
        if not isinstance(files, dict):
            raise TypeError("files is not an object")
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {}, [f"invalid config: {error}"]

    resolved, errors = {}, []
    for role in REQUIRED + OPTIONAL:
        if role not in files and role in OPTIONAL:
            continue
        names = files.get(role)
        if not isinstance(names, list) or not names:
            errors.append(f"{role}: must be a non-empty list")
            continue
        for name in names:
            if not isinstance(name, str) or not name:
                errors.append(f"{role}: invalid path {name!r}")
                continue
            path = Path(name)
            full = (exercise / path).resolve()
            if path.is_absolute() or ".." in path.parts or exercise not in full.parents:
                errors.append(f"{role}: outside exercise: {name}")
            elif not full.is_file():
                errors.append(f"{role}: missing file: {name}")
            else:
                resolved.setdefault(role, []).append(full)
    return resolved, errors


if __name__ == "__main__":
    found, problems = check_config(EXERCISE)
    for role, paths in found.items():
        for p in paths:
            print(f"{role}: {p.relative_to(EXERCISE.resolve()).as_posix()}")
    for problem in problems:
        print(f"ERROR {problem}")
    print("FAIL" if problems else "PASS")
    sys.exit(1 if problems else 0)