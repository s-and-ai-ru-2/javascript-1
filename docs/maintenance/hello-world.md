# Maintenance: Hello World (`exercises/practice/hello-world`)

## Specification Contract

- **Exercise:** `exercises/practice/hello-world`
- **Canonical UUID:** `af9ffe10-dc13-42d8-a742-e7bdafac449d`
- **Track Test Identifier:** `Say Hi!`
- **Function Contract:** `hello()` takes zero arguments and returns the exact string `'Hello, World!'`.
- **String Characteristics:** 13 ASCII characters; starts with uppercase `'Hello'`, followed by a comma (`,`) at index 5, a single space (` `) at index 6, uppercase `'World'` from index 7 to 11, and concludes with an exclamation mark (`!`) at index 12.

## Reference Implementation

- **File:** `exercises/practice/hello-world/.meta/proof.ci.js`
- **Implementation:**
  ```javascript
  export const hello = () => 'Hello, World!';
  ```
- **Execution:** Passes all test cases in `hello-world.spec.js` (1/1 passed).

## Deliberate Mutant

### Mutant Construction

To analyze test sensitivity under a mutation-driven regression workflow, a small and deliberate output construction defect was introduced into a scratch copy of the reference implementation:

```javascript
export const hello = () => 'Hello World!';
```

### Mistaken Assumption

The mutant models a common mistake made by learners and novice programmers: omitting the formal comma separator in direct address salutations. In informal usage and colloquial greetings, phrases like "Hello World" are often written without punctuation. Learners frequently assume that the greeting consists merely of two words joined by a whitespace character (`"Hello" + " " + "World!"`).

### Mutation Validity

Changing only whitespace within code syntax, variable names, or quotes (e.g. `'Hello, World!'` vs `"Hello, World!"`) represents a formatting change and is not a valid behavioral mutation. In contrast, altering the output construction by dropping the comma character changes the runtime return value from a 13-character string to a 12-character string (`"Hello World!"`), creating an observable behavioral regression against the specification contract.

## Rejecting Test Case & Verification

### Test Identification

- **Test Name:** `Say Hi!`
- **UUID:** `af9ffe10-dc13-42d8-a742-e7bdafac449d`
- **Test File:** `exercises/practice/hello-world/hello-world.spec.js`
- **Assertion:**
  ```javascript
  expect(hello()).toEqual('Hello, World!');
  ```

### Inputs and Outcomes

- **Smallest Diagnostic Input:** `hello()` (0 arguments; empty argument list allowed by specification).
- **Expected Return Value:** `'Hello, World!'`
- **Reference Output:** `'Hello, World!'` → **PASS** (`✓ Say Hi!`)
- **Mutant Output:** `'Hello World!'` → **FAIL** (`✕ Say Hi!`)

### Jest Failure Diagnostic Diff

```text
  ● Hello World › Say Hi!

    expect(received).toEqual(expected) // deep equality

    - Expected  - 1
    + Received  + 1

    - Hello, World!
    + Hello World!

      4 | describe('Hello World', () => {
      5 |   test('Say Hi!', () => {
    > 6 |     expect(hello()).toEqual('Hello, World!');
        |                     ^
```

## Suite Evaluation and Proposed Diagnostic

The existing test suite successfully detects and rejects the mutant via strict equality comparison (`toEqual`). The current suite does not miss this defect.

To help learners diagnose this exact mistaken assumption without revealing the complete solution string, diagnostic hints have been added to `exercises/practice/hello-world/.docs/hints.md`. The hints explain the punctuation requirement and offer length/character boundary checks (`hello().length === 13`, `hello()[5] === ','`) for debugging.

## Learner Stub Status

- **File:** `exercises/practice/hello-world/hello-world.js`
- **Current Content:**
  ```javascript
  export function hello() {
    return 'Goodbye, Mars!';
  }
  ```
- **Status:** Unsolved learner skeleton. Fails `Say Hi!` with exit code 1 as expected.
