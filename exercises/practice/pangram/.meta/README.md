# Maintainer File Map for `pangram`

Maps maintained files in `exercises/practice/pangram/.meta/config.json`, explains runner discovery, and distinguishes tracked source files from generated artifacts.

## Metadata File Manifest (`.meta/config.json`)

The `files` object declares paths relative to `exercises/practice/pangram/`:

- `files.solution`: `["pangram.js"]` -> `exercises/practice/pangram/pangram.js` (learner starter stub; must remain unsolved).
- `files.test`: `["pangram.spec.js"]` -> `exercises/practice/pangram/pangram.spec.js` (Jest test suite).
- `files.example`: `[".meta/proof.ci.js"]` -> `exercises/practice/pangram/.meta/proof.ci.js` (maintained reference solution).
- `files.editor`: optional array of extra editor files; when present, every entry must resolve inside `exercises/practice/pangram/`.

All declared entries under `solution`, `test`, `example`, and `editor` must be relative paths without `..` traversal, resolve inside `exercises/practice/pangram/`, and exist on disk.

## How the Runner Finds `pangram.spec.js` and `.meta/proof.ci.js`

1. **Test discovery (`exercises/practice/pangram/pangram.spec.js`):** Running `npm test -- --watchAll=false` executes `corepack pnpm jest` from `package.json`. Jest reads `jest.config.js` (`projects: ['<rootDir>']`, `testMatch: ['**/?(*.)+(spec|test).[jt]s?(x)']`), matching `pangram.spec.js` while ignoring `node_modules`.
2. **Reference execution (`exercises/practice/pangram/.meta/proof.ci.js`):** `pangram.spec.js` imports `{ isPangram } from './pangram'`. Jest does not execute `.meta/proof.ci.js` directly; CI and `work/R53-T038/check.py` parse `files.example` and `files.solution` from `.meta/config.json`, copy the exercise (including dotfiles) into a temporary directory, copy `.meta/proof.ci.js` over `pangram.js` in that copy, enable `xtest` cases, and run Jest.

## Tracked Source vs. Generated Artifacts

- **Maintained tracked files:** `pangram.js`, `pangram.spec.js`, `.meta/config.json`, `.meta/proof.ci.js`, `.meta/tests.toml`, `.meta/README.md`, `.docs/instructions.md`, `.docs/introduction.md`, `package.json`, `jest.config.js`, `babel.config.js`, `eslint.config.mjs`, `.npmrc`, `.gitignore`, `LICENSE`, and `.approaches/`.
- **Generated / local artifacts (gitignored):** `/node_modules`, `/package-lock.json`, `/yarn.lock`, `/bin/configlet`, `/bin/configlet.exe`, and temporary test reports.
