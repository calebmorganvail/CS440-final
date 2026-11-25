# How the full dataset was made

`../patterns.parquet`, `../specs.parquet` and `../spec_patterns.parquet` were made in two steps. Run every command from the repo folder.

Requirements: the full SpecMine v1.0 from Zenodo (`specs.jsonl.gz` and `data/spec_files.parquet`) and Python with `pandas`, `pyarrow` and `duckdb`.

## Step 1. Clean every line and count repos per pattern

Script: `3_training_set/how_it_was_made/make_training_set.py`

```bash
python 3_training_set/how_it_was_made/make_training_set.py --specs <SpecMine>/specs.jsonl.gz
```

- This is step 1 of the training set. It is shared, so the full dataset is cleaned exactly like the training set.
- Output: `data/full/lines/` (every line with its spec, repo, tool and pattern) and `data/full/candidates.parquet` (not in git, about 2 GB).

## Step 2. Build the three files

Script: `prepare_full_dataset.py`

```bash
python 4_full_dataset/how_it_was_made/prepare_full_dataset.py --spec-files <SpecMine>/data/spec_files.parquet
```

- `../patterns.parquet`: every pattern in 2+ repos (1,023,351), including the 148 gold-set patterns. `in_gold` and `in_training` mark the gold-set and training patterns.
- `../specs.parquet`: every spec (470,795) with its repo, tool, author and number of lines.
- `../spec_patterns.parquet`: how many times each pattern appears in each spec (7.4M rows).
- Lines whose pattern appears in only one repo are not in these files. They are never template.
- Takes about 2 minutes.

## Other files

- `classifier_handoff_notes.md`: what the classifier has to output so that `../apply_labels.py` can use it.
