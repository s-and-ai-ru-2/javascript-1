# Hints

## Choosing an approach

You can guess the middle of a range, square it, and discard the half
that cannot contain the root. For 81:

| low | high | middle | middle squared | next move |
|-----|------|--------|----------------|-----------|
| 1   | 81   | 41     | 1681           | go lower  |
| 1   | 40   | 20     | 400            | go lower  |
| 1   | 19   | 10     | 100            | go lower  |
| 1   | 9    | 5      | 25             | go higher |
| 6   | 9    | 7      | 49             | go higher |
| 8   | 9    | 8      | 64             | go higher |
| 9   | 9    | 9      | 81             | found     |

Trade-off: this is easier to follow than building the root bit by bit,
but it needs a multiplication at every step.