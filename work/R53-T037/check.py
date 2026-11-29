#!/usr/bin/env python3
"""Verification script for R53-T037 (exercises/practice/micro-blog)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "micro-blog"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
GUIDANCE_PATH = EXERCISE_DIR / ".docs" / "instructions.append.md"
OUT_DIR = Path(__file__).resolve().parent
REPORT_PATH = OUT_DIR / "results.json"

NAMED_CASES = [
    {"name": "English language short", "input": "Hi", "expected": "Hi"},
    {"name": "English language long", "input": "Hello there", "expected": "Hello"},
    {"name": "German language short (broth)", "input": "brühe", "expected": "brühe"},
]


def get_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return res.stdout.strip() or res.stderr.strip()
    except Exception as exc:
        return f"unavailable ({exc})"


def load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def enable_all_tests(test_file: Path) -> None:
    content = test_file.read_text(encoding="utf-8")
    updated = re.sub(r"\bxtest\s*\(", "test(", content)
    updated = re.sub(r"\btest\.skip\s*\(", "test(", updated)
    updated = re.sub(r"\bxit\s*\(", "it(", updated)
    updated = re.sub(r"\bit\.skip\s*\(", "it(", updated)
    test_file.write_text(updated, encoding="utf-8")


def run_micro_examples() -> tuple[list[dict], list[str]]:
    examples = [
        {
            "name": "Intl.Segmenter grapheme segmentation",
            "input": "Fly 🛫",
            "code": (
                "const sample = 'Fly 🛫';"
                "const segments = Array.from(new Intl.Segmenter().segment(sample), ({ segment }) => segment);"
                "console.log(JSON.stringify({ segments, length: segments.length }));"
            ),
            "expected": {"segments": ["F", "l", "y", " ", "🛫"], "length": 5},
        },
        {
            "name": "UTF-16 slice pitfall (splits surrogate pair)",
            "input": "Fly 🛫",
            "code": (
                "const sample = 'Fly 🛫';"
                "const broken = sample.slice(0, 5);"
                "console.log(JSON.stringify({"
                "  utf16Length: sample.length,"
                "  brokenLength: broken.length,"
                "  lastCodeUnitHex: broken.charCodeAt(4).toString(16).toUpperCase(),"
                "  equalsOriginal: broken === sample"
                "}));"
            ),
            "expected": {
                "utf16Length": 6,
                "brokenLength": 5,
                "lastCodeUnitHex": "D83D",
                "equalsOriginal": False,
            },
        },
    ]

    results = []
    failures = []
    for ex in examples:
        proc = subprocess.run(["node", "-e", ex["code"]], capture_output=True, text=True)
        actual = None
        passed = False
        if proc.returncode == 0:
            try:
                actual = json.loads(proc.stdout.strip())
                passed = actual == ex["expected"]
            except json.JSONDecodeError as exc:
                actual = f"invalid json: {exc} ({proc.stdout.strip()})"
        else:
            actual = f"exit {proc.returncode}: {proc.stderr.strip()}"

        if not passed:
            failures.append(ex["name"])

        results.append(
            {
                "name": ex["name"],
                "input": ex["input"],
                "expected": ex["expected"],
                "actual": actual,
                "passed": passed,
            }
        )

    return results, failures


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"ERROR: Missing config file at {CONFIG_PATH}", file=sys.stderr)
        return 1

    config = load_config(CONFIG_PATH)
    files = config.get("files", {})
    solution_rel = files["solution"][0]
    test_rel = files["test"][0]
    example_rel = files["example"][0]

    tool_versions = {
        "python": sys.version.split()[0],
        "node": get_version(["node", "--version"]),
        "npm": get_version(["npm", "--version"]),
    }

    guidance_text = GUIDANCE_PATH.read_text(encoding="utf-8") if GUIDANCE_PATH.exists() else ""
    guidance_mentions_segmenter = "Intl.Segmenter" in guidance_text

    micro_results, micro_failures = run_micro_examples()

    with tempfile.TemporaryDirectory(prefix="r53_t037_micro_blog_") as tmp_dir:
        tmp_exercise = Path(tmp_dir) / "micro-blog"
        shutil.copytree(EXERCISE_DIR, tmp_exercise, symlinks=True)

        root_node_modules = REPO_ROOT / "node_modules"
        tmp_node_modules = tmp_exercise / "node_modules"
        if root_node_modules.exists() and not tmp_node_modules.exists():
            os.symlink(root_node_modules, tmp_node_modules)

        shutil.copy2(tmp_exercise / example_rel, tmp_exercise / solution_rel)
        enable_all_tests(tmp_exercise / test_rel)

        jest_json_path = Path(tmp_dir) / "jest-output.json"
        cmd = [
            "npm",
            "test",
            "--",
            "--watchAll=false",
            "--json",
            f"--outputFile={jest_json_path}",
        ]
        env = os.environ.copy()
        env["CI"] = "true"

        proc = subprocess.run(cmd, cwd=tmp_exercise, env=env, capture_output=True, text=True)

        jest_data = {}
        if jest_json_path.exists():
            jest_data = json.loads(jest_json_path.read_text(encoding="utf-8"))

        num_total = jest_data.get("numTotalTests", 0)
        num_passed = jest_data.get("numPassedTests", 0)
        num_failed = jest_data.get("numFailedTests", 0)

        assertion_map = {}
        for suite in jest_data.get("testResults", []):
            for assertion in suite.get("assertionResults", []):
                assertion_map[assertion.get("title", "").lower()] = assertion.get("status", "unknown")

        named_case_results = []
        missing_or_failed_named = []
        for case in NAMED_CASES:
            matched_status = None
            for title, status in assertion_map.items():
                if case["name"].lower() in title:
                    matched_status = status
                    break
            named_case_results.append(
                {
                    "case": case["name"],
                    "input": case["input"],
                    "expected": case["expected"],
                    "actual_status": matched_status or "not_found",
                }
            )
            if matched_status != "passed":
                missing_or_failed_named.append(case["name"])

        report = {
            "task": "R53-T037",
            "exercise": "exercises/practice/micro-blog",
            "resolved_paths": {
                "solution": solution_rel,
                "test": test_rel,
                "example": example_rel,
            },
            "tool_versions": tool_versions,
            "command": " ".join(cmd),
            "return_code": proc.returncode,
            "test_counts": {"total": num_total, "passed": num_passed, "failed": num_failed},
            "named_cases": named_case_results,
            "guidance_mentions_intl_segmenter": guidance_mentions_segmenter,
            "micro_examples": micro_results,
        }

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        print(f"Executed tests: {num_total} (passed: {num_passed}, failed: {num_failed})")
        print(f"Micro-examples passed: {len(micro_results) - len(micro_failures)}/{len(micro_results)}")
        print(f"Report saved to: {REPORT_PATH.relative_to(REPO_ROOT)}")

        if proc.returncode != 0:
            print("FAIL: Test runner exited with non-zero status.", file=sys.stderr)
            print(proc.stdout, file=sys.stderr)
            print(proc.stderr, file=sys.stderr)
            return proc.returncode

        if num_total == 0:
            print("FAIL: Zero tests were executed.", file=sys.stderr)
            return 1

        if num_failed > 0 or missing_or_failed_named:
            print(f"FAIL: Failed tests={num_failed}, missing/failed named cases={missing_or_failed_named}", file=sys.stderr)
            return 1

        if not guidance_mentions_segmenter or micro_failures:
            print(f"FAIL: guidance_mentions_segmenter={guidance_mentions_segmenter}, failed micro_examples={micro_failures}", file=sys.stderr)
            return 1

        print("PASS: All enabled cases, named cases, and micro-example assertions passed.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
