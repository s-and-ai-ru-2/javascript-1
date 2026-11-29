#!/usr/bin/env python3
"""Verification script for R53-T036 (exercises/practice/kindergarten-garden)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "kindergarten-garden"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"

NAMED_CASES = [
    {
        "name": "garden with single student",
        "diagram": "RC\nGG",
        "student": "Alice",
        "expected": ["radishes", "clover", "grass", "grass"],
    },
    {
        "name": "different garden with single student",
        "diagram": "VC\nRC",
        "student": "Alice",
        "expected": ["violets", "clover", "radishes", "clover"],
    },
    {
        "name": "garden with two students",
        "diagram": "VVCG\nVVRC",
        "student": "Bob",
        "expected": ["clover", "grass", "radishes", "clover"],
    },
]

# Independently written alternative: non-mutating sorted roster copy + lazy slice-on-query
ALTERNATIVE_IMPL = """const DEFAULT_ROSTER = [
  'Alice',
  'Bob',
  'Charlie',
  'David',
  'Eve',
  'Fred',
  'Ginny',
  'Harriet',
  'Ileana',
  'Joseph',
  'Kincaid',
  'Larry',
];

const SEED_TO_PLANT = new Map([
  ['G', 'grass'],
  ['C', 'clover'],
  ['R', 'radishes'],
  ['V', 'violets'],
]);

export class Garden {
  constructor(diagram, students = DEFAULT_ROSTER) {
    this.rows = diagram.split('\\n');
    this.sortedRoster = [...students].sort();
  }

  plants(student) {
    const rank = this.sortedRoster.indexOf(student);
    if (rank === -1) {
      return undefined;
    }
    const startCol = rank * 2;
    const endCol = startCol + 2;
    const codes =
      this.rows[0].slice(startCol, endCol) +
      this.rows[1].slice(startCol, endCol);
    return Array.from(codes, (code) => SEED_TO_PLANT.get(code));
  }
}
"""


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
        with tempfile.TemporaryDirectory(prefix=f"r53_t036_{mode}_") as tmp_dir:
            tmp_root = Path(tmp_dir)
            tmp_record = str(tmp_root)
            tmp_ex = tmp_root / "kindergarten-garden"
            shutil.copytree(EXERCISE_DIR, tmp_ex, symlinks=True)

            root_nm = REPO_ROOT / "node_modules"
            tmp_nm = tmp_ex / "node_modules"
            if root_nm.exists() and not tmp_nm.exists():
                os.symlink(root_nm, tmp_nm)

            target_sol = tmp_ex / sol_rel
            if mode == "reference":
                shutil.copy2(tmp_ex / ex_rel, target_sol)
            elif mode == "alternative":
                target_sol.write_text(ALTERNATIVE_IMPL, encoding="utf-8")
            elif mode == "failing_impl":
                target_sol.write_text(
                    "export class Garden { plants() { return []; } }\n",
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
                cmd.extend(["-t", "__NO_SUCH_GARDEN_TEST__"])

            env = {**os.environ, "CI": "true"}
            proc = subprocess.run(cmd, cwd=tmp_ex, env=env, capture_output=True, text=True)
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

    if mode in ("reference", "alternative"):
        verdict = "pass" if (proc_rc == 0 and executed > 0 and failed == 0) else "fail"
    elif mode == "failing_impl":
        verdict = "fail_assertion" if (proc_rc != 0 and failed > 0) else "unexpected_pass"
    else:
        verdict = "fail_zero_tests" if executed == 0 else "unexpected_execution"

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
    }


def verify_hint_doc() -> dict:
    if not HINTS_PATH.exists():
        return {"exists": False, "passed": False, "reason": "Missing .docs/hints.md"}

    text = HINTS_PATH.read_text(encoding="utf-8")
    lower = text.lower()
    checks = {
        "mentions_single_student_1": "rc\\ngg" in lower and "garden with single student" in lower,
        "mentions_single_student_2": "vc\\nrc" in lower and "different garden with single student" in lower,
        "mentions_two_students": "vvcg\\nvvrc" in lower and "garden with two students" in lower,
        "discusses_tradeoffs": ("trade-off" in lower or "tradeoff" in lower) and "memory" in lower,
        "avoids_full_solution_listing": "export class garden" not in lower and "constructor(" not in lower,
    }
    return {
        "exists": True,
        "path": str(HINTS_PATH.relative_to(REPO_ROOT)),
        "checks": checks,
        "passed": all(checks.values()),
    }


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"ERROR: Missing {CONFIG_PATH}", file=sys.stderr)
        return 1

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    files = cfg["files"]
    sol_rel, test_rel, ex_rel = files["solution"][0], files["test"][0], files["example"][0]
    tracked_files = [sol_rel, test_rel]

    versions = {
        "python": sys.version.split()[0],
        "node": get_version(["node", "--version"]),
        "npm": get_version(["npm", "--version"]),
    }

    stub_text = (EXERCISE_DIR / sol_rel).read_text(encoding="utf-8")
    stub_unsolved = "Remove this line and implement the function" in stub_text

    ref_text = (EXERCISE_DIR / ex_rel).read_text(encoding="utf-8")
    distinct_approach = (
        "this.plots" in ref_text
        and "this.plots" not in ALTERNATIVE_IMPL
        and "this.sortedRoster" in ALTERNATIVE_IMPL
    )

    ref_run = run_isolated("reference", sol_rel, test_rel, ex_rel, tracked_files)
    alt_run = run_isolated("alternative", sol_rel, test_rel, ex_rel, tracked_files)
    fail_run = run_isolated("failing_impl", sol_rel, test_rel, ex_rel, tracked_files)
    zero_run = run_isolated("zero_tests", sol_rel, test_rel, ex_rel, tracked_files)

    ref_map = ref_run.pop("assertion_map")
    alt_map = alt_run.pop("assertion_map")
    fail_run.pop("assertion_map")
    zero_run.pop("assertion_map")

    parity_equal = ref_map == alt_map and len(ref_map) > 0

    named_results = []
    bad_named = []
    for c in NAMED_CASES:
        key = c["name"].lower()
        ref_st = ref_map.get(key, "not_found")
        alt_st = alt_map.get(key, "not_found")
        named_results.append(
            {
                "case": c["name"],
                "input": {"diagram": c["diagram"], "student": c["student"]},
                "expected": c["expected"],
                "reference_status": ref_st,
                "alternative_status": alt_st,
                "agreed": ref_st == "passed" and alt_st == "passed",
            }
        )
        if ref_st != "passed" or alt_st != "passed":
            bad_named.append(c["name"])

    hint_audit = verify_hint_doc()
    all_hashes_ok = all(r["hashes_identical"] for r in (ref_run, alt_run, fail_run, zero_run))
    all_cleaned = all(r["temp_dir_cleaned"] for r in (ref_run, alt_run, fail_run, zero_run))

    report = {
        "task": "R53-T036",
        "exercise": "exercises/practice/kindergarten-garden",
        "resolved_paths": {"solution": sol_rel, "test": test_rel, "example": ex_rel},
        "tool_versions": versions,
        "learner_stub_unsolved": stub_unsolved,
        "implementations_structurally_distinct": distinct_approach,
        "implementations_assertion_parity": parity_equal,
        "named_cases": named_results,
        "runs": {
            "reference": {**ref_run, "expected_verdict": "pass"},
            "alternative": {**alt_run, "expected_verdict": "pass"},
            "failing_impl": {**fail_run, "expected_verdict": "fail_assertion"},
            "zero_tests": {**zero_run, "expected_verdict": "fail_zero_tests"},
        },
        "hint_audit": hint_audit,
        "all_learner_hashes_identical": all_hashes_ok,
        "all_temp_dirs_cleaned": all_cleaned,
    }

    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rc_ref = ref_run["counts"]
    rc_alt = alt_run["counts"]
    print(f"Reference executed: {rc_ref['executed']} (passed: {rc_ref['passed']}, failed: {rc_ref['failed']})")
    print(f"Alternative executed: {rc_alt['executed']} (passed: {rc_alt['passed']}, failed: {rc_alt['failed']})")
    print(f"Assertion parity across all {len(ref_map)} tests: {parity_equal} | Distinct approach: {distinct_approach}")
    print(f"Failure guard: {fail_run['verdict']} | Zero-test guard: {zero_run['verdict']}")
    print(f"Hint audit passed: {hint_audit['passed']} | Hashes identical: {all_hashes_ok}")
    print(f"Report saved to: {REPORT_PATH.relative_to(REPO_ROOT)}")

    ok = (
        stub_unsolved
        and distinct_approach
        and parity_equal
        and ref_run["verdict"] == "pass"
        and alt_run["verdict"] == "pass"
        and not bad_named
        and fail_run["verdict"] == "fail_assertion"
        and zero_run["verdict"] == "fail_zero_tests"
        and hint_audit["passed"]
        and all_hashes_ok
        and all_cleaned
    )
    if not ok:
        print("FAIL: One or more R53-T036 verification checks failed.", file=sys.stderr)
        return 1

    print("PASS: Reference & alternative parity, named cases, guards, hint audit, and stub integrity verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
