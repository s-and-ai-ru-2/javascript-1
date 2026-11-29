# Hints

## Mapping Alphabetical Rank to Garden Columns

Each student owns **4 cups**: 2 consecutive cups in the window row (row `0`) and 2 consecutive cups directly behind them in the second row (row `1`).

When the student roster is sorted alphabetically (`0`-indexed rank $i$):

- First row columns: `2 * i` and `2 * i + 1`
- Second row columns: `2 * i` and `2 * i + 1`
- Returned order: `[row0[2 * i], row0[2 * i + 1], row1[2 * i], row1[2 * i + 1]]`

## Worked Examples

1. **`garden with single student` (`'RC\nGG'`, student `'Alice'`)**
   - `'Alice'` is at sorted index `0`, so her slice is columns `0..1` (`slice(0, 2)`).
   - Row `0` (`'RC'`) gives `'R'` (`'radishes'`) and `'C'` (`'clover'`).
   - Row `1` (`'GG'`) gives `'G'` (`'grass'`) and `'G'` (`'grass'`).
   - Result: `['radishes', 'clover', 'grass', 'grass']`.

2. **`different garden with single student` (`'VC\nRC'`, student `'Alice'`)**
   - `'Alice'` is again at sorted index `0` (columns `0..1`).
   - Row `0` (`'VC'`) gives `'V'` (`'violets'`) and `'C'` (`'clover'`).
   - Row `1` (`'RC'`) gives `'R'` (`'radishes'`) and `'C'` (`'clover'`).
   - Result: `['violets', 'clover', 'radishes', 'clover']`.

3. **`garden with two students` (`'VVCG\nVVRC'`, student `'Bob'`)**
   - With the default roster sorted alphabetically, `'Alice'` occupies index `0` (columns `0..1`) and `'Bob'` occupies index `1` (columns `2..3`, via `slice(2, 4)`).
   - Row `0` (`'VVCG'.slice(2, 4)` $\rightarrow$ `'CG'`) gives `'C'` (`'clover'`) and `'G'` (`'grass'`).
   - Row `1` (`'VVRC'.slice(2, 4)` $\rightarrow$ `'RC'`) gives `'R'` (`'radishes'`) and `'C'` (`'clover'`).
   - Result: `['clover', 'grass', 'radishes', 'clover']`.

## Implementation Approaches & Trade-offs

Two distinct designs satisfy the `Garden` contract:

1. **Eager Precomputation into a Student Lookup Map**
   - **How it works:** Sorts the student list during construction, parses the diagram into decoded plant rows, and pre-populates a dictionary mapping every student name to their 4-plant array upfront.
   - **Trade-off:** `plants(student)` becomes an $O(1)$ property lookup, which is ideal when querying many students repeatedly on a fixed garden. However, constructing the garden allocates decoded arrays for every student in the roster upfront—even when only one or two students are ever queried—and calling `students.sort()` directly without copying (`[...students].sort()`) mutates the caller's input array.

2. **Non-Mutating Roster Copy with Lazy Slice-on-Query**
   - **How it works:** Stores the two raw row strings (`diagram.split('\n')`) and a shallow sorted copy of the student names (`[...students].sort()`) in the constructor without building a `plots` map or decoding unused columns. Inside `plants(student)`, locates the student's rank `i` via `indexOf`, slices the 2-character window `[2 * i, 2 * i + 2)` from each row, and maps only those 4 characters.
   - **When it is clearer & memory/work trade-off:** Keeping the raw row strings and slicing 2 characters per row avoids allocating an intermediate 2D matrix of decoded plant names or a full `plots` dictionary, and copying before sorting prevents side effects on caller-supplied `students` arrays. In exchange, each `plants(student)` call performs an $O(S)$ `indexOf` scan across the roster (for $S$ students) and allocates a fresh 4-element array on every call rather than reusing a precomputed dictionary entry.
