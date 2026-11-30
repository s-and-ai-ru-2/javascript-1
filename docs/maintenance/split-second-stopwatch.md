# Split Second Stopwatch: maintenance

All paths below are relative to `exercises/practice/split-second-stopwatch/`.

## File roles

| Path | Role | Declared in `files` as |
|---|---|---|
| `split-second-stopwatch.js` | Learner stub (must stay unsolved) | `solution` |
| `split-second-stopwatch.spec.js` | Jest tests | `test` |
| `.meta/proof.ci.js` | Reference solution | `example` |
| `.meta/config.json` | Exercise metadata | not listed |
| `.meta/tests.toml` | Auto-generated test list (`configlet sync`) | not listed |
| `.docs/instructions.md` | Exercise instructions | not listed |

No `editor` files are declared.

## How the runner finds the files

1. `scripts/test.mjs` calls the helpers in `scripts/helpers.mjs`, which read
   the `files` object in `.meta/config.json`.
2. The `test` file is copied to
   `tmp_exercises/practice/split-second-stopwatch/`, where `xtest`, `xit` and
   `xdescribe` are enabled.
3. The `example` file `.meta/proof.ci.js` is copied there under the `solution`
   name, so the spec's import `./split-second-stopwatch` loads the reference.
4. Jest finds the spec because its name matches the `.spec.js` pattern in
   `testMatch`.

## Generated artifacts

- `.meta/tests.toml` is generated. Change it through its source.
- `tmp_exercises/` is temporary output from the test runner and is removed
  after a run. Do not commit it.

## Validation

From the repository root:

```shell
python3 tools/course_checks/r53-t028.py
```

To run the reference tests:

```shell
ASSIGNMENT=practice/split-second-stopwatch corepack pnpm node scripts/test.mjs
```