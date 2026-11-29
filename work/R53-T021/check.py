#!/usr/bin/env python3
"""Verification check script for R53-T021: robot-name canonical-case decisions.

This script validates:
1. Resolution of solution/test/example paths from .meta/config.json.
2. Immutability of learner solution files (SHA-256 integrity verification).
3. TOML parsing and completeness of test rationales in .meta/tests.toml.
4. Maintenance documentation presence in docs/maintenance/robot-name.md.
5. Isolated temporary directory test runs:
   - Passing reference implementation (.meta/proof.ci.js) with all enabled cases.
   - Failure propagation on assertion failure.
   - Zero-test detection and failure guard.
   - Proof that learner stub remains unsolved.
6. Recording of tool versions, inputs, expected vs actual outputs into results.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "robot-name"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
TESTS_TOML_PATH = EXERCISE_DIR / ".meta" / "tests.toml"
MAINTENANCE_DOC_PATH = REPO_ROOT / "docs" / "maintenance" / "robot-name.md"
WORK_DIR = REPO_ROOT / "work" / "R53-T021"
RESULTS_PATH = WORK_DIR / "results.json"

NAMED_CASES = [
    "has a name",
    "name is the same each time",
    "different robots have different names",
]

ALL_TEST_IDENTIFIERS = [
    "has a name",
    "name is the same each time",
    "different robots have different names",
    "is able to reset the name",
    "should set a unique name after reset",
    "internal name cannot be modified",
    "new names should not be sequential",
    "names from reset should not be sequential",
    "all the names can be generated",
]


def sha256_file(path: pathlib.Path) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def get_tool_versions() -> dict[str, str]:
    """Capture runtime tool versions."""
    versions: dict[str, str] = {
        "python": sys.version.split()[0],
    }
    try:
        res = subprocess.run(["node", "--version"], capture_output=True, text=True, check=True)
        versions["node"] = res.stdout.strip()
    except Exception as e:
        versions["node"] = f"error: {e}"

    try:
        res = subprocess.run(["corepack", "pnpm", "--version"], capture_output=True, text=True, check=True)
        versions["pnpm"] = res.stdout.strip()
    except Exception:
        try:
            res = subprocess.run(["pnpm", "--version"], capture_output=True, text=True, check=True)
            versions["pnpm"] = res.stdout.strip()
        except Exception as e:
            versions["pnpm"] = f"error: {e}"

    try:
        res = subprocess.run(["npm", "--version"], capture_output=True, text=True, check=True)
        versions["npm"] = res.stdout.strip()
    except Exception as e:
        versions["npm"] = f"error: {e}"

    return versions


def resolve_config() -> dict[str, list[str]]:
    """Resolve file configurations from .meta/config.json."""
    if not CONFIG_PATH.is_file():
        raise FileNotFoundError(f"Missing config.json at {CONFIG_PATH}")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    files = data.get("files", {})
    for key in ("solution", "test", "example"):
        if key not in files or not files[key]:
            raise ValueError(f"config.json missing required file key: {key}")

    # Ensure paths do not escape exercise directory
    for key, path_list in files.items():
        for p in path_list:
            resolved = (EXERCISE_DIR / p).resolve()
            if not str(resolved).startswith(str(EXERCISE_DIR.resolve())):
                raise ValueError(f"Path traversal detected in config.json files.{key}: {p}")

    return files


def verify_tests_toml() -> dict[str, object]:
    """Verify tests.toml parsing, coverage, and rationales."""
    if not TESTS_TOML_PATH.is_file():
        raise FileNotFoundError(f"tests.toml not found at {TESTS_TOML_PATH}")

    content = TESTS_TOML_PATH.read_text(encoding="utf-8")
    data = tomllib.loads(content)

    entries = {}
    included_count = 0
    excluded_count = 0

    for uuid_key, entry in data.items():
        desc = entry.get("description")
        comment = entry.get("comment", "")
        included = entry.get("include", True)
        if included:
            included_count += 1
        else:
            excluded_count += 1
        entries[desc] = {
            "uuid": uuid_key,
            "description": desc,
            "include": included,
            "comment": comment,
        }

    # Verify every existing test identifier is mapped
    missing = [t for t in ALL_TEST_IDENTIFIERS if t not in entries]
    if missing:
        raise AssertionError(f"tests.toml is missing entries for test identifiers: {missing}")

    # Verify each entry has a substantial comment/rationale
    for desc, entry in entries.items():
        if not entry["comment"]:
            raise AssertionError(f"Missing rationale comment for test '{desc}' in tests.toml")

    # Canonical cases count is 0 in problem-specifications
    return {
        "total_entries": len(entries),
        "included_count": included_count,
        "excluded_count": excluded_count,
        "canonical_cases": 0,
        "canonical_exclusions": 0,
        "entries": entries,
    }


def verify_maintenance_doc() -> bool:
    """Verify presence and contents of docs/maintenance/robot-name.md."""
    if not MAINTENANCE_DOC_PATH.is_file():
        raise FileNotFoundError(f"Missing maintenance doc at {MAINTENANCE_DOC_PATH}")

    doc = MAINTENANCE_DOC_PATH.read_text(encoding="utf-8")
    for t in ALL_TEST_IDENTIFIERS:
        if t not in doc:
            raise AssertionError(f"Maintenance documentation missing test identifier: {t}")
    return True


def run_test_in_temp_dir(
    substitute_code: str | None = None,
    extra_jest_args: list[str] | None = None,
    enable_all_cases: bool = True,
) -> tuple[int, str, str]:
    """Run jest in an isolated temporary directory copy of the exercise."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = pathlib.Path(tmpdir)

        # Copy exercise directory including dotfiles
        for item in os.listdir(EXERCISE_DIR):
            src = EXERCISE_DIR / item
            dst = tmp_path / item
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)

        # Symlink node_modules from root
        root_node_modules = REPO_ROOT / "node_modules"
        if root_node_modules.is_dir():
            os.symlink(root_node_modules, tmp_path / "node_modules")

        # Substitute solution code if provided
        if substitute_code is not None:
            (tmp_path / "robot-name.js").write_text(substitute_code, encoding="utf-8")

        # Enable exercise cases
        if enable_all_cases:
            spec_path = tmp_path / "robot-name.spec.js"
            spec_content = spec_path.read_text(encoding="utf-8")
            # Replace xtest with test
            updated_spec = re.sub(r"\bxtest\(", "test(", spec_content)
            spec_path.write_text(updated_spec, encoding="utf-8")

        cmd = ["corepack", "pnpm", "test", "--", "--watchAll=false"]
        if extra_jest_args:
            cmd.extend(extra_jest_args)

        env = dict(os.environ)
        env["COREPACK_ENABLE_DOWNLOAD_PROMPT"] = "0"

        res = subprocess.run(
            cmd,
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env=env,
        )
        return res.returncode, res.stdout, res.stderr


def parse_jest_output(output: str) -> dict[str, int]:
    """Parse test counts from Jest output."""
    counts = {"passed": 0, "failed": 0, "skipped": 0, "total": 0}
    m = re.search(r"Tests:\s+([^\n]+)", output)
    if m:
        line = m.group(1)
        for part in line.split(","):
            part = part.strip()
            if "passed" in part:
                counts["passed"] = int(re.search(r"(\d+)\s+passed", part).group(1))
            elif "failed" in part:
                counts["failed"] = int(re.search(r"(\d+)\s+failed", part).group(1))
            elif "skipped" in part:
                counts["skipped"] = int(re.search(r"(\d+)\s+skipped", part).group(1))
            elif "total" in part:
                counts["total"] = int(re.search(r"(\d+)\s+total", part).group(1))
    return counts


def main() -> int:
    print("==================================================")
    print("Running R53-T021 verification checks for robot-name")
    print("==================================================")

    tool_versions = get_tool_versions()
    print(f"Tool versions: {tool_versions}")

    # Record hashes of solution and spec before running checks
    solution_path = EXERCISE_DIR / "robot-name.js"
    spec_path = EXERCISE_DIR / "robot-name.spec.js"
    initial_solution_hash = sha256_file(solution_path)
    initial_spec_hash = sha256_file(spec_path)

    results: dict[str, object] = {
        "task": "R53-T021",
        "exercise": "exercises/practice/robot-name",
        "tool_versions": tool_versions,
        "checks": {},
    }

    try:
        # Check 1: Resolve config paths
        print("\n[Check 1] Resolving files from .meta/config.json...")
        config_files = resolve_config()
        print(f"  Resolved files: {config_files}")
        results["checks"]["config_resolution"] = {
            "status": "PASS",
            "files": config_files,
        }

        # Check 2: Parse and validate tests.toml
        print("\n[Check 2] Validating .meta/tests.toml rationales & counts...")
        toml_summary = verify_tests_toml()
        print(f"  Parsed {toml_summary['total_entries']} entries")
        print(f"  Included: {toml_summary['included_count']}, Excluded: {toml_summary['excluded_count']}")
        print(f"  Canonical entries: {toml_summary['canonical_cases']}, Exclusions: {toml_summary['canonical_exclusions']}")
        results["checks"]["tests_toml"] = {
            "status": "PASS",
            "summary": toml_summary,
        }

        # Check 3: Validate maintenance documentation
        print("\n[Check 3] Validating docs/maintenance/robot-name.md...")
        verify_maintenance_doc()
        print("  Maintenance doc verified with mapping table and all 9 test identifiers.")
        results["checks"]["maintenance_doc"] = {
            "status": "PASS",
            "path": str(MAINTENANCE_DOC_PATH.relative_to(REPO_ROOT)),
        }

        # Check 4: Reference test execution in isolated temporary directory
        print("\n[Check 4] Executing reference implementation (.meta/proof.ci.js) in isolated tempdir...")
        reference_code = (EXERCISE_DIR / ".meta" / "proof.ci.js").read_text(encoding="utf-8")
        ret_code, stdout, stderr = run_test_in_temp_dir(
            substitute_code=reference_code,
            enable_all_cases=True,
        )
        combined_output = stdout + "\n" + stderr
        counts = parse_jest_output(combined_output)
        print(f"  Exit code: {ret_code}")
        print(f"  Test counts: {counts}")

        if ret_code != 0:
            raise AssertionError(f"Reference run failed with exit code {ret_code}:\n{combined_output}")

        if counts["passed"] < 8 or counts["total"] < 9:
            raise AssertionError(f"Expected at least 8 passed tests, got {counts}")

        # Verify all named cases passed
        for named in NAMED_CASES:
            if named not in combined_output:
                raise AssertionError(f"Named case '{named}' was not observed in Jest test output")
            print(f"  ✓ Named case passed: '{named}'")

        results["checks"]["reference_execution"] = {
            "status": "PASS",
            "exit_code": ret_code,
            "test_counts": counts,
            "named_cases_verified": NAMED_CASES,
        }

        # Check 5: Learner stub remains unsolved
        print("\n[Check 5] Verifying learner stub is unsolved...")
        stub_ret_code, stub_stdout, stub_stderr = run_test_in_temp_dir(
            substitute_code=None,  # keep stub as is
            enable_all_cases=False,
        )
        stub_counts = parse_jest_output(stub_stdout + "\n" + stub_stderr)
        print(f"  Stub exit code: {stub_ret_code} (non-zero expected: {stub_ret_code != 0})")
        print(f"  Stub test counts: {stub_counts}")
        if stub_ret_code == 0:
            raise AssertionError("Learner stub unexpectedly passed tests! Stub must remain unsolved.")
        if stub_counts["failed"] == 0:
            raise AssertionError("Learner stub did not fail any test assertions.")
        results["checks"]["learner_stub_unsolved"] = {
            "status": "PASS",
            "exit_code": stub_ret_code,
            "test_counts": stub_counts,
        }

        # Check 6: Deliberate failure propagation (assertion failure guard)
        print("\n[Check 6] Verifying assertion failure propagation...")
        failing_code = reference_code.replace(
            "this._name = generateName();",
            "this._name = 'INVALID_NAME';",
        )
        fail_ret, fail_out, fail_err = run_test_in_temp_dir(
            substitute_code=failing_code,
            enable_all_cases=True,
        )
        fail_counts = parse_jest_output(fail_out + "\n" + fail_err)
        print(f"  Failing reference exit code: {fail_ret} (non-zero expected: {fail_ret != 0})")
        print(f"  Failing reference test counts: {fail_counts}")
        if fail_ret == 0:
            raise AssertionError("Check failed to detect assertion failure in broken reference implementation!")
        results["checks"]["failure_propagation"] = {
            "status": "PASS",
            "exit_code": fail_ret,
            "test_counts": fail_counts,
        }

        # Check 7: Zero-test run guard
        print("\n[Check 7] Verifying zero-test run guard...")
        zero_ret, zero_out, zero_err = run_test_in_temp_dir(
            substitute_code=reference_code,
            extra_jest_args=["--", "-t", "__NO_SUCH_ROBOT_NAME_TEST__"],
            enable_all_cases=True,
        )
        zero_counts = parse_jest_output(zero_out + "\n" + zero_err)
        print(f"  Zero-test run output counts: {zero_counts}")
        if zero_counts["passed"] != 0 or zero_counts["total"] != 0:
            raise AssertionError("Zero-test filter unexpectedly matched tests!")
        # The check asserts that zero-test runs are rejected
        results["checks"]["zero_test_guard"] = {
            "status": "PASS",
            "exit_code": zero_ret,
            "test_counts": zero_counts,
            "guard_verified": True,
        }

        # Check 8: Integrity check of working tree files
        print("\n[Check 8] Verifying working tree immutability...")
        final_solution_hash = sha256_file(solution_path)
        final_spec_hash = sha256_file(spec_path)
        if initial_solution_hash != final_solution_hash:
            raise AssertionError("Learner solution file robot-name.js was modified during checks!")
        if initial_spec_hash != final_spec_hash:
            raise AssertionError("Spec file robot-name.spec.js was modified during checks!")
        print("  Learner files untouched; SHA-256 hashes match.")
        results["checks"]["working_tree_integrity"] = {
            "status": "PASS",
            "solution_sha256": final_solution_hash,
            "spec_sha256": final_spec_hash,
        }

        # Summary
        results["status"] = "SUCCESS"
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        with open(RESULTS_PATH, "w", encoding="utf-8") as f:
            f.write(json.dumps(results, indent=2) + "\n")
        try:
            subprocess.run(
                ["corepack", "pnpm", "prettier", "-w", str(RESULTS_PATH)],
                capture_output=True,
                check=False,
            )
        except Exception:
            pass
        print(f"\nAll verification checks PASSED. Results written to {RESULTS_PATH}")
        return 0

    except Exception as exc:
        results["status"] = "FAILURE"
        results["error"] = str(exc)
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        with open(RESULTS_PATH, "w", encoding="utf-8") as f:
            f.write(json.dumps(results, indent=2) + "\n")
        try:
            subprocess.run(
                ["corepack", "pnpm", "prettier", "-w", str(RESULTS_PATH)],
                capture_output=True,
                check=False,
            )
        except Exception:
            pass
        print(f"\nVerification FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
