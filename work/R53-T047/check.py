#!/usr/bin/env python3
"""Verification script for R53-T047 (exercises/practice/flower-field)."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "flower-field"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"

NAMED_CASES = [
    {
        "name": "handles no rows",
        "input": [],
        "expected": [],
    },
    {
        "name": "handles no columns",
        "input": [""],
        "expected": [""],
    },
    {
        "name": "handles no flowers",
        "input": ["   ", "   ", "   "],
        "expected": ["   ", "   ", "   "],
    },
]

MICRO_EXAMPLES = [
    {
        "name": "valid_row_lookup_truthy",
        "code": "const board = [[' ', '*']]; console.log(Boolean(board[0]));",
        "expected": "true",
    },
    {
        "name": "out_of_bounds_row_falsy",
        "code": "const board = [[' ', '*']]; console.log(Boolean(board[-1]));",
        "expected": "false",
    },
]


def get_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return res.stdout.strip() or res.stderr.strip()
    except Exception as exc:
        return f"unavailable ({exc})"


def hash_files(base_dir: Path, rel_paths: list[str]) -> dict[str, str]:
    return {
        rel: hashlib.sha256((base_dir / rel).read_bytes()).hexdigest()
        for rel in rel_paths
    }


def enable_all_tests(test_file: Path) -> None:
    content = test_file.read_text(encoding="utf-8")
    updated = re.sub(r"\bxtest\s*\(", "test(", content)
    updated = re.sub(r"\btest\.skip\s*\(", "test(", updated)
    test_file.write_text(updated, encoding="utf-8")


def run_micro_examples() -> list[dict]:
    results = []
    for ex in MICRO_EXAMPLES:
        proc = subprocess.run(
            ["node", "-e", ex["code"]],
            capture_output=True,
            text=True,
        )
        actual = proc.stdout.strip()
        passed = (proc.returncode == 0) and (actual == ex["expected"])
        results.append({
            "name": ex["name"],
            "code": ex["code"],
            "expected": ex["expected"],
            "actual": actual,
            "return_code": proc.returncode,
            "passed": passed,
        })
    return results


def run_isolated(
    mode: str,
    sol_rel: str,
    test_rel: str,
    ex_rel: str,
    tracked_files: list[str],
) -> dict:
    hashes_before = hash_files(EXERCISE_DIR, tracked_files)
    tmp_record = None
    proc_rc = None
    jdata = {}
    cmd = []

    try:
        with tempfile.TemporaryDirectory(prefix=f"r53_t047_{mode}_") as tmp_dir:
            tmp_root = Path(tmp_dir)
            tmp_record = str(tmp_root)
            tmp_ex = tmp_root / "flower-field"
            shutil.copytree(EXERCISE_DIR, tmp_ex, symlinks=True)

            root_nm = REPO_ROOT / "node_modules"
            tmp_nm = tmp_ex / "node_modules"
            if root_nm.exists() and not tmp_nm.exists():
                os.symlink(root_nm, tmp_nm)

            target_sol = tmp_ex / sol_rel
            if mode == "reference":
                shutil.copy2(tmp_ex / ex_rel, target_sol)
            elif mode == "failing_impl":
                target_sol.write_text(
                    "export function annotate() { return ['invalid']; }\n",
                    encoding="utf-8",
                )
            elif mode == "zero_tests":
                shutil.copy2(tmp_ex / ex_rel, target_sol)

            enable_all_tests(tmp_ex / test_rel)

            jest_json = tmp_root / "jest-output.json"
            cmd = [
                "npm",
                "test",
                "--",
                "--watchAll=false",
                "--json",
                f"--outputFile={jest_json}",
            ]
            if mode == "zero_tests":
                cmd.extend(["-t", "__NO_SUCH_FLOWER_TEST__"])

            env = {**os.environ, "CI": "true"}
            proc = subprocess.run(
                cmd,
                cwd=tmp_ex,
                env=env,
                capture_output=True,
                text=True,
            )
            proc_rc = proc.returncode
            if jest_json.exists():
                jdata = json.loads(jest_json.read_text(encoding="utf-8"))
    finally:
        temp_cleaned = tmp_record is not None and not Path(tmp_record).exists()
        hashes_after = hash_files(EXERCISE_DIR, tracked_files)

    passed = jdata.get("numPassedTests", 0)
    failed = jdata.get("numFailedTests", 0)
    executed = passed + failed
    amap = {
        a.get("title", "").lower(): a.get("status", "unknown")
        for s in jdata.get("testResults", [])
        for a in s.get("assertionResults", [])
    }

    if mode == "reference":
        verdict = (
            "pass"
            if (proc_rc == 0 and executed > 0 and failed == 0)
            else "fail"
        )
    elif mode == "failing_impl":
        verdict = (
            "fail_assertion"
            if (proc_rc != 0 and failed > 0)
            else "unexpected_pass"
        )
    else:
        verdict = (
            "fail_zero_tests"
            if executed == 0
            else "unexpected_execution"
        )

    return {
        "mode": mode,
        "command": " ".join(cmd),
        "child_return_code": proc_rc,
        "counts": {
            "total_in_suite": jdata.get("numTotalTests", 0),
            "executed": executed,
            "passed": passed,
            "failed": failed,
        },
        "verdict": verdict,
        "temp_dir_cleaned": temp_cleaned,
        "hashes_identical": hashes_before == hashes_after,
        "assertion_map": amap,
        "expected_verdict": (
            "pass"
            if mode == "reference"
            else "fail_assertion"
            if mode == "failing_impl"
            else "fail_zero_tests"
        ),
    }


def audit_hints() -> dict:
    if not HINTS_PATH.exists():
        return {"exists": False, "passed": False}

    text = HINTS_PATH.read_text(encoding="utf-8")
    checks = {
        "names_construct_coercion": (
            "coercion" in text.lower() or "truthy" in text.lower()
        ),
        "names_adjacentSquareIsOnBoard": "adjacentSquareIsOnBoard" in text,
        "contains_micro_examples": (
            "Boolean(board[0])" in text and "Boolean(board[-1])" in text
        ),
        "contains_expected_output": "true" in text and "false" in text,
        "contains_language_reference_link": "http" in text,
        "mentions_handles_no_rows": "handles no rows" in text,
        "mentions_handles_no_columns": "handles no columns" in text,
        "mentions_handles_no_flowers": "handles no flowers" in text,
    }
    return {
        "exists": True,
        "path": str(HINTS_PATH.relative_to(REPO_ROOT)),
        "checks": checks,
        "passed": all(checks.values()),
    }


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"FAIL: config.json not found at {CONFIG_PATH}", file=sys.stderr)
        return 1

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    files = cfg.get("files", {})
    sol_rel = files.get("solution", ["flower-field.js"])[0]
    test_rel = files.get("test", ["flower-field.spec.js"])[0]
    ex_rel = files.get("example", [".meta/proof.ci.js"])[0]

    tracked = [sol_rel, test_rel, ex_rel]
    stub_content = (EXERCISE_DIR / sol_rel).read_text(encoding="utf-8")
    stub_unsolved = (
        "Remove this line and implement the function" in stub_content
        or "throw new Error" in stub_content
    )

    versions = {
        "python": sys.version.split()[0],
        "node": get_version(["node", "--version"]),
        "npm": get_version(["npm", "--version"]),
    }

    micro_results = run_micro_examples()
    micro_all_passed = all(m["passed"] for m in micro_results)

    ref_run = run_isolated("reference", sol_rel, test_rel, ex_rel, tracked)
    fail_run = run_isolated("failing_impl", sol_rel, test_rel, ex_rel, tracked)
    zero_run = run_isolated("zero_tests", sol_rel, test_rel, ex_rel, tracked)

    named_results = []
    named_ok = True
    for c in NAMED_CASES:
        name_lower = c["name"].lower()
        ref_status = ref_run["assertion_map"].get(name_lower, "not_found")
        passed = (ref_status == "passed")
        if not passed:
            named_ok = False
        named_results.append({
            "case": c["name"],
            "input": c["input"],
            "expected": c["expected"],
            "reference_status": ref_status,
            "passed": passed,
        })

    hint_audit = audit_hints()

    all_hashes_ok = all(
        r["hashes_identical"]
        for r in (ref_run, fail_run, zero_run)
    )
    all_cleaned = all(
        r["temp_dir_cleaned"]
        for r in (ref_run, fail_run, zero_run)
    )

    report = {
        "task": "R53-T047",
        "exercise": "exercises/practice/flower-field",
        "resolved_paths": {
            "solution": sol_rel,
            "test": test_rel,
            "example": ex_rel,
        },
        "tool_versions": versions,
        "learner_stub_unsolved": stub_unsolved,
        "micro_examples": micro_results,
        "micro_examples_all_passed": micro_all_passed,
        "named_cases": named_results,
        "runs": {
            "reference": {k: v for k, v in ref_run.items() if k != "assertion_map"},
            "failing_impl": {k: v for k, v in fail_run.items() if k != "assertion_map"},
            "zero_tests": {k: v for k, v in zero_run.items() if k != "assertion_map"},
        },
        "hint_audit": hint_audit,
        "all_learner_hashes_identical": all_hashes_ok,
        "all_temp_dirs_cleaned": all_cleaned,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Micro-examples passed: {micro_all_passed} ({len(micro_results)}/{len(micro_results)})")
    print(f"Reference run: {ref_run['verdict']} ({ref_run['counts']['passed']}/{ref_run['counts']['total_in_suite']})")
    print(f"Failing run: {fail_run['verdict']}")
    print(f"Zero tests run: {zero_run['verdict']}")
    print(f"Named cases passed: {named_ok}")
    print(f"Learner stub unsolved: {stub_unsolved}")
    print(f"Hints audit passed: {hint_audit['passed']}")
    print(f"Report saved to: {REPORT_PATH}")

    ok = (
        stub_unsolved
        and micro_all_passed
        and named_ok
        and ref_run["verdict"] == "pass"
        and fail_run["verdict"] == "fail_assertion"
        and zero_run["verdict"] == "fail_zero_tests"
        and hint_audit["passed"]
        and all_hashes_ok
        and all_cleaned
    )
    if not ok:
        print("FAIL: One or more R53-T047 verification checks failed.", file=sys.stderr)
        return 1

    print("PASS: Micro-examples, named cases, reference execution, guards, hint audit, and stub integrity verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
