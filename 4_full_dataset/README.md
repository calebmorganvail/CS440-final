# Full dataset

**What it's for:** running the trained classifier on everything. Label every row of `patterns.parquet`, save `pattern_id,label`, then run `python 4_full_dataset/apply_labels.py --labels <that file>`.

**`patterns.parquet`**: the classifier's input. Every pattern found in 2+ repos (1,023,351 rows).

| pattern_id | pattern | repos | example | tool | lines | in_gold | in_training |
|---|---|---|---|---|---|---|---|
| 1 | `### functional requirements` | 10311 | `### Functional Requirements` | speckit | 43344 | False | False |

**`specs.parquet`**: every spec (470,795 rows).

| spec_id | repo | tool | spec_role | author_login | author_type | owner_type | n_lines |
|---|---|---|---|---|---|---|---|
| 001097602b0ed355 | cedricziel/sponsorly | openspec | change_proposal | cedricziel | User | User | 14 |

**`spec_patterns.parquet`**: how many times a pattern appears in a spec (7.4M rows).

| spec_id | pattern_id | count |
|---|---|---|
| 00001b3c90f61e5c | 1 | 1 |

How this data was made (code, intermediate files, agent logs): [how_it_was_made/](how_it_was_made/)
