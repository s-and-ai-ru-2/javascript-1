# Reference Complexity Study: exercises/practice/book-store

## Input Size Definition

- **Basket size ($n$):** Number of books in the input array `books` passed to `cost(books)`.
- **Group size ($k$):** Number of distinct book titles in a single discounted group passed to `groupCost(size)`, bounded by $1 \le k \le 5$ because the problem domain defines a 5-book series (`DISCOUNTS = [1, 0.95, 0.9, 0.8, 0.75]`).

## Cost of `groupCost(size)`

In `exercises/practice/book-store/.meta/proof.ci.js`:

```js
const groupCost = (size) => size * BOOK_PRICE * DISCOUNTS[size - 1];
```

`groupCost` is **$O(1)$ time and $O(1)$ space** across its entire supported domain ($1 \le \text{size} \le 5$):

| Operation | Count per Call | Notes |
|---|---|---|
| Subtraction (`size - 1`) | 1 | Computes 0-based index into `DISCOUNTS` |
| Array index (`DISCOUNTS[size - 1]`) | 1 | Fixed 5-element lookup table |
| Multiplication (`*`) | 2 | `size * BOOK_PRICE * discount` |
| **Total** | **4** | Constant regardless of basket size $n$ |

## Measured Algorithm Timings (`cost(books)`)

While `groupCost` itself is $O(1)$, overall `cost(books)` calls `calculate` recursively across distinct group sizes (`size = Object.keys(volumes).length` down to `2`).

Measurements were taken in-process in Node.js (`v26.13.1`, `process.hrtime.bigint()`) **after** asserting correctness on every input and completing a 200-iteration warmup, isolating algorithm work from Node.js process startup and JIT compilation:

| Case | Basket Size ($n$) | Expected Cost | Repetitions (Batch = 500) | Median Time per Call |
|---|---|---|---|---|
| `single_book` (`[1]`) | 1 | 800 | 7 | 117 ns |
| `five_different` (`[1, 2, 3, 4, 5]`) | 5 | 3000 | 7 | 4,888 ns |
| `two_of_each` (`[1, 1, 2, 2, 3, 3, 4, 4, 5, 5]`) | 10 | 6000 | 7 | 46,573 ns |

## Limit of Conclusion

- `groupCost` is strictly $O(1)$ only within the 5-title problem domain (`1 <= size <= 5`); passing `size < 1` or `size > 5` indexes outside `DISCOUNTS` and produces `NaN`.
- The superlinear growth from $n = 1$ (117 ns) to $n = 10$ (46,573 ns) comes from the recursive branching and object/array allocations in `calculate`, `removeMostFrequent`, and `collectionFromGroup`, not from `groupCost`.
