# Maintenance Notes: `word-search`

## Mutation-Driven Regression Check (`searchHorizontally`)

### Documented Mutant

In a temporary copy of `exercises/practice/word-search/.meta/proof.ci.js`, `getCoords` inside `searchHorizontally` was mutated by dropping `- 1` from the inclusive end-column calculation:

- **Original (`exercises/practice/word-search/.meta/proof.ci.js`):**
  ```javascript
  const getCoords = () => [
    [rowIndex + 1, startCol],
    [rowIndex + 1, startCol + word.length - 1],
  ];
  ```
- **Mutant (off-by-one inclusive end column):**
  ```javascript
  const getCoords = () => [
    [rowIndex + 1, startCol],
    [rowIndex + 1, startCol + word.length],
  ];
  ```

### Rejecting Test Case

- **Rejecting Jest test:** `'Should locate a word written left to right'` (`exercises/practice/word-search/word-search.spec.js`)
- **Canonical UUID (`.meta/tests.toml`):** `6b22bcc5-6cbf-4674-931b-d2edbff73132` (`"Should locate one word written left to right"`)
- **Behavior on anchored cases:**
  - `'Should accept an initial game grid'` -> **passes** on both original and mutant (only checks `instanceof WordSearch`).
  - `'Can accept a target search word'` -> **passes** on both original and mutant (`glasnost` is absent, returning `{ glasnost: undefined }`).
  - `'Should locate a word written left to right'` (`grid = ['clojurermt']`, `word = 'clojure'`) -> **passes** on original (`{ start: [1, 1], end: [1, 7] }`), **rejected** on mutant (`{ start: [1, 1], end: [1, 8] }`).

### Smallest Diagnostic Input

Under the specification, the smallest horizontal input that distinguishes the mutant from the contract is a 1-row, 2-character grid:

- **Input:** `new WordSearch(['ab']).find(['ab'])`
- **Expected:** `{ ab: { start: [1, 1], end: [1, 2] } }`
- **Mutant output:** `{ ab: { start: [1, 1], end: [1, 3] } }` (column `3` is past the 2-column grid boundary)
