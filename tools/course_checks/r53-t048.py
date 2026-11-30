#!/usr/bin/env python3
"""Path and metadata configuration checker for poker (R53-T048)."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "poker"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"


class MetaError(Exception):
    def __init__(self, reason: str, detail: str):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def validate_metadata(cfg: dict, root: Path) -> dict[str, list[str]]:
    if not isinstance(cfg, dict) or not isinstance(cfg.get("files"), dict):
        raise MetaError("invalid_config", "Missing or invalid 'files' object.")

    files_obj = cfg["files"]
    root_resolved = root.resolve()
    resolved: dict[str, list[str]] = {}

    for role in ("solution", "test", "example", "editor"):
        entries = files_obj.get(role)
        if entries is None:
            if role in ("solution", "test", "example"):
                raise MetaError(f"missing_{role}_entry", f"Mandatory role '{role}' is missing.")
            resolved[role] = []
            continue

        if not isinstance(entries, list) or not entries:
            if role in ("solution", "test", "example"):
                raise MetaError(f"empty_{role}_entry", f"Mandatory role '{role}' must be a non-empty array.")
            resolved[role] = []
            continue

        resolved[role] = []
        for rel in entries:
            if not isinstance(rel, str) or not rel.strip():
                raise MetaError("invalid_path_entry", f"Invalid path entry in files.{role}: {rel!r}")

            clean = rel.strip()
            if ".." in Path(clean).parts or Path(clean).is_absolute():
                raise MetaError("outside_exercise_path", f"Traversal or absolute path in files.{role}: {clean}")

            target = (root / clean).resolve()
            try:
                target.relative_to(root_resolved)
            except ValueError:
                raise MetaError("outside_exercise_path", f"Path escapes exercise root: {clean}")

            if not target.exists():
                reason = "missing_reference_file" if role == "example" else f"missing_{role}_file"
                raise MetaError(reason, f"Missing {role} file: {clean}")

            resolved[role].append(clean)

    return resolved


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"FAIL: config.json not found at {CONFIG_PATH}", file=sys.stderr)
        return 1

    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        resolved = validate_metadata(cfg, EXERCISE_DIR)
        print("PASS: poker metadata is valid and all declared paths resolve within exercise.")
        for role, paths in resolved.items():
            print(f"  {role}: {paths}")
        return 0
    except MetaError as err:
        print(f"FAIL: {err.reason} - {err.detail}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
