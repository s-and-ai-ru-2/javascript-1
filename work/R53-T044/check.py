#!/usr/bin/env python3
"""Verification script for issue R53-T044 (exercises/practice/armstrong-numbers)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

BASELINE_BEFORE_CODE = """export const isArmstrongNumber = (input) => {
  const bigInput = BigInt(input);

  const digits = [...String(bigInput)];

  const sum = digits.reduce(
    (total, current) => total + BigInt(current) ** BigInt(digits.length),
    BigInt(0),
  );

  return sum === bigInput;
};
"""

ALL_CANONICAL_CASES = [
    {"name": "Zero is an Armstrong number", "input_js": "0", "expected": True},
    {"name": "Single-digit numbers are Armstrong numbers", "input_js": "5", "expected": True},
    {"name": "There are no two-digit Armstrong numbers", "input_js": "10", "expected": False},
    {"name": "Three-digit number that is an Armstrong number", "input_js": "153", "expected": True},
    {"name": "Three-digit number that is not an Armstrong number", "input_js": "100", "expected": False},
    {"name": "Four-digit number that is an Armstrong number", "input_js": "9474", "expected": True},
    {"name": "Four-digit number that is not an Armstrong number", "input_js": "9475", "expected": False},
    {"name": "Seven-digit number that is an Armstrong number", "input_js": "9926315", "expected": True},
    {"name": "Seven-digit number that is not an Armstrong number", "input_js": "9926314", "expected": False},
    {
        "name": "Armstrong number containing seven zeroes",
        "input_js": "186709961001538790100634132976990n",
        "expected": True,
    },
    {
        "name": "The largest and last Armstrong number",
        "input_js": "115132219018763992565095597973971522401n",
        "expected": True,
    },
]

NAMED_CASES = [
    "Zero is an Armstrong number",
    "Single-digit numbers are Armstrong numbers",
    "There are no two-digit Armstrong numbers",
]


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe_tool_version(cmd: list[str], cwd: pathlib.Path | None = None) -> str:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return f"not available ({exc})"
    lines = (proc.stdout or proc.stderr).strip().splitlines()
    if proc.returncode != 0:
        return f"unavailable ({lines[0] if lines else proc.returncode})"
    return lines[0] if lines else "unknown"


def resolve_exercise_paths(repo_root: pathlib.Path, exercise_dir: pathlib.Path) -> dict[str, list[str]]:
    meta_config_path = exercise_dir / ".meta" / "config.json"
    meta_config = json.loads(meta_config_path.read_text(encoding="utf-8"))
    files = meta_config.get("files") or json.loads(
        (repo_root / "config.json").read_text(encoding="utf-8")
    )["files"]
    slug = exercise_dir.name
    resolved = {
        k: [entry.replace("%{kebab_slug}", slug) for entry in v]
        for k, v in files.items()
        if isinstance(v, list)
    }
    for key in ("solution", "test", "example"):
        if not resolved.get(key):
            raise ValueError(f"Missing files.{key} in {meta_config_path}")
    return resolved


def enable_all_tests(spec_text: str) -> str:
    updated = re.sub(r"\bx(test|it)\(", "test(", spec_text)
    updated = re.sub(r"\bxdescribe\(", "describe(", updated)
    return updated


def sanitize_tmp(text: str, tmp_root: pathlib.Path) -> str:
    resolved = str(tmp_root.resolve())
    return text.replace(resolved, "<TEMP_DIR>").replace(str(tmp_root), "<TEMP_DIR>")


def eval_cases_in_node(module_path: pathlib.Path) -> list[dict[str, Any]]:
    cases_js = ",\n".join(
        f"  {{ name: {json.dumps(c['name'])}, input: {json.dumps(c['input_js'])}, out: isArmstrongNumber({c['input_js']}) }}"
        for c in ALL_CANONICAL_CASES
    )
    script = (
        f"import {{ isArmstrongNumber }} from {json.dumps(module_path.resolve().as_uri())};\n"
        f"console.log(JSON.stringify([\n{cases_js}\n]));\n"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"Node evaluation failed for {module_path}: {proc.stderr}")
    return json.loads(proc.stdout.strip())


def run_failure_condition_checks(repo_root: pathlib.Path, check_script: pathlib.Path) -> list[dict[str, Any]]:
    scenarios = [
        "zero_executed_tests",
        "failed_test",
        "nonzero_child_exit",
        "before_after_mismatch",
        "modified_learner_solution",
    ]
    results: list[dict[str, Any]] = []
    source_ex = repo_root / "exercises" / "practice" / "armstrong-numbers"

    for scenario in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"r53-t044-fail-{scenario}-") as tmp_root:
            tmp_repo = pathlib.Path(tmp_root)
            tmp_ex = tmp_repo / "exercises" / "practice" / "armstrong-numbers"
            shutil.copytree(source_ex, tmp_ex, symlinks=True)
            shutil.copy2(repo_root / "config.json", tmp_repo / "config.json")
            if (repo_root / "node_modules").exists():
                (tmp_repo / "node_modules").symlink_to(repo_root / "node_modules")

            tmp_work = tmp_repo / "work" / "R53-T044"
            tmp_work.mkdir(parents=True, exist_ok=True)
            tmp_check = tmp_work / "check.py"
            shutil.copy2(check_script, tmp_check)

            if scenario == "zero_executed_tests":
                (tmp_ex / "armstrong-numbers.spec.js").write_text(
                    "import { describe } from '@jest/globals';\n\ndescribe('Armstrong Numbers', () => {});\n",
                    encoding="utf-8",
                )
            elif scenario == "failed_test":
                (tmp_ex / ".meta" / "proof.ci.js").write_text(
                    "export const isArmstrongNumber = () => false;\n",
                    encoding="utf-8",
                )
            elif scenario == "nonzero_child_exit":
                pkg_path = tmp_ex / "package.json"
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg["scripts"]["test"] = 'node -e "process.exit(2)" --'
                pkg_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
            elif scenario == "before_after_mismatch":
                # Keep all Jest tests passing while altering an out-of-spec input or baseline comparison
                # by modifying BASELINE_BEFORE_CODE inside tmp_check
                tmp_check.write_text(
                    tmp_check.read_text(encoding="utf-8").replace(
                        "return sum === bigInput;",
                        "return false;",
                    ),
                    encoding="utf-8",
                )
            elif scenario == "modified_learner_solution":
                tamper_script = tmp_repo / "tamper.mjs"
                tamper_script.write_text(
                    "import fs from 'node:fs';\n"
                    f"fs.appendFileSync({json.dumps(str(tmp_ex / 'armstrong-numbers.js'))}, '\\n// tampered\\n');\n",
                    encoding="utf-8",
                )
                pkg_path = tmp_ex / "package.json"
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg["scripts"]["test"] = f"node {json.dumps(str(tamper_script))} && corepack pnpm jest"
                pkg_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(tmp_check), "--skip-failure-checks"],
                cwd=tmp_repo,
                capture_output=True,
                text=True,
                check=False,
            )
            combined = f"{proc.stdout}\n{proc.stderr}"
            lines = (proc.stderr or proc.stdout).strip().splitlines()
            err_lines = [l for l in lines if l.startswith("ERROR:") or l.startswith("AssertionError:")]
            detail = err_lines[-1] if err_lines else (lines[-1] if lines else f"exit code {proc.returncode}")
            detail = re.sub(r"(?:/private)?/var/folders/\S+", "<TEMP_DIR>", detail)
            if proc.returncode == 0:
                raise AssertionError(f"Failure check {scenario!r} unexpectedly exited 0")
            if scenario == "nonzero_child_exit" and "exit code 2" not in combined:
                raise AssertionError(f"nonzero_child_exit failed unexpectedly: {combined}")
            if scenario == "modified_learner_solution" and "learner" not in combined.lower():
                raise AssertionError(f"modified_learner_solution failed unexpectedly: {combined}")
            results.append(
                {
                    "condition": scenario,
                    "rejected": True,
                    "returncode": proc.returncode,
                    "detail": detail,
                }
            )
    return results


def write_evidence(work_dir: pathlib.Path, evidence: dict[str, Any]) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    md = [
        "# Verification Evidence: R53-T044 (`exercises/practice/armstrong-numbers`)",
        "",
        f"- **Overall Status:** `{evidence['overall_status']}`",
        f"- **Executed Test Counts:** `{json.dumps(evidence['executed_test_counts'])}`",
        f"- **Before/After Behavioral Agreement (All 11 Cases):** `{evidence['verification_results']['before_after_agreement']}`",
        f"- **Learner Stub Unsolved:** `{evidence['verification_results']['learner_stub_unsolved']}`",
        f"- **Original Learner Solution Unchanged:** `{evidence['verification_results']['original_learner_solution_unchanged']}`",
        "",
        "## Tool Versions",
        "",
    ]
    for tool, ver in evidence["tool_versions"].items():
        md.append(f"- `{tool}`: `{ver}`")
    md.extend(
        [
            "",
            "## Before vs After Comparison (All 11 Canonical Cases)",
            "",
            "| Test Case | Input | Expected | Before | After | Jest Status |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for row in evidence["before_vs_after"]:
        md.append(
            f"| `{row['name']}` | `{row['input']}` | `{row['expected']}` | `{row['before']}` | `{row['after']}` | `{row['jest_status']}` |"
        )
    if "failure_condition_checks" in evidence:
        md.extend(
            [
                "",
                "## Failure-Condition Checks",
                "",
                "| Condition | Rejected | Return Code | Detail |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for item in evidence["failure_condition_checks"]:
            md.append(
                f"| `{item['condition']}` | `{item['rejected']}` | `{item['returncode']}` | `{item['detail']}` |"
            )
    (work_dir / "evidence.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify R53-T044 (exercises/practice/armstrong-numbers).")
    parser.add_argument("--skip-failure-checks", action="store_true")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "armstrong-numbers"
    work_dir = repo_root / "work" / "R53-T044"

    resolved_files = resolve_exercise_paths(repo_root, exercise_dir)
    solution_paths = [exercise_dir / rel for rel in resolved_files["solution"]]
    original_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}

    learner_stub_unsolved = False
    if not args.skip_failure_checks:
        with tempfile.TemporaryDirectory(prefix="r53-t044-stub-") as stub_tmp:
            stub_dir = pathlib.Path(stub_tmp) / exercise_dir.name
            shutil.copytree(exercise_dir, stub_dir, symlinks=True)
            if (repo_root / "node_modules").exists() and not (stub_dir / "node_modules").exists():
                (stub_dir / "node_modules").symlink_to(repo_root / "node_modules")
            env = os.environ.copy()
            env["CI"] = "true"
            stub_proc = subprocess.run(
                ["corepack", "pnpm", "run", "test", "--watchAll=false"],
                cwd=stub_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if stub_proc.returncode == 0:
                raise AssertionError("Learner stub unexpectedly passed; expected unsolved stub.")
            learner_stub_unsolved = True

    with tempfile.TemporaryDirectory(prefix="r53-t044-run-") as tmp_root:
        tmp_path = pathlib.Path(tmp_root)
        temp_ex_dir = tmp_path / exercise_dir.name
        shutil.copytree(exercise_dir, temp_ex_dir, symlinks=True)
        if (repo_root / "node_modules").exists() and not (temp_ex_dir / "node_modules").exists():
            (temp_ex_dir / "node_modules").symlink_to(repo_root / "node_modules")

        for sol_rel, ex_rel in zip(resolved_files["solution"], resolved_files["example"]):
            ref_code = (temp_ex_dir / ex_rel).read_text(encoding="utf-8").replace("from '../", "from './")
            (temp_ex_dir / sol_rel).write_text(ref_code, encoding="utf-8")

        for test_rel in resolved_files["test"]:
            test_path = temp_ex_dir / test_rel
            test_path.write_text(enable_all_tests(test_path.read_text(encoding="utf-8")), encoding="utf-8")

        jest_json_path = tmp_path / "jest-results.json"
        cmd = [
            "corepack",
            "pnpm",
            "run",
            "test",
            "--watchAll=false",
            "--verbose",
            "--json",
            f"--outputFile={jest_json_path}",
        ]
        env = os.environ.copy()
        env["CI"] = "true"
        proc = subprocess.run(cmd, cwd=temp_ex_dir, env=env, capture_output=True, text=True, check=False)

        current_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}
        if current_hashes != original_hashes:
            print("ERROR: original learner solution file was modified", file=sys.stderr)
            return 1

        if proc.returncode != 0:
            print(f"ERROR: test command failed with exit code {proc.returncode}", file=sys.stderr)
            return 1
        if not jest_json_path.is_file():
            print("ERROR: Jest JSON report missing", file=sys.stderr)
            return 1

        report = json.loads(jest_json_path.read_text(encoding="utf-8"))
        counts = {
            "total": int(report["numTotalTests"]),
            "passed": int(report["numPassedTests"]),
            "failed": int(report["numFailedTests"]),
            "pending": int(report.get("numPendingTests", 0)),
            "success": bool(report.get("success", False)),
        }
        if counts["total"] <= 0 or counts["failed"] != 0 or counts["pending"] != 0 or not counts["success"]:
            print(f"ERROR: expected all tests to pass, got {counts}", file=sys.stderr)
            return 1

        statuses = {
            a["title"]: a["status"]
            for s in report.get("testResults", [])
            for a in s.get("assertionResults", [])
        }
        for case in NAMED_CASES:
            if statuses.get(case) != "passed":
                raise AssertionError(f"Named case {case!r} failed or missing: {statuses.get(case)!r}")

        before_path = tmp_path / "before.mjs"
        before_path.write_text(BASELINE_BEFORE_CODE, encoding="utf-8")
        before_out = eval_cases_in_node(before_path)
        after_out = eval_cases_in_node(temp_ex_dir / "armstrong-numbers.js")

        before_vs_after: list[dict[str, Any]] = []
        for expected_case, b, a in zip(ALL_CANONICAL_CASES, before_out, after_out):
            if b["out"] != expected_case["expected"] or a["out"] != expected_case["expected"] or b["out"] != a["out"]:
                raise AssertionError(
                    f"Before/after mismatch on {expected_case['name']!r}: expected={expected_case['expected']}, before={b['out']}, after={a['out']}"
                )
            before_vs_after.append(
                {
                    "name": expected_case["name"],
                    "input": expected_case["input_js"],
                    "expected": expected_case["expected"],
                    "before": b["out"],
                    "after": a["out"],
                    "jest_status": statuses.get(expected_case["name"], "missing"),
                }
            )

        sanitized_cmd = [sanitize_tmp(part, tmp_path) for part in cmd]

    tool_versions = {
        "python": platform.python_version(),
        "node": probe_tool_version(["node", "--version"], cwd=repo_root),
        "pnpm": probe_tool_version(["pnpm", "--version"], cwd=repo_root),
        "corepack": probe_tool_version(["corepack", "--version"], cwd=repo_root),
        "jest": probe_tool_version(["corepack", "pnpm", "jest", "--version"], cwd=repo_root),
    }

    evidence: dict[str, Any] = {
        "overall_status": "PASS",
        "tool_versions": tool_versions,
        "inputs": {
            "exercise_dir": "exercises/practice/armstrong-numbers",
            "resolved_files": resolved_files,
            "test_command": sanitized_cmd,
        },
        "executed_test_counts": counts,
        "before_vs_after": before_vs_after,
        "verification_results": {
            "learner_stub_unsolved": learner_stub_unsolved,
            "original_learner_solution_unchanged": True,
            "learner_solution_sha256": current_hashes,
            "before_after_agreement": True,
            "named_cases_verified": True,
        },
    }
    if not args.skip_failure_checks:
        evidence["failure_condition_checks"] = run_failure_condition_checks(
            repo_root, pathlib.Path(__file__).resolve()
        )
    write_evidence(work_dir, evidence)
    print("SUCCESS: all R53-T044 verification checks passed.")
    print(f"Executed test counts: {json.dumps(counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
