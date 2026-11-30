#!/usr/bin/env python3
"""
R53-T032 check script for exercises/practice/twelve-days.

Runs tools/course_checks/r53-t032.py, copies the exercise to a temp directory,
substitutes proof.ci.js for twelve-days.js, enables all xtest cases, runs the
exercise package.json test script with CI=true, verifies all tests pass, and
saves results to work/R53-T032/results.json.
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
EXERCISE_DIR = os.path.join(REPO_ROOT, "exercises", "practice", "twelve-days")
WORK_DIR = os.path.dirname(os.path.abspath(__file__))


def get_tool_versions():
    versions = {"python": sys.version.split()[0]}
    for name, cmd in [("node", ["node", "--version"]), ("pnpm", ["corepack", "pnpm", "--version"])]:
        res = subprocess.run(cmd, capture_output=True, text=True)
        versions[name] = res.stdout.strip() if res.returncode == 0 else "unknown"
    return versions


def main():
    # Run the reusable course check first
    course_check = os.path.join(REPO_ROOT, "tools", "course_checks", "r53-t032.py")
    cc_res = subprocess.run([sys.executable, course_check], capture_output=True, text=True)
    print(cc_res.stdout)
    if cc_res.returncode != 0:
        print(cc_res.stderr)
        sys.exit(cc_res.returncode)

    config_path = os.path.join(EXERCISE_DIR, ".meta", "config.json")
    with open(config_path, "r") as f:
        config = json.load(f)

    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    tmpdir = tempfile.mkdtemp(prefix="twelve_days_check_")
    try:
        exercise_tmp = os.path.join(tmpdir, "twelve-days")
        shutil.copytree(EXERCISE_DIR, exercise_tmp, symlinks=True)

        root_nm = os.path.join(REPO_ROOT, "node_modules")
        tmp_nm = os.path.join(exercise_tmp, "node_modules")
        if os.path.exists(root_nm) and not os.path.exists(tmp_nm):
            os.symlink(root_nm, tmp_nm)

        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(os.path.join(exercise_tmp, ex), os.path.join(exercise_tmp, sol))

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
        print(full_output)
        assert result.returncode == 0, f"Test command failed with exit code {result.returncode}"

        tests_match = re.search(
            r"Tests:\s+(?:(\d+)\s+failed,\s+)?(?:(\d+)\s+skipped,\s+)?(\d+)\s+passed,\s+(\d+)\s+total",
            full_output,
        )
        assert tests_match is not None, "Could not parse Jest test output"

        failed = int(tests_match.group(1) or 0)
        skipped = int(tests_match.group(2) or 0)
        passed = int(tests_match.group(3))
        total = int(tests_match.group(4))

        assert total > 0, "Zero-test run detected"
        assert skipped == 0, f"Expected all cases enabled, but {skipped} skipped"
        assert failed == 0, f"{failed} test(s) failed"
        assert passed == total, f"Passed ({passed}) != total ({total})"

        # Verify learner stub is still unsolved
        with open(os.path.join(EXERCISE_DIR, solution_files[0]), "r") as f:
            stub_content = f.read()
        assert "Remove this line and implement the function" in stub_content, (
            "Learner stub appears modified!"
        )

        report = {
            "task": "R53-T032",
            "exercise": "exercises/practice/twelve-days",
            "tool_versions": get_tool_versions(),
            "anchor_cases": [
                "verse first day a partridge in a pear tree",
                "verse second day two turtle doves",
                "verse third day three french hens",
            ],
            "test_results": {
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "total": total,
                "exit_code": result.returncode,
            },
        }
        with open(os.path.join(WORK_DIR, "results.json"), "w") as f:
            json.dump(report, f, indent=2)

        print(f"Executed {total} cases: {passed} passed, {failed} failed, {skipped} skipped.")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
