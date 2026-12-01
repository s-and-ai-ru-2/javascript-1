# Hints

## Coordinate Contract (`[row, column]`)

- Coordinates returned by `WordSearch.find(words)` are **1-based** (`[1, 1]` is the top-left letter) and **inclusive** of both the first letter (`start`) and the last letter (`end`).
- For a horizontal left-to-right match starting at 1-based column `startCol`, the last letter is at column `startCol + word.length - 1` (subtracting `1` avoids an off-by-one column past the end of the word).
- For a right-to-left horizontal match, `start` still points to the first letter of the target word (higher column index) and `end` points to the last letter (lower column index).
- If a word is not present in the grid, map its key to `undefined`.

## Small Diagnostic Input

Test your inclusive end-column calculation with the minimal horizontal grid `['ab']`:

```javascript
new WordSearch(['ab']).find(['ab']);
// Expected: { ab: { start: [1, 1], end: [1, 2] } }
```

If your result returns `end: [1, 3]`, you are adding `word.length` without subtracting `1` for the inclusive endpoint.
