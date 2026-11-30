# Hints

## JavaScript: converting to BigInt

The reference solution uses explicit type conversion with `BigInt()`.
A `Number` cannot represent every integer above
`Number.MAX_SAFE_INTEGER`, but a `BigInt` can.

```js
const asNumber = 2 ** 53 + 1;
const asBigInt = BigInt(2) ** BigInt(53) + BigInt(1);

console.log(String(asNumber));
console.log(String(asBigInt));
```

Expected output:

```text
9007199254740992
9007199254740993
```

Pitfall: convert before calculating. `BigInt(2 ** 53 + 1)` is too late,
because the `Number` has already lost the final `1`.

Reference: [BigInt on MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/BigInt)