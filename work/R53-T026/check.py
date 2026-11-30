#!/usr/bin/env python3
"""Run the square-root tests against the reference and the alternative."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE = Path("exercises/practice/square-root")
HERE = ROOT / "work/R53-T026"
EXPECTED = 6


def run(label, solution):
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(ROOT, copy, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "work", "tmp_exercises"))
        shutil.copyfile(solution, copy / EXERCISE / ".meta/proof.ci.js")
        env = {**os.environ, "ASSIGNMENT": "practice/square-root", "FORCE_COLOR": "0"}
        p = subprocess.run(["corepack", "pnpm", "node", "scripts/test.mjs"],
                           cwd=copy, env=env, text=True, timeout=300,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (HERE / f"{label}.log").write_text(f"{p.stdout}\nexit code: {p.returncode}\n")
    summary = rf"^Tests:\s+{EXPECTED} passed, {EXPECTED} total\s*$"
    ok = p.returncode == 0 and re.search(summary, p.stdout, re.M) is not None
    print(f"{label}: {'PASS' if ok else 'FAIL'} (exit {p.returncode})")
    return ok


stub = ROOT / EXERCISE / "square-root.js"
before = stub.read_bytes()
results = [run("reference", ROOT / EXERCISE / ".meta/proof.ci.js"),
           run("alternative", HERE / "alternative.js")]
unchanged = stub.read_bytes() == before and b"Remove this line" in before
print(f"stub unsolved and unchanged: {unchanged}")
sys.exit(0 if all(results) and unchanged else 1)