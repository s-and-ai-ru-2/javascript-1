# Hints

## General

- A leap year in the Gregorian calendar is governed by three divisibility rules, not two:
  1. The year must be evenly divisible by `4`.
  2. If the year is also evenly divisible by `100`, it is **not** a leap year — **unless** the third rule applies.
  3. If the year is evenly divisible by `400`, it **is** a leap year.
- A common mistake is checking only `year % 4 === 0 && year % 100 !== 0` and forgetting the `400`-year exception.
- Diagnostic check: test your function with `isLeap(2000)` (or `isLeap(400)`). Both are divisible by `100` *and* `400`, so they must return `true`.
