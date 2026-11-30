# Hints

## Counting Set Bits (Population Count)

Eliud's chicken coop encodes the number of eggs as the count of `1` bits (set bits or population count) in the binary representation of a non-negative integer.

## Worked Examples

1. **`0 eggs` (input: `0`)**
   - Binary representation: `0`
   - Active bits: None
   - Result: `0`

2. **`1 egg` (input: `16`)**
   - Base-2 expansion: $16 = 2^4 = 10000_2$
   - Active bits: exactly one set bit at position 4
   - Result: `1`

3. **`4 eggs` (input: `89`)**
   - Base-2 expansion: $89 = 64 + 16 + 8 + 1 = 2^6 + 2^4 + 2^3 + 2^0 = 1011001_2$
   - Active bits: bits at positions 0, 3, 4, 6 are `1`
   - Result: `4`

## Implementation Approaches & Trade-offs

Two distinct implementation strategies satisfy the `eggCount` contract:

1. **Binary String Conversion with Array Reduction**
   - **How it works:** Uses `displayValue.toString(2)` to generate the base-2 string representation, converts or spreads the characters into an iterable, and reduces or filters for `'1'` characters.
   - **Trade-off:** Highly declarative and readable in modern JavaScript. However, it allocates an intermediate string and an array of character elements proportional to $\lfloor\log_2 n\rfloor + 1$, adding garbage collection overhead for repeated queries.

2. **Numeric Bitwise Extraction & Right-Shift Loop**
   - **How it works:** Operates directly on the numeric value using bitwise operations: tests the least significant bit (`n & 1`) in a loop and shifts right (`n >>>= 1`) until `n === 0`. Alternatively, Brian Kernighan's algorithm clears the lowest set bit (`n = n & (n - 1)`) in exactly as many iterations as there are set bits.
   - **Trade-off:** Operates with $O(1)$ auxiliary memory without allocating any intermediate strings or arrays. Execution is fast and mirrors processor bitwise instructions. Note that JavaScript bitwise operators coerce operands to 32-bit integers, which fits standard JavaScript integers up to $2^{31} - 1$.
