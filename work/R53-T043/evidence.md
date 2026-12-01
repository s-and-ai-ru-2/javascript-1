# Verification Evidence: R53-T043 (`exercises/practice/word-search`)

- **Overall Status:** `PASS`
- **Mutated Expression:** `startCol + word.length - 1` → `startCol + word.length`
- **Rejecting Test:** `Should locate a word written left to right` (`6b22bcc5-6cbf-4674-931b-d2edbff73132`)
- **Learner Stub Unsolved:** `True`
- **Original Learner Solution Unchanged:** `True`

## Tool Versions

- `python`: `3.9.6`
- `node`: `v26.13.1`
- `pnpm`: `9.15.2`
- `corepack`: `0.36.0`
- `jest`: `30.1.3`

## Original vs Mutant Test Execution

- **Original counts:** `{"total": 26, "passed": 26, "failed": 0, "pending": 0, "success": true}`
- **Mutant counts:** `{"total": 26, "passed": 6, "failed": 20, "pending": 0, "success": false}`

### Anchored & Minimal Case Comparison

- **Minimal input (`['ab']`, `['ab']`) expected/original:** `{"ab": {"start": [1, 1], "end": [1, 2]}}`
- **Minimal input (`['ab']`, `['ab']`) mutant:** `{"ab": {"start": [1, 1], "end": [1, 3]}}`
- **Named case (`['clojurermt']`, `['clojure']`) original:** `{"clojure": {"start": [1, 1], "end": [1, 7]}}`
- **Named case (`['clojurermt']`, `['clojure']`) mutant:** `{"clojure": {"start": [1, 1], "end": [1, 8]}}`

| Case                                         | Original Jest Status | Mutant Jest Status |
| :------------------------------------------- | :------------------- | :----------------- |
| `Should accept an initial game grid`         | `passed`             | `passed`           |
| `Can accept a target search word`            | `passed`             | `passed`           |
| `Should locate a word written left to right` | `passed`             | `failed`           |

## Failure-Condition Checks

| Condition                   | Rejected | Return Code | Detail                                                       |
| :-------------------------- | :------- | :---------- | :----------------------------------------------------------- |
| `zero_executed_tests`       | `True`   | `1`         | `ERROR: original test command failed with exit code 1`       |
| `failed_test`               | `True`   | `1`         | `ERROR: original test command failed with exit code 1`       |
| `nonzero_child_exit`        | `True`   | `1`         | `ERROR: original test command failed with exit code 2`       |
| `unrejected_mutant`         | `True`   | `1`         | `AssertionError: Mutant unexpectedly passed all Jest tests!` |
| `modified_learner_solution` | `True`   | `1`         | `ERROR: original learner solution file was modified`         |
