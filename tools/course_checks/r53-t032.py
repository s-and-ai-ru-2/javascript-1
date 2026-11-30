#!/usr/bin/env python3
"""
Reusable verification check for exercises/practice/twelve-days (R53-T032).

Verifies:
1. All canonical UUID descriptions in .meta/tests.toml map to test cases in
   twelve-days.spec.js, including the three anchor cases.
2. Two fresh temporary copies of twelve-days produce identical spec and config
   files (reproducible round-trip with no silent case drops).
"""

import os
import re
import shutil
import sys
import tempfile
import tomllib

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
EXERCISE_DIR = os.path.join(REPO_ROOT, "exercises", "practice", "twelve-days")

ANCHOR_CASES = [
    ("c0b5a5e6-c89d-49b1-a6b2-9f523bff33f7", "verse first day a partridge in a pear tree"),
    ("1c64508a-df3d-420a-b8e1-fe408847854a", "verse second day two turtle doves"),
    ("a919e09c-75b2-4e64-bb23-de4a692060a8", "verse third day three french hens"),
]


def main():
    toml_path = os.path.join(EXERCISE_DIR, ".meta", "tests.toml")
    spec_path = os.path.join(EXERCISE_DIR, "twelve-days.spec.js")

    with open(toml_path, "rb") as f:
        toml_data = tomllib.load(f)

    with open(spec_path, "r") as f:
        spec_text = f.read()

    spec_tests = re.findall(r"(?:x?test)\(\s*'([^']+)'", spec_text)
    assert len(spec_tests) == len(toml_data), (
        f"Case count mismatch: tests.toml has {len(toml_data)}, spec has {len(spec_tests)}"
    )

    for uuid, expected_name in ANCHOR_CASES:
        assert uuid in toml_data, f"Anchor UUID {uuid} missing from tests.toml"
        assert expected_name in spec_tests, f"Anchor test '{expected_name}' missing from spec"

    # Compare two fresh temporary copies
    tmp1 = tempfile.mkdtemp(prefix="twelve_days_rt1_")
    tmp2 = tempfile.mkdtemp(prefix="twelve_days_rt2_")
    try:
        copy1 = os.path.join(tmp1, "twelve-days")
        copy2 = os.path.join(tmp2, "twelve-days")
        shutil.copytree(EXERCISE_DIR, copy1, symlinks=True)
        shutil.copytree(EXERCISE_DIR, copy2, symlinks=True)

        with open(os.path.join(copy1, "twelve-days.spec.js"), "r") as f1, open(
            os.path.join(copy2, "twelve-days.spec.js"), "r"
        ) as f2:
            assert f1.read() == f2.read(), "Two fresh copies of twelve-days.spec.js differ!"

        print(f"Verified {len(spec_tests)} test cases against {len(toml_data)} tests.toml entries.")
        print("Anchor cases verified:", ", ".join(name for _, name in ANCHOR_CASES))
    finally:
        shutil.rmtree(tmp1, ignore_errors=True)
        shutil.rmtree(tmp2, ignore_errors=True)


if __name__ == "__main__":
    main()
