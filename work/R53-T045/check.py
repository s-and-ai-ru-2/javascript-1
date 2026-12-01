#!/usr/bin/env python3
"""Verification script for issue R53-T045 (exercises/practice/scale-generator)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any

NAMED_CASES = [
    "Chromatic scale with sharps",
    "Chromatic scale with flats",
    "Chromatic scale with sharps from D",
]

DOMAIN_STUDY_CASES = [
    {
        "label": "Pentatonic (N=5)",
        "tonic": "A",
        "method": "interval",
        "intervals": "MMAMA",
        "n": 5,
        "expected": ["A", "B", "C#", "E", "F#", "A"],
    },
    {
        "label": "Simple major scale (N=7)",
        "tonic": "C",
        "method": "interval",
        "intervals": "MMmMMMm",
        "n": 7,
        "expected": ["C", "D", "E", "F", "G", "A", "B", "C"],
    },
    {
        "label": "Chromatic scale with sharps (N=11)",
        "tonic": "C",
        "method": "chromatic",
        "intervals": "mmmmmmmmmmm",
        "n": 11,
        "expected": ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"],
    },
]

REPETITIONS = 7
BATCH_ITERATIONS = 5000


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


def measure_domain_operations_and_timings(temp_ex_dir: pathlib.Path) -> dict[str, Any]:
    """Assert specification correctness first, then measure operation counts and 7-rep median in-process timings."""
    js_code = f"""
import assert from 'node:assert/strict';
import {{ performance }} from 'node:perf_hooks';
import {{ Scale }} from './scale-generator.js';

const cases = {json.dumps(DOMAIN_STUDY_CASES)};
const reps = {REPETITIONS};
const batch = {BATCH_ITERATIONS};

// 1. Assert correctness against specification BEFORE any timing
for (const c of cases) {{
  const s = new Scale(c.tonic);
  const actual = c.method === 'chromatic' ? s.chromatic() : s.interval(c.intervals);
  assert.deepStrictEqual(actual, c.expected, `Correctness check failed for ${{c.label}}`);
}}

// 2. Exact operation counts in the fixed-domain model
const results = [];
for (const c of cases) {{
  const probe = new Scale(c.tonic);
  const sharpIdx = probe.sharpStart.indexOf(c.tonic);
  const sharpChecks = sharpIdx >= 0 ? sharpIdx + 1 : probe.sharpStart.length;
  const tonicIdx = probe.accidental.indexOf(probe.toTitleCase(c.tonic));
  const indexOfChecks = tonicIdx + 1;
  const opCounts = {{
    sharpStart_checks: sharpChecks,
    accidental_indexOf_checks: indexOfChecks,
    interval_steps: c.n,
    output_notes: c.n + 1,
  }};

  // Warmup
  for (let w = 0; w < 500; w += 1) {{
    const s = new Scale(c.tonic);
    if (c.method === 'chromatic') s.chromatic();
    else s.interval(c.intervals);
  }}

  const perCallNs = [];
  for (let r = 0; r < reps; r += 1) {{
    const t0 = performance.now();
    for (let i = 0; i < batch; i += 1) {{
      const s = new Scale(c.tonic);
      if (c.method === 'chromatic') s.chromatic();
      else s.interval(c.intervals);
    }}
    const elapsedMs = performance.now() - t0;
    perCallNs.push(Math.round((elapsedMs * 1e6) / batch));
  }}

  results.push({{
    label: c.label,
    n: c.n,
    op_counts: opCounts,
    repetitions_per_call_ns: perCallNs,
  }});
}}

console.log(JSON.stringify(results));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_code],
        cwd=temp_ex_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        err_lines = [l for l in proc.stderr.splitlines() if "Correctness check failed" in l or "AssertionError" in l]
        summary = err_lines[0] if err_lines else proc.stderr.strip().splitlines()[-1]
        raise AssertionError(f"Domain study Node run failed: {summary}")
    raw_results = json.loads(proc.stdout.strip())
    for item in raw_results:
        item["median_per_call_ns"] = int(statistics.median(item["repetitions_per_call_ns"]))

    # Measure bare Node process startup + module load separately (5 repetitions)
    startup_samples_ms: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        p = subprocess.run(
            ["node", "--input-type=module", "-e", "import './scale-generator.js';"],
            cwd=temp_ex_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if p.returncode != 0:
            raise AssertionError(f"Startup baseline failed: {p.stderr}")
        startup_samples_ms.append(round((time.perf_counter() - t0) * 1000, 2))

    return {
        "repetitions": REPETITIONS,
        "batch_iterations_per_rep": BATCH_ITERATIONS,
        "cases": raw_results,
        "node_startup_plus_compile_ms_samples": startup_samples_ms,
        "node_startup_plus_compile_median_ms": round(statistics.median(startup_samples_ms), 2),
    }


def run_failure_condition_checks(repo_root: pathlib.Path, check_script: pathlib.Path) -> list[dict[str, Any]]:
    scenarios = [
        "zero_executed_tests",
        "failed_test",
        "nonzero_child_exit",
        "incorrect_output_before_timing",
        "modified_learner_solution",
    ]
    results: list[dict[str, Any]] = []
    source_ex = repo_root / "exercises" / "practice" / "scale-generator"

    for scenario in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"r53-t045-fail-{scenario}-") as tmp_root:
            tmp_repo = pathlib.Path(tmp_root)
            tmp_ex = tmp_repo / "exercises" / "practice" / "scale-generator"
            shutil.copytree(source_ex, tmp_ex, symlinks=True)
            shutil.copy2(repo_root / "config.json", tmp_repo / "config.json")
            if (repo_root / "node_modules").exists():
                (tmp_repo / "node_modules").symlink_to(repo_root / "node_modules")

            tmp_work = tmp_repo / "work" / "R53-T045"
            tmp_work.mkdir(parents=True, exist_ok=True)
            tmp_check = tmp_work / "check.py"
            shutil.copy2(check_script, tmp_check)

            if scenario == "zero_executed_tests":
                (tmp_ex / "scale-generator.spec.js").write_text(
                    "import { describe } from '@jest/globals';\n\ndescribe('ScaleGenerator', () => {});\n",
                    encoding="utf-8",
                )
            elif scenario == "failed_test":
                (tmp_ex / ".meta" / "proof.ci.js").write_text(
                    "export class Scale { chromatic() { return []; } interval() { return []; } }\n",
                    encoding="utf-8",
                )
            elif scenario == "nonzero_child_exit":
                pkg_path = tmp_ex / "package.json"
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg["scripts"]["test"] = 'node -e "process.exit(2)" --'
                pkg_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
            elif scenario == "incorrect_output_before_timing":
                tmp_check.write_text(
                    tmp_check.read_text(encoding="utf-8").replace(
                        '"expected": ["A", "B", "C#", "E", "F#", "A"]',
                        '"expected": ["WRONG"]',
                    ),
                    encoding="utf-8",
                )
            elif scenario == "modified_learner_solution":
                tamper_script = tmp_repo / "tamper.mjs"
                tamper_script.write_text(
                    "import fs from 'node:fs';\n"
                    f"fs.appendFileSync({json.dumps(str(tmp_ex / 'scale-generator.js'))}, '\\n// tampered\\n');\n",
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
        "# Verification Evidence: R53-T045 (`exercises/practice/scale-generator`)",
        "",
        f"- **Overall Status:** `{evidence['overall_status']}`",
        f"- **Executed Test Counts:** `{json.dumps(evidence['executed_test_counts'])}`",
        f"- **Learner Stub Unsolved:** `{evidence['verification_results']['learner_stub_unsolved']}`",
        f"- **Original Learner Solution Unchanged:** `{evidence['verification_results']['original_learner_solution_unchanged']}`",
        f"- **Node Startup + Module Compile Median (separate from algorithm):** `{evidence['scaling_study']['node_startup_plus_compile_median_ms']} ms`",
        "",
        "## Tool Versions",
        "",
    ]
    for tool, ver in evidence["tool_versions"].items():
        md.append(f"- `{tool}`: `{ver}`")
    md.extend(
        [
            "",
            "## Domain Operation Counts & Median Timings (7 Repetitions)",
            "",
            "| Case | N | `sharpStart` Checks | `indexOf` Checks | `map` Steps | Output Notes | Median Per Call (ns) |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for row in evidence["scaling_study"]["cases"]:
        ops = row["op_counts"]
        md.append(
            f"| `{row['label']}` | `{row['n']}` | `{ops['sharpStart_checks']}` | `{ops['accidental_indexOf_checks']}` | `{ops['interval_steps']}` | `{ops['output_notes']}` | `{row['median_per_call_ns']}` |"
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
    parser = argparse.ArgumentParser(description="Verify R53-T045 (exercises/practice/scale-generator).")
    parser.add_argument("--skip-failure-checks", action="store_true")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "scale-generator"
    work_dir = repo_root / "work" / "R53-T045"

    resolved_files = resolve_exercise_paths(repo_root, exercise_dir)
    solution_paths = [exercise_dir / rel for rel in resolved_files["solution"]]
    original_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}

    learner_stub_unsolved = False
    if not args.skip_failure_checks:
        with tempfile.TemporaryDirectory(prefix="r53-t045-stub-") as stub_tmp:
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

    with tempfile.TemporaryDirectory(prefix="r53-t045-run-") as tmp_root:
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

        scaling_study = measure_domain_operations_and_timings(temp_ex_dir)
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
            "exercise_dir": "exercises/practice/scale-generator",
            "resolved_files": resolved_files,
            "test_command": sanitized_cmd,
        },
        "executed_test_counts": counts,
        "named_case_statuses": {c: statuses[c] for c in NAMED_CASES},
        "scaling_study": scaling_study,
        "verification_results": {
            "learner_stub_unsolved": learner_stub_unsolved,
            "original_learner_solution_unchanged": True,
            "learner_solution_sha256": current_hashes,
            "named_cases_verified": True,
        },
    }
    if not args.skip_failure_checks:
        evidence["failure_condition_checks"] = run_failure_condition_checks(
            repo_root, pathlib.Path(__file__).resolve()
        )
    write_evidence(work_dir, evidence)
    print("SUCCESS: all R53-T045 verification checks passed.")
    print(f"Executed test counts: {json.dumps(counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
