# Test Generation & Maintenance: exercises/practice/twelve-days

This document records how test cases, configuration files, and documentation
for `exercises/practice/twelve-days` are maintained and verified in the
Exercism JavaScript track.

## Generated vs. Hand-Maintained Files

The Exercism JavaScript track does **not** use a per-exercise Jinja template or
automated `.spec.js` generator for `twelve-days`. Instead, files are divided
between track-level tooling and hand-maintained exercise files:

| File | Maintained By | Source / Command |
|---|---|---|
| `.meta/tests.toml` | `configlet sync` | Synced from `exercism/problem-specifications` (`canonical-data.json`) |
| `.docs/instructions.md` | `configlet sync` | Synced from `exercism/problem-specifications` |
| `package.json`, `babel.config.js`, `eslint.config.mjs`, `jest.config.js`, `LICENSE`, `.gitignore`, `.npmrc` | `scripts/sync.mjs` | `ASSIGNMENT=practice/twelve-days corepack pnpm node scripts/sync.mjs` |
| `twelve-days.spec.js` | **Hand-maintained** | Written and updated manually to match `.meta/tests.toml` |
| `.meta/proof.ci.js` | **Hand-maintained** | Reference implementation verified in CI |
| `twelve-days.js` | **Hand-maintained** | Learner stub (must remain unsolved) |
| `.meta/config.json` | **Hand-maintained** | Exercise file manifest (`solution`, `test`, `example`) |

## Exact Reproduction & Verification Commands

1. **Sync exercise config files** (from repo root):
   ```sh
   ASSIGNMENT=practice/twelve-days corepack pnpm node scripts/sync.mjs
   ```
2. **Sync canonical test metadata** (requires `bin/fetch-configlet` first):
   ```sh
   ./bin/fetch-configlet
   ./bin/configlet sync --exercise twelve-days --tests include
   ```
3. **Run the exercise test suite against the reference solution** (in a temporary copy with `xtest` enabled):
   ```sh
   CI=true corepack pnpm test
   ```
4. **Run the automated verification check**:
   ```sh
   python3 work/R53-T032/check.py
   python3 tools/course_checks/r53-t032.py
   ```

## Case-to-Output Mapping (Anchor Cases)

| `tests.toml` UUID | `tests.toml` Description | `twelve-days.spec.js` Test Name | Call & Expected Behavior |
|---|---|---|---|
| `c0b5a5e6-c89d-49b1-a6b2-9f523bff33f7` | `first day a partridge in a pear tree` | `verse first day a partridge in a pear tree` | `recite(1)` returns `'On the first day of Christmas my true love gave to me: a Partridge in a Pear Tree.\n'` |
| `1c64508a-df3d-420a-b8e1-fe408847854a` | `second day two turtle doves` | `verse second day two turtle doves` | `recite(2)` returns `'On the second day of Christmas my true love gave to me: two Turtle Doves, and a Partridge in a Pear Tree.\n'` |
| `a919e09c-75b2-4e64-bb23-de4a692060a8` | `third day three french hens` | `verse third day three french hens` | `recite(3)` returns `'On the third day of Christmas my true love gave to me: three French Hens, two Turtle Doves, and a Partridge in a Pear Tree.\n'` |
