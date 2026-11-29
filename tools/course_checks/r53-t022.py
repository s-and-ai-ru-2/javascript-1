#!/usr/bin/env python3
"""Reusable focused regeneration check for R53-T022: parallel-letter-frequency.

Verifies that the test preparation route in scripts/helpers.mjs produces
byte-identical, reproducible test suites across independent git archive copies.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ENABLE_RULES = [
    (re.compile(r"\bx(test|it)\("), "test("),
    (re.compile(r"\bxdescribe\("), "describe("),
]

ANCHOR_CASES = [
    "no texts",
    "one text with one letter",
    "one text with multiple letters",
]


def enable_all(src: str) -> str:
    """Mirror scripts/helpers.mjs prepare() test enabling logic."""
    lines = []
    for line in src.splitlines(keepends=True):
        for rx, rep in ENABLE_RULES:
            line = rx.sub(rep, line, count=1)
        lines.append(line)
    return "".join(lines)


def normalize_generated(data: bytes) -> bytes:
    """Normalisation step for generated exercise files.

    Neither tmp_exercises/practice/parallel-letter-frequency/parallel-letter-frequency.spec.js
    nor parallel-letter-frequency.js embeds timestamps, randomized seeds, or environment-specific
    tokens. Therefore, the normalisation step is the identity function.
    """
    return data


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_git_archive(repo: Path, rev: str, dst: Path) -> None:
    res = subprocess.run(
        ["git", "archive", "--format=tar", rev],
        cwd=repo,
        capture_output=True,
        timeout=300,
    )
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git archive failed for rev {rev!r}: {err}")
    with tarfile.open(fileobj=io.BytesIO(res.stdout), mode="r|*") as tf:
        if hasattr(tarfile, "data_filter"):
            tf.extractall(dst, filter="data")
        else:
            tf.extractall(dst)


def resolve_exercise_files(repo_copy: Path, exercise: str) -> tuple[list[str], list[str]]:
    ex_config = repo_copy / "exercises" / exercise / ".meta" / "config.json"
    files_cfg = None
    if ex_config.is_file():
        data = json.loads(ex_config.read_text(encoding="utf-8"))
        if data.get("files") and len(data["files"].get("test", [])) > 0:
            files_cfg = data["files"]
    if files_cfg is None:
        root_cfg = json.loads((repo_copy / "config.json").read_text(encoding="utf-8"))
        files_cfg = root_cfg["files"]

    slug = Path(exercise).name
    resolved: dict[str, list[str]] = {}
    for key, entries in files_cfg.items():
        resolved[key] = [e.replace("%{kebab_slug}", slug) for e in entries]
    return resolved["test"], resolved["solution"]


def run_prepare_in_copy(
    repo: Path,
    rev: str,
    exercise: str,
    label: str,
) -> tuple[dict[str, bytes], str]:
    with tempfile.TemporaryDirectory(prefix=f"r53-t022-{label}-") as td:
        copy_dir = Path(td) / "repo"
        copy_dir.mkdir(parents=True, exist_ok=True)
        extract_git_archive(repo, rev, copy_dir)

        # Symlink node_modules from main repo root
        root_node_modules = repo / "node_modules"
        if root_node_modules.is_dir():
            os.symlink(root_node_modules, copy_dir / "node_modules")

        driver_path = copy_dir / "driver.mjs"
        driver_path.write_text(
            "import { prepareAndRun } from './scripts/helpers.mjs';\n"
            "prepareAndRun('node -e \"0\"', 'Preparing assignment...', 'Prepare failed');\n",
            encoding="utf-8",
        )

        prep_env = {
            **os.environ,
            "CI": "true",
            "COREPACK_ENABLE_DOWNLOAD_PROMPT": "0",
            "FORCE_COLOR": "0",
            "PREPARE": "true",
            "CLEANUP": "false",
            "ASSIGNMENT": exercise,
        }

        prep_res = subprocess.run(
            ["node", "driver.mjs"],
            cwd=copy_dir,
            env=prep_env,
            timeout=300,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if prep_res.returncode != 0:
            raise RuntimeError(
                f"[{label}] driver.mjs failed (rc={prep_res.returncode}):\n"
                + prep_res.stdout
                + prep_res.stderr
            )

        test_rels, sol_rels = resolve_exercise_files(copy_dir, exercise)
        source_test_path = copy_dir / "exercises" / exercise / test_rels[0]
        source_test = source_test_path.read_text(encoding="utf-8")

        outputs: dict[str, bytes] = {}
        # tmp_exercises structure: tmp_exercises/<exercise>/<filename>
        for rel in test_rels + sol_rels:
            filename = Path(rel).name
            gen_path = copy_dir / "tmp_exercises" / exercise / filename
            if not gen_path.is_file():
                # Check direct path as fallback
                gen_path_alt = copy_dir / "tmp_exercises" / rel
                if gen_path_alt.is_file():
                    gen_path = gen_path_alt
                else:
                    raise RuntimeError(f"[{label}] Expected generated file missing: {gen_path}")
            outputs[rel] = gen_path.read_bytes()

        return outputs, source_test


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify reproducibility of scripts/helpers.mjs prepare() across two clean git archives."
    )
    parser.add_argument(
        "--exercise",
        default="practice/parallel-letter-frequency",
        help="Assignment path relative to exercises/, e.g. practice/parallel-letter-frequency",
    )
    parser.add_argument(
        "--rev",
        default="HEAD",
        help="Git revision to archive into two isolated copies (default: HEAD)",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Optional directory to write generated files and reproducibility.json",
    )
    return parser.parse_args(argv)


def run_check(
    exercise: str = "practice/parallel-letter-frequency",
    rev: str = "HEAD",
    out_dir: Path | None = None,
) -> dict:
    repo = Path(__file__).resolve().parents[2]
    rev_check = subprocess.run(
        ["git", "rev-parse", "--verify", rev],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    if rev_check.returncode != 0:
        raise RuntimeError(f"Git revision {rev!r} not found: {rev_check.stderr.strip()}")
    rev_sha = rev_check.stdout.strip()

    outputs_1, src_test_1 = run_prepare_in_copy(repo, rev, exercise, "copy1")
    outputs_2, src_test_2 = run_prepare_in_copy(repo, rev, exercise, "copy2")

    if src_test_1 != src_test_2:
        raise AssertionError("Source test file differed between git archives!")

    expected_enabled = enable_all(src_test_1).encode("utf-8")

    files_report: dict[str, dict] = {}
    all_ok = True

    for rel in sorted(set(outputs_1.keys()) | set(outputs_2.keys())):
        b1 = normalize_generated(outputs_1[rel])
        b2 = normalize_generated(outputs_2[rel])
        h1 = sha256_bytes(b1)
        h2 = sha256_bytes(b2)
        match = b1 == b2
        diff_lines: list[str] = []
        if not match:
            all_ok = False
            diff_lines = list(
                difflib.unified_diff(
                    b1.decode("utf-8", errors="replace").splitlines(keepends=True),
                    b2.decode("utf-8", errors="replace").splitlines(keepends=True),
                    fromfile=f"copy1/tmp_exercises/{rel}",
                    tofile=f"copy2/tmp_exercises/{rel}",
                )
            )

        entry: dict = {
            "copy1_sha256": h1,
            "copy2_sha256": h2,
            "identical": match,
            "byte_length": len(b1),
            "diff": "".join(diff_lines),
        }

        if rel.endswith(".spec.js"):
            eq_enable_all = (b1 == expected_enabled) and (b2 == expected_enabled)
            entry["equals_enable_all"] = eq_enable_all
            if not eq_enable_all:
                all_ok = False
                enable_diff = list(
                    difflib.unified_diff(
                        expected_enabled.decode("utf-8", errors="replace").splitlines(keepends=True),
                        b1.decode("utf-8", errors="replace").splitlines(keepends=True),
                        fromfile="enable_all(source)",
                        tofile=f"copy1/tmp_exercises/{rel}",
                    )
                )
                entry["enable_all_diff"] = "".join(enable_diff)

        files_report[rel] = entry

    # Verify anchor cases are present in generated test
    gen_text = outputs_1["parallel-letter-frequency.spec.js"].decode("utf-8", errors="replace")
    anchor_verified = {}
    for case in ANCHOR_CASES:
        present = f"'{case}'" in gen_text or f'"{case}"' in gen_text
        anchor_verified[case] = present
        if not present:
            all_ok = False

    summary = {
        "exercise": exercise,
        "rev": rev,
        "rev_sha": rev_sha,
        "normalization": "identity (no timestamps or run-specific tokens exist in prepare() outputs)",
        "reproducible": all_ok,
        "files": files_report,
        "anchor_cases_verified": anchor_verified,
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "reproducibility.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        for rel, data in outputs_1.items():
            fname = Path(rel).name
            (out_dir / f"generated-copy1-{fname}.txt").write_bytes(data)
        for rel, data in outputs_2.items():
            fname = Path(rel).name
            (out_dir / f"generated-copy2-{fname}.txt").write_bytes(data)

    return summary


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    out_dir = Path(args.out_dir) if args.out_dir else None
    try:
        summary = run_check(exercise=args.exercise, rev=args.rev, out_dir=out_dir)
        print("Reproducibility check SUCCESS:")
        for rel, rep in summary["files"].items():
            print(f"  {rel}: identical={rep['identical']}, sha256={rep['copy1_sha256']}")
        print(f"Anchor cases: {summary['anchor_cases_verified']}")
        return 0 if summary["reproducible"] else 1
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
