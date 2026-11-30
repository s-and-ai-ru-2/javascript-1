#!/usr/bin/env python3
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from shutil import copytree, ignore_patterns


ROOT = Path(__file__).resolve().parents[2]
TASK_DIR = Path(__file__).resolve().parent
EXERCISE = ROOT / "exercises/practice/killer-sudoku-helper"
EVIDENCE_CASES = TASK_DIR / "contract-cases.json"

CASES = [
    {
        "name": "1",
        "input": {"sum": 1, "size": 1, "exclude": []},
        "expected": [[1]],
    },
    {
        "name": "2",
        "input": {"sum": 2, "size": 1, "exclude": []},
        "expected": [[2]],
    },
    {
        "name": "3",
        "input": {"sum": 3, "size": 1, "exclude": []},
        "expected": [[3]],
    },
]

PROBE_SPEC = """import { readFileSync, writeFileSync } from 'node:fs';
import { combinations } from './killer-sudoku-helper';
import { expect, test } from '@jest/globals';

test('contract case output probe', () => {
  const cases = JSON.parse(readFileSync(process.env.CONTRACT_CASES_INPUT, 'utf8'));
  const results = cases.map(({ name, input }) => ({
    name,
    input,
    actual: combinations(input),
  }));
  writeFileSync(process.env.CONTRACT_CASES_OUTPUT, JSON.stringify(results, null, 2));
  expect(results.map(({ actual }) => actual)).toEqual(
    cases.map(({ expected }) => expected),
  );
});
"""


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tool_version(command):
    result = subprocess.run(
        command, cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def main():
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    files = config["files"]
    solution_files = files["solution"]
    test_file = files["test"][0]
    reference_file = files["example"][0]
    manifest = json.loads((EXERCISE / "package.json").read_text())

    lockfiles = {
        "pnpm": ROOT / "pnpm-lock.yaml",
        "npm": ROOT / "package-lock.json",
        "yarn": ROOT / "yarn.lock",
    }
    manager = next(
        (name for name, path in lockfiles.items() if path.is_file()), None
    )
    if manager is None:
        raise FileNotFoundError("No supported package-manager lockfile found.")
    declared_manager = manifest.get("packageManager", "").split("@", 1)[0]
    if declared_manager != manager:
        raise ValueError(
            f"Exercise packageManager is {declared_manager!r}, "
            f"but the repository lockfile selects {manager!r}."
        )
    if manager != "pnpm":
        raise NotImplementedError(
            f"The exercise test script currently requires pnpm, not {manager}."
        )

    versions = {
        "python": tool_version(["python3", "--version"]),
        "node": tool_version(["node", "--version"]),
        "package_manager": tool_version(["corepack", "pnpm", "--version"]),
        "jest": tool_version(["corepack", "pnpm", "exec", "jest", "--version"]),
    }
    (TASK_DIR / "tool-versions.json").write_text(
        json.dumps(versions, indent=2) + "\n"
    )

    solution_hashes_before = {
        file: sha256(EXERCISE / file) for file in solution_files
    }
    EVIDENCE_CASES.write_text(json.dumps(CASES, indent=2) + "\n")

    with tempfile.TemporaryDirectory(prefix="r53-t030-", dir=ROOT) as temp_dir:
        temp_root = Path(temp_dir)
        exercise_copy = temp_root / "killer-sudoku-helper"
        copytree(
            EXERCISE,
            exercise_copy,
            ignore=ignore_patterns("node_modules"),
        )
        if (ROOT / "node_modules").is_dir():
            (exercise_copy / "node_modules").symlink_to(
                ROOT / "node_modules", target_is_directory=True
            )

        if not (exercise_copy / ".meta").is_dir():
            raise RuntimeError("The exercise copy is missing its .meta dotfiles.")

        copied_solution = exercise_copy / solution_files[0]
        shutil.copyfile(exercise_copy / reference_file, copied_solution)

        copied_test = exercise_copy / test_file
        test_source = copied_test.read_text()
        enabled_test_source = re.sub(r"\bx(test|it)\s*\(", r"\1(", test_source)
        copied_test.write_text(enabled_test_source)
        expected_test_names = re.findall(
            r"\btest\(\s*(['\"])(.*?)\1", enabled_test_source
        )
        expected_test_names = [name for _, name in expected_test_names]
        if not {"1", "2", "3"}.issubset(expected_test_names):
            raise RuntimeError("The named contract tests were not found in the spec.")

        probe_spec = exercise_copy / "contract-cases.probe.spec.js"
        probe_spec.write_text(PROBE_SPEC)
        actual_cases_path = temp_root / "contract-cases.actual.json"
        jest_results_path = temp_root / "jest-results.json"
        command = [
            "corepack",
            "pnpm",
            "run",
            "test",
            "--watch=false",
            "--runInBand",
            "--json",
            f"--outputFile={jest_results_path}",
            "--runTestsByPath",
            str(copied_test),
            str(probe_spec),
        ]
        env = {
            **os.environ,
            "CONTRACT_CASES_INPUT": str(EVIDENCE_CASES),
            "CONTRACT_CASES_OUTPUT": str(actual_cases_path),
        }
        result = subprocess.run(
            command,
            cwd=exercise_copy,
            env=env,
            capture_output=True,
            text=True,
        )
        test_output = result.stdout + result.stderr
        test_output = test_output.replace(str(temp_root), "<temporary-copy>")
        test_output = test_output.replace(str(ROOT), ".")
        (TASK_DIR / "test-output.log").write_text(test_output)
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)

        if actual_cases_path.is_file():
            probe_results = json.loads(actual_cases_path.read_text())
            actual_by_name = {
                case["name"]: case["actual"] for case in probe_results
            }
            evidence = [
                {
                    **case,
                    "actual": actual_by_name.get(case["name"]),
                }
                for case in CASES
            ]
            EVIDENCE_CASES.write_text(json.dumps(evidence, indent=2) + "\n")

        if jest_results_path.is_file():
            jest_results = json.loads(jest_results_path.read_text())
        else:
            jest_results = {}

        assertions = [
            assertion
            for suite in jest_results.get("testResults", [])
            if "contract-cases.probe.spec.js" not in suite.get("name", "")
            for assertion in suite.get("assertionResults", [])
        ]
        probe_assertions = [
            assertion
            for suite in jest_results.get("testResults", [])
            if "contract-cases.probe.spec.js" in suite.get("name", "")
            for assertion in suite.get("assertionResults", [])
        ]
        observed_names = {assertion.get("title") for assertion in assertions}
        required_tests_present = set(expected_test_names).issubset(observed_names)
        total = len(assertions)
        passed = sum(assertion.get("status") == "passed" for assertion in assertions)
        pending = sum(
            assertion.get("status") in {"pending", "todo"}
            for assertion in assertions
        )
        test_summary = {
            "child_exit_code": result.returncode,
            "exercise_cases": {
                "executed": total,
                "passed": passed,
                "pending": pending,
                "tests": [
                    {
                        "name": assertion.get("fullName"),
                        "status": assertion.get("status"),
                    }
                    for assertion in assertions
                ],
            },
            "probe": [
                {
                    "name": assertion.get("fullName"),
                    "status": assertion.get("status"),
                }
                for assertion in probe_assertions
            ],
            "suites": {
                "total": len(jest_results.get("testResults", [])),
                "failed": jest_results.get("numFailedTestSuites", 0),
            },
        }
        (TASK_DIR / "test-results.json").write_text(
            json.dumps(test_summary, indent=2) + "\n"
        )
        actual_cases_match = (
            actual_cases_path.is_file()
            and all(case.get("actual") == case["expected"] for case in evidence)
        )
        success = (
            result.returncode == 0
            and total == len(expected_test_names)
            and passed == total
            and pending == 0
            and required_tests_present
            and actual_cases_match
            and len(probe_assertions) == 1
            and probe_assertions[0].get("status") == "passed"
            and jest_results.get("numFailedTestSuites", 0) == 0
            and jest_results.get("numFailedTests", 0) == 0
        )
        print(
            f"exercise_cases={total} passed={passed} pending={pending} "
            f"child_exit={result.returncode}"
        )

    solution_hashes_after = {
        file: sha256(EXERCISE / file) for file in solution_files
    }
    if solution_hashes_after != solution_hashes_before:
        raise RuntimeError("The learner solution files changed during the check.")

    if not success:
        print(
            "Check failed: inspect test-results.json, contract-cases.json, "
            "and test-output.log for details.",
            file=sys.stderr,
        )
        return 1
    print("Learner solution files are unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
