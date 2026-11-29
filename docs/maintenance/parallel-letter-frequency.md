# Maintenance: Parallel Letter Frequency (`exercises/practice/parallel-letter-frequency`)

## Overview

`parallel-letter-frequency` exercises asynchronous and multi-threaded computation in JavaScript.
In this track, exercise test cases are synchronized with canonical problem specifications from Exercism's `problem-specifications` repository via `.meta/tests.toml`, while the Jest test suite `parallel-letter-frequency.spec.js` is maintained by track authors. No per-exercise Jinja template is used; instead, test preparation is handled deterministically by the track runner (`scripts/helpers.mjs`).

## Hand-Maintained vs. Generated Files

| File                                                                             | Status                  | Description                                                                                       |
| :------------------------------------------------------------------------------- | :---------------------- | :------------------------------------------------------------------------------------------------ |
| `exercises/practice/parallel-letter-frequency/.meta/tests.toml`                  | Track metadata / synced | Records the 13 canonical test case UUIDs, descriptions, and inclusion flags.                      |
| `exercises/practice/parallel-letter-frequency/parallel-letter-frequency.spec.js` | Hand-maintained         | Authored Jest test specifications corresponding 1:1 with canonical cases.                         |
| `exercises/practice/parallel-letter-frequency/parallel-letter-frequency.js`      | Hand-maintained         | Unsolved learner stub with asynchronous function signature.                                       |
| `exercises/practice/parallel-letter-frequency/.meta/proof.ci.js`                 | Hand-maintained         | Reference implementation using Node.js `worker_threads` (pinned source L31: `processSingleText`). |
| `exercises/practice/parallel-letter-frequency/.meta/config.json`                 | Hand-maintained         | Exercise metadata declaring file roles (`solution`, `test`, `example`).                           |
| `tmp_exercises/practice/parallel-letter-frequency/*`                             | Generated / Prepared    | Ephemeral files produced by `scripts/helpers.mjs` `prepare()` with all `xtest` cases enabled.     |

## Source-to-Test Preparation Route

The path from canonical metadata (`tests.toml`) to runnable test suite follows these stages:

1. **Canonical Specifications:**
   Exercism's `problem-specifications/exercises/parallel-letter-frequency/canonical-data.json` defines 13 canonical test cases with deterministic text inputs and expected frequency maps.
2. **Metadata Tracking:**
   `configlet sync tests --exercise parallel-letter-frequency` populates `.meta/tests.toml` with the 13 UUID entries. All 13 cases are included (`include = true` by default).
3. **Spec Maintenance:**
   Track maintainers maintain `parallel-letter-frequency.spec.js` adhering to Jest `@jest/globals` conventions. The first test (`no texts`) is enabled as `test()`, while the remaining 12 tests are marked `xtest()`.
4. **CI & Reference Preparation:**
   When running `ASSIGNMENT=practice/parallel-letter-frequency node scripts/test.mjs`, `scripts/helpers.mjs` invokes `prepare('practice/parallel-letter-frequency')`:
   - Resolves `files.test` and `files.example` from `.meta/config.json`.
   - Copies `parallel-letter-frequency.spec.js` to `tmp_exercises/practice/parallel-letter-frequency/parallel-letter-frequency.spec.js`.
   - Transforms `x(test|it)(` to `test(` (enabling all 13 test cases).
   - Copies `.meta/proof.ci.js` to `tmp_exercises/practice/parallel-letter-frequency/parallel-letter-frequency.js` (substituting the reference implementation).
5. **Normalisation:**
   The generated test and solution files contain no compilation timestamps, volatile seeds, or machine-specific tokens. Thus, output normalisation is the identity function (`data -> data`). Two independent generations produce byte-identical SHA-256 digests.

## Case-to-Output Mapping Table

All 13 canonical test cases from `.meta/tests.toml` map directly to `parallel-letter-frequency.spec.js`:

| Canonical UUID                         | Description                                                              | Status                       | Input `texts`                                                     | Expected Frequency Output                      |
| :------------------------------------- | :----------------------------------------------------------------------- | :--------------------------- | :---------------------------------------------------------------- | :--------------------------------------------- |
| `c054d642-c1fa-4234-8007-9339f2337886` | **no texts** _(anchor)_                                                  | Included (`test`)            | `[]`                                                              | `{}`                                           |
| `818031be-49dc-4675-b2f9-c4047f638a2a` | **one text with one letter** _(anchor)_                                  | Included (`xtest` -> `test`) | `['a']`                                                           | `{'a': 1}`                                     |
| `c0b81d1b-940d-4cea-9f49-8445c69c17ae` | **one text with multiple letters** _(anchor)_                            | Included (`xtest` -> `test`) | `['bbcccd']`                                                      | `{'b': 2, 'c': 3, 'd': 1}`                     |
| `708ff1e0-f14a-43fd-adb5-e76750dcf108` | two texts with one letter                                                | Included (`xtest` -> `test`) | `['e', 'f']`                                                      | `{'e': 1, 'f': 1}`                             |
| `1b5c28bb-4619-4c9d-8db9-a4bb9c3bdca0` | two texts with multiple letters                                          | Included (`xtest` -> `test`) | `['ggh', 'hhi']`                                                  | `{'g': 2, 'h': 3, 'i': 1}`                     |
| `6366e2b8-b84c-4334-a047-03a00a656d63` | ignore letter casing                                                     | Included (`xtest` -> `test`) | `['m', 'M']`                                                      | `{'m': 2}`                                     |
| `92ebcbb0-9181-4421-a784-f6f5aa79f75b` | ignore whitespace                                                        | Included (`xtest` -> `test`) | `['   ', '\t', '\r\n']`                                           | `{}`                                           |
| `bc5f4203-00ce-4acc-a5fa-f7b865376fd9` | ignore punctuation                                                       | Included (`xtest` -> `test`) | `['!', '?', ';', ',', '.']`                                       | `{}`                                           |
| `68032b8b-346b-4389-a380-e397618f6831` | ignore numbers                                                           | Included (`xtest` -> `test`) | `['1', '2', '3', '4', '5', '6', '7', '8', '9', '0']`              | `{}`                                           |
| `aa9f97ac-3961-4af1-88e7-6efed1bfddfd` | Unicode letters                                                          | Included (`xtest` -> `test`) | `['本', 'φ', 'ほ', 'ø']`                                          | `{'本': 1, 'φ': 1, 'ほ': 1, 'ø': 1}`           |
| `7b1da046-701b-41fc-813e-dcfb5ee51813` | combination of lower- and uppercase letters, punctuation and white space | Included (`xtest` -> `test`) | Sam's monologue from _The Lord of the Rings_                      | Complete frequency map of 22 Latin letters     |
| `4727f020-df62-4dcf-99b2-a6e58319cb4f` | large texts                                                              | Included (`xtest` -> `test`) | Three lengthy passages from Dostoevsky's _Notes from Underground_ | Complete frequency map across 4 extended texts |
| `adf8e57b-8e54-4483-b6b8-8b32c115884c` | many small texts                                                         | Included (`xtest` -> `test`) | 50 repetitions of `'abbccc'`                                      | `{'a': 50, 'b': 100, 'c': 150}`                |

## Reproduction Commands

### 1. Track Runner Test Preparation & Execution

To prepare the test workspace and run Jest against the reference implementation:

```bash
ASSIGNMENT=practice/parallel-letter-frequency node scripts/test.mjs
```

### 2. Multi-Archive Reproducibility Verification

To verify byte-for-byte identical output across two fresh `git archive` extractions:

```bash
python3 tools/course_checks/r53-t022.py --exercise practice/parallel-letter-frequency --rev HEAD
```

### 3. Isolated Automated Verification Suite

To execute the comprehensive suite with negative controls, learner stub checks, and results generation:

```bash
python3 work/R53-T022/check.py
```
