#!/usr/bin/env python3
"""Verification script for issue R53-T042 (exercises/practice/meetup)."""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any


def load_reusable_check(repo_root: pathlib.Path):
    module_path = repo_root / "tools" / "course_checks" / "r53-t042.py"
    spec = importlib.util.spec_from_file_location("r53_t042", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def probe_tool_version(cmd: list[str], cwd: pathlib.Path | None = None) -> str:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return f"not available ({exc})"
    lines = (proc.stdout or proc.stderr).strip().splitlines()
    if proc.returncode != 0:
        return f"unavailable ({lines[0] if lines else proc.returncode})"
    return lines[0] if lines else "unknown"


def run_failure_condition_checks(repo_root: pathlib.Path, check_script: pathlib.Path) -> list[dict[str, Any]]:
    scenarios = [
        "zero_executed_tests",
        "failed_test",
        "nonzero_child_exit",
        "dropped_canonical_case",
    ]
    results: list[dict[str, Any]] = []
    for scenario in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"r53-t042-fail-{scenario}-") as tmp_root:
            tmp_repo = pathlib.Path(tmp_root)
            for rel_file in ("config.json", "package.json", "babel.config.js", "eslint.config.mjs", "jest.config.js"):
                src = repo_root / rel_file
                if src.is_file():
                    shutil.copy2(src, tmp_repo / rel_file)
            shutil.copytree(repo_root / "scripts", tmp_repo / "scripts", symlinks=True)
            shutil.copytree(
                repo_root / "exercises" / "practice" / "meetup",
                tmp_repo / "exercises" / "practice" / "meetup",
                symlinks=True,
            )
            shutil.copytree(repo_root / "tools", tmp_repo / "tools", symlinks=True)
            if (repo_root / "node_modules").exists():
                (tmp_repo / "node_modules").symlink_to(repo_root / "node_modules")

            tmp_work = tmp_repo / "work" / "R53-T042"
            tmp_work.mkdir(parents=True, exist_ok=True)
            tmp_check = tmp_work / "check.py"
            shutil.copy2(check_script, tmp_check)

            tmp_ex = tmp_repo / "exercises" / "practice" / "meetup"
            if scenario == "zero_executed_tests":
                (tmp_ex / "meetup.spec.js").write_text(
                    "import { describe } from '@jest/globals';\n\ndescribe('Meetup', () => {});\n",
                    encoding="utf-8",
                )
            elif scenario == "failed_test":
                (tmp_ex / ".meta" / "proof.ci.js").write_text(
                    "export const meetup = () => new Date(2000, 0, 1);\n",
                    encoding="utf-8",
                )
            elif scenario == "nonzero_child_exit":
                pkg_path = tmp_ex / "package.json"
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg["scripts"]["test"] = 'node -e "process.exit(2)" --'
                pkg_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
            elif scenario == "dropped_canonical_case":
                spec_path = tmp_ex / "meetup.spec.js"
                spec_text = spec_path.read_text(encoding="utf-8")
                spec_path.write_text(
                    spec_text.replace("monteenth of September 2013", "removed case"),
                    encoding="utf-8",
                )

            proc = subprocess.run(
                [sys.executable, str(tmp_check), "--skip-failure-checks"],
                cwd=tmp_repo,
                capture_output=True,
                text=True,
                check=False,
            )
            lines = (proc.stderr or proc.stdout).strip().splitlines()
            err_lines = [l for l in lines if "AssertionError:" in l or "ERROR:" in l]
            detail = err_lines[-1] if err_lines else (lines[-1] if lines else f"exit code {proc.returncode}")
            detail = re.sub(r"(?:/private)?/var/folders/\S+", "<TEMP_DIR>", detail)
            if proc.returncode == 0:
                raise AssertionError(f"Failure scenario {scenario!r} unexpectedly exited 0")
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
        "# Verification Evidence: R53-T042 (`exercises/practice/meetup`)",
        "",
        f"- **Overall Status:** `{evidence['overall_status']}`",
        f"- **Canonical Cases (`tests.toml`):** `{evidence['summary']['canonical_case_count']}`",
        f"- **Spec Cases (`meetup.spec.js`):** `{evidence['summary']['spec_case_count']}`",
        f"- **Two Generations Identical (Timestamp-Normalized):** `{evidence['summary']['two_generations_identical_after_timestamp_norm']}`",
        f"- **Offline `configlet sync` Verified:** `{evidence['summary']['configlet_sync_offline_ran']}`",
        f"- **Learner Stub Unsolved:** `{evidence['summary']['learner_stub_unsolved']}`",
        f"- **Original Learner Solution Unchanged:** `{evidence['summary']['original_learner_solution_unchanged']}`",
        "",
        "## Tool Versions",
        "",
    ]
    for tool, ver in evidence["tool_versions"].items():
        md.append(f"- `{tool}`: `{ver}`")
    md.extend(
        [
            "",
            "## Executed Test Counts",
            "",
            f"- `{json.dumps(evidence['summary']['executed_test_counts'])}`",
            "",
            "## Anchored Expected vs Actual Results",
            "",
            "| UUID | Description | Args | Expected | Actual |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for row in evidence["summary"]["expected_vs_actual"]:
        md.append(
            f"| `{row['uuid']}` | `{row['description']}` | `{row['args']}` | `{row['expected_iso']}` | `{row['actual']}` |"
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
    parser = argparse.ArgumentParser(description="Verify R53-T042 (exercises/practice/meetup).")
    parser.add_argument("--skip-failure-checks", action="store_true")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    work_dir = repo_root / "work" / "R53-T042"
    r53 = load_reusable_check(repo_root)
    summary = r53.run_meetup_regeneration_check(repo_root)

    tool_versions = {
        "python": platform.python_version(),
        "node": probe_tool_version(["node", "--version"], cwd=repo_root),
        "pnpm": probe_tool_version(["pnpm", "--version"], cwd=repo_root),
        "corepack": probe_tool_version(["corepack", "--version"], cwd=repo_root),
        "jest": probe_tool_version(["corepack", "pnpm", "jest", "--version"], cwd=repo_root),
        "configlet": probe_tool_version([str(repo_root / "bin" / "configlet"), "--version"], cwd=repo_root),
    }

    evidence: dict[str, Any] = {
        "overall_status": "PASS",
        "tool_versions": tool_versions,
        "summary": summary,
    }
    if not args.skip_failure_checks:
        evidence["failure_condition_checks"] = run_failure_condition_checks(
            repo_root, pathlib.Path(__file__).resolve()
        )
    write_evidence(work_dir, evidence)
    print("SUCCESS: all R53-T042 verification checks passed.")
    print(f"Executed test counts: {json.dumps(summary['executed_test_counts'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
