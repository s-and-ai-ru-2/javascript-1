#!/usr/bin/env python3
"""Reusable focused regeneration check for R53-T042 (exercises/practice/meetup)."""

from __future__ import annotations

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

ANCHORED_CASES = [
    {
        "uuid": "d7f8eadd-d4fc-46ee-8a20-e97bd3fd01c8",
        "description": "monteenth of May 2013",
        "args": [2013, 5, "teenth", "Monday"],
        "expected_date_args": [2013, 4, 13],
        "expected_iso": "2013-05-13",
    },
    {
        "uuid": "f78373d1-cd53-4a7f-9d37-e15bf8a456b4",
        "description": "monteenth of August 2013",
        "args": [2013, 8, "teenth", "Monday"],
        "expected_date_args": [2013, 7, 19],
        "expected_iso": "2013-08-19",
    },
    {
        "uuid": "8c78bea7-a116-425b-9c6b-c9898266d92a",
        "description": "monteenth of September 2013",
        "args": [2013, 9, "teenth", "Monday"],
        "expected_date_args": [2013, 8, 16],
        "expected_iso": "2013-09-16",
    },
]

TIMESTAMP_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?\b"
)


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_generated_timestamps(text: str) -> str:
    """Normalize only generated timestamp comments/headers while leaving test code intact."""
    lines: list[str] = []
    for line in text.splitlines():
        if re.search(r"generated|timestamp|synced", line, re.IGNORECASE):
            lines.append(TIMESTAMP_RE.sub("<GENERATED_TIMESTAMP>", line))
        else:
            lines.append(line)
    return "\n".join(lines)


def parse_tests_toml(toml_path: pathlib.Path) -> list[dict[str, Any]]:
    """Parse canonical UUID sections and descriptions from .meta/tests.toml."""
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in toml_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            if current is not None:
                entries.append(current)
            current = {"uuid": line[1:-1].strip(), "include": True}
            continue
        if current is not None and "=" in line:
            key, val = [part.strip() for part in line.split("=", 1)]
            if key == "description" and val.startswith('"') and val.endswith('"'):
                current["description"] = json.loads(val)
            elif key == "include":
                current["include"] = val != "false"
    if current is not None:
        entries.append(current)
    return entries


def extract_spec_test_names(spec_text: str) -> list[str]:
    return re.findall(r"^\s*(?:x?(?:test|it))\(\s*['\"]([^'\"]+)['\"]", spec_text, re.M)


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


def _copy_repo_for_generation(repo_root: pathlib.Path, dst_root: pathlib.Path) -> pathlib.Path:
    for rel_file in ("config.json", "package.json", "babel.config.js", "eslint.config.mjs", "jest.config.js"):
        src = repo_root / rel_file
        if src.is_file():
            shutil.copy2(src, dst_root / rel_file)
    shutil.copytree(repo_root / "scripts", dst_root / "scripts", symlinks=True)
    src_exercise = repo_root / "exercises" / "practice" / "meetup"
    dst_exercise = dst_root / "exercises" / "practice" / "meetup"
    shutil.copytree(src_exercise, dst_exercise, symlinks=True)
    if (repo_root / "node_modules").exists():
        (dst_root / "node_modules").symlink_to(repo_root / "node_modules")
    if (repo_root / "bin").is_dir():
        shutil.copytree(repo_root / "bin", dst_root / "bin", symlinks=True)
    return dst_exercise


def regenerate_in_temp_copy(repo_root: pathlib.Path, tmp_root: pathlib.Path) -> dict[str, Any]:
    """Run track preparation (and offline configlet sync when cached) in a fresh temp copy."""
    _copy_repo_for_generation(repo_root, tmp_root)

    configlet_bin = tmp_root / "bin" / "configlet"
    configlet_ran = False
    if configlet_bin.is_file():
        sync_proc = subprocess.run(
            [str(configlet_bin), "-t", str(tmp_root), "sync", "-e", "meetup", "--offline"],
            cwd=tmp_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if sync_proc.returncode == 0:
            configlet_ran = True

    prepare_proc = subprocess.run(
        ["node", "-e", "import { prepare } from './scripts/helpers.mjs'; prepare('practice/meetup');"],
        cwd=tmp_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if prepare_proc.returncode != 0:
        raise AssertionError(
            f"Track prepare('practice/meetup') failed ({prepare_proc.returncode}): {prepare_proc.stderr}"
        )

    maintained_spec = (tmp_root / "exercises" / "practice" / "meetup" / "meetup.spec.js").read_text(
        encoding="utf-8"
    )
    generated_spec = (tmp_root / "tmp_exercises" / "practice" / "meetup" / "meetup.spec.js").read_text(
        encoding="utf-8"
    )
    tests_toml = (tmp_root / "exercises" / "practice" / "meetup" / ".meta" / "tests.toml").read_text(
        encoding="utf-8"
    )
    return {
        "configlet_sync_offline": configlet_ran,
        "maintained_spec": maintained_spec,
        "generated_spec": generated_spec,
        "tests_toml": tests_toml,
    }


def run_meetup_regeneration_check(repo_root: pathlib.Path) -> dict[str, Any]:
    exercise_dir = repo_root / "exercises" / "practice" / "meetup"
    resolved_files = resolve_exercise_paths(repo_root, exercise_dir)
    solution_paths = [exercise_dir / rel for rel in resolved_files["solution"]]
    original_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}

    # 1. Verify canonical tests.toml entries match meetup.spec.js without silent drops
    toml_entries = parse_tests_toml(exercise_dir / ".meta" / "tests.toml")
    included_entries = [e for e in toml_entries if e.get("include", True)]
    maintained_spec_text = (exercise_dir / "meetup.spec.js").read_text(encoding="utf-8")
    spec_names = extract_spec_test_names(maintained_spec_text)

    missing_from_spec = [
        e["description"] for e in included_entries if e["description"] not in set(spec_names)
    ]
    if missing_from_spec:
        raise AssertionError(f"Canonical cases dropped from meetup.spec.js: {missing_from_spec}")

    # 2. Regenerate in two independent temporary copies and verify equality after timestamp normalization
    with tempfile.TemporaryDirectory(prefix="r53-t042-gen-a-") as tmp_a, tempfile.TemporaryDirectory(
        prefix="r53-t042-gen-b-"
    ) as tmp_b:
        gen_a = regenerate_in_temp_copy(repo_root, pathlib.Path(tmp_a))
        gen_b = regenerate_in_temp_copy(repo_root, pathlib.Path(tmp_b))

    for artifact in ("maintained_spec", "generated_spec", "tests_toml"):
        norm_a = normalize_generated_timestamps(gen_a[artifact])
        norm_b = normalize_generated_timestamps(gen_b[artifact])
        if norm_a != norm_b:
            raise AssertionError(f"Two regenerations diverged for {artifact}")

    generated_names = extract_spec_test_names(gen_a["generated_spec"])
    if len(generated_names) != len(included_entries) or set(generated_names) != {
        e["description"] for e in included_entries
    }:
        raise AssertionError("Generated spec test count/names do not match tests.toml")

    # 3. Verify learner stub is unsolved in an isolated temp copy
    with tempfile.TemporaryDirectory(prefix="r53-t042-stub-") as stub_tmp:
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

    # 4. Run full enabled Jest suite against .meta/proof.ci.js in an isolated temp copy
    with tempfile.TemporaryDirectory(prefix="r53-t042-run-") as run_tmp:
        run_tmp_path = pathlib.Path(run_tmp)
        temp_ex_dir = run_tmp_path / exercise_dir.name
        shutil.copytree(exercise_dir, temp_ex_dir, symlinks=True)
        if (repo_root / "node_modules").exists() and not (temp_ex_dir / "node_modules").exists():
            (temp_ex_dir / "node_modules").symlink_to(repo_root / "node_modules")

        for sol_rel, ex_rel in zip(resolved_files["solution"], resolved_files["example"]):
            ref_code = (temp_ex_dir / ex_rel).read_text(encoding="utf-8").replace("from '../", "from './")
            (temp_ex_dir / sol_rel).write_text(ref_code, encoding="utf-8")

        for test_rel in resolved_files["test"]:
            test_path = temp_ex_dir / test_rel
            test_path.write_text(enable_all_tests(test_path.read_text(encoding="utf-8")), encoding="utf-8")

        jest_json_path = run_tmp_path / "jest-results.json"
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

        if proc.returncode != 0:
            raise AssertionError(f"Jest command failed with exit code {proc.returncode}: {proc.stderr}")
        if not jest_json_path.is_file():
            raise AssertionError("Jest JSON report was not produced")

        report = json.loads(jest_json_path.read_text(encoding="utf-8"))
        counts = {
            "total": int(report["numTotalTests"]),
            "passed": int(report["numPassedTests"]),
            "failed": int(report["numFailedTests"]),
            "pending": int(report.get("numPendingTests", 0)),
            "success": bool(report.get("success", False)),
        }
        if counts["total"] <= 0 or counts["failed"] != 0 or counts["pending"] != 0 or not counts["success"]:
            raise AssertionError(f"Unexpected Jest test counts: {counts}")

        statuses = {
            a["title"]: a["status"]
            for s in report.get("testResults", [])
            for a in s.get("assertionResults", [])
        }

        node_script = (
            "import { meetup } from './meetup.js';\n"
            "const fmt = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;\n"
            "const cases = [\n"
            + ",\n".join(
                f"  {{ desc: {json.dumps(c['description'])}, out: fmt(meetup({c['args'][0]}, {c['args'][1]}, {json.dumps(c['args'][2])}, {json.dumps(c['args'][3])})) }}"
                for c in ANCHORED_CASES
            )
            + "\n];\nconsole.log(JSON.stringify(cases));\n"
        )
        node_proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            cwd=temp_ex_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if node_proc.returncode != 0:
            raise AssertionError(f"Node evaluation failed: {node_proc.stderr}")
        node_outputs = {item["desc"]: item["out"] for item in json.loads(node_proc.stdout.strip())}

        expected_vs_actual = []
        for case in ANCHORED_CASES:
            jest_status = statuses.get(case["description"], "missing")
            actual_iso = node_outputs.get(case["description"])
            if jest_status != "passed" or actual_iso != case["expected_iso"]:
                raise AssertionError(
                    f"Anchored case failed ({case['description']}): jest={jest_status}, actual={actual_iso}, expected={case['expected_iso']}"
                )
            expected_vs_actual.append(
                {
                    "uuid": case["uuid"],
                    "description": case["description"],
                    "args": case["args"],
                    "expected_iso": case["expected_iso"],
                    "actual": {"jest_status": jest_status, "node_iso": actual_iso},
                }
            )

        sanitized_cmd = [sanitize_tmp(part, run_tmp_path) for part in cmd]

    final_hashes = {str(p.relative_to(repo_root)): sha256_file(p) for p in solution_paths}
    if final_hashes != original_hashes:
        raise AssertionError("Original learner solution files were modified")

    return {
        "canonical_case_count": len(included_entries),
        "spec_case_count": len(spec_names),
        "configlet_sync_offline_ran": gen_a["configlet_sync_offline"] and gen_b["configlet_sync_offline"],
        "two_generations_identical_after_timestamp_norm": True,
        "learner_stub_unsolved": True,
        "original_learner_solution_unchanged": True,
        "learner_solution_sha256": final_hashes,
        "resolved_files": resolved_files,
        "test_command": sanitized_cmd,
        "executed_test_counts": counts,
        "expected_vs_actual": expected_vs_actual,
        "python": platform.python_version(),
    }


def main() -> int:
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    summary = run_meetup_regeneration_check(repo_root)
    print("SUCCESS: R53-T042 meetup regeneration and test check passed.")
    print(f"Executed test counts: {json.dumps(summary['executed_test_counts'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
