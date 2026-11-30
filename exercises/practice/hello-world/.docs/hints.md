# Hints

## General

- The `hello` function should return a [`string`][string-type] greeting when invoked with no arguments.
- Pay close attention to exact punctuation, spacing, and capitalization in the output string.

## Punctuation and Formatting

- In formal English orthography, direct address salutations require a comma immediately following the greeting word, before the addressee.
- A common mistaken assumption is omitting the comma separator (for example, constructing `"Hello World!"` instead of including the comma).
- Ensure that the greeting word and the addressee are separated by both a comma and a single space.

## Diagnostic Checks

- You can verify your function's return value against the specification contract by checking:
  - Return type: `typeof hello() === 'string'`
  - Total length: `hello().length === 13`
  - Separator punctuation: `hello()[5] === ','` and `hello()[6] === ' '`
  - Terminal punctuation: `hello().endsWith('!') === true`

[string-type]: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String
