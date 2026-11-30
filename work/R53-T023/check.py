#!/usr/bin/env python3
"""Verification check script for R53-T023: hello-world mutant regression.

This script validates:
1. Resolution of solution/test/example paths from .meta/config.json.
2. Parsing and validation of .meta/tests.toml.
3. Maintenance documentation presence in docs/maintenance/hello-world.md.
4. Hints documentation presence in exercises/practice/hello-world/.docs/hints.md.
5. Isolated temporary directory test runs:
   - Passing reference implementation (.meta/proof.ci.js) with all cases.
   - Mutant rejection: deliberate mutant ('Hello World!') fails 'Say Hi!'.
   - Proof that learner stub remains unsolved ('Goodbye, Mars!').
   - Zero-test detection and failure guard.
6. Verification that working tree files (learner stub, spec, proof) are unchanged.
7. Recording of tool versions, inputs, expected vs actual outputs into results.json.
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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "hello-world"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
TESTS_TOML_PATH = EXERCISE_DIR / ".meta" / "tests.toml"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
MAINTENANCE_DOC_PATH = REPO_ROOT / "docs" / "maintenance" / "hello-world.md"
WORK_DIR = REPO_ROOT / "work" / "R53-T023"
RESULTS_PATH = WORK_DIR / "results.json"

NAMED_CASES = ["Say Hi!"]
CANONICAL_UUID = "af9ffe10-dc13-42d8-a742-e7bdafac449d"
DELIBERATE_MUTANT_CODE = "export const hello = () => 'Hello World!';\n"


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


def verify_tests_toml() -> dict[str, object]:
    """Verify tests.toml parsing and canonical test case presence."""
    if not TESTS_TOML_PATH.is_file():
        raise FileNotFoundError(f"tests.toml not found at {TESTS_TOML_PATH}")

    content = TESTS_TOML_PATH.read_text(encoding="utf-8")
    data = tomllib.loads(content)

    if CANONICAL_UUID not in data:
        raise AssertionError(f"Expected canonical UUID {CANONICAL_UUID} in tests.toml")

    entry = data[CANONICAL_UUID]
    desc = entry.get("description")
    if desc != "Say Hi!":
        raise AssertionError(f"Expected description 'Say Hi!', got '{desc}'")

    return {
        "uuid": CANONICAL_UUID,
        "description": desc,
        "include": entry.get("include", True),
    }


def verify_maintenance_doc() -> bool:
    """Verify presence and contents of docs/maintenance/hello-world.md."""
    if not MAINTENANCE_DOC_PATH.is_file():
        raise FileNotFoundError(f"Missing maintenance doc at {MAINTENANCE_DOC_PATH}")

    doc = MAINTENANCE_DOC_PATH.read_text(encoding="utf-8")
    for phrase in [CANONICAL_UUID, "Say Hi!", "Hello World!", "proof.ci.js"]:
        if phrase not in doc:
            raise AssertionError(f"Maintenance documentation missing reference to: '{phrase}'")
    return True


def verify_hints_doc() -> bool:
    """Verify presence and contents of exercises/practice/hello-world/.docs/hints.md."""
    if not HINTS_PATH.is_file():
        raise FileNotFoundError(f"Missing hints doc at {HINTS_PATH}")

    doc = HINTS_PATH.read_text(encoding="utf-8")
    for phrase in ["punctuation", "comma", "diagnostic", "typeof hello()"]:
        if phrase.lower() not in doc.lower():
            raise AssertionError(f"Hints documentation missing guidance on: '{phrase}'")
    # Verify that the full solution code is not leaked in hints
    if "return 'Hello, World!'" in doc or 'return "Hello, World!"' in doc:
        raise AssertionError("Hints file must not disclose the full solution code.")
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
            (tmp_path / "hello-world.js").write_text(substitute_code, encoding="utf-8")

        # Enable exercise cases
        if enable_all_cases:
            spec_path = tmp_path / "hello-world.spec.js"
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
    print("==================================================")
    print("Running R53-T023 verification checks for hello-world")
    print("==================================================")

    tool_versions = get_tool_versions()
    print(f"Tool versions: {tool_versions}")

    solution_path = EXERCISE_DIR / "hello-world.js"
    spec_path = EXERCISE_DIR / "hello-world.spec.js"
    proof_path = EXERCISE_DIR / ".meta" / "proof.ci.js"

    initial_solution_hash = sha256_file(solution_path)
    initial_spec_hash = sha256_file(spec_path)
    initial_proof_hash = sha256_file(proof_path)

    results: dict[str, object] = {
        "task": "R53-T023",
        "exercise": "exercises/practice/hello-world",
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
        print("\n[Check 2] Validating .meta/tests.toml...")
        toml_summary = verify_tests_toml()
        print(f"  Canonical UUID: {toml_summary['uuid']}")
        print(f"  Description: {toml_summary['description']}")
        results["checks"]["tests_toml"] = {
            "status": "PASS",
            "summary": toml_summary,
        }

        # Check 3: Validate maintenance documentation
        print("\n[Check 3] Validating docs/maintenance/hello-world.md...")
        verify_maintenance_doc()
        print("  Maintenance doc verified with mutant and rejecting test details.")
        results["checks"]["maintenance_doc"] = {
            "status": "PASS",
            "path": str(MAINTENANCE_DOC_PATH.relative_to(REPO_ROOT)),
        }

        # Check 4: Validate hints documentation
        print("\n[Check 4] Validating exercises/practice/hello-world/.docs/hints.md...")
        verify_hints_doc()
        print("  Hints doc verified with diagnostic guidance without leaking full solution.")
        results["checks"]["hints_doc"] = {
            "status": "PASS",
            "path": str(HINTS_PATH.relative_to(REPO_ROOT)),
        }

        # Check 5: Reference test execution
        print("\n[Check 5] Executing reference implementation (.meta/proof.ci.js)...")
        reference_code = proof_path.read_text(encoding="utf-8")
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

        if counts["passed"] < 1 or counts["failed"] != 0:
            raise AssertionError(f"Expected 1 passed test, got {counts}")

        for named in NAMED_CASES:
            if named not in combined_output:
                raise AssertionError(f"Named case '{named}' was not observed in Jest test output")
            print(f"  ✓ Named case passed: '{named}'")

        results["checks"]["reference_execution"] = {
            "status": "PASS",
            "exit_code": ret_code,
            "test_counts": counts,
            "named_cases_verified": NAMED_CASES,
            "input": "hello()",
            "expected": "Hello, World!",
            "actual": "Hello, World!",
        }

        # Check 6: Deliberate mutant rejection
        print("\n[Check 6] Executing deliberate mutant ('Hello World!')...")
        mutant_ret, mutant_out, mutant_err = run_test_in_temp_dir(
            substitute_code=DELIBERATE_MUTANT_CODE,
            enable_all_cases=True,
        )
        mutant_combined = mutant_out + "\n" + mutant_err
        mutant_counts = parse_jest_output(mutant_combined)
        print(f"  Mutant exit code: {mutant_ret} (non-zero expected: {mutant_ret != 0})")
        print(f"  Mutant test counts: {mutant_counts}")

        if mutant_ret == 0:
            raise AssertionError("Deliberate mutant unexpectedly passed tests! Suite must reject the mutant.")
        if mutant_counts["failed"] == 0:
            raise AssertionError("Mutant execution did not record any failed tests.")
        if "Say Hi!" not in mutant_combined:
            raise AssertionError("Rejecting test 'Say Hi!' not found in mutant test failure output.")
        print("  ✓ Mutant was correctly rejected by 'Say Hi!' assertion.")

        results["checks"]["mutant_rejection"] = {
            "status": "PASS",
            "exit_code": mutant_ret,
            "test_counts": mutant_counts,
            "rejecting_test_uuid": CANONICAL_UUID,
            "rejecting_test_name": "Say Hi!",
            "input": "hello()",
            "expected": "Hello, World!",
            "actual": "Hello World!",
            "mutant_code": DELIBERATE_MUTANT_CODE.strip(),
        }

        # Check 7: Learner stub remains unsolved
        print("\n[Check 7] Verifying learner stub remains unsolved...")
        stub_ret, stub_out, stub_err = run_test_in_temp_dir(
            substitute_code=None,
            enable_all_cases=True,
        )
        stub_counts = parse_jest_output(stub_out + "\n" + stub_err)
        print(f"  Learner stub exit code: {stub_ret} (non-zero expected: {stub_ret != 0})")
        print(f"  Learner stub test counts: {stub_counts}")

        if stub_ret == 0:
            raise AssertionError("Learner stub unexpectedly passed tests! Stub must remain unsolved.")
        if stub_counts["failed"] == 0:
            raise AssertionError("Learner stub did not fail any assertions.")

        results["checks"]["learner_stub_unsolved"] = {
            "status": "PASS",
            "exit_code": stub_ret,
            "test_counts": stub_counts,
        }

        # Check 8: Zero-test run guard
        print("\n[Check 8] Verifying zero-test run guard...")
        zero_ret, zero_out, zero_err = run_test_in_temp_dir(
            substitute_code=reference_code,
            extra_jest_args=["--", "-t", "__NO_SUCH_HELLO_WORLD_TEST__"],
            enable_all_cases=True,
        )
        zero_counts = parse_jest_output(zero_out + "\n" + zero_err)
        print(f"  Zero-test run counts: {zero_counts}")
        if zero_counts["passed"] != 0 or zero_counts["total"] != 0:
            raise AssertionError("Zero-test filter unexpectedly matched tests!")

        results["checks"]["zero_test_guard"] = {
            "status": "PASS",
            "exit_code": zero_ret,
            "test_counts": zero_counts,
            "guard_verified": True,
        }

        # Check 9: Working tree immutability
        print("\n[Check 9] Verifying working tree immutability...")
        final_solution_hash = sha256_file(solution_path)
        final_spec_hash = sha256_file(spec_path)
        final_proof_hash = sha256_file(proof_path)

        if initial_solution_hash != final_solution_hash:
            raise AssertionError("Learner solution hello-world.js was modified during checks!")
        if initial_spec_hash != final_spec_hash:
            raise AssertionError("Spec file hello-world.spec.js was modified during checks!")
        if initial_proof_hash != final_proof_hash:
            raise AssertionError("Reference proof.ci.js was modified during checks!")

        print("  Learner and spec files untouched; SHA-256 hashes match.")
        results["checks"]["working_tree_integrity"] = {
            "status": "PASS",
            "solution_sha256": final_solution_hash,
            "spec_sha256": final_spec_hash,
            "proof_sha256": final_proof_hash,
        }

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
