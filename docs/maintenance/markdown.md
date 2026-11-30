# Canonical Case Rationale: exercises/practice/markdown

This document maps all 18 canonical test UUIDs for the `markdown` exercise
to their descriptions, inclusion status, and any rationale for exclusions.

## UUID → Test Case Mapping

| # | UUID | Description | Included | Rationale |
|---|------|-------------|----------|-----------|
| 1 | `e75c8103-a6b8-45d9-84ad-e68520545f6e` | parses normal text as a paragraph | ✅ Yes | — |
| 2 | `69a4165d-9bf8-4dd7-bfdc-536eaca80a6a` | parsing italics | ✅ Yes | — |
| 3 | `ec345a1d-db20-4569-a81a-172fe0cad8a1` | parsing bold text | ✅ Yes | — |
| 4 | `51164ed4-5641-4909-8fab-fbaa9d37d5a8` | mixed normal, italics and bold text | ✅ Yes | — |
| 5 | `ad85f60d-0edd-4c6a-a9b1-73e1c4790d15` | with h1 header level | ✅ Yes | — |
| 6 | `d0f7a31f-6935-44ac-8a9a-1e8ab16af77f` | with h2 header level | ✅ Yes | — |
| 7 | `9df3f500-0622-4696-81a7-d5babd9b5f49` | with h3 header level | ✅ Yes | — |
| 8 | `50862777-a5e8-42e9-a3b8-4ba6fcd0ed03` | with h4 header level | ✅ Yes | — |
| 9 | `ee1c23ac-4c86-4f2a-8b9c-403548d4ab82` | with h5 header level | ✅ Yes | — |
| 10 | `13b5f410-33f5-44f0-a6a7-cfd4ab74b5d5` | with h6 header level | ✅ Yes | — |
| 11 | `6dca5d10-5c22-4e2a-ac2b-bd6f21e61939` | with h7 header level | ❌ No | Reimplemented by `81c0c4db` as "h7 header level is a paragraph" with a clearer description. The JavaScript implementation correctly treats `#######` as paragraph text, not a header, since HTML only supports h1–h6. The reimplementation preserves this behavior. |
| 12 | `81c0c4db-435e-4d77-860d-45afacdad810` | h7 header level is a paragraph | ✅ Yes | Reimplements `6dca5d10`. Clearer description of the same expected behavior. |
| 13 | `25288a2b-8edc-45db-84cf-0b6c6ee034d6` | unordered lists | ✅ Yes | — |
| 14 | `7bf92413-df8f-4de8-9184-b724f363c3da` | With a little bit of everything | ✅ Yes | — |
| 15 | `0b3ed1ec-3991-4b8b-8518-5cb73d4a64fe` | with markdown symbols in the header text that should not be interpreted | ✅ Yes | — |
| 16 | `113a2e58-78de-4efa-90e9-20972224d759` | with markdown symbols in the list item text that should not be interpreted | ✅ Yes | — |
| 17 | `e65e46e2-17b7-4216-b3ac-f44a1b9bcdb4` | with markdown symbols in the paragraph text that should not be interpreted | ✅ Yes | — |
| 18 | `f0bbbbde-0f52-4c0c-99ec-be4c60126dd4` | unordered lists close properly with preceding and following lines | ✅ Yes | — |

## Summary

- **Total canonical cases:** 18
- **Included:** 17
- **Excluded:** 1 (UUID `6dca5d10`, reimplemented by `81c0c4db`)

## Exclusion Details

### UUID `6dca5d10-5c22-4e2a-ac2b-bd6f21e61939` — "with h7 header level"

**Status:** Excluded (`include = false`)

**Reason:** This test was reimplemented by UUID `81c0c4db-435e-4d77-860d-45afacdad810`
("h7 header level is a paragraph") with a clearer description.

The original test case expected `#######` (7 hash marks) to be treated as paragraph text
rather than a header element, since HTML only defines header levels h1–h6. The
reimplementation (`81c0c4db`) preserves exactly the same expected behavior but uses a
more descriptive test name that makes the intent obvious: the input is rendered as a
paragraph, not a header.

The JavaScript reference solution (`proof.ci.js`) handles this correctly by checking
`p1.length > 6` and wrapping the entire match in a `<p>` tag when the hash count
exceeds 6.
