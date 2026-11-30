# Contract examples

`combinations` receives a JavaScript object with `sum`, `size`, and `exclude`
properties. It returns an array of combinations, where each combination is an
array of numbers. For these cases, `exclude` is an empty array:

| Test | Input | Expected result | Why |
| --- | --- | --- | --- |
| 1 | `{ sum: 1, size: 1, exclude: [] }` | `[[1]]` | The one digit must total 1. |
| 2 | `{ sum: 2, size: 1, exclude: [] }` | `[[2]]` | The one digit must total 2. |
| 3 | `{ sum: 3, size: 1, exclude: [] }` | `[[3]]` | The one digit must total 3. |

Each result is a nested array: the outer array lists possible combinations,
and the inner array contains the digits in one combination. Each of these
inputs has exactly one possible combination. The exercise requires the
combinations to be sorted; these single-result cases do not distinguish
between possible ordering conventions.

These are valid cage inputs. The specification does not define how invalid
inputs, such as a sum or size outside the exercise's intended cases, should be
handled, so these examples do not imply an error-handling rule.
