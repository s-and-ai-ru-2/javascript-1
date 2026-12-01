# Maintenance Notes: `meetup`

## Test Generation & Maintenance Route

The Exercism JavaScript track does **not** use a per-exercise Jinja template or automated `.spec.js` code generator. Instead, test metadata and runnable CI test preparation follow a two-stage route:

| File                                              | Role                                                           | Maintained By                      | Source / Command                                                                                                                           |
| :------------------------------------------------ | :------------------------------------------------------------- | :--------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------- |
| `exercises/practice/meetup/.meta/tests.toml`      | Canonical test-case registry (95 UUIDs, all included)          | Generated / synced                 | `./bin/configlet sync -e meetup` (from `problem-specifications/exercises/meetup/canonical-data.json`)                                      |
| `exercises/practice/meetup/.docs/instructions.md` | Exercise problem instructions                                  | Generated / synced                 | `./bin/configlet sync -e meetup --docs` (from `problem-specifications/exercises/meetup/instructions.md`)                                   |
| `exercises/practice/meetup/.meta/config.json`     | Exercise file paths (`solution`, `test`, `example`) & metadata | Track-maintained + `configlet fmt` | `./bin/configlet fmt -e meetup`                                                                                                            |
| `exercises/practice/meetup/meetup.spec.js`        | Jest test suite with progressive `xtest` scaffolding           | Hand-maintained                    | Authored from canonical cases in `tests.toml`; 1-to-1 match across all 95 cases                                                            |
| `tmp_exercises/practice/meetup/meetup.spec.js`    | Runnable CI test file (`xtest` → `test`)                       | Generated in temp dir              | `corepack pnpm node scripts/pr.mjs exercises/practice/meetup/.meta/tests.toml` (via `prepare('practice/meetup')` in `scripts/helpers.mjs`) |

### Exact Reproduction Commands

1. **Sync canonical metadata and instructions from `problem-specifications`:**
   ```shell
   ./bin/configlet sync -e meetup
   ```
   _(Offline with populated cache: `./bin/configlet sync -e meetup --offline`.)_
2. **Prepare and execute all 95 tests against `.meta/proof.ci.js`:**
   ```shell
   corepack pnpm node scripts/pr.mjs exercises/practice/meetup/.meta/tests.toml
   ```
3. **Run the focused reproducible regeneration check:**
   ```shell
   python3 tools/course_checks/r53-t042.py
   ```

## Anchored Case-to-Output Mapping

The three anchored cases in `exercises/practice/meetup/.meta/tests.toml` map directly to Jest assertions in `exercises/practice/meetup/meetup.spec.js` and are evaluated by `meetup(year, month, weekOrdinal, dayOfWeek)` in `exercises/practice/meetup/.meta/proof.ci.js` (note: JavaScript `Date` uses 0-indexed months, so May is `4`, August is `7`, and September is `8`):

| UUID                                   | Canonical Description (`.meta/tests.toml`) | `meetup.spec.js` Test                       | Input Arguments                       | Expected Output                        |
| :------------------------------------- | :----------------------------------------- | :------------------------------------------ | :------------------------------------ | :------------------------------------- |
| `d7f8eadd-d4fc-46ee-8a20-e97bd3fd01c8` | `monteenth of May 2013`                    | `test('monteenth of May 2013', ...)`        | `meetup(2013, 5, 'teenth', 'Monday')` | `new Date(2013, 4, 13)` (`2013-05-13`) |
| `f78373d1-cd53-4a7f-9d37-e15bf8a456b4` | `monteenth of August 2013`                 | `xtest('monteenth of August 2013', ...)`    | `meetup(2013, 8, 'teenth', 'Monday')` | `new Date(2013, 7, 19)` (`2013-08-19`) |
| `8c78bea7-a116-425b-9c6b-c9898266d92a` | `monteenth of September 2013`              | `xtest('monteenth of September 2013', ...)` | `meetup(2013, 9, 'teenth', 'Monday')` | `new Date(2013, 8, 16)` (`2013-09-16`) |

## Determinism & Timestamp Normalization

Both `configlet sync` and `prepare('practice/meetup')` are deterministic. When comparing two independent temporary regenerations, any generated timestamp headers (such as ISO-8601 timestamps) are normalized before diffing; in practice, `meetup.spec.js`, `.meta/tests.toml`, and `.docs/instructions.md` produce identical content across both temporary copies with all 95 cases preserved.
