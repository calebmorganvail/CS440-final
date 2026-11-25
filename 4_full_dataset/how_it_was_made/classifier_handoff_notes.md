# The full dataset, ready for the classifier

The full SpecMine v1.0, cleaned and filtered exactly like the gold set and the training set:
every line of 4+ characters, cleaned with `common.masked`, and only patterns in 2+ repos.

| File | One row per | Columns |
|---|---|---|
| `patterns.parquet` | pattern in 2+ repos (1,023,351) | `pattern_id, pattern, example, tool, repos, lines, in_gold, in_training` |
| `specs.parquet` | spec (470,795) | `spec_id, repo, tool, spec_role, author_login, author_type, owner_type, n_lines` |
| `spec_patterns.parquet` | spec × pattern (7.4M) | `spec_id, pattern_id, count` |

`patterns.parquet` has the same columns as `3_training_set/labeled_training_set.csv` (minus `label`),
so a model trained on that file runs on it directly. `in_gold` marks the 148 gold-set patterns,
`in_training` the 3,000 training patterns.

## Classify everything

1. Predict a label for every row of `patterns.parquet`.
2. Save `pattern_id,label` (`template` / `not`, one row per pattern) as CSV or Parquet,
   e.g. `4_full_dataset/pattern_labels.csv`.
3. Run:
   ```bash
   python 4_full_dataset/apply_labels.py --labels 4_full_dataset/pattern_labels.csv
   ```

This writes `results/`: the share of template lines for every spec (`spec_ratios.parquet`) and
the comparison by tool, author type and owner type (`by_*.csv`, median per repo first).
Lines whose pattern is in one repo only count as not template.
