#!/usr/bin/env python3
"""Isolated test runner for exercises/practice/protein-translation (R53-T049)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "protein-translation"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"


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


def run_in_temp_dir(
    mode: str = "reference",
    filter_pattern: str | None = None,
) -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing config.json at {CONFIG_PATH}")

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    files = cfg.get("files", {})
    sol_rel = files.get("solution", ["protein-translation.js"])[0]
    test_rel = files.get("test", ["protein-translation.spec.js"])[0]
    ex_rel = files.get("example", [".meta/proof.ci.js"])[0]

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
                target_sol.write_text(
                    "export const translate = () => ['FAIL'];\n",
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
            if filter_pattern:
                cmd.extend(["-t", filter_pattern])
            elif mode == "zero_tests":
                cmd.extend(["-t", "__NO_SUCH_PROTEIN_TEST__"])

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
        hashes_after = hash_files(EXERCISE_DIR, tracked)

    passed = jdata.get("numPassedTests", 0)
    failed = jdata.get("numFailedTests", 0)
    executed = passed + failed

    amap = {
        a.get("title", "").lower(): a.get("status", "unknown")
        for s in jdata.get("testResults", [])
        for a in s.get("assertionResults", [])
    }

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
        "counts": {
            "total_in_suite": jdata.get("numTotalTests", 0),
            "executed": executed,
            "passed": passed,
            "failed": failed,
        },
        "verdict": verdict,
        "temp_dir_cleaned": temp_cleaned,
        "hashes_identical": (hashes_before == hashes_after),
        "assertion_map": amap,
    }


def main() -> int:
    try:
        res = run_in_temp_dir("reference")
        print(f"PASS: Isolated runner executed successfully. Verdict: {res['verdict']}")
        print(f"Executed cases: {res['counts']['executed']} (passed: {res['counts']['passed']}, failed: {res['counts']['failed']})")
        print(f"Learner files unchanged: {res['hashes_identical']}, temp cleaned: {res['temp_dir_cleaned']}")
        return 0 if res["verdict"] == "pass" else 1
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
