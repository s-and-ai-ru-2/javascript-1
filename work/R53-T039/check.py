#!/usr/bin/env python3
"""Isolated runner & verification suite for R53-T039 (exercises/practice/satellite)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "satellite"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"

NAMED_CASES = [
    {"name": "Empty tree", "input": {"preorder": [], "inorder": []}, "expected": {}},
    {
        "name": "Tree with one item",
        "input": {"preorder": ["a"], "inorder": ["a"]},
        "expected": {"value": "a", "left": {}, "right": {}},
    },
    {
        "name": "Tree with many items",
        "input": {"preorder": ["a", "i", "x", "f", "r"], "inorder": ["i", "a", "f", "x", "r"]},
        "expected": {
            "value": "a",
            "left": {"value": "i", "left": {}, "right": {}},
            "right": {
                "value": "x",
                "left": {"value": "f", "left": {}, "right": {}},
                "right": {"value": "r", "left": {}, "right": {}},
            },
        },
    },
]


def get_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return res.stdout.strip() or res.stderr.strip()
    except Exception as exc:
        return f"unavailable ({exc})"


def hash_learner_files(exercise_dir: Path, rel_paths: list[str]) -> dict[str, str]:
    hashes = {}
    for rel in rel_paths:
        target = exercise_dir / rel
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        hashes[rel] = digest
    return hashes


def enable_all_tests(test_file: Path) -> None:
    content = test_file.read_text(encoding="utf-8")
    updated = re.sub(r"\bxtest\s*\(", "test(", content)
    updated = re.sub(r"\btest\.skip\s*\(", "test(", updated)
    test_file.write_text(updated, encoding="utf-8")


def run_isolated_scenario(
    scenario: str,
    sol_rel: str,
    test_rel: str,
    ex_rel: str,
    tracked_files: list[str],
) -> dict:
    hashes_before = hash_learner_files(EXERCISE_DIR, tracked_files)
    tmp_path_record = None
    proc_rc = None
    jdata = {}
    cmd = []

    try:
        with tempfile.TemporaryDirectory(prefix=f"r53_t039_{scenario}_") as tmp_dir:
            tmp_root = Path(tmp_dir)
            tmp_path_record = str(tmp_root)
            tmp_ex = tmp_root / "satellite"
            shutil.copytree(EXERCISE_DIR, tmp_ex, symlinks=True)

            root_nm = REPO_ROOT / "node_modules"
            tmp_nm = tmp_ex / "node_modules"
            if root_nm.exists() and not tmp_nm.exists():
                os.symlink(root_nm, tmp_nm)

            if scenario == "failing_reference":
                (tmp_ex / sol_rel).write_text(
                    "export const treeFromTraversals = () => ({ broken: true });\n",
                    encoding="utf-8",
                )
            else:
                shutil.copy2(tmp_ex / ex_rel, tmp_ex / sol_rel)

            enable_all_tests(tmp_ex / test_rel)

            jest_json = tmp_root / "jest-output.json"
            cmd = ["npm", "test", "--", "--watchAll=false", "--json", f"--outputFile={jest_json}"]
            if scenario == "empty_test_selection":
                cmd.extend(["-t", "__NO_SUCH_SATELLITE_TEST__"])

            env = {**os.environ, "CI": "true"}
            proc = subprocess.run(cmd, cwd=tmp_ex, env=env, capture_output=True, text=True)
            proc_rc = proc.returncode
            if jest_json.exists():
                jdata = json.loads(jest_json.read_text(encoding="utf-8"))
    finally:
        temp_cleaned = tmp_path_record is not None and not Path(tmp_path_record).exists()
        hashes_after = hash_learner_files(EXERCISE_DIR, tracked_files)

    total = jdata.get("numTotalTests", 0)
    passed = jdata.get("numPassedTests", 0)
    failed = jdata.get("numFailedTests", 0)
    pending = jdata.get("numPendingTests", 0)
    executed = passed + failed

    amap = {
        a.get("title", "").lower(): a.get("status", "unknown")
        for s in jdata.get("testResults", [])
        for a in s.get("assertionResults", [])
    }

    if scenario == "real_reference":
        runner_verdict = "pass" if (proc_rc == 0 and executed > 0 and failed == 0) else "fail"
    elif scenario == "failing_reference":
        runner_verdict = "fail_assertion" if (proc_rc != 0 and failed > 0) else "unexpected_pass"
    else:
        runner_verdict = "fail_zero_tests" if executed == 0 else "unexpected_execution"

    return {
        "scenario": scenario,
        "command": " ".join(cmd),
        "child_return_code": proc_rc,
        "counts": {
            "total_in_suite": total,
            "executed": executed,
            "passed": passed,
            "failed": failed,
            "skipped_or_pending": pending,
        },
        "runner_verdict": runner_verdict,
        "temp_dir_cleaned": temp_cleaned,
        "hashes_before": hashes_before,
        "hashes_after": hashes_after,
        "hashes_identical": hashes_before == hashes_after,
        "assertion_map": amap,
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

    real_run = run_isolated_scenario("real_reference", sol_rel, test_rel, ex_rel, tracked_files)
    fail_run = run_isolated_scenario("failing_reference", sol_rel, test_rel, ex_rel, tracked_files)
    zero_run = run_isolated_scenario("empty_test_selection", sol_rel, test_rel, ex_rel, tracked_files)

    amap = real_run.pop("assertion_map")
    fail_run.pop("assertion_map")
    zero_run.pop("assertion_map")

    named_results = []
    bad_named = []
    for c in NAMED_CASES:
        status = amap.get(c["name"].lower(), "not_found")
        named_results.append({"case": c["name"], "input": c["input"], "expected": c["expected"], "actual_status": status})
        if status != "passed":
            bad_named.append(c["name"])

    all_hashes_ok = all(r["hashes_identical"] for r in (real_run, fail_run, zero_run))
    all_cleaned = all(r["temp_dir_cleaned"] for r in (real_run, fail_run, zero_run))

    report = {
        "task": "R53-T039",
        "exercise": "exercises/practice/satellite",
        "resolved_paths": {"solution": sol_rel, "test": test_rel, "example": ex_rel},
        "tool_versions": versions,
        "learner_stub_unsolved": stub_unsolved,
        "named_cases": named_results,
        "runs": {
            "real_reference": {**real_run, "expected_verdict": "pass"},
            "failing_reference": {**fail_run, "expected_verdict": "fail_assertion"},
            "empty_test_selection": {**zero_run, "expected_verdict": "fail_zero_tests"},
        },
        "all_learner_hashes_identical": all_hashes_ok,
        "all_temp_dirs_cleaned": all_cleaned,
    }

    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rc_real = real_run["counts"]
    print(f"Real reference executed: {rc_real['executed']} (passed: {rc_real['passed']}, failed: {rc_real['failed']})")
    print(f"Failing reference verdict: {fail_run['runner_verdict']} (child rc={fail_run['child_return_code']}, failed={fail_run['counts']['failed']})")
    print(f"Empty selection verdict: {zero_run['runner_verdict']} (executed={zero_run['counts']['executed']})")
    print(f"Hashes identical across all runs: {all_hashes_ok} | Temp dirs cleaned: {all_cleaned}")
    print(f"Report saved to: {REPORT_PATH.relative_to(REPO_ROOT)}")

    ok = (
        stub_unsolved
        and real_run["runner_verdict"] == "pass"
        and not bad_named
        and fail_run["runner_verdict"] == "fail_assertion"
        and zero_run["runner_verdict"] == "fail_zero_tests"
        and all_hashes_ok
        and all_cleaned
    )
    if not ok:
        print("FAIL: One or more R53-T039 verification assertions failed.", file=sys.stderr)
        return 1

    print("PASS: Reference suite, failure propagation, zero-test guard, hash integrity, and cleanup all verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
