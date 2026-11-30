#!/usr/bin/env python3
"""Check the grains reference tests and the example published in hints.md."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXERCISE = ROOT / "exercises/practice/grains"
EXPECTED = 11


def run(cmd, cwd, **extra):
    exe = shutil.which(cmd[0]) or cmd[0]
    return subprocess.run([exe, *cmd[1:]], cwd=cwd, text=True, timeout=300,
                          env={**os.environ, "FORCE_COLOR": "0", **extra},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


stub = EXERCISE / "grains.js"
before = stub.read_bytes()

with tempfile.TemporaryDirectory() as tmp:
    copy = Path(tmp) / "repo"
    shutil.copytree(ROOT, copy, symlinks=True,
                    ignore=shutil.ignore_patterns(".git", "work", "tmp_exercises"))
    tests = run(["corepack", "pnpm", "node", "scripts/test.mjs"], copy,
                ASSIGNMENT="practice/grains")

match = re.search(r"^Tests:.*?(\d+) total\s*$", tests.stdout, re.M)
count = int(match.group(1)) if match else 0
all_passed = re.search(rf"^Tests:\s+{EXPECTED} passed, {EXPECTED} total\s*$",
                       tests.stdout, re.M)
tests_ok = tests.returncode == 0 and all_passed is not None

hint = (EXERCISE / ".docs/hints.md").read_text(encoding="utf-8")
code = re.search(r"```js\n(.*?)```", hint, re.S).group(1)
expected = re.search(r"```text\n(.*?)```", hint, re.S).group(1).strip()
example = run(["node", "-e", code], ROOT)
actual = example.stdout.strip()
example_ok = example.returncode == 0 and actual == expected

unchanged = stub.read_bytes() == before and before.count(b"Remove this line") == 2

report = "\n".join([
    f"node: {run(['node', '-v'], ROOT).stdout.strip()}",
    f"pnpm: {run(['corepack', 'pnpm', '-v'], ROOT).stdout.strip()}",
    f"python: {sys.version.split()[0]}",
    "", "example input:", code.strip(),
    "", "expected output:", expected,
    "", "actual output:", actual,
    "", f"cases executed: {count} (expected {EXPECTED})",
    f"test exit code: {tests.returncode}",
    f"tests: {'PASS' if tests_ok else 'FAIL'}",
    f"example: {'PASS' if example_ok else 'FAIL'}",
    f"stub unsolved and unchanged: {unchanged}",
])
print(report)
(HERE / "results.txt").write_text(report + "\n", encoding="utf-8")
(HERE / "test.log").write_text(tests.stdout, encoding="utf-8")
sys.exit(0 if tests_ok and example_ok and unchanged else 1)