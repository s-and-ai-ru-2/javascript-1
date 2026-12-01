# Verification Evidence: R53-T045 (`exercises/practice/scale-generator`)

- **Overall Status:** `PASS`
- **Executed Test Counts:** `{"total": 19, "passed": 19, "failed": 0, "pending": 0, "success": true}`
- **Learner Stub Unsolved:** `True`
- **Original Learner Solution Unchanged:** `True`
- **Node Startup + Module Compile Median (separate from algorithm):** `77.77 ms`

## Tool Versions

- `python`: `3.9.6`
- `node`: `v26.13.1`
- `pnpm`: `9.15.2`
- `corepack`: `0.36.0`
- `jest`: `30.1.3`

## Domain Operation Counts & Median Timings (7 Repetitions)

| Case                                 | N    | `sharpStart` Checks | `indexOf` Checks | `map` Steps | Output Notes | Median Per Call (ns) |
| :----------------------------------- | :--- | :------------------ | :--------------- | :---------- | :----------- | :------------------- |
| `Pentatonic (N=5)`                   | `5`  | `3`                 | `1`              | `5`         | `6`          | `154`                |
| `Simple major scale (N=7)`           | `7`  | `13`                | `4`              | `7`         | `8`          | `164`                |
| `Chromatic scale with sharps (N=11)` | `11` | `13`                | `4`              | `11`        | `12`         | `216`                |

## Failure-Condition Checks

| Condition                        | Rejected | Return Code | Detail                                                                                                                        |
| :------------------------------- | :------- | :---------- | :---------------------------------------------------------------------------------------------------------------------------- |
| `zero_executed_tests`            | `True`   | `1`         | `ERROR: test command failed with exit code 1`                                                                                 |
| `failed_test`                    | `True`   | `1`         | `ERROR: test command failed with exit code 1`                                                                                 |
| `nonzero_child_exit`             | `True`   | `1`         | `ERROR: test command failed with exit code 2`                                                                                 |
| `incorrect_output_before_timing` | `True`   | `1`         | `AssertionError: Domain study Node run failed: AssertionError [ERR_ASSERTION]: Correctness check failed for Pentatonic (N=5)` |
| `modified_learner_solution`      | `True`   | `1`         | `ERROR: original learner solution file was modified`                                                                          |
