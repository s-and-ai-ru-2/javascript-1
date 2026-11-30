# Mutation-Driven Regression: exercises/practice/leap

## Reference Implementation Contract

In `exercises/practice/leap/.meta/proof.ci.js`:

```js
export const isLeap = (year) =>
  year % 400 === 0 || (year % 4 === 0 && year % 100 !== 0);
```

## Deliberate Mutant

Omitting the `year % 400 === 0` exception produces:

```js
export const isLeap = (year) =>
  year % 4 === 0 && year % 100 !== 0;
```

## Rejecting Test Case

- **Rejecting Test ID:** `42ee56ad-d3e6-48f1-8e3f-c84078d916fc` (`year divisible by 400 in leap year`)
- **Input:** `2000` (and also `2400` in `57902c77-6fe9-40de-8302-587b5c27121e`; smallest positive year in the domain is `400`)
- **Expected Behavior:** `isLeap(2000)` returns `true` because `2000 % 400 === 0`.
- **Mutant Behavior:** `isLeap(2000)` returns `false` because `2000 % 100 !== 0` is `false`, so the suite rejects the mutant.
- **Passing Baseline Cases:** `2015` (`6466b30d`), `1970` (`ac227e82`), `1996` (`4fe9b84c`) all pass under both the reference and the mutant, proving that only the `400`-divisibility test cases distinguish this bug.
