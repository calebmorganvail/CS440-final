# Labeling guide: template or not?

We need a small **ground truth** to measure how accurate each method is (exact match, masking, word embeddings, …). Two of us label the same 200 lines **separately**, so we can also report how much we agree (Cohen's κ).

## What to do

1. Open **your own** sheet: `gold_set_labeler_A.csv` or `gold_set_labeler_B.csv` (Numbers, Excel or Google Sheets).
2. For each row, read `pattern` and `example`, and type in the `label` column:
   - **`template`**: the line comes from a tool's template, or is generic spec structure
   - **`not`**: the line is the project's own content, or formatting
3. Optional: write anything you weren't sure about in `note`.
4. **Don't look at the other person's sheet, and don't discuss rows until both are done.**
5. Save **as CSV** under the same name, and send it back.

## What the columns mean

- `pattern`: the line after cleanup: lowercased, numbers → `<n>`, text in `[brackets]` or `` `backticks` `` → `<x>`.
- `example`: a real, original version of that line.
- `tool`: the spec tool it most often comes from.

## The one question

> **Would this exact line make sense, word for word, in someone else's spec?**
> Yes → `template`. No → `not`.

## Rules

| # | Rule | Examples | Label |
|---|---|---|---|
| 1 | Template headings and generic section names | `## purpose`, `### edge cases`, `## out of scope`, `## <n>. overview` | `template` |
| 2 | Field label with a filled-in value | `**created**: <n>-<n>-<n>`, `**feature branch**: <x>`, `**status**: draft` | `template` |
| 3 | Generic labels and template instructions | `example:`, `none.`, `**request:**`, `action required: the content in this section represents placeholders.` | `template` |
| 4 | Non-English headings: judge by meaning | `## 의존성` ("dependencies") | `template` |
| 5 | Scenario lines: only the keyword is from the tool | `- **when** <x> is called`, `- **then** it returns <x>`, `- **given** <x>` | `not` |
| 6 | Numbered or ID'd requirement items and titles | `- **sc-<n>**: <x>`, `### requirement: error handling`, `#### scenario: empty state` | `not` |
| 7 | Headings naming a specific technology, product or component | `## redis cache`, `### stripe webhooks` | `not` |
| 8 | Mostly `<x>`/`<n>`, so the real content was hidden by cleanup | `- <x>`, `<x>`, `- <x>: <x>`, `### <x>` | `not` |
| 9 | Formatting with no real words | `\|---\|---\|`, `│ │`, `<!--`, code-fence openers like `<x>`json` | `not` |
| 10 | Code | `else:`, `id: string;`, `return <x>;` | `not` |
| 11 | Normal sentences written for the project | `- q: what lifecycle statuses does the catalog expose?` | `not` |

If a row fits none of these, use the one question, and write why in `note`.
