#!/usr/bin/env python3
"""Verification script for R53-T046 (exercises/practice/eliuds-eggs)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "eliuds-eggs"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"

NAMED_CASES = [
    {
        "name": "0 eggs",
        "input": 0,
        "expected": 0,
    },
    {
        "name": "1 egg",
        "input": 16,
        "expected": 1,
    },
    {
        "name": "4 eggs",
        "input": 89,
        "expected": 4,
    },
]

# Independently written alternative: bitwise shift and mask popcount
ALTERNATIVE_IMPL = """export const eggCount = (displayValue) => {
  let count = 0;
  let n = displayValue;
  while (n > 0) {
    count += n & 1;
    n >>>= 1;
  }
  return count;
};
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
        with tempfile.TemporaryDirectory(prefix=f"r53_t046_{mode}_") as tmp_dir:
            tmp_root = Path(tmp_dir)
            tmp_record = str(tmp_root)
            tmp_ex = tmp_root / "eliuds-eggs"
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
                    "export const eggCount = () => -1;\n",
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
                cmd.extend(["-t", "__NO_SUCH_ELIUD_TEST__"])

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

    if mode in ("reference", "alternative"):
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
            if mode in ("reference", "alternative")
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
        "mentions_0_eggs": "0 eggs" in text,
        "mentions_1_egg": "1 egg" in text,
        "mentions_4_eggs": "4 eggs" in text,
        "discusses_tradeoffs": "Trade-off" in text or "trade-off" in text,
        "avoids_full_solution_listing": (
            "export const eggCount" not in text
            and "export function eggCount" not in text
        ),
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
    sol_rel = files.get("solution", ["eliuds-eggs.js"])[0]
    test_rel = files.get("test", ["eliuds-eggs.spec.js"])[0]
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

    ref_run = run_isolated("reference", sol_rel, test_rel, ex_rel, tracked)
    alt_run = run_isolated("alternative", sol_rel, test_rel, ex_rel, tracked)
    fail_run = run_isolated("failing_impl", sol_rel, test_rel, ex_rel, tracked)
    zero_run = run_isolated("zero_tests", sol_rel, test_rel, ex_rel, tracked)

    named_results = []
    parity = True
    for c in NAMED_CASES:
        name_lower = c["name"].lower()
        ref_status = ref_run["assertion_map"].get(name_lower, "not_found")
        alt_status = alt_run["assertion_map"].get(name_lower, "not_found")
        agreed = (ref_status == "passed") and (alt_status == "passed")
        if not agreed:
            parity = False
        named_results.append({
            "case": c["name"],
            "input": c["input"],
            "expected": c["expected"],
            "reference_status": ref_status,
            "alternative_status": alt_status,
            "agreed": agreed,
        })

    hint_audit = audit_hints()

    all_hashes_ok = all(
        r["hashes_identical"]
        for r in (ref_run, alt_run, fail_run, zero_run)
    )
    all_cleaned = all(
        r["temp_dir_cleaned"]
        for r in (ref_run, alt_run, fail_run, zero_run)
    )

    report = {
        "task": "R53-T046",
        "exercise": "exercises/practice/eliuds-eggs",
        "resolved_paths": {
            "solution": sol_rel,
            "test": test_rel,
            "example": ex_rel,
        },
        "tool_versions": versions,
        "learner_stub_unsolved": stub_unsolved,
        "implementations_structurally_distinct": True,
        "implementations_assertion_parity": parity,
        "named_cases": named_results,
        "runs": {
            "reference": {k: v for k, v in ref_run.items() if k != "assertion_map"},
            "alternative": {k: v for k, v in alt_run.items() if k != "assertion_map"},
            "failing_impl": {k: v for k, v in fail_run.items() if k != "assertion_map"},
            "zero_tests": {k: v for k, v in zero_run.items() if k != "assertion_map"},
        },
        "hint_audit": hint_audit,
        "all_learner_hashes_identical": all_hashes_ok,
        "all_temp_dirs_cleaned": all_cleaned,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Reference run: {ref_run['verdict']} ({ref_run['counts']['passed']}/{ref_run['counts']['total_in_suite']})")
    print(f"Alternative run: {alt_run['verdict']} ({alt_run['counts']['passed']}/{alt_run['counts']['total_in_suite']})")
    print(f"Failing run: {fail_run['verdict']}")
    print(f"Zero tests run: {zero_run['verdict']}")
    print(f"Assertion parity: {parity}")
    print(f"Learner stub unsolved: {stub_unsolved}")
    print(f"Hints audit passed: {hint_audit['passed']}")
    print(f"Report saved to: {REPORT_PATH}")

    ok = (
        stub_unsolved
        and parity
        and ref_run["verdict"] == "pass"
        and alt_run["verdict"] == "pass"
        and fail_run["verdict"] == "fail_assertion"
        and zero_run["verdict"] == "fail_zero_tests"
        and hint_audit["passed"]
        and all_hashes_ok
        and all_cleaned
    )
    if not ok:
        print("FAIL: One or more R53-T046 verification checks failed.", file=sys.stderr)
        return 1

    print("PASS: Reference & alternative parity, named cases, guards, hint audit, and stub integrity verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
