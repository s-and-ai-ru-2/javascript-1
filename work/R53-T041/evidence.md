# Verification Evidence: R53-T041 (`exercises/practice/sieve`)

- **Overall Status:** `PASS`
- **TOML Parser Backend:** `builtin-fallback:strict-toml-subset`
- **Test Command:** `corepack pnpm run test --watchAll=false --verbose --json --outputFile=<TEMP_DIR>/jest-results.json`

## Tool Versions

- `python`: `3.9.6`
- `toml_backend`: `builtin-fallback:strict-toml-subset`
- `node`: `v26.13.1`
- `npm`: `11.20.0`
- `corepack`: `0.36.0`
- `pnpm`: `9.15.2`
- `jest`: `30.1.3`
- `jest_declared`: `^30.2.0`

## Canonical Counts

- Original: total=5, included=5, excluded=0
- Final: total=5, included=5, excluded=0

## Executed Test Counts

- `{"total": 5, "passed": 5, "failed": 0, "pending": 0, "success": true}`

## Expected vs Actual Results

| UUID                                   | Canonical Description  | Jest Test               | Input | Expected       | Actual                                                   |
| :------------------------------------- | :--------------------- | :---------------------- | :---- | :------------- | :------------------------------------------------------- |
| `88529125-c4ce-43cc-bb36-1eb4ddd7b44f` | `no primes under two`  | `no primes under two`   | `1`   | `[]`           | `{'jest_status': 'passed', 'node_output': []}`           |
| `4afe9474-c705-4477-9923-840e1024cc2b` | `find first prime`     | `finds first prime`     | `2`   | `[2]`          | `{'jest_status': 'passed', 'node_output': [2]}`          |
| `974945d8-8cd9-4f00-9463-7d813c7f17b7` | `find primes up to 10` | `finds primes up to 10` | `10`  | `[2, 3, 5, 7]` | `{'jest_status': 'passed', 'node_output': [2, 3, 5, 7]}` |

## Verification Checks

- `toml_parsed`: `True`
- `canonical_counts_unchanged`: `True`
- `config_resolved`: `True`
- `temp_copy_created`: `True`
- `reference_solution_injected_in_temp_only`: `True`
- `child_returncode`: `0`
- `zero_test_check_passed`: `True`
- `test_failures_none`: `True`
- `named_cases_verified`: `True`
- `learner_stub_unsolved`: `True`
- `original_learner_solution_unchanged`: `True`
- `overall_status`: `PASS`
- `test_stdout`: `
  > @exercism/javascript-sieve@ test <TEMP_DIR>/sieve
  > corepack pnpm jest "--watchAll=false" "--verbose" "--json" "--outputFile=<TEMP_DIR>/jest-results.json"

`

- `test_stderr`: `(node:2843) ExperimentalWarning: localStorage is not available because --localstorage-file was not provided.
(Use `node --trace-warnings ...` to show where the warning was created)
  PASS ./sieve.spec.js
  Sieve
  ✓ no primes under two (1 ms)
  ✓ finds first prime
  ✓ finds primes up to 10
  ✓ limit is prime
  ✓ finds primes up to 1000 (1 ms)

Test Suites: 1 passed, 1 total
Tests: 5 passed, 5 total
Snapshots: 0 total
Time: 0.226 s
Ran all test suites.
Test results written to: ../../../../../../../..<TEMP_DIR>/jest-results.json
`

- `learner_solution_sha256`: `{'exercises/practice/sieve/sieve.js': '6e2420e5a9cbdaf587662f41f94a4251d1750ad7709a3298136da6f13a0fd257'}`
- `all_failure_conditions_rejected`: `True`

## Failure-Condition Checks

| Condition                   | Rejected (Non-Zero Exit) | Return Code | Detail                                                                                                           |
| :-------------------------- | :----------------------- | :---------- | :--------------------------------------------------------------------------------------------------------------- |
| `zero_executed_tests`       | `True`                   | `1`         | `AssertionError: Enabled Jest test not found for 'no primes under two'`                                          |
| `failed_test`               | `True`                   | `1`         | `ERROR: test command failed with exit code 1`                                                                    |
| `nonzero_child_exit`        | `True`                   | `1`         | `ERROR: test command failed with exit code 2`                                                                    |
| `incorrect_expected_output` | `True`                   | `1`         | `AssertionError: Expected value mismatch for 'finds primes up to 10': spec has [2, 3, 5], expected [2, 3, 5, 7]` |
| `modified_learner_solution` | `True`                   | `1`         | `ERROR: named case verification or learner immutability check failed`                                            |
