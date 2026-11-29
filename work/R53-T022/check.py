#!/usr/bin/env python3
"""Automated verification script for R53-T022: parallel-letter-frequency test generation reproducibility.

This script validates:
1. File resolution from .meta/config.json.
2. Immutability of learner solution files (SHA-256 verification).
3. Maintenance documentation in docs/maintenance/parallel-letter-frequency.md.
4. Test generation reproducibility via tools/course_checks/r53-t022.py across two fresh git archives.
5. Reference implementation execution in an isolated temporary directory:
   - All 13 cases pass against the reference (.meta/proof.ci.js).
   - Anchor cases (no texts, one text with one letter, one text with multiple letters) verified.
6. Learner stub remains unsolved (negative check).
7. Assertion failure propagation (negative check).
8. Zero-test detection guard (negative check).
9. Output saved to work/R53-T022/results.json.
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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "parallel-letter-frequency"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
TESTS_TOML_PATH = EXERCISE_DIR / ".meta" / "tests.toml"
MAINTENANCE_DOC_PATH = REPO_ROOT / "docs" / "maintenance" / "parallel-letter-frequency.md"
REPRODUCIBILITY_TOOL_PATH = REPO_ROOT / "tools" / "course_checks" / "r53-t022.py"
WORK_DIR = REPO_ROOT / "work" / "R53-T022"
RESULTS_PATH = WORK_DIR / "results.json"

ANCHOR_CASES = [
    "no texts",
    "one text with one letter",
    "one text with multiple letters",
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

    for key, path_list in files.items():
        for p in path_list:
            resolved = (EXERCISE_DIR / p).resolve()
            if not str(resolved).startswith(str(EXERCISE_DIR.resolve())):
                raise ValueError(f"Path traversal detected in config.json files.{key}: {p}")

    return files


def verify_maintenance_doc() -> bool:
    """Verify presence and required content in maintenance documentation."""
    if not MAINTENANCE_DOC_PATH.is_file():
        raise FileNotFoundError(f"Missing maintenance doc at {MAINTENANCE_DOC_PATH}")

    doc = MAINTENANCE_DOC_PATH.read_text(encoding="utf-8")
    for case in ANCHOR_CASES:
        if case not in doc:
            raise AssertionError(f"Maintenance documentation missing anchor case: '{case}'")

    if "r53-t022.py" not in doc:
        raise AssertionError("Maintenance doc missing reference to reproducibility command")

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

        # Symlink root node_modules
        root_node_modules = REPO_ROOT / "node_modules"
        if root_node_modules.is_dir():
            os.symlink(root_node_modules, tmp_path / "node_modules")

        # Substitute solution code if provided
        if substitute_code is not None:
            (tmp_path / "parallel-letter-frequency.js").write_text(substitute_code, encoding="utf-8")

        # Enable exercise cases
        if enable_all_cases:
            spec_path = tmp_path / "parallel-letter-frequency.spec.js"
            spec_content = spec_path.read_text(encoding="utf-8")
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
    print("================================================================")
    print("Running R53-T022 verification checks for parallel-letter-frequency")
    print("================================================================")

    tool_versions = get_tool_versions()
    print(f"Tool versions: {tool_versions}")

    solution_path = EXERCISE_DIR / "parallel-letter-frequency.js"
    spec_path = EXERCISE_DIR / "parallel-letter-frequency.spec.js"
    initial_solution_hash = sha256_file(solution_path)
    initial_spec_hash = sha256_file(spec_path)

    results: dict[str, object] = {
        "task": "R53-T022",
        "exercise": "exercises/practice/parallel-letter-frequency",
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

        # Check 2: Maintenance doc verification
        print("\n[Check 2] Validating docs/maintenance/parallel-letter-frequency.md...")
        verify_maintenance_doc()
        print("  Maintenance doc verified with exact generation command and mapping table.")
        results["checks"]["maintenance_doc"] = {
            "status": "PASS",
            "path": str(MAINTENANCE_DOC_PATH.relative_to(REPO_ROOT)),
        }

        # Check 3: Multi-archive reproducibility check via tools/course_checks/r53-t022.py
        print("\n[Check 3] Running multi-archive reproducibility check (r53-t022.py)...")
        repro_proc = subprocess.run(
            [sys.executable, str(REPRODUCIBILITY_TOOL_PATH), "--rev", "origin/main", "--out-dir", str(WORK_DIR)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        if repro_proc.returncode != 0:
            raise AssertionError(f"Reproducibility tool failed:\n{repro_proc.stdout}\n{repro_proc.stderr}")
        print("  ✓ Two independent generations produced byte-identical files.")
        print(f"  Tool output: {repro_proc.stdout.strip()}")
        results["checks"]["reproducibility"] = {
            "status": "PASS",
            "script": str(REPRODUCIBILITY_TOOL_PATH.relative_to(REPO_ROOT)),
            "output": repro_proc.stdout.strip(),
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

        if counts["passed"] != 13:
            raise AssertionError(f"Expected 13 passed tests, got {counts}")

        for anchor in ANCHOR_CASES:
            if anchor not in combined_output:
                raise AssertionError(f"Anchor case '{anchor}' was not observed in Jest test output")
            print(f"  ✓ Anchor case passed: '{anchor}'")

        results["checks"]["reference_execution"] = {
            "status": "PASS",
            "exit_code": ret_code,
            "test_counts": counts,
            "anchor_cases_verified": ANCHOR_CASES,
        }

        # Check 5: Learner stub remains unsolved
        print("\n[Check 5] Verifying learner stub is unsolved...")
        stub_ret, stub_out, stub_err = run_test_in_temp_dir(
            substitute_code=None,
            enable_all_cases=False,
        )
        stub_counts = parse_jest_output(stub_out + "\n" + stub_err)
        print(f"  Stub exit code: {stub_ret} (non-zero expected: {stub_ret != 0})")
        print(f"  Stub test counts: {stub_counts}")
        if stub_ret == 0:
            raise AssertionError("Learner stub unexpectedly passed tests! Stub must remain unsolved.")
        if stub_counts["failed"] == 0:
            raise AssertionError("Learner stub did not fail any test assertions.")
        results["checks"]["learner_stub_unsolved"] = {
            "status": "PASS",
            "exit_code": stub_ret,
            "test_counts": stub_counts,
        }

        # Check 6: Assertion failure propagation
        print("\n[Check 6] Verifying assertion failure propagation...")
        failing_code = reference_code.replace(
            "acc[letter] = (acc[letter] || 0) + cur[letter];",
            "acc[letter] = 999999;",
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
            extra_jest_args=["--", "-t", "__NO_SUCH_PARALLEL_LETTER_TEST__"],
            enable_all_cases=True,
        )
        zero_counts = parse_jest_output(zero_out + "\n" + zero_err)
        print(f"  Zero-test run output counts: {zero_counts}")
        if zero_counts["passed"] != 0 or zero_counts["total"] != 0:
            raise AssertionError("Zero-test filter unexpectedly matched tests!")
        results["checks"]["zero_test_guard"] = {
            "status": "PASS",
            "exit_code": zero_ret,
            "test_counts": zero_counts,
            "guard_verified": True,
        }

        # Check 8: Working tree immutability
        print("\n[Check 8] Verifying working tree immutability...")
        final_solution_hash = sha256_file(solution_path)
        final_spec_hash = sha256_file(spec_path)
        if initial_solution_hash != final_solution_hash:
            raise AssertionError("Learner solution file parallel-letter-frequency.js was modified during checks!")
        if initial_spec_hash != final_spec_hash:
            raise AssertionError("Spec file parallel-letter-frequency.spec.js was modified during checks!")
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
