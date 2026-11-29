#!/usr/bin/env python3
"""Verification script for R53-T040 (exercises/practice/binary)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "binary"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
OUT_DIR = Path(__file__).resolve().parent
REPORT_PATH = OUT_DIR / "results.json"

NAMED_CASES = [
    {"name": "0 is decimal 0", "input": "0", "expected": 0},
    {"name": "1 is decimal 1", "input": "1", "expected": 1},
    {"name": "10 is decimal 2", "input": "10", "expected": 2},
]


def get_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return res.stdout.strip() or res.stderr.strip()
    except Exception as exc:
        return f"unavailable ({exc})"


def load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def enable_all_tests(test_file: Path) -> None:
    content = test_file.read_text(encoding="utf-8")
    updated = re.sub(r"\bxtest\s*\(", "test(", content)
    updated = re.sub(r"\btest\.skip\s*\(", "test(", updated)
    updated = re.sub(r"\bxit\s*\(", "it(", updated)
    updated = re.sub(r"\bit\.skip\s*\(", "it(", updated)
    test_file.write_text(updated, encoding="utf-8")


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"ERROR: Missing config file at {CONFIG_PATH}", file=sys.stderr)
        return 1

    config = load_config(CONFIG_PATH)
    files = config.get("files", {})
    solution_rel = files["solution"][0]
    test_rel = files["test"][0]
    example_rel = files["example"][0]

    tool_versions = {
        "python": sys.version.split()[0],
        "node": get_version(["node", "--version"]),
        "npm": get_version(["npm", "--version"]),
    }

    with tempfile.TemporaryDirectory(prefix="r53_t040_binary_") as tmp_dir:
        tmp_exercise = Path(tmp_dir) / "binary"
        shutil.copytree(EXERCISE_DIR, tmp_exercise, symlinks=True)

        root_node_modules = REPO_ROOT / "node_modules"
        tmp_node_modules = tmp_exercise / "node_modules"
        if root_node_modules.exists() and not tmp_node_modules.exists():
            os.symlink(root_node_modules, tmp_node_modules)

        src_example = tmp_exercise / example_rel
        dst_solution = tmp_exercise / solution_rel
        shutil.copy2(src_example, dst_solution)

        tmp_test_file = tmp_exercise / test_rel
        enable_all_tests(tmp_test_file)

        jest_json_path = Path(tmp_dir) / "jest-output.json"
        cmd = [
            "npm",
            "test",
            "--",
            "--watchAll=false",
            "--json",
            f"--outputFile={jest_json_path}",
        ]
        env = os.environ.copy()
        env["CI"] = "true"

        proc = subprocess.run(
            cmd,
            cwd=tmp_exercise,
            env=env,
            capture_output=True,
            text=True,
        )

        jest_data = {}
        if jest_json_path.exists():
            jest_data = json.loads(jest_json_path.read_text(encoding="utf-8"))

        num_total = jest_data.get("numTotalTests", 0)
        num_passed = jest_data.get("numPassedTests", 0)
        num_failed = jest_data.get("numFailedTests", 0)

        assertion_map = {}
        for suite in jest_data.get("testResults", []):
            for assertion in suite.get("assertionResults", []):
                title = assertion.get("title", "")
                assertion_map[title.lower()] = assertion.get("status", "unknown")

        named_case_results = []
        missing_or_failed_named = []
        for case in NAMED_CASES:
            matched_status = None
            for title, status in assertion_map.items():
                if case["name"].lower() in title:
                    matched_status = status
                    break
            named_case_results.append(
                {
                    "case": case["name"],
                    "input": case["input"],
                    "expected": case["expected"],
                    "actual_status": matched_status or "not_found",
                }
            )
            if matched_status != "passed":
                missing_or_failed_named.append(case["name"])

        report = {
            "task": "R53-T040",
            "exercise": "exercises/practice/binary",
            "resolved_paths": {
                "solution": solution_rel,
                "test": test_rel,
                "example": example_rel,
            },
            "tool_versions": tool_versions,
            "command": " ".join(cmd),
            "return_code": proc.returncode,
            "test_counts": {
                "total": num_total,
                "passed": num_passed,
                "failed": num_failed,
            },
            "named_cases": named_case_results,
        }

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        print(f"Executed tests: {num_total} (passed: {num_passed}, failed: {num_failed})")
        print(f"Report saved to: {REPORT_PATH.relative_to(REPO_ROOT)}")

        if proc.returncode != 0:
            print("FAIL: Test runner exited with non-zero status.", file=sys.stderr)
            print(proc.stdout, file=sys.stderr)
            print(proc.stderr, file=sys.stderr)
            return proc.returncode

        if num_total == 0:
            print("FAIL: Zero tests were executed.", file=sys.stderr)
            return 1

        if num_failed > 0 or missing_or_failed_named:
            print(
                f"FAIL: Failed tests={num_failed}, missing/failed named cases={missing_or_failed_named}",
                file=sys.stderr,
            )
            return 1

        print("PASS: All enabled cases and named cases passed against the reference.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
