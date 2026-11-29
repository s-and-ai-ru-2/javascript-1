#!/usr/bin/env python3
"""Verification script for R53-T038 (exercises/practice/pangram)."""

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "pangram"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
DOC_PATH = EXERCISE_DIR / ".meta" / "README.md"
REPORT_PATH = Path(__file__).resolve().parent / "results.json"

NAMED_CASES = [
    {"name": "empty sentence", "input": "", "expected": False},
    {"name": "perfect lower case", "input": "abcdefghijklmnopqrstuvwxyz", "expected": True},
    {"name": "only lower case", "input": "the quick brown fox jumps over the lazy dog", "expected": True},
]

MISSING_REASON = {
    "solution": "missing_solution_file",
    "test": "missing_test_file",
    "example": "missing_reference_file",
    "editor": "missing_editor_file",
}


class MetaError(Exception):
    def __init__(self, reason: str, detail: str):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def get_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return res.stdout.strip() or res.stderr.strip()
    except Exception as exc:
        return f"unavailable ({exc})"


def validate_files(cfg: dict, root: Path) -> dict[str, list[str]]:
    if not isinstance(cfg, dict) or not isinstance(cfg.get("files"), dict):
        raise MetaError("invalid_config", "Missing or invalid 'files' object.")

    files_obj = cfg["files"]
    root_resolved = root.resolve()
    resolved: dict[str, list[str]] = {}

    for role in ("solution", "test", "example", "editor"):
        entries = files_obj.get(role)
        if entries is None:
            if role == "editor":
                resolved[role] = []
                continue
            raise MetaError("missing_role", f"Missing required files.{role}.")

        if not isinstance(entries, list) or (role != "editor" and not entries):
            raise MetaError("invalid_role", f"files.{role} must be a non-empty list.")

        resolved[role] = []
        for entry in entries:
            if not isinstance(entry, str) or not entry.strip():
                raise MetaError("invalid_path", f"Empty or non-string path in files.{role}.")
            rel = Path(entry)
            if rel.is_absolute() or entry.startswith(("/", "\\")) or ".." in rel.parts:
                raise MetaError("outside_exercise_path", f"Traversal or absolute path in files.{role}: {entry}")
            candidate = (root / rel).resolve()
            if not candidate.is_relative_to(root_resolved):
                raise MetaError("outside_exercise_path", f"Path escapes exercise dir in files.{role}: {entry}")
            if not candidate.is_file():
                raise MetaError(MISSING_REASON[role], f"Missing {role} file: {entry}")
            resolved[role].append(candidate.relative_to(root_resolved).as_posix())

    return resolved


def run_fixture_checks(real_cfg: dict, root: Path) -> tuple[list[dict], list[str]]:
    results, failures = [], []
    try:
        resolved = validate_files(real_cfg, root)
        results.append({"fixture": "real_config", "expected_valid": True, "actual_valid": True, "resolved_paths": resolved, "passed": True})
    except MetaError as exc:
        failures.append("real_config")
        results.append({"fixture": "real_config", "expected_valid": True, "actual_valid": False, "actual_reason": exc.reason, "passed": False})

    bad_ref = copy.deepcopy(real_cfg)
    bad_ref["files"]["example"] = [".meta/missing-proof.ci.js"]
    bad_test = copy.deepcopy(real_cfg)
    bad_test["files"]["test"] = ["missing-pangram.spec.js"]
    bad_outside = copy.deepcopy(real_cfg)
    bad_outside["files"]["editor"] = ["../micro-blog/micro-blog.js"]

    for name, cfg, expected_reason in [
        ("missing_reference", bad_ref, "missing_reference_file"),
        ("missing_test", bad_test, "missing_test_file"),
        ("outside_exercise", bad_outside, "outside_exercise_path"),
    ]:
        try:
            validate_files(cfg, root)
            failures.append(name)
            results.append({"fixture": name, "expected_valid": False, "expected_reason": expected_reason, "actual_valid": True, "passed": False})
        except MetaError as exc:
            ok = exc.reason == expected_reason
            if not ok:
                failures.append(name)
            results.append({"fixture": name, "expected_valid": False, "expected_reason": expected_reason, "actual_valid": False, "actual_reason": exc.reason, "detail": exc.detail, "passed": ok})
    return results, failures


def main() -> int:
    real_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    versions = {"python": sys.version.split()[0], "node": get_version(["node", "--version"]), "npm": get_version(["npm", "--version"])}
    meta_results, meta_failures = run_fixture_checks(real_cfg, EXERCISE_DIR)
    resolved = meta_results[0].get("resolved_paths", {})
    if not resolved:
        print("FAIL: Real metadata validation failed.", file=sys.stderr)
        return 1

    sol_rel, test_rel, ex_rel = resolved["solution"][0], resolved["test"][0], resolved["example"][0]
    stub_unsolved = "Remove this line and implement the function" in (EXERCISE_DIR / sol_rel).read_text(encoding="utf-8")
    doc_text = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
    doc_checks = {
        "exists": DOC_PATH.exists(),
        "names_stub": "pangram.js" in doc_text,
        "names_reference": ".meta/proof.ci.js" in doc_text,
        "names_test": "pangram.spec.js" in doc_text,
        "distinguishes_generated": "node_modules" in doc_text and "Generated" in doc_text,
    }

    with tempfile.TemporaryDirectory(prefix="r53_t038_pangram_") as tmp_dir:
        tmp_ex = Path(tmp_dir) / "pangram"
        shutil.copytree(EXERCISE_DIR, tmp_ex, symlinks=True)
        if (REPO_ROOT / "node_modules").exists() and not (tmp_ex / "node_modules").exists():
            os.symlink(REPO_ROOT / "node_modules", tmp_ex / "node_modules")
        shutil.copy2(tmp_ex / ex_rel, tmp_ex / sol_rel)
        spec_path = tmp_ex / test_rel
        spec_path.write_text(re.sub(r"\bxtest\s*\(", "test(", spec_path.read_text(encoding="utf-8")), encoding="utf-8")

        jest_json = Path(tmp_dir) / "jest.json"
        cmd = ["npm", "test", "--", "--watchAll=false", "--json", f"--outputFile={jest_json}"]
        env = {**os.environ, "CI": "true"}
        proc = subprocess.run(cmd, cwd=tmp_ex, env=env, capture_output=True, text=True)
        jdata = json.loads(jest_json.read_text(encoding="utf-8")) if jest_json.exists() else {}

        total, passed, failed = jdata.get("numTotalTests", 0), jdata.get("numPassedTests", 0), jdata.get("numFailedTests", 0)
        amap = {a.get("title", "").lower(): a.get("status", "unknown") for s in jdata.get("testResults", []) for a in s.get("assertionResults", [])}
        named = [{"case": c["name"], "input": c["input"], "expected": c["expected"], "actual_status": amap.get(c["name"].lower(), "not_found")} for c in NAMED_CASES]
        bad_named = [n["case"] for n in named if n["actual_status"] != "passed"]

        report = {"task": "R53-T038", "exercise": "exercises/practice/pangram", "resolved_paths": resolved, "tool_versions": versions, "metadata_validation": meta_results, "learner_stub_unsolved": stub_unsolved, "maintenance_doc_checks": doc_checks, "command": " ".join(cmd), "return_code": proc.returncode, "test_counts": {"total": total, "passed": passed, "failed": failed}, "named_cases": named}
        REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        print(f"Metadata checks passed: {len(meta_results) - len(meta_failures)}/{len(meta_results)}")
        print(f"Executed tests: {total} (passed: {passed}, failed: {failed})")
        print(f"Learner stub still unsolved: {stub_unsolved}")
        print(f"Report saved to: {REPORT_PATH.relative_to(REPO_ROOT)}")

        if meta_failures or not stub_unsolved or not all(doc_checks.values()) or proc.returncode != 0 or total == 0 or failed > 0 or bad_named:
            print(f"FAIL: meta_failures={meta_failures}, stub_unsolved={stub_unsolved}, doc_checks={doc_checks}, rc={proc.returncode}, total={total}, failed={failed}, bad_named={bad_named}", file=sys.stderr)
            return 1

        print("PASS: Real metadata, all 3 invalid fixtures, maintenance doc, and all reference tests passed.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
