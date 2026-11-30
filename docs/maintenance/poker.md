# Maintainer File Map for `poker`

Maps maintained files in `exercises/practice/poker/.meta/config.json`, explains runner discovery, and distinguishes tracked source files from generated artifacts.

## Metadata File Manifest (`.meta/config.json`)

The `files` object declares paths relative to `exercises/practice/poker/`:

- `files.solution`: `["poker.js"]` -> `exercises/practice/poker/poker.js` (learner starter stub; must remain unsolved).
- `files.test`: `["poker.spec.js"]` -> `exercises/practice/poker/poker.spec.js` (Jest test suite).
- `files.example`: `[".meta/proof.ci.js"]` -> `exercises/practice/poker/.meta/proof.ci.js` (maintained reference solution).
- `files.editor`: optional array of extra editor files; when present, every entry must resolve inside `exercises/practice/poker/`.

All declared entries under `solution`, `test`, `example`, and `editor` must be relative paths without `..` parent traversal, resolve inside `exercises/practice/poker/`, and exist on disk.

## How the Runner Finds `poker.spec.js` and `.meta/proof.ci.js`

1. **Test discovery (`exercises/practice/poker/poker.spec.js`):** Running `npm test -- --watchAll=false` executes `corepack pnpm jest` from `package.json`. Jest reads `jest.config.js` (`projects: ['<rootDir>']`, `testMatch: ['**/?(*.)+(spec|test).[jt]s?(x)']`), matching `poker.spec.js` while ignoring `node_modules`.
2. **Reference execution (`exercises/practice/poker/.meta/proof.ci.js`):** `poker.spec.js` imports `{ bestHands } from './poker'`. Jest does not execute `.meta/proof.ci.js` directly; CI and `work/R53-T048/check.py` parse `files.example` and `files.solution` from `.meta/config.json`, copy the exercise (including dotfiles) into a temporary directory, substitute `.meta/proof.ci.js` over `poker.js` in that copy, enable `xtest` cases, and run Jest.

## Reproducible Validation Command

To validate the `config.json` schema, verify path resolution, test deliberate failure fixtures, and run all 37 test cases against the reference in an isolated temporary environment:

```bash
python3 tools/course_checks/r53-t048.py
# or
python3 work/R53-T048/check.py
```

## Tracked Source vs. Generated Artifacts

- **Maintained tracked files:** `poker.js`, `poker.spec.js`, `.meta/config.json`, `.meta/proof.ci.js`, `.meta/tests.toml`, `.docs/instructions.md`, `.docs/introduction.md`, `package.json`, `jest.config.js`, `babel.config.js`, `eslint.config.mjs`, `.npmrc`, `.gitignore`, `LICENSE`.
- **Generated / local artifacts (gitignored):** `/node_modules`, `/package-lock.json`, `/pnpm-lock.yaml`, `/yarn.lock`, `/bin/configlet`, `/bin/configlet.exe`, and temporary test execution directories.
