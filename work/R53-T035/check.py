#!/usr/bin/env python3
"""
R53-T035 check script for exercises/practice/book-store.

1. Copies the exercise to a temp directory, substitutes proof.ci.js for
   book-store.js, enables all xtest cases, runs Jest with CI=true, and asserts
   all cases pass (including named cases).
2. Runs an in-process Node.js benchmark on three valid basket sizes (n=1, 5, 10)
   with correctness asserted before timing, 7 repetitions per size after warmup,
   reporting median algorithm time (separate from Node startup).
3. Verifies the learner stub in the working tree is still unsolved.
4. Saves results to work/R53-T035/results.json.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
EXERCISE_DIR = os.path.join(REPO_ROOT, "exercises", "practice", "book-store")
WORK_DIR = os.path.dirname(os.path.abspath(__file__))

BENCH_JS = r"""
import assert from 'node:assert/strict';
import { cost } from './book-store.js';

const CASES = [
  { name: 'single_book', size: 1, basket: [1], expected: 800 },
  { name: 'five_different', size: 5, basket: [1, 2, 3, 4, 5], expected: 3000 },
  { name: 'two_of_each', size: 10, basket: [1, 1, 2, 2, 3, 3, 4, 4, 5, 5], expected: 6000 },
];

// Assert correctness before any timing
for (const c of CASES) {
  const actual = cost([...c.basket]);
  assert.equal(actual, c.expected, `Correctness failed for ${c.name}: expected ${c.expected}, got ${actual}`);
}

// Warmup
for (let i = 0; i < 200; i++) {
  for (const c of CASES) cost([...c.basket]);
}

const REPS = 7;
const BATCH = 500;
const results = [];

for (const c of CASES) {
  const perRepNs = [];
  for (let r = 0; r < REPS; r++) {
    const start = process.hrtime.bigint();
    for (let b = 0; b < BATCH; b++) {
      cost([...c.basket]);
    }
    const elapsed = Number(process.hrtime.bigint() - start);
    perRepNs.push(elapsed / BATCH);
  }
  const sorted = [...perRepNs].sort((a, b) => a - b);
  const medianNs = sorted[Math.floor(sorted.length / 2)];
  results.push({
    name: c.name,
    basket_size: c.size,
    expected_cost: c.expected,
    repetitions: REPS,
    batch_iterations: BATCH,
    median_ns_per_call: Math.round(medianNs),
    all_reps_ns_per_call: perRepNs.map((x) => Math.round(x)),
  });
}

console.log('BENCH_JSON:' + JSON.stringify(results));
"""


def get_tool_versions():
    versions = {"python": sys.version.split()[0]}
    for name, cmd in [("node", ["node", "--version"]), ("pnpm", ["corepack", "pnpm", "--version"])]:
        res = subprocess.run(cmd, capture_output=True, text=True)
        versions[name] = res.stdout.strip() if res.returncode == 0 else "unknown"
    return versions


def main():
    config_path = os.path.join(EXERCISE_DIR, ".meta", "config.json")
    with open(config_path, "r") as f:
        config = json.load(f)

    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    tmpdir = tempfile.mkdtemp(prefix="book_store_check_")
    try:
        exercise_tmp = os.path.join(tmpdir, "book-store")
        shutil.copytree(EXERCISE_DIR, exercise_tmp, symlinks=True)

        root_nm = os.path.join(REPO_ROOT, "node_modules")
        tmp_nm = os.path.join(exercise_tmp, "node_modules")
        if os.path.exists(root_nm) and not os.path.exists(tmp_nm):
            os.symlink(root_nm, tmp_nm)

        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(os.path.join(exercise_tmp, ex), os.path.join(exercise_tmp, sol))

        for tf in test_files:
            tf_path = os.path.join(exercise_tmp, tf)
            with open(tf_path, "r") as f:
                content = f.read()
            content = re.sub(r"\bxtest\s*\(", "test(", content)
            with open(tf_path, "w") as f:
                f.write(content)

        env = os.environ.copy()
        env["CI"] = "true"
        result = subprocess.run(
            ["corepack", "pnpm", "test"],
            cwd=exercise_tmp,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )

        full_output = result.stdout + "\n" + result.stderr
        print(full_output)
        assert result.returncode == 0, f"Test command failed with exit code {result.returncode}"

        tests_match = re.search(
            r"Tests:\s+(?:(\d+)\s+failed,\s+)?(?:(\d+)\s+skipped,\s+)?(\d+)\s+passed,\s+(\d+)\s+total",
            full_output,
        )
        assert tests_match is not None, "Could not parse Jest test output"

        failed = int(tests_match.group(1) or 0)
        skipped = int(tests_match.group(2) or 0)
        passed = int(tests_match.group(3))
        total = int(tests_match.group(4))

        assert total > 0, "Zero-test run detected"
        assert skipped == 0, f"Expected all cases enabled, but {skipped} skipped"
        assert failed == 0, f"{failed} test(s) failed"
        assert passed == total, f"Passed ({passed}) != total ({total})"

        for named in ["only a single book", "two of the same book", "empty basket"]:
            assert named in full_output, f"Named case '{named}' not found in test output"

        # Run in-process Node.js benchmark
        bench_path = os.path.join(exercise_tmp, "bench.mjs")
        with open(bench_path, "w") as f:
            f.write(BENCH_JS)
        bench_res = subprocess.run(
            ["node", bench_path],
            cwd=exercise_tmp,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert bench_res.returncode == 0, f"Benchmark failed:\n{bench_res.stderr}"
        bench_line = [l for l in bench_res.stdout.splitlines() if l.startswith("BENCH_JSON:")][0]
        bench_data = json.loads(bench_line.split("BENCH_JSON:", 1)[1])

        with open(os.path.join(EXERCISE_DIR, solution_files[0]), "r") as f:
            stub_content = f.read()
        assert "Remove this line and implement the function" in stub_content, (
            "Learner stub appears modified!"
        )

        report = {
            "task": "R53-T035",
            "exercise": "exercises/practice/book-store",
            "tool_versions": get_tool_versions(),
            "test_results": {
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "total": total,
                "exit_code": result.returncode,
            },
            "groupCost_operations": {
                "complexity": "O(1)",
                "domain_bound": "1 <= size <= 5",
                "ops_per_call": 4,
            },
            "cost_measurements": bench_data,
        }
        with open(os.path.join(WORK_DIR, "results.json"), "w") as f:
            json.dump(report, f, indent=2)

        print(f"Executed {total} cases: {passed} passed, {failed} failed, {skipped} skipped.")
        print("Benchmark medians (ns/call):", {d["name"]: d["median_ns_per_call"] for d in bench_data})
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
