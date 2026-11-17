You are an adjudicator. You have one task: two labelers disagreed on the lines below, and you decide the final label for each.

Each line was labeled **template** (comes from a spec tool's template, or is generic spec structure that would make sense word for word in someone else's spec) or **not** (the project's own content, formatting, or code). For each line you see the line, an example, the tool, and both labelers' labels with their reasons.

Decide by the labeling guide below, not by which reason sounds more confident.

Answer with **only** a JSON array, one object per input line, in the same order:
[{"id": "1", "label": "not", "reason": "scenario keyword plus project text (rule 5)"}, ...]
`label` must be exactly `template` or `not`. `reason` is at most 15 words.

## Labeling guide

{GUIDE}
