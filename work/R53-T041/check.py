#!/usr/bin/env python3
"""Verification script for issue R53-T041 (exercises/practice/sieve)."""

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

try:
    import tomllib  # type: ignore[import-not-found]

    TOML_BACKEND = "stdlib:tomllib"
except ModuleNotFoundError:
    try:
        import tomli as tomllib  # type: ignore[import-not-found,no-redef]

        TOML_BACKEND = "third-party:tomli"
    except ModuleNotFoundError:
        tomllib = None  # type: ignore[assignment]
        TOML_BACKEND = "builtin-fallback:strict-toml-subset"


EXPECTED_CANONICAL_CASES = [
    {
        "uuid": "88529125-c4ce-43cc-bb36-1eb4ddd7b44f",
        "canonical_description": "no primes under two",
        "jest_test_name": "no primes under two",
        "input": 1,
        "expected": [],
    },
    {
        "uuid": "4afe9474-c705-4477-9923-840e1024cc2b",
        "canonical_description": "find first prime",
        "jest_test_name": "finds first prime",
        "input": 2,
        "expected": [2],
    },
    {
        "uuid": "974945d8-8cd9-4f00-9463-7d813c7f17b7",
        "canonical_description": "find primes up to 10",
        "jest_test_name": "finds primes up to 10",
        "input": 10,
        "expected": [2, 3, 5, 7],
    },
]

# Baseline counts recorded before edits in Step 1.
ORIGINAL_CANONICAL_COUNTS = {
    "total": 5,
    "included": 5,
    "excluded": 0,
}


def _strip_toml_comment(line: str) -> str:
    """Remove trailing `# ...` comments outside quoted strings."""
    in_double = False
    in_single = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "'" and not in_double:
            in_single = not in_single
        elif ch == "#" and not in_double and not in_single:
            return line[:idx]
    return line


def _parse_toml_value(raw: str) -> Any:
    raw = raw.strip()
    if raw == "true":
        return True
    if raw == "false":
        return False
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        return json.loads(raw)
    if raw.startswith("'") and raw.endswith("'") and len(raw) >= 2:
        return raw[1:-1]
    if re.fullmatch(r"[+-]?\d+", raw):
        return int(raw)
    raise ValueError(f"Unsupported TOML value in fallback parser: {raw!r}")


def parse_toml(path: pathlib.Path) -> dict[str, Any]:
    """Parse a TOML file using tomllib/tomli when available, or strict subset fallback."""
    if tomllib is not None:
        with path.open("rb") as fh:
            return tomllib.load(fh)

    data: dict[str, Any] = {}
    current_table: dict[str, Any] = data
    for lineno, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        cleaned = _strip_toml_comment(raw_line).strip()
        if not cleaned:
            continue
        if cleaned.startswith("[") and cleaned.endswith("]"):
            section = cleaned[1:-1].strip()
            if (section.startswith('"') and section.endswith('"')) or (
                section.startswith("'") and section.endswith("'")
            ):
                section = section[1:-1]
            if not section:
                raise ValueError(f"{path}:{lineno}: empty table header")
            if section in data:
                raise ValueError(f"{path}:{lineno}: duplicate table [{section}]")
            data[section] = {}
            current_table = data[section]
            continue
        if "=" not in cleaned:
            raise ValueError(f"{path}:{lineno}: expected key = value, got {cleaned!r}")
        key, value_raw = cleaned.split("=", 1)
        key = key.strip()
        if (key.startswith('"') and key.endswith('"')) or (
            key.startswith("'") and key.endswith("'")
        ):
            key = key[1:-1]
        if not key:
            raise ValueError(f"{path}:{lineno}: empty key")
        if key in current_table:
            raise ValueError(f"{path}:{lineno}: duplicate key {key!r}")
        current_table[key] = _parse_toml_value(value_raw)
    return data


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe_tool_version(cmd: list[str], cwd: pathlib.Path | None = None) -> str:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return f"not available ({exc})"
    output = (proc.stdout or proc.stderr).strip().splitlines()
    if proc.returncode != 0:
        detail = output[0] if output else f"exit code {proc.returncode}"
        return f"unavailable ({detail})"
    return output[0] if output else "unknown"


def resolve_exercise_paths(repo_root: pathlib.Path, exercise_dir: pathlib.Path) -> dict[str, list[str]]:
    meta_config_path = exercise_dir / ".meta" / "config.json"
    if not meta_config_path.is_file():
        raise FileNotFoundError(f"Missing config file: {meta_config_path}")
    meta_config = json.loads(meta_config_path.read_text(encoding="utf-8"))
    files = meta_config.get("files")
    if not files:
        root_config = json.loads((repo_root / "config.json").read_text(encoding="utf-8"))
        files = root_config["files"]

    slug = exercise_dir.name
    resolved: dict[str, list[str]] = {}
    for key, entries in files.items():
        if isinstance(entries, list):
            resolved[key] = [entry.replace("%{kebab_slug}", slug) for entry in entries]
    for required_key in ("solution", "test", "example"):
        if not resolved.get(required_key):
            raise ValueError(f"Missing files.{required_key} in {meta_config_path}")
    return resolved


def enable_all_tests(spec_text: str) -> str:
    updated = re.sub(r"\bx(test|it)\(", "test(", spec_text)
    updated = re.sub(r"\bxdescribe\(", "describe(", updated)
    return updated


def parse_jest_output(
    stdout: str,
    stderr: str,
    json_report_path: pathlib.Path,
) -> tuple[dict[str, int], dict[str, str]]:
    """Extract executed test counts and per-test statuses from Jest output without guessing."""
    counts: dict[str, int] = {}
    statuses: dict[str, str] = {}

    combined = f"{stdout}\n{stderr}"
    summary_match = re.search(
        r"Tests:\s+(?:(?P<failed>\d+)\s+failed,\s*)?(?:(?P<skipped>\d+)\s+(?:skipped|pending),\s*)?(?P<passed>\d+)\s+passed,\s*(?P<total>\d+)\s+total",
        combined,
    )

    if json_report_path.is_file():
        report = json.loads(json_report_path.read_text(encoding="utf-8"))
        if report.get("numRuntimeErrorTestSuites", 0) != 0:
            raise AssertionError(
                f"Jest reported runtime error test suites: {report.get('numRuntimeErrorTestSuites')}"
            )
        counts = {
            "total": int(report["numTotalTests"]),
            "passed": int(report["numPassedTests"]),
            "failed": int(report["numFailedTests"]),
            "pending": int(report.get("numPendingTests", 0)),
            "success": bool(report.get("success", False)),
        }
        if summary_match and int(summary_match.group("total")) != counts["total"]:
            raise AssertionError(
                f"Jest JSON total ({counts['total']}) disagrees with text summary ({summary_match.group('total')})"
            )
        for suite in report.get("testResults", []):
            for assertion in suite.get("assertionResults", []):
                title = assertion.get("title")
                status = assertion.get("status")
                if isinstance(title, str) and isinstance(status, str):
                    statuses[title] = status
        return counts, statuses

    if summary_match:
        counts = {
            "total": int(summary_match.group("total")),
            "passed": int(summary_match.group("passed")),
            "failed": int(summary_match.group("failed") or 0),
            "pending": int(summary_match.group("skipped") or 0),
        }
    for line in combined.splitlines():
        m_pass = re.match(r"^\s*[✓√]\s+(.+?)(?:\s+\(\d+\s*m?s\))?\s*$", line)
        if m_pass:
            statuses[m_pass.group(1).strip()] = "passed"
        m_fail = re.match(r"^\s*[✕×]\s+(.+?)(?:\s+\(\d+\s*m?s\))?\s*$", line)
        if m_fail:
            statuses[m_fail.group(1).strip()] = "failed"
    return counts, statuses


def verify_spec_expected_assertions(spec_text: str) -> dict[str, str]:
    """Verify the expected expressions written in the Jest spec for the three target cases."""
    found: dict[str, str] = {}
    for case in EXPECTED_CANONICAL_CASES:
        name = re.escape(case["jest_test_name"])
        pattern = rf"test\(\s*['\"]{name}['\"],\s*\(\)\s*=>\s*\{{(.*?)\}}\s*\)"
        match = re.search(pattern, spec_text, re.S)
        if not match:
            raise AssertionError(f"Enabled Jest test not found for {case['jest_test_name']!r}")
        body = match.group(1)
        exp_match = re.search(
            rf"expect\(\s*primes\(\s*{case['input']}\s*\)\s*\)\.toEqual\(\s*(\[[^\]]*\])\s*\)",
            body,
            re.S,
        )
        if not exp_match:
            raise AssertionError(
                f"Expected primes({case['input']}) assertion not found in {case['jest_test_name']!r}"
            )
        parsed_expected = json.loads(exp_match.group(1))
        if parsed_expected != case["expected"]:
            raise AssertionError(
                f"Expected value mismatch for {case['jest_test_name']!r}: "
                f"spec has {parsed_expected!r}, expected {case['expected']!r}"
            )
        found[case["jest_test_name"]] = exp_match.group(1)
    return found


def write_evidence(work_dir: pathlib.Path, evidence: dict[str, Any]) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    json_path = work_dir / "evidence.json"
    md_path = work_dir / "evidence.md"
    json_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Verification Evidence: R53-T041 (`exercises/practice/sieve`)",
        "",
        f"- **Overall Status:** `{evidence['verification_results']['overall_status']}`",
        f"- **TOML Parser Backend:** `{evidence['tool_versions']['toml_backend']}`",
        f"- **Test Command:** `{evidence['inputs']['test_command_display']}`",
        "",
        "## Tool Versions",
        "",
    ]
    for tool, version in evidence["tool_versions"].items():
        lines.append(f"- `{tool}`: `{version}`")

    lines.extend(
        [
            "",
            "## Canonical Counts",
            "",
            f"- Original: total={evidence['canonical_counts']['original']['total']}, "
            f"included={evidence['canonical_counts']['original']['included']}, "
            f"excluded={evidence['canonical_counts']['original']['excluded']}",
            f"- Final: total={evidence['canonical_counts']['final']['total']}, "
            f"included={evidence['canonical_counts']['final']['included']}, "
            f"excluded={evidence['canonical_counts']['final']['excluded']}",
            "",
            "## Executed Test Counts",
            "",
            f"- `{json.dumps(evidence['executed_test_counts'])}`",
            "",
            "## Expected vs Actual Results",
            "",
            "| UUID | Canonical Description | Jest Test | Input | Expected | Actual |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for row in evidence["expected_vs_actual"]:
        lines.append(
            f"| `{row['uuid']}` | `{row['canonical_description']}` | "
            f"`{row['jest_test_name']}` | `{row['input']}` | `{row['expected']}` | `{row['actual']}` |"
        )

    lines.extend(
        [
            "",
            "## Verification Checks",
            "",
        ]
    )
    for key, value in evidence["verification_results"].items():
        lines.append(f"- `{key}`: `{value}`")

    if "failure_condition_checks" in evidence:
        lines.extend(
            [
                "",
                "## Failure-Condition Checks",
                "",
                "| Condition | Rejected (Non-Zero Exit) | Return Code | Detail |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for item in evidence["failure_condition_checks"]:
            lines.append(
                f"| `{item['condition']}` | `{item['rejected']}` | `{item['returncode']}` | `{item['detail']}` |"
            )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_failure_condition_checks(repo_root: pathlib.Path, check_script_path: pathlib.Path) -> list[dict[str, Any]]:
    """Verify check.py rejects all 5 required failure conditions using isolated temp repo copies."""
    scenarios = [
        "zero_executed_tests",
        "failed_test",
        "nonzero_child_exit",
        "incorrect_expected_output",
        "modified_learner_solution",
    ]
    results: list[dict[str, Any]] = []
    source_exercise = repo_root / "exercises" / "practice" / "sieve"

    for scenario in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"r53-t041-fail-{scenario}-") as tmp_root:
            tmp_repo = pathlib.Path(tmp_root)
            tmp_exercise = tmp_repo / "exercises" / "practice" / "sieve"
            shutil.copytree(source_exercise, tmp_exercise, symlinks=True)
            shutil.copy2(repo_root / "config.json", tmp_repo / "config.json")
            if (repo_root / "node_modules").exists():
                (tmp_repo / "node_modules").symlink_to(repo_root / "node_modules")

            tmp_work = tmp_repo / "work" / "R53-T041"
            tmp_work.mkdir(parents=True, exist_ok=True)
            tmp_check = tmp_work / "check.py"
            shutil.copy2(check_script_path, tmp_check)

            if scenario == "zero_executed_tests":
                (tmp_exercise / "sieve.spec.js").write_text(
                    "import { describe } from '@jest/globals';\n\ndescribe('Sieve', () => {});\n",
                    encoding="utf-8",
                )
            elif scenario == "failed_test":
                (tmp_exercise / ".meta" / "proof.ci.js").write_text(
                    "export const primes = () => [];\n",
                    encoding="utf-8",
                )
            elif scenario == "nonzero_child_exit":
                pkg_path = tmp_exercise / "package.json"
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg["scripts"]["test"] = 'node -e "process.exit(2)" --'
                pkg_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
            elif scenario == "incorrect_expected_output":
                spec_path = tmp_exercise / "sieve.spec.js"
                spec_text = spec_path.read_text(encoding="utf-8")
                spec_path.write_text(
                    spec_text.replace("[2, 3, 5, 7]", "[2, 3, 5]"),
                    encoding="utf-8",
                )
                proof_path = tmp_exercise / ".meta" / "proof.ci.js"
                proof_path.write_text(
                    "export const primes = (n) => (n === 1 ? [] : n === 2 ? [2] : [2, 3, 5]);\n",
                    encoding="utf-8",
                )
            elif scenario == "modified_learner_solution":
                tamper_script = tmp_repo / "tamper.mjs"
                tamper_script.write_text(
                    "import fs from 'node:fs';\n"
                    f"fs.appendFileSync({json.dumps(str(tmp_exercise / 'sieve.js'))}, '\\n// tampered\\n');\n",
                    encoding="utf-8",
                )
                pkg_path = tmp_exercise / "package.json"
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
            combined_output = f"{proc.stdout}\n{proc.stderr}"
            combined_msg = (proc.stderr or proc.stdout).strip().splitlines()
            error_lines = [line for line in combined_msg if line.startswith("ERROR:") or line.startswith("AssertionError:")]
            detail = error_lines[-1] if error_lines else (combined_msg[-1] if combined_msg else f"exit code {proc.returncode}")
            detail = re.sub(r"(?:/private)?/var/folders/\S+", "<TEMP_DIR>", detail)
            rejected = proc.returncode != 0
            if scenario == "nonzero_child_exit" and "exit code 2" not in combined_output:
                raise AssertionError(
                    f"nonzero_child_exit failed for unexpected reason: {combined_output}"
                )
            if scenario == "modified_learner_solution" and "learner immutability" not in combined_output:
                raise AssertionError(
                    f"modified_learner_solution failed for unexpected reason: {combined_output}"
                )
            results.append(
                {
                    "condition": scenario,
                    "rejected": rejected,
                    "returncode": proc.returncode,
                    "detail": detail,
                }
            )
            if not rejected:
                raise AssertionError(
                    f"Failure-condition check {scenario!r} unexpectedly exited with 0"
                )
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify R53-T041 (exercises/practice/sieve).")
    parser.add_argument(
        "--skip-failure-checks",
        action="store_true",
        help="Skip isolated failure-condition self-tests (used internally during self-testing).",
    )
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "sieve"
    work_dir = repo_root / "work" / "R53-T041"
    tests_toml_path = exercise_dir / ".meta" / "tests.toml"
    exercise_pkg_path = exercise_dir / "package.json"

    resolved_files = resolve_exercise_paths(repo_root, exercise_dir)
    solution_paths = [exercise_dir / rel for rel in resolved_files["solution"]]
    original_solution_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}

    # 1. Parse and validate TOML
    toml_data = parse_toml(tests_toml_path)
    final_included = 0
    final_excluded = 0
    for uuid_key, entry in toml_data.items():
        if not isinstance(entry, dict):
            raise ValueError(f"Expected table for [{uuid_key}] in {tests_toml_path}")
        if entry.get("include", True) is False:
            final_excluded += 1
        else:
            final_included += 1

    final_counts = {
        "total": len(toml_data),
        "included": final_included,
        "excluded": final_excluded,
    }
    if final_counts != ORIGINAL_CANONICAL_COUNTS:
        raise AssertionError(
            f"Canonical inclusion/exclusion counts changed: expected {ORIGINAL_CANONICAL_COUNTS}, got {final_counts}"
        )

    for case in EXPECTED_CANONICAL_CASES:
        entry = toml_data.get(case["uuid"])
        if not entry:
            raise AssertionError(f"Missing UUID {case['uuid']} in {tests_toml_path}")
        if entry.get("description") != case["canonical_description"]:
            raise AssertionError(
                f"Description mismatch for {case['uuid']}: "
                f"{entry.get('description')!r} != {case['canonical_description']!r}"
            )
        if entry.get("include", True) is False:
            raise AssertionError(f"UUID {case['uuid']} unexpectedly excluded")

    # 2. Read exercise package.json script
    exercise_pkg = json.loads(exercise_pkg_path.read_text(encoding="utf-8"))
    pkg_test_script = exercise_pkg.get("scripts", {}).get("test")
    if not pkg_test_script:
        raise ValueError(f"Missing scripts.test in {exercise_pkg_path}")

    tool_versions = {
        "python": platform.python_version(),
        "toml_backend": TOML_BACKEND,
        "node": probe_tool_version(["node", "--version"]),
        "npm": probe_tool_version(["npm", "--version"]),
        "corepack": probe_tool_version(["corepack", "--version"]),
        "pnpm": probe_tool_version(["pnpm", "--version"], cwd=repo_root),
        "jest": probe_tool_version(["corepack", "pnpm", "jest", "--version"], cwd=repo_root),
        "jest_declared": str(exercise_pkg.get("devDependencies", {}).get("jest", "unknown")),
    }

    evidence: dict[str, Any] = {
        "inputs": {
            "exercise_dir": str(exercise_dir.relative_to(repo_root)),
            "config_json": str((exercise_dir / ".meta" / "config.json").relative_to(repo_root)),
            "tests_toml": str(tests_toml_path.relative_to(repo_root)),
            "resolved_files": resolved_files,
            "package_test_script": pkg_test_script,
            "test_command": [],
            "test_command_display": "",
            "target_uuids": [c["uuid"] for c in EXPECTED_CANONICAL_CASES],
        },
        "expected_vs_actual": [],
        "tool_versions": tool_versions,
        "canonical_counts": {
            "original": ORIGINAL_CANONICAL_COUNTS,
            "final": final_counts,
        },
        "executed_test_counts": {},
        "verification_results": {
            "toml_parsed": True,
            "canonical_counts_unchanged": True,
            "config_resolved": True,
            "temp_copy_created": False,
            "reference_solution_injected_in_temp_only": False,
            "child_returncode": None,
            "zero_test_check_passed": False,
            "test_failures_none": False,
            "named_cases_verified": False,
            "learner_stub_unsolved": False,
            "original_learner_solution_unchanged": False,
            "overall_status": "FAIL",
        },
    }

    def sanitize_tmp(text: str, tmp_root: str) -> str:
        resolved = str(pathlib.Path(tmp_root).resolve())
        return text.replace(resolved, "<TEMP_DIR>").replace(tmp_root, "<TEMP_DIR>")

    # Verify the learner stub is still unsolved in a separate temporary copy.
    if not args.skip_failure_checks:
        with tempfile.TemporaryDirectory(prefix="r53-t041-stub-") as stub_tmp:
            stub_dir = pathlib.Path(stub_tmp) / exercise_dir.name
            shutil.copytree(exercise_dir, stub_dir, symlinks=True)
            root_node_modules = repo_root / "node_modules"
            if root_node_modules.exists() and not (stub_dir / "node_modules").exists():
                (stub_dir / "node_modules").symlink_to(root_node_modules)
            stub_env = os.environ.copy()
            stub_env["CI"] = "true"
            stub_proc = subprocess.run(
                ["corepack", "pnpm", "run", "test", "--watchAll=false"],
                cwd=stub_dir,
                env=stub_env,
                capture_output=True,
                text=True,
                check=False,
            )
            if stub_proc.returncode == 0:
                raise AssertionError("Learner stub unexpectedly passed tests; expected unsolved stub.")
            evidence["verification_results"]["learner_stub_unsolved"] = True

    with tempfile.TemporaryDirectory(prefix="r53-t041-sieve-") as tmp_root:
        temp_exercise_dir = pathlib.Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, temp_exercise_dir, symlinks=True)
        root_node_modules = repo_root / "node_modules"
        temp_node_modules = temp_exercise_dir / "node_modules"
        if root_node_modules.exists() and not temp_node_modules.exists():
            temp_node_modules.symlink_to(root_node_modules)
        evidence["verification_results"]["temp_copy_created"] = True

        # Replace learner solution with maintained reference ONLY in temporary copy.
        for sol_rel, ex_rel in zip(resolved_files["solution"], resolved_files["example"]):
            src_example = temp_exercise_dir / ex_rel
            dst_solution = temp_exercise_dir / sol_rel
            content = src_example.read_text(encoding="utf-8").replace("from '../", "from './")
            dst_solution.write_text(content, encoding="utf-8")
        evidence["verification_results"]["reference_solution_injected_in_temp_only"] = True

        # Enable all tests (xtest -> test) in temporary copy.
        enabled_spec_texts: list[str] = []
        for test_rel in resolved_files["test"]:
            test_path = temp_exercise_dir / test_rel
            enabled_text = enable_all_tests(test_path.read_text(encoding="utf-8"))
            test_path.write_text(enabled_text, encoding="utf-8")
            enabled_spec_texts.append(enabled_text)

        verify_spec_expected_assertions("\n".join(enabled_spec_texts))

        jest_json_path = pathlib.Path(tmp_root) / "jest-results.json"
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
        evidence["inputs"]["test_command"] = [sanitize_tmp(part, tmp_root) for part in cmd]
        evidence["inputs"]["test_command_display"] = " ".join(evidence["inputs"]["test_command"])

        env = os.environ.copy()
        env["CI"] = "true"

        try:
            proc = subprocess.run(
                cmd,
                cwd=temp_exercise_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            returncode = proc.returncode
            stdout = proc.stdout
            stderr = proc.stderr
        except OSError as exc:
            returncode = 127
            stdout = ""
            stderr = f"Command failed to launch: {exc}"

        evidence["verification_results"]["child_returncode"] = returncode
        evidence["verification_results"]["test_stdout"] = sanitize_tmp(stdout, tmp_root)
        evidence["verification_results"]["test_stderr"] = sanitize_tmp(stderr, tmp_root)

        # Verify original learner solution stayed untouched regardless of test outcome.
        current_solution_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}
        learner_unchanged = current_solution_hashes == original_solution_hashes
        evidence["verification_results"]["original_learner_solution_unchanged"] = learner_unchanged
        evidence["verification_results"]["learner_solution_sha256"] = current_solution_hashes

        counts, statuses = parse_jest_output(stdout, stderr, jest_json_path)
        evidence["executed_test_counts"] = counts

        if returncode != 0:
            for case in EXPECTED_CANONICAL_CASES:
                evidence["expected_vs_actual"].append(
                    {
                        **case,
                        "actual": f"NOT EXECUTED (command exited with {returncode}: {stderr.strip()})",
                    }
                )
            write_evidence(work_dir, evidence)
            print(f"ERROR: test command failed with exit code {returncode}", file=sys.stderr)
            if stderr.strip():
                print(stderr.strip(), file=sys.stderr)
            return 1

        if not counts or counts.get("total", 0) <= 0:
            write_evidence(work_dir, evidence)
            print("ERROR: zero executed tests or unparseable Jest test count", file=sys.stderr)
            return 1
        evidence["verification_results"]["zero_test_check_passed"] = True

        if counts.get("failed", 0) != 0 or counts.get("pending", 0) != 0 or counts.get("success") is False:
            write_evidence(work_dir, evidence)
            print(
                f"ERROR: expected all tests to pass with 0 pending, got {counts}",
                file=sys.stderr,
            )
            return 1
        evidence["verification_results"]["test_failures_none"] = True

        # Cross-check expected outputs for the three named cases directly in node + Jest status
        node_eval_code = (
            "import { primes } from './sieve.js';\n"
            "console.log(JSON.stringify({1: primes(1), 2: primes(2), 10: primes(10)}));\n"
        )
        node_proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_eval_code],
            cwd=temp_exercise_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        actual_outputs: dict[str, Any] = {}
        if node_proc.returncode == 0:
            actual_outputs = json.loads(node_proc.stdout.strip())

        all_cases_ok = True
        for case in EXPECTED_CANONICAL_CASES:
            jest_status = statuses.get(case["jest_test_name"], "missing")
            node_val = actual_outputs.get(str(case["input"]))
            passed = (
                jest_status == "passed"
                and node_proc.returncode == 0
                and node_val == case["expected"]
            )
            if not passed:
                all_cases_ok = False
            evidence["expected_vs_actual"].append(
                {
                    **case,
                    "actual": {
                        "jest_status": jest_status,
                        "node_output": node_val if node_proc.returncode == 0 else "node eval failed",
                    },
                }
            )

        evidence["verification_results"]["named_cases_verified"] = all_cases_ok
        if not all_cases_ok or not learner_unchanged:
            write_evidence(work_dir, evidence)
            print("ERROR: named case verification or learner immutability check failed", file=sys.stderr)
            return 1

        if not args.skip_failure_checks:
            failure_checks = run_failure_condition_checks(repo_root, pathlib.Path(__file__).resolve())
            evidence["failure_condition_checks"] = failure_checks
            evidence["verification_results"]["all_failure_conditions_rejected"] = all(
                item["rejected"] for item in failure_checks
            )

        evidence["verification_results"]["overall_status"] = "PASS"
        write_evidence(work_dir, evidence)
        print("SUCCESS: all R53-T041 verification checks passed.")
        print(f"Executed test counts: {json.dumps(counts)}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
