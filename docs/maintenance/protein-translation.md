# Maintainer Guide: Isolated Test Runner for `protein-translation`

Documents the isolated test execution pattern for `exercises/practice/protein-translation`, tool prerequisites, and working tree protection.

## Overview & Goal

When maintaining Exercism exercises, test suites must be validated against the reference solution (`.meta/proof.ci.js`) without altering or solving the student starter files (`protein-translation.js`).

`tools/course_checks/r53-t049.py` and `work/R53-T049/check.py` implement an isolated runner that:
1. Reads `exercises/practice/protein-translation/.meta/config.json` to resolve `solution`, `test`, and `example` paths.
2. Copies the entire exercise directory (including dotfiles) into a clean Python `tempfile.TemporaryDirectory`.
3. Symlinks the repository's `node_modules` into the temporary directory to allow instant Jest execution without overhead.
4. Overwrites the solution file with `.meta/proof.ci.js` inside the isolated directory only.
5. Enables all tests (`xtest` -> `test`) in the copy.
6. Runs `npm test -- --watchAll=false` and parses Jest's structured JSON report.
7. Guarantees that working tree files are never modified, recording SHA-256 hashes of learner stubs before and after each run.

## Prerequisites & Tool Requirements

- **Node.js:** Node version matching `package.json` (`>=18.0.0`, tested on `v26.10.0`).
- **Package Manager:** `pnpm` (`9.15.2` via `corepack`).
- **Python:** Python 3 (`>=3.9`, tested on `3.14.7`).

## Running the Verification Checks

To run the runner against the real reference, a deliberately failing reference, and an empty test selection:

```bash
python3 tools/course_checks/r53-t049.py
# or
python3 work/R53-T049/check.py
```

## Behavior under Scenarios

- **Real Reference Solution:** All 29 enabled test cases pass (including `Empty RNA sequence results in no proteins`, `Methionine RNA sequence`, and `Phenylalanine RNA sequence 1`).
- **Deliberately Failing Reference:** Exits with non-zero exit status and flags `fail_assertion`.
- **Zero-Test Selection (`-t __NO_SUCH_PROTEIN_TEST__`):** Detects 0 executed tests and exits with non-zero status (`fail_zero_tests`).
- **Hash Invariance:** SHA-256 hashes of `protein-translation.js` and `protein-translation.spec.js` in the repository tree remain identical before, during, and after execution.
