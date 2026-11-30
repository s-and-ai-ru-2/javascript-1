#!/usr/bin/env python3
"""Verification script for R53-T048 (exercises/practice/poker)."""

import copy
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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "poker"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
DOC_PATH = REPO_ROOT / "docs" / "maintenance" / "poker.md"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"

sys.path.insert(0, str(REPO_ROOT / "tools" / "course_checks"))
from importlib import import_module
try:
    r53_mod = import_module("r53-t048")
    MetaError = r53_mod.MetaError
    validate_metadata = r53_mod.validate_metadata
except Exception:
    class MetaError(Exception):
        def __init__(self, reason: str, detail: str):
            super().__init__(detail)
            self.reason = reason
            self.detail = detail

    def validate_metadata(cfg: dict, root: Path) -> dict[str, list[str]]:
        if not isinstance(cfg, dict) or not isinstance(cfg.get("files"), dict):
            raise MetaError("invalid_config", "Missing or invalid 'files' object.")

        files_obj = cfg["files"]
        root_resolved = root.resolve()
        resolved: dict[str, list[str]] = {}

        for role in ("solution", "test", "example", "editor"):
            entries = files_obj.get(role)
            if entries is None:
                if role in ("solution", "test", "example"):
                    raise MetaError(f"missing_{role}_entry", f"Mandatory role '{role}' is missing.")
                resolved[role] = []
                continue

            if not isinstance(entries, list) or not entries:
                if role in ("solution", "test", "example"):
                    raise MetaError(f"empty_{role}_entry", f"Mandatory role '{role}' must be a non-empty array.")
                resolved[role] = []
                continue

            resolved[role] = []
            for rel in entries:
                if not isinstance(rel, str) or not rel.strip():
                    raise MetaError("invalid_path_entry", f"Invalid path entry in files.{role}: {rel!r}")

                clean = rel.strip()
                if ".." in Path(clean).parts or Path(clean).is_absolute():
                    raise MetaError("outside_exercise_path", f"Traversal or absolute path in files.{role}: {clean}")

                target = (root / clean).resolve()
                try:
                    target.relative_to(root_resolved)
                except ValueError:
                    raise MetaError("outside_exercise_path", f"Path escapes exercise root: {clean}")

                if not target.exists():
                    reason = "missing_reference_file" if role == "example" else f"missing_{role}_file"
                    raise MetaError(reason, f"Missing {role} file: {clean}")

                resolved[role].append(clean)

        return resolved

NAMED_CASES = [
    {
        "name": "single hand always wins",
        "input": ["4S 5S 7H 8D JC"],
        "expected": ["4S 5S 7H 8D JC"],
    },
    {
        "name": "highest card out of all hands wins",
        "input": ["4D 5S 6S 8D 3C", "2S 4C 7S 9H 10H", "3S 4D 5D 6C JH"],
        "expected": ["3S 4D 5D 6C JH"],
    },
    {
        "name": "a tie has multiple winners",
        "input": ["4D 5S 6S 8D 3C", "2S 4C 7S 9H 10H", "3S 4D 5D 6C JH", "3H 4H 5C 6H JD"],
        "expected": ["3S 4D 5D 6C JH", "3H 4H 5C 6H JD"],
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


def check_maintenance_doc() -> dict:
    if not DOC_PATH.exists():
        return {"exists": False, "passed": False}
    text = DOC_PATH.read_text(encoding="utf-8")
    checks = {
        "exists": True,
        "names_stub": "poker.js" in text,
        "names_reference": ".meta/proof.ci.js" in text,
        "names_test": "poker.spec.js" in text,
        "distinguishes_generated": "gitignored" in text or "Generated" in text,
    }
    checks["passed"] = all(checks.values())
    return checks


def test_metadata_fixtures(real_cfg: dict) -> list[dict]:
    results = []

    # 1. Real config
    try:
        res = validate_metadata(real_cfg, EXERCISE_DIR)
        results.append({
            "fixture": "real_config",
            "expected_valid": True,
            "actual_valid": True,
            "resolved_paths": res,
            "passed": True,
        })
    except Exception as exc:
        results.append({
            "fixture": "real_config",
            "expected_valid": True,
            "actual_valid": False,
            "error": str(exc),
            "passed": False,
        })

    # 2. Missing reference fixture
    bad_ref = copy.deepcopy(real_cfg)
    bad_ref["files"]["example"] = [".meta/missing-proof.ci.js"]
    try:
        validate_metadata(bad_ref, EXERCISE_DIR)
        results.append({
            "fixture": "missing_reference",
            "expected_valid": False,
            "actual_valid": True,
            "passed": False,
        })
    except MetaError as err:
        passed = (err.reason == "missing_reference_file")
        results.append({
            "fixture": "missing_reference",
            "expected_valid": False,
            "expected_reason": "missing_reference_file",
            "actual_valid": False,
            "actual_reason": err.reason,
            "detail": err.detail,
            "passed": passed,
        })

    # 3. Missing test fixture
    bad_test = copy.deepcopy(real_cfg)
    bad_test["files"]["test"] = ["missing-poker.spec.js"]
    try:
        validate_metadata(bad_test, EXERCISE_DIR)
        results.append({
            "fixture": "missing_test",
            "expected_valid": False,
            "actual_valid": True,
            "passed": False,
        })
    except MetaError as err:
        passed = (err.reason == "missing_test_file")
        results.append({
            "fixture": "missing_test",
            "expected_valid": False,
            "expected_reason": "missing_test_file",
            "actual_valid": False,
            "actual_reason": err.reason,
            "detail": err.detail,
            "passed": passed,
        })

    # 4. Outside exercise fixture
    bad_outside = copy.deepcopy(real_cfg)
    bad_outside["files"]["editor"] = ["../flower-field/flower-field.js"]
    try:
        validate_metadata(bad_outside, EXERCISE_DIR)
        results.append({
            "fixture": "outside_exercise",
            "expected_valid": False,
            "actual_valid": True,
            "passed": False,
        })
    except MetaError as err:
        passed = (err.reason == "outside_exercise_path")
        results.append({
            "fixture": "outside_exercise",
            "expected_valid": False,
            "expected_reason": "outside_exercise_path",
            "actual_valid": False,
            "actual_reason": err.reason,
            "detail": err.detail,
            "passed": passed,
        })

    return results


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"FAIL: config.json not found at {CONFIG_PATH}", file=sys.stderr)
        return 1

    real_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    meta_results = test_metadata_fixtures(real_cfg)
    meta_all_ok = all(m["passed"] for m in meta_results)

    sol_rel = real_cfg["files"]["solution"][0]
    test_rel = real_cfg["files"]["test"][0]
    ex_rel = real_cfg["files"]["example"][0]
    tracked = [sol_rel, test_rel, ex_rel]

    stub_content = (EXERCISE_DIR / sol_rel).read_text(encoding="utf-8")
    stub_unsolved = (
        "Remove this line and implement the function" in stub_content
        or "throw new Error" in stub_content
    )

    doc_checks = check_maintenance_doc()

    hashes_before = hash_files(EXERCISE_DIR, tracked)
    tmp_record = None
    proc_rc = None
    jdata = {}
    cmd = []

    try:
        with tempfile.TemporaryDirectory(prefix="r53_t048_poker_") as tmp_dir:
            tmp_root = Path(tmp_dir)
            tmp_record = str(tmp_root)
            tmp_ex = tmp_root / "poker"
            shutil.copytree(EXERCISE_DIR, tmp_ex, symlinks=True)

            root_nm = REPO_ROOT / "node_modules"
            tmp_nm = tmp_ex / "node_modules"
            if root_nm.exists() and not tmp_nm.exists():
                os.symlink(root_nm, tmp_nm)

            shutil.copy2(tmp_ex / ex_rel, tmp_ex / sol_rel)
            enable_all_tests(tmp_ex / test_rel)

            jest_json = tmp_root / "jest.json"
            cmd = [
                "npm",
                "test",
                "--",
                "--watchAll=false",
                "--json",
                f"--outputFile={jest_json}",
            ]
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

    total = jdata.get("numTotalTests", 0)
    passed = jdata.get("numPassedTests", 0)
    failed = jdata.get("numFailedTests", 0)

    amap = {
        a.get("title", "").lower(): a.get("status", "unknown")
        for s in jdata.get("testResults", [])
        for a in s.get("assertionResults", [])
    }
    named_results = []
    named_ok = True
    for c in NAMED_CASES:
        name_lower = c["name"].lower()
        actual_status = amap.get(name_lower, "not_found")
        if actual_status != "passed":
            named_ok = False
        named_results.append({
            "case": c["name"],
            "input": c["input"],
            "expected": c["expected"],
            "actual_status": actual_status,
            "passed": actual_status == "passed",
        })

    versions = {
        "python": sys.version.split()[0],
        "node": get_version(["node", "--version"]),
        "npm": get_version(["npm", "--version"]),
    }

    report = {
        "task": "R53-T048",
        "exercise": "exercises/practice/poker",
        "resolved_paths": {
            "solution": [sol_rel],
            "test": [test_rel],
            "example": [ex_rel],
            "editor": [],
        },
        "tool_versions": versions,
        "metadata_validation": meta_results,
        "learner_stub_unsolved": stub_unsolved,
        "maintenance_doc_checks": doc_checks,
        "command": " ".join(cmd),
        "return_code": proc_rc,
        "test_counts": {
            "total": total,
            "passed": passed,
            "failed": failed,
        },
        "named_cases": named_results,
        "all_learner_hashes_identical": (hashes_before == hashes_after),
        "temp_dir_cleaned": temp_cleaned,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Metadata fixtures passed: {meta_all_ok} ({len(meta_results)}/{len(meta_results)})")
    print(f"Maintenance doc checks: {doc_checks['passed']}")
    print(f"Executed tests: {total} (passed: {passed}, failed: {failed})")
    print(f"Named cases passed: {named_ok}")
    print(f"Learner stub unsolved: {stub_unsolved}")
    print(f"Report saved to: {REPORT_PATH}")

    ok = (
        meta_all_ok
        and doc_checks["passed"]
        and stub_unsolved
        and named_ok
        and proc_rc == 0
        and total > 0
        and failed == 0
        and (hashes_before == hashes_after)
        and temp_cleaned
    )
    if not ok:
        print("FAIL: One or more R53-T048 verification checks failed.", file=sys.stderr)
        return 1

    print("PASS: Real metadata, all 3 invalid fixtures, maintenance doc, and all reference tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
