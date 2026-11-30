#!/usr/bin/env python3
"""
R53-T031 check script for exercises/practice/markdown.

Copies the exercise to a temp directory, enables all xtest cases in the temp
copy, substitutes the reference solution (proof.ci.js) for the learner stub
(markdown.js), runs the exercise package.json test script, validates
tests.toml with tomllib, and saves results to work/R53-T031/results.json.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
EXERCISE_DIR = os.path.join(REPO_ROOT, "exercises", "practice", "markdown")
WORK_DIR = os.path.dirname(os.path.abspath(__file__))


def get_tool_versions():
    versions = {"python": sys.version.split()[0]}
    for name, cmd in [("node", ["node", "--version"]), ("pnpm", ["corepack", "pnpm", "--version"])]:
        res = subprocess.run(cmd, capture_output=True, text=True)
        versions[name] = res.stdout.strip() if res.returncode == 0 else "unknown"
    return versions


def main():
    config_path = os.path.join(EXERCISE_DIR, ".meta", "config.json")
    with open(config_path, "r") as f:
        config = json.load(f)

    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    # Validate tests.toml with tomllib
    toml_path = os.path.join(EXERCISE_DIR, ".meta", "tests.toml")
    with open(toml_path, "rb") as f:
        toml_data = tomllib.load(f)

    included = [k for k, v in toml_data.items() if v.get("include", True)]
    excluded = [k for k, v in toml_data.items() if not v.get("include", True)]
    assert len(toml_data) == 18, f"Expected 18 canonical entries, found {len(toml_data)}"
    assert "6dca5d10-5c22-4e2a-ac2b-bd6f21e61939" in excluded

    tmpdir = tempfile.mkdtemp(prefix="markdown_check_")
    try:
        exercise_tmp = os.path.join(tmpdir, "markdown")
        shutil.copytree(EXERCISE_DIR, exercise_tmp, symlinks=True)

        # Link root node_modules if present, otherwise install
        root_nm = os.path.join(REPO_ROOT, "node_modules")
        tmp_nm = os.path.join(exercise_tmp, "node_modules")
        if os.path.exists(root_nm) and not os.path.exists(tmp_nm):
            os.symlink(root_nm, tmp_nm)
        else:
            inst = subprocess.run(
                ["corepack", "pnpm", "install"],
                cwd=exercise_tmp,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if inst.returncode != 0:
                print("pnpm install failed:", inst.stderr)
                sys.exit(1)

        # Substitute reference implementation (proof.ci.js) into solution file
        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(os.path.join(exercise_tmp, ex), os.path.join(exercise_tmp, sol))

        # Enable all xtest cases in the temp copy only
        for tf in test_files:
            tf_path = os.path.join(exercise_tmp, tf)
            with open(tf_path, "r") as f:
                content = f.read()
            content = re.sub(r"\bxtest\s*\(", "test(", content)
            with open(tf_path, "w") as f:
                f.write(content)

        # Run exercise package.json test script with watch mode disabled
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

        # Verify learner stub in working tree is still unsolved
        with open(os.path.join(EXERCISE_DIR, solution_files[0]), "r") as f:
            stub_content = f.read()
        assert "Remove this line and implement the function" in stub_content or "throw new Error" in stub_content, (
            "Learner stub appears modified!"
        )

        report = {
            "task": "R53-T031",
            "exercise": "exercises/practice/markdown",
            "tool_versions": get_tool_versions(),
            "inputs": {
                "config": config_path,
                "solution_substituted": example_files,
                "test_files": test_files,
            },
            "tests_toml": {
                "total_entries": len(toml_data),
                "included_before": len(included),
                "excluded_before": len(excluded),
                "included_after": len(included),
                "excluded_after": len(excluded),
                "excluded_uuids": excluded,
            },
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
        print(f"tests.toml: {len(included)} included, {len(excluded)} excluded (total {len(toml_data)}).")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
