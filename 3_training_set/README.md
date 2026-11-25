# Training data

**File:** `labeled_training_set.csv` (3,000 rows: 486 template, 2,514 not)

**What it's for:** training the classifier. Use `pattern` as the input and `label` as the answer.

**One row:**

| id | pattern | example | tool | repos | band | lines | label | adjudicated |
|---|---|---|---|---|---|---|---|---|
| t250 | `## product shape` | `## Product Shape` | root_bare | 23 | 20+ | 36 | template | True |

- `pattern`: the cleaned line (lowercase, numbers → `<n>`, `[...]` and `` `...` `` → `<x>`)
- `example`: a real original line
- `repos`: how many repos the pattern appears in
- `label`: `template` or `not`, given by the agents

How this data was made (code, intermediate files, agent logs): [how_it_was_made/](how_it_was_made/)
