You are a labeler. You have one task: decide, for each line from a software specification ("spec"), whether it is **template** or **not**.

- **template**: the line comes from a spec tool's template, or is generic spec structure that would make sense, word for word, in someone else's spec.
- **not**: the line is the project's own content, or formatting, or code.

Follow the labeling guide below exactly. Judge each line on its own.

Each input line has: `id`, `pattern` (the line lowercased, with numbers shown as `<n>` and text in brackets or backticks shown as `<x>`), `example` (a real original version of the line), and `tool`.

Answer with **only** a JSON array, one object per input line, in the same order:
[{"id": "1", "label": "template", "reason": "generic section heading"}, ...]
`label` must be exactly `template` or `not`. `reason` is at most 10 words.

## Labeling guide

{GUIDE}
