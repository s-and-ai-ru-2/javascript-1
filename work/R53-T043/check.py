#!/usr/bin/env python3
"""Verification script for issue R53-T043 (exercises/practice/word-search)."""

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

NAMED_CASES = [
    "Should accept an initial game grid",
    "Can accept a target search word",
    "Should locate a word written left to right",
]
REJECTING_TEST = "Should locate a word written left to right"
REJECTING_UUID = "6b22bcc5-6cbf-4674-931b-d2edbff73132"
ORIGINAL_EXPR = "startCol + word.length - 1"
MUTANT_EXPR = "startCol + word.length"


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


def run_jest_in_copy(
    repo_root: pathlib.Path,
    exercise_dir: pathlib.Path,
    resolved_files: dict[str, list[str]],
    mutate_solution: bool = False,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="r53-t043-ws-") as tmp_root:
        tmp_path = pathlib.Path(tmp_root)
        temp_ex_dir = tmp_path / exercise_dir.name
        shutil.copytree(exercise_dir, temp_ex_dir, symlinks=True)
        if (repo_root / "node_modules").exists() and not (temp_ex_dir / "node_modules").exists():
            (temp_ex_dir / "node_modules").symlink_to(repo_root / "node_modules")

        for sol_rel, ex_rel in zip(resolved_files["solution"], resolved_files["example"]):
            ref_code = (temp_ex_dir / ex_rel).read_text(encoding="utf-8").replace("from '../", "from './")
            if mutate_solution:
                if ORIGINAL_EXPR not in ref_code:
                    raise AssertionError(f"Could not find {ORIGINAL_EXPR!r} to mutate in {ex_rel}")
                ref_code = ref_code.replace(ORIGINAL_EXPR, MUTANT_EXPR, 1)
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

        counts: dict[str, Any] = {}
        statuses: dict[str, str] = {}
        if jest_json_path.is_file():
            report = json.loads(jest_json_path.read_text(encoding="utf-8"))
            counts = {
                "total": int(report["numTotalTests"]),
                "passed": int(report["numPassedTests"]),
                "failed": int(report["numFailedTests"]),
                "pending": int(report.get("numPendingTests", 0)),
                "success": bool(report.get("success", False)),
            }
            statuses = {
                a["title"]: a["status"]
                for s in report.get("testResults", [])
                for a in s.get("assertionResults", [])
            }

        # Minimal specification input evaluation via Jest/Babel-compatible or Node CJS/ESM
        # proof.ci.js uses module.exports, so load via createRequire from node.
        node_eval = (
            "const WordSearch = require('./word-search.js');\n"
            "const minimal = new WordSearch(['ab']).find(['ab']);\n"
            "const named = new WordSearch(['clojurermt']).find(['clojure']);\n"
            "console.log(JSON.stringify({ minimal, named }));\n"
        )
        node_proc = subprocess.run(
            ["node", "-e", node_eval],
            cwd=temp_ex_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if node_proc.returncode != 0:
            raise AssertionError(f"Node evaluation failed: {node_proc.stderr}")
        node_outputs = json.loads(node_proc.stdout.strip())

        return {
            "returncode": proc.returncode,
            "counts": counts,
            "statuses": statuses,
            "node_outputs": node_outputs,
            "test_command": [sanitize_tmp(part, tmp_path) for part in cmd],
            "stdout": sanitize_tmp(proc.stdout, tmp_path),
            "stderr": sanitize_tmp(proc.stderr, tmp_path),
        }


def run_failure_condition_checks(repo_root: pathlib.Path, check_script: pathlib.Path) -> list[dict[str, Any]]:
    scenarios = [
        "zero_executed_tests",
        "failed_test",
        "nonzero_child_exit",
        "unrejected_mutant",
        "modified_learner_solution",
    ]
    results: list[dict[str, Any]] = []
    source_ex = repo_root / "exercises" / "practice" / "word-search"

    for scenario in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"r53-t043-fail-{scenario}-") as tmp_root:
            tmp_repo = pathlib.Path(tmp_root)
            tmp_ex = tmp_repo / "exercises" / "practice" / "word-search"
            shutil.copytree(source_ex, tmp_ex, symlinks=True)
            shutil.copy2(repo_root / "config.json", tmp_repo / "config.json")
            if (repo_root / "node_modules").exists():
                (tmp_repo / "node_modules").symlink_to(repo_root / "node_modules")

            tmp_work = tmp_repo / "work" / "R53-T043"
            tmp_work.mkdir(parents=True, exist_ok=True)
            tmp_check = tmp_work / "check.py"
            shutil.copy2(check_script, tmp_check)

            if scenario == "zero_executed_tests":
                (tmp_ex / "word-search.spec.js").write_text(
                    "import { describe } from '@jest/globals';\n\ndescribe('Word Search', () => {});\n",
                    encoding="utf-8",
                )
            elif scenario == "failed_test":
                (tmp_ex / ".meta" / "proof.ci.js").write_text(
                    "class WordSearch { find() { return {}; } }\nmodule.exports = WordSearch;\n",
                    encoding="utf-8",
                )
            elif scenario == "nonzero_child_exit":
                pkg_path = tmp_ex / "package.json"
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg["scripts"]["test"] = 'node -e "process.exit(2)" --'
                pkg_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
            elif scenario == "unrejected_mutant":
                # Put ORIGINAL_EXPR in an unused helper so mutating it leaves getCoords equivalent
                proof_path = tmp_ex / ".meta" / "proof.ci.js"
                proof_text = proof_path.read_text(encoding="utf-8").replace(
                    ORIGINAL_EXPR, "startCol + (word.length - 1)"
                )
                proof_text = f"// {ORIGINAL_EXPR}\n" + proof_text
                proof_path.write_text(proof_text, encoding="utf-8")
            elif scenario == "modified_learner_solution":
                tamper_script = tmp_repo / "tamper.mjs"
                tamper_script.write_text(
                    "import fs from 'node:fs';\n"
                    f"fs.appendFileSync({json.dumps(str(tmp_ex / 'word-search.js'))}, '\\n// tampered\\n');\n",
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
        "# Verification Evidence: R53-T043 (`exercises/practice/word-search`)",
        "",
        f"- **Overall Status:** `{evidence['overall_status']}`",
        f"- **Mutated Expression:** `{ORIGINAL_EXPR}` → `{MUTANT_EXPR}`",
        f"- **Rejecting Test:** `{REJECTING_TEST}` (`{REJECTING_UUID}`)",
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
            "## Original vs Mutant Test Execution",
            "",
            f"- **Original counts:** `{json.dumps(evidence['original_run']['counts'])}`",
            f"- **Mutant counts:** `{json.dumps(evidence['mutant_run']['counts'])}`",
            "",
            "### Anchored & Minimal Case Comparison",
            "",
            f"- **Minimal input (`['ab']`, `['ab']`) expected/original:** `{json.dumps(evidence['original_run']['minimal_output'])}`",
            f"- **Minimal input (`['ab']`, `['ab']`) mutant:** `{json.dumps(evidence['mutant_run']['minimal_output'])}`",
            f"- **Named case (`['clojurermt']`, `['clojure']`) original:** `{json.dumps(evidence['original_run']['named_output'])}`",
            f"- **Named case (`['clojurermt']`, `['clojure']`) mutant:** `{json.dumps(evidence['mutant_run']['named_output'])}`",
            "",
            "| Case | Original Jest Status | Mutant Jest Status |",
            "| :--- | :--- | :--- |",
        ]
    )
    for case in NAMED_CASES:
        md.append(
            f"| `{case}` | `{evidence['original_run']['named_statuses'][case]}` | `{evidence['mutant_run']['named_statuses'][case]}` |"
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
    parser = argparse.ArgumentParser(description="Verify R53-T043 (exercises/practice/word-search).")
    parser.add_argument("--skip-failure-checks", action="store_true")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "word-search"
    work_dir = repo_root / "work" / "R53-T043"

    resolved_files = resolve_exercise_paths(repo_root, exercise_dir)
    solution_paths = [exercise_dir / rel for rel in resolved_files["solution"]]
    original_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}

    # Verify learner stub is unsolved
    learner_stub_unsolved = False
    if not args.skip_failure_checks:
        with tempfile.TemporaryDirectory(prefix="r53-t043-stub-") as stub_tmp:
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

    orig = run_jest_in_copy(repo_root, exercise_dir, resolved_files, mutate_solution=False)
    current_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}
    if current_hashes != original_hashes:
        print("ERROR: original learner solution file was modified", file=sys.stderr)
        return 1

    if orig["returncode"] != 0:
        print(f"ERROR: original test command failed with exit code {orig['returncode']}", file=sys.stderr)
        return 1
    if not orig["counts"] or orig["counts"].get("total", 0) <= 0:
        print("ERROR: zero executed tests", file=sys.stderr)
        return 1
    if orig["counts"].get("failed", 0) != 0 or orig["counts"].get("pending", 0) != 0 or not orig["counts"].get("success"):
        print(f"ERROR: expected all original tests to pass, got {orig['counts']}", file=sys.stderr)
        return 1
    for case in NAMED_CASES:
        if orig["statuses"].get(case) != "passed":
            raise AssertionError(f"Named case {case!r} did not pass on original reference")

    mutant = run_jest_in_copy(repo_root, exercise_dir, resolved_files, mutate_solution=True)
    if mutant["returncode"] == 0:
        raise AssertionError("Mutant unexpectedly passed all Jest tests!")
    if mutant["statuses"].get(REJECTING_TEST) != "failed":
        raise AssertionError(
            f"Expected mutant to fail {REJECTING_TEST!r}, got status {mutant['statuses'].get(REJECTING_TEST)!r}"
        )
    if orig["node_outputs"]["minimal"] == mutant["node_outputs"]["minimal"]:
        raise AssertionError("Minimal input failed to distinguish mutant from original")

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
            "exercise_dir": "exercises/practice/word-search",
            "resolved_files": resolved_files,
            "test_command": orig["test_command"],
            "original_expression": ORIGINAL_EXPR,
            "mutant_expression": MUTANT_EXPR,
            "rejecting_test": REJECTING_TEST,
            "rejecting_uuid": REJECTING_UUID,
        },
        "original_run": {
            "returncode": orig["returncode"],
            "counts": orig["counts"],
            "named_statuses": {c: orig["statuses"].get(c) for c in NAMED_CASES},
            "minimal_output": orig["node_outputs"]["minimal"],
            "named_output": orig["node_outputs"]["named"],
        },
        "mutant_run": {
            "returncode": mutant["returncode"],
            "counts": mutant["counts"],
            "named_statuses": {c: mutant["statuses"].get(c) for c in NAMED_CASES},
            "minimal_output": mutant["node_outputs"]["minimal"],
            "named_output": mutant["node_outputs"]["named"],
        },
        "verification_results": {
            "learner_stub_unsolved": learner_stub_unsolved,
            "original_learner_solution_unchanged": True,
            "learner_solution_sha256": current_hashes,
            "original_all_passed": True,
            "mutant_rejected_by_named_case": True,
            "minimal_input_distinguishes_mutant": True,
        },
    }
    if not args.skip_failure_checks:
        evidence["failure_condition_checks"] = run_failure_condition_checks(
            repo_root, pathlib.Path(__file__).resolve()
        )
    write_evidence(work_dir, evidence)
    print("SUCCESS: all R53-T043 verification checks passed.")
    print(f"Executed test counts: {json.dumps(orig['counts'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
