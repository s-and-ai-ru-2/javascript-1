#!/usr/bin/env python3
"""
R53-T033 check script for exercises/practice/leap.

1. Copies the exercise to a temp directory, substitutes proof.ci.js, enables
   all xtest cases, runs Jest with CI=true, and asserts all 9 cases pass.
2. Repeats with a deliberate mutant (omitting `year % 400 === 0 ||`), asserting
   that the named test (`year divisible by 400 in leap year`) fails.
3. Verifies the learner stub in the working tree is still unsolved.
4. Saves results to work/R53-T033/results.json.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
EXERCISE_DIR = os.path.join(REPO_ROOT, "exercises", "practice", "leap")
WORK_DIR = os.path.dirname(os.path.abspath(__file__))

MUTANT_CODE = """export const isLeap = (year) =>
  year % 4 === 0 && year % 100 !== 0;
"""


def get_tool_versions():
    versions = {"python": sys.version.split()[0]}
    for name, cmd in [("node", ["node", "--version"]), ("pnpm", ["corepack", "pnpm", "--version"])]:
        res = subprocess.run(cmd, capture_output=True, text=True)
        versions[name] = res.stdout.strip() if res.returncode == 0 else "unknown"
    return versions


def run_suite(solution_override_code=None):
    config_path = os.path.join(EXERCISE_DIR, ".meta", "config.json")
    with open(config_path, "r") as f:
        config = json.load(f)

    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    tmpdir = tempfile.mkdtemp(prefix="leap_check_")
    try:
        exercise_tmp = os.path.join(tmpdir, "leap")
        shutil.copytree(EXERCISE_DIR, exercise_tmp, symlinks=True)

        root_nm = os.path.join(REPO_ROOT, "node_modules")
        tmp_nm = os.path.join(exercise_tmp, "node_modules")
        if os.path.exists(root_nm) and not os.path.exists(tmp_nm):
            os.symlink(root_nm, tmp_nm)

        if solution_override_code is None:
            for sol, ex in zip(solution_files, example_files):
                shutil.copy2(os.path.join(exercise_tmp, ex), os.path.join(exercise_tmp, sol))
        else:
            with open(os.path.join(exercise_tmp, solution_files[0]), "w") as f:
                f.write(solution_override_code)

        for tf in test_files:
            tf_path = os.path.join(exercise_tmp, tf)
            with open(tf_path, "r") as f:
                content = f.read()
            content = re.sub(r"\bxtest\s*\(", "test(", content)
            with open(tf_path, "w") as f:
                f.write(content)

        env = os.environ.copy()
        env["CI"] = "true"
        result = subprocess.run(
            ["corepack", "pnpm", "test"],
            cwd=exercise_tmp,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
        full_output = result.stdout + "\n" + result.stderr
        tests_match = re.search(
            r"Tests:\s+(?:(\d+)\s+failed,\s+)?(?:(\d+)\s+skipped,\s+)?(\d+)\s+passed,\s+(\d+)\s+total",
            full_output,
        )
        assert tests_match is not None, f"Could not parse Jest output:\n{full_output}"
        failed = int(tests_match.group(1) or 0)
        skipped = int(tests_match.group(2) or 0)
        passed = int(tests_match.group(3))
        total = int(tests_match.group(4))
        assert total > 0, "Zero-test run detected"
        assert skipped == 0, f"Expected 0 skipped tests, got {skipped}"
        return {
            "returncode": result.returncode,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "total": total,
            "output": full_output,
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    print("=== Running reference implementation ===")
    ref_res = run_suite(None)
    print(ref_res["output"])
    assert ref_res["returncode"] == 0, "Reference implementation failed tests!"
    assert ref_res["failed"] == 0 and ref_res["passed"] == ref_res["total"]

    print("=== Running deliberate mutant (missing % 400 check) ===")
    mut_res = run_suite(MUTANT_CODE)
    print(mut_res["output"])
    assert mut_res["returncode"] != 0, "Mutant unexpectedly passed!"
    assert mut_res["failed"] > 0, "Mutant had 0 failed tests!"
    assert "year divisible by 400 in leap year" in mut_res["output"], (
        "Expected rejecting test 'year divisible by 400 in leap year' in failure output"
    )

    with open(os.path.join(EXERCISE_DIR, "leap.js"), "r") as f:
        stub_content = f.read()
    assert "Remove this line and implement the function" in stub_content, (
        "Learner stub appears modified!"
    )

    report = {
        "task": "R53-T033",
        "exercise": "exercises/practice/leap",
        "tool_versions": get_tool_versions(),
        "reference_run": {
            "passed": ref_res["passed"],
            "failed": ref_res["failed"],
            "total": ref_res["total"],
            "exit_code": ref_res["returncode"],
        },
        "mutant_run": {
            "mutant": "year % 4 === 0 && year % 100 !== 0",
            "rejecting_test": "year divisible by 400 in leap year",
            "rejecting_uuid": "42ee56ad-d3e6-48f1-8e3f-c84078d916fc",
            "passed": mut_res["passed"],
            "failed": mut_res["failed"],
            "total": mut_res["total"],
            "exit_code": mut_res["returncode"],
        },
    }
    with open(os.path.join(WORK_DIR, "results.json"), "w") as f:
        json.dump(report, f, indent=2)

    print(
        f"Reference: {ref_res['passed']}/{ref_res['total']} passed. "
        f"Mutant: {mut_res['failed']}/{mut_res['total']} failed (rejected as expected)."
    )


if __name__ == "__main__":
    main()
