# Hints

## Contract & Specification Walkthrough for `nucleotide-count`

The `countNucleotides` function takes a DNA strand string and computes the occurrence counts of the four canonical DNA nucleotides: Adenine (`A`), Cytosine (`C`), Guanine (`G`), and Thymine (`T`).

### JavaScript Output Representation & Ordering Requirement

- The return value must be a single string containing the four counts separated by a single space: `"<A> <C> <G> <T>"`.
- The nucleotide ordering is fixed: Adenine (`A`) first, Cytosine (`C`) second, Guanine (`G`) third, and Thymine (`T`) fourth.
- Any character other than `A`, `C`, `G`, or `T` is invalid and must throw `new Error('Invalid nucleotide in strand')`.

### Input / Output Walkthrough for Selected Cases

1. **`empty strand` (`""`)**
   - **Input:** `""`
   - **Analysis:** A strand of length 0 contains zero occurrences of each nucleotide ($A=0, C=0, G=0, T=0$). It contains no invalid characters.
   - **Expected Outcome:** `'0 0 0 0'`

2. **`can count one nucleotide in single-character input` (`"G"`)**
   - **Input:** `"G"`
   - **Analysis:** The strand contains exactly one Guanine. The counts for $A$, $C$, and $T$ are 0, while $G$ is 1.
   - **Expected Outcome:** `'0 0 1 0'`

3. **`strand with repeated nucleotide` (`"GGGGGGG"`)**
   - **Input:** `"GGGGGGG"` (length 7)
   - **Analysis:** All 7 characters are Guanine. $A=0, C=0, G=7, T=0$.
   - **Expected Outcome:** `'0 0 7 0'`

### Decision Table

| Input Condition | Sample Input | Expected Outcome | Output Representation | Contract Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Empty strand** | `""` | `'0 0 0 0'` | Space-delimited string | Valid; all four counts evaluate to `0` |
| **Single nucleotide** | `"G"` | `'0 0 1 0'` | Space-delimited string | Fixed `A C G T` ordering maintained |
| **Repeated nucleotide** | `"GGGGGGG"` | `'0 0 7 0'` | Space-delimited string | Only matching nucleotide increments; others stay `0` |
| **Mixed valid strand** | `"AGCTTTTC..."` | `'20 12 17 21'` | Space-delimited string | Counts every valid nucleotide in sequence |
| **Invalid characters** | `"AGXXACT"` | Throws `Error` | Exception: `'Invalid nucleotide in strand'` | Rejects any strand containing non-`A/C/G/T` characters |

### Behavior Outside the Exercise Contract

- **Case sensitivity:** The canonical specification defines nucleotides exclusively as uppercase `'A'`, `'C'`, `'G'`, and `'T'`. Lowercase characters (e.g., `'a'`, `'g'`) are not recognized as valid nucleotides and throw `'Invalid nucleotide in strand'`.
- **Non-string or missing arguments:** The test suite only invokes `countNucleotides` with string arguments. Behavior for non-string types (`null`, `undefined`, numbers) is left unspecified by the track specification; implementations should avoid imposing unnecessary type coercion or custom error hierarchies beyond the specified `Error('Invalid nucleotide in strand')`.
- **Ordering format:** No trailing or leading spaces are allowed; exactly three space separators delimit the four integer counts.
