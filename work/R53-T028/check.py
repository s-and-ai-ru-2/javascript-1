#!/usr/bin/env python3
"""Validate metadata (real and invalid) and run all tests against the reference."""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location(
    "metadata", ROOT / "tools/course_checks/r53-t028.py")
metadata = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(metadata)
EXERCISE = metadata.EXERCISE
IGNORE = shutil.ignore_patterns("node_modules")
checks = []


def record(name, ok, expected, actual):
    checks.append(dict(name=name, ok=bool(ok), expected=expected, actual=actual))
    print(f"{'PASS' if ok else 'FAIL'} {name}")


def command(cmd, cwd):
    exe = shutil.which(cmd[0]) or cmd[0]
    return subprocess.run([exe, *cmd[1:]], cwd=cwd, text=True, timeout=300,
                          env={**os.environ, "CI": "true", "FORCE_COLOR": "0"},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def tests_ok(code, report, expected):
    return (code == 0 and expected > 0 and report.get("success") is True
            and report.get("numTotalTests") == expected
            and report.get("numPassedTests") == expected)


def snapshot():
    return {p.relative_to(EXERCISE).as_posix(): p.read_bytes()
            for p in EXERCISE.rglob("*")
            if p.is_file() and "node_modules" not in p.parts}


before = snapshot()

files, errors = metadata.check_config(EXERCISE)
record("real metadata", not errors, [], errors)

fixtures = [
    ("missing reference", "example", ".meta/absent.js", "example: missing file"),
    ("missing test", "test", "absent.spec.js", "test: missing file"),
    ("outside exercise", "solution", "../outside.js", "solution: outside exercise"),
]
for name, role, bad, reason in fixtures:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE, copy, ignore=IGNORE)
        (Path(tmp) / "outside.js").write_text("")
        path = copy / ".meta/config.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["files"][role] = [bad]
        path.write_text(json.dumps(data), encoding="utf-8")
        _, found = metadata.check_config(copy)
    wanted = [f"{reason}: {bad}"]
    record(f"fixture: {name}", found == wanted, wanted, found)

# The pass/fail rule itself must reject bad runs.
good = dict(success=True, numTotalTests=2, numPassedTests=2)
for name, code, report, count in [
    ("zero tests", 0, dict(success=True, numTotalTests=0, numPassedTests=0), 0),
    ("non-zero exit", 1, good, 2),
    ("assertion failure", 0, dict(good, success=False, numPassedTests=1), 2),
]:
    result = tests_ok(code, report, count)
    record(f"rejects {name}", result is False, False, result)

toml = (EXERCISE / ".meta/tests.toml").read_text(encoding="utf-8")
expected = (len(re.findall(r"^\[[0-9a-f-]{36}\]", toml, re.M))
            - len(re.findall(r"^include\s*=\s*false", toml, re.M)))
count, log = 0, "tests not run: metadata invalid"

if not errors:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp).resolve() / "exercise"
        shutil.copytree(EXERCISE, copy, ignore=IGNORE)
        os.symlink(ROOT / "node_modules", copy / "node_modules",
                   target_is_directory=True)
        base = EXERCISE.resolve()
        for source, target in zip(files["example"], files["solution"]):
            shutil.copyfile(copy / source.relative_to(base),
                            copy / target.relative_to(base))
        for test in files["test"]:
            path = copy / test.relative_to(base)
            text = path.read_text(encoding="utf-8")
            text = re.sub(r"\bx(test|it|describe)\(", r"\1(", text)
            path.write_text(text, encoding="utf-8")
        run = command(["corepack", "pnpm", "run", "test", "--watchAll=false",
                       "--json", "--outputFile=jest-result.json"], copy)
        log = f"{run.stdout}\nexit code: {run.returncode}\n"
        output = copy / "jest-result.json"
        report = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {}
    count = report.get("numTotalTests", 0)
    actual = dict(exit=run.returncode, total=count,
                  passed=report.get("numPassedTests", 0))
    record("reference tests", tests_ok(run.returncode, report, expected),
           dict(exit=0, total=expected, passed=expected), actual)
else:
    record("reference tests", False, "run", "skipped")

stub = EXERCISE / "split-second-stopwatch.js"
same = snapshot() == before
unsolved = b"Remove this line" in stub.read_bytes()
record("working tree unchanged", same, True, same)
record("learner stub unsolved", unsolved, True, unsolved)

versions = {"python": sys.version.split()[0]}
for name, cmd in [("node", ["node", "-v"]), ("pnpm", ["corepack", "pnpm", "-v"])]:
    versions[name] = command(cmd, ROOT).stdout.strip()

summary = dict(
    inputs=dict(exercise=EXERCISE.relative_to(ROOT).as_posix(),
                config=json.loads((EXERCISE / ".meta/config.json").read_text(encoding="utf-8"))["files"],
                invalid_fixtures={f[0]: {f[1]: f[2]} for f in fixtures}),
    versions=versions, cases_executed=count, checks=checks)
(HERE / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
(HERE / "test.log").write_text(log, encoding="utf-8")
print(f"cases executed: {count} (expected {expected})")
sys.exit(0 if all(c["ok"] for c in checks) else 1)