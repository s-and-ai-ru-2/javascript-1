# Hints

## JavaScript Language-Specific Guidance: Boolean Coercion in Boundary Guards

In the flower-field exercise, calculating adjacent flower counts requires inspecting up to 8 surrounding neighbor cells (`DELTAS`). A critical implementation challenge in JavaScript is safely handling boundary checks without triggering runtime exceptions.

### Language Construct: Boolean Coercion (Truthiness vs. Falsiness)

In `.meta/proof.ci.js`, the boundary guard is defined as:

```javascript
function adjacentSquareIsOnBoard(board, x, d) {
  return board[x + d[0]];
}
```

When used inside `DELTAS.filter((d) => adjacentSquareIsOnBoard(board, x, d))`, `Array.prototype.filter` tests the truthiness of the return value via JavaScript boolean coercion:

1. **In-bounds row lookup:**
   When row index `x + d[0]` is within the array bounds (`0 <= x + d[0] < board.length`), `board[x + d[0]]` returns an array reference. In JavaScript, all object references—including arrays—are **truthy**:
   ```javascript
   const board = [[' ', '*']];
   console.log(Boolean(board[0])); // Output: true
   ```
   **Expected output:** `true`

2. **Out-of-bounds row lookup:**
   When row index `x + d[0]` is out of bounds (such as `-1` or `board.length`), array indexing returns `undefined`. In JavaScript, `undefined` is one of the falsy primitives (`Boolean(undefined) === false`):
   ```javascript
   const board = [[' ', '*']];
   console.log(Boolean(board[-1])); // Output: false
   ```
   **Expected output:** `false`

### The Contrasting Pitfall: Chained Property Access on Falsy Values

JavaScript does not throw errors when accessing non-existent array indices directly; it returns `undefined`. However, chaining property access on `undefined` immediately throws an unrecoverable `TypeError`:

```javascript
const board = [[' ', '*']];

// Pitfall: Evaluating board[x + d[0]][y + d[1]] directly without the row guard:
// When x + d[0] is -1: board[-1] is undefined, so board[-1][0] crashes:
// TypeError: Cannot read properties of undefined (reading '0')
```

Because `adjacentSquareIsOnBoard` filters out falsy row lookups first, subsequent column lookups `board[x + d[0]][y + d[1]] === '*'` are guaranteed to operate on an existing array. If the column index `y + d[1]` is out of bounds, `row[y + d[1]]` evaluates to `undefined`, and `undefined === '*'` safely evaluates to `false` without throwing.

Additionally, in `countAdjacentFlowers(inputBoard, x, y) || ' '`, numeric `0` is falsy in JavaScript, so `0 || ' '` evaluates to `' '`, cleanly mapping zero-adjacent flower counts to space characters.

### Language References
- [MDN: Truthy](https://developer.mozilla.org/en-US/docs/Glossary/Truthy)
- [MDN: Type coercion](https://developer.mozilla.org/en-US/docs/Glossary/Type_coercion)
- [MDN: Array.prototype.filter()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/filter)

## Handled Edge Cases

- **`handles no rows`:** An empty board (`[]`) contains no row entries and returns `[]` immediately.
- **`handles no columns`:** A board with empty strings (`['']`) has height 1 and width 0, returning `['']`.
- **`handles no flowers`:** An all-space board (`['   ', '   ', '   ']`) has zero adjacent flowers at all positions and returns identical spaces.
