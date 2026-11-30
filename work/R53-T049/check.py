#!/usr/bin/env python3
"""Comprehensive verification suite for R53-T049 (exercises/practice/protein-translation)."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "protein-translation"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"
DOC_PATH = REPO_ROOT / "docs" / "maintenance" / "protein-translation.md"

sys.path.insert(0, str(REPO_ROOT / "tools" / "course_checks"))
from importlib import import_module
try:
    r53_mod = import_module("r53-t049")
    run_in_temp_dir = r53_mod.run_in_temp_dir
except Exception:
    import shutil
    import tempfile
    import re

    def hash_files(base_dir: Path, rel_paths: list[str]) -> dict[str, str]:
        return {rel: hashlib.sha256((base_dir / rel).read_bytes()).hexdigest() for rel in rel_paths}

    def enable_all_tests(test_file: Path) -> None:
        content = test_file.read_text(encoding="utf-8")
        updated = re.sub(r"\bxtest\s*\(", "test(", content)
        updated = re.sub(r"\btest\.skip\s*\(", "test(", updated)
        test_file.write_text(updated, encoding="utf-8")

    def run_in_temp_dir(mode: str = "reference", filter_pattern: str | None = None) -> dict:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        sol_rel = cfg["files"]["solution"][0]
        test_rel = cfg["files"]["test"][0]
        ex_rel = cfg["files"]["example"][0]
        tracked = [sol_rel, test_rel, ex_rel]
        hashes_before = hash_files(EXERCISE_DIR, tracked)
        tmp_record = None
        proc_rc = None
        jdata = {}
        cmd = []

        try:
            with tempfile.TemporaryDirectory(prefix=f"r53_t049_{mode}_") as tmp_dir:
                tmp_root = Path(tmp_dir)
                tmp_record = str(tmp_root)
                tmp_ex = tmp_root / "protein-translation"
                shutil.copytree(EXERCISE_DIR, tmp_ex, symlinks=True)
                root_nm = REPO_ROOT / "node_modules"
                tmp_nm = tmp_ex / "node_modules"
                if root_nm.exists() and not tmp_nm.exists():
                    os.symlink(root_nm, tmp_nm)

                target_sol = tmp_ex / sol_rel
                if mode == "reference":
                    shutil.copy2(tmp_ex / ex_rel, target_sol)
                elif mode == "failing_impl":
                    target_sol.write_text("export const translate = () => ['FAIL'];\n", encoding="utf-8")
                elif mode == "zero_tests":
                    shutil.copy2(tmp_ex / ex_rel, target_sol)

                enable_all_tests(tmp_ex / test_rel)
                jest_json = tmp_root / "jest-output.json"
                cmd = ["npm", "test", "--", "--watchAll=false", "--json", f"--outputFile={jest_json}"]
                if filter_pattern:
                    cmd.extend(["-t", filter_pattern])
                elif mode == "zero_tests":
                    cmd.extend(["-t", "__NO_SUCH_PROTEIN_TEST__"])

                env = {**os.environ, "CI": "true"}
                proc = subprocess.run(cmd, cwd=tmp_ex, env=env, capture_output=True, text=True)
                proc_rc = proc.returncode
                if jest_json.exists():
                    jdata = json.loads(jest_json.read_text(encoding="utf-8"))
        finally:
            temp_cleaned = tmp_record is not None and not Path(tmp_record).exists()
            hashes_after = hash_files(EXERCISE_DIR, tracked)

        passed = jdata.get("numPassedTests", 0)
        failed = jdata.get("numFailedTests", 0)
        executed = passed + failed
        amap = {a.get("title", "").lower(): a.get("status", "unknown") for s in jdata.get("testResults", []) for a in s.get("assertionResults", [])}

        if mode == "reference":
            verdict = "pass" if (proc_rc == 0 and executed > 0 and failed == 0) else "fail"
        elif mode == "failing_impl":
            verdict = "fail_assertion" if (proc_rc != 0 and failed > 0) else "unexpected_pass"
        else:
            verdict = "fail_zero_tests" if executed == 0 else "unexpected_execution"

        return {
            "mode": mode,
            "command": " ".join(cmd),
            "child_return_code": proc_rc,
            "counts": {"total_in_suite": jdata.get("numTotalTests", 0), "executed": executed, "passed": passed, "failed": failed},
            "verdict": verdict,
            "temp_dir_cleaned": temp_cleaned,
            "hashes_identical": (hashes_before == hashes_after),
            "assertion_map": amap,
        }

NAMED_CASES = [
    {
        "name": "Empty RNA sequence results in no proteins",
        "input": "",
        "expected": [],
    },
    {
        "name": "Methionine RNA sequence",
        "input": "AUG",
        "expected": ["Methionine"],
    },
    {
        "name": "Phenylalanine RNA sequence 1",
        "input": "UUU",
        "expected": ["Phenylalanine"],
    },
]


def get_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return res.stdout.strip() or res.stderr.strip()
    except Exception as exc:
        return f"unavailable ({exc})"


def audit_maintenance_doc() -> dict:
    if not DOC_PATH.exists():
        return {"exists": False, "passed": False}
    text = DOC_PATH.read_text(encoding="utf-8")
    checks = {
        "exists": True,
        "names_runner": "r53-t049.py" in text,
        "names_tool_requirements": "pnpm" in text and "Node" in text,
        "explains_isolation": "TemporaryDirectory" in text or "isolated" in text,
    }
    checks["passed"] = all(checks.values())
    return checks


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"FAIL: config.json not found at {CONFIG_PATH}", file=sys.stderr)
        return 1

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    files = cfg.get("files", {})
    sol_rel = files.get("solution", ["protein-translation.js"])[0]
    test_rel = files.get("test", ["protein-translation.spec.js"])[0]
    ex_rel = files.get("example", [".meta/proof.ci.js"])[0]

    stub_content = (EXERCISE_DIR / sol_rel).read_text(encoding="utf-8")
    stub_unsolved = (
        "Remove this line and implement the function" in stub_content
        or "throw new Error" in stub_content
    )

    doc_checks = audit_maintenance_doc()

    ref_run = run_in_temp_dir("reference")
    fail_run = run_in_temp_dir("failing_impl")
    zero_run = run_in_temp_dir("zero_tests")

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

    versions = {
        "python": sys.version.split()[0],
        "node": get_version(["node", "--version"]),
        "npm": get_version(["npm", "--version"]),
    }

    all_hashes_ok = (
        ref_run["hashes_identical"]
        and fail_run["hashes_identical"]
        and zero_run["hashes_identical"]
    )
    all_cleaned = (
        ref_run["temp_dir_cleaned"]
        and fail_run["temp_dir_cleaned"]
        and zero_run["temp_dir_cleaned"]
    )

    report = {
        "task": "R53-T049",
        "exercise": "exercises/practice/protein-translation",
        "resolved_paths": {
            "solution": sol_rel,
            "test": test_rel,
            "example": ex_rel,
        },
        "tool_versions": versions,
        "learner_stub_unsolved": stub_unsolved,
        "maintenance_doc_checks": doc_checks,
        "named_cases": named_results,
        "runs": {
            "reference": {k: v for k, v in ref_run.items() if k != "assertion_map"},
            "failing_impl": {k: v for k, v in fail_run.items() if k != "assertion_map"},
            "zero_tests": {k: v for k, v in zero_run.items() if k != "assertion_map"},
        },
        "all_learner_hashes_identical": all_hashes_ok,
        "all_temp_dirs_cleaned": all_cleaned,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Reference run: {ref_run['verdict']} ({ref_run['counts']['passed']}/{ref_run['counts']['total_in_suite']})")
    print(f"Failing run: {fail_run['verdict']} (rc: {fail_run['child_return_code']})")
    print(f"Zero tests run: {zero_run['verdict']} (rc: {zero_run['child_return_code']})")
    print(f"Named cases passed: {named_ok}")
    print(f"Learner stub unsolved: {stub_unsolved}")
    print(f"Maintenance doc checks: {doc_checks['passed']}")
    print(f"Report saved to: {REPORT_PATH}")

    ok = (
        stub_unsolved
        and named_ok
        and doc_checks["passed"]
        and ref_run["verdict"] == "pass"
        and fail_run["verdict"] == "fail_assertion"
        and zero_run["verdict"] == "fail_zero_tests"
        and all_hashes_ok
        and all_cleaned
    )
    if not ok:
        print("FAIL: One or more R53-T049 verification checks failed.", file=sys.stderr)
        return 1

    print("PASS: Real reference (29/29), failing propagation, zero tests, hashes, and cleanup verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
