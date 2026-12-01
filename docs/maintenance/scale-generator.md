# Maintenance Notes: `scale-generator`

## Complexity & Scaling Study (`Scale`)

### Domain & Input Size Definition

`Scale` in `exercises/practice/scale-generator/.meta/proof.ci.js` operates over the Western 12-pitch chromatic system:

- **Fixed tables (`constructor`):** `notes.sharp` ($12$ pitches), `notes.flat` ($12$ pitches), `sharpStart` ($14$ tonics), and `steps` ($3$ entries: `m: 1`, `M: 2`, `A: 3`).
- **Input size $N$:** Number of interval symbols in `intervals` (`N = intervals.length`). `chromatic()` fixes `intervals = 'mmmmmmmmmmm'` ($N = 11$, returning $12$ notes), while `interval(intervals)` returns $N + 1$ notes. Within a single ascending octave ($\sum \text{steps} \le 12$), $N$ is bounded by $1 \le N \le 12$.

### Operation Count & Branch Table (Fixed-Domain Bound)

For a given `tonic` and interval string of length $N$:

| Input Case (Spec)                                  | Input Size ($N$) | `sharpStart.includes` Checks (Worst / Actual) | `accidental.indexOf` Comparisons | `generateScale` Step Lookups (`map`) | Output Length ($N + 1$) |
| :------------------------------------------------- | :--------------- | :-------------------------------------------- | :------------------------------- | :----------------------------------- | :---------------------- |
| Pentatonic (`new Scale('A').interval('MMAMA')`)    | `5`              | `14` max / `3` (`'A'` at index 2)             | `1` (`'A'` at index 0)           | `5`                                  | `6`                     |
| Major (`new Scale('C').interval('MMmMMMm')`)       | `7`              | `14` max / `13` (`'C'` at index 12)           | `4` (`'C'` at index 3)           | `7`                                  | `8`                     |
| Chromatic (`new Scale('C').chromatic()`, `N = 11`) | `11`             | `14` max / `13` (`'C'` at index 12)           | `4` (`'C'` at index 3)           | `11`                                 | `12`                    |

Because the chromatic table ($12$ pitches) and `sharpStart` ($14$ tonics) are constant size, constructor work is **$O(1)$** (at most $14 + 12 = 26$ array element checks), and `generateScale(intervals)` is **$O(N)$** time and **$O(N)$** output space — which is bounded by $O(1)$ for single-octave musical scales ($N \le 12$).

### Algorithm Cost vs. Process Startup & Compilation

Measured on Node `v26.13.1` across 7 warmed repetitions of 5,000 calls per repetition (with specification assertions verified before any timing):

- **Pentatonic ($N = 5$, `new Scale('A').interval('MMAMA')`):** median `160 ns/call`
- **Major ($N = 7$, `new Scale('C').interval('MMmMMMm')`):** median `173 ns/call`
- **Chromatic ($N = 11$, `new Scale('C').chromatic()`):** median `219 ns/call`
- **Bare Node process startup + module load (separate 5-run median):** `70.14 ms` (~320,000× larger than a single `Scale` call)

Run `python3 work/R53-T045/check.py` to reproduce the exact operation counts, 7-repetition median timings (asserting specification correctness before timing), and Node process-startup separation in `work/R53-T045/evidence.md`.

### Limits of Conclusion

- Within the exercise's musical domain ($1 \le N \le 12$), in-process algorithm execution takes sub-microsecond time and is negligible compared to Node.js process startup and module compilation overhead (tens of milliseconds).
- Calling `chromatic()` or `interval()` mutates `this.index` in place on the `Scale` instance, so each measurement constructs a fresh `new Scale(tonic)` as specified by the test suite.
- For synthetic arbitrarily long `intervals` strings ($N \gg 12$), `split('')` and `map(...)` scale linearly as $O(N)$ time and $O(N)$ memory, wrapping around the 12-note array via `% 12`.
