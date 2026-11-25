# How the training set was made

`../labeled_training_set.csv` was made in four steps. 

Requirements: the full SpecMine v1.0 from Zenodo (`specs.jsonl.gz`), Python with `pandas`, `pyarrow` and `duckdb`, and the Claude Code CLI for step 3.

## Step 1. Clean every line and count repos per pattern

Script: `make_training_set.py`

```bash
python 3_training_set/how_it_was_made/make_training_set.py --specs <SpecMine>/specs.jsonl.gz
```

- Splits all 470,795 specs into lines and keeps lines of 4+ characters (39,715,695 lines).
- Cleans each line the same way as the gold set (`masked()` in `common.py`): lowercase, numbers become `<n>`, text in brackets or backticks becomes `<x>`.
- Counts how many repos each cleaned line (pattern) appears in. Of 24,127,947 patterns, 1,023,203 appear in 2+ repos and are not one of the 200 gold-set patterns.
- Output: `data/full/lines/` and `data/full/candidates.parquet` (not in git, about 2 GB).

## Step 2. Draw the sample

Script: `make_training_set.py` (the same command; it continues from step 1)

- Draws 3,000 patterns at random (seed 2027): 750 from each repo band (2, 3-4, 5-19, 20+ repos).
- No tool fills more than a third of a band.
- Output: `training_set.csv` and `sampling_summary.csv`.

## Step 3. Label the sample with the agents

Script: `agents/label_subset.py` (the same agents that were compared with the human labels in `2_agents_vs_humans/`)

```bash
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --backend cli
```

- Two labelers label every pattern separately, and an adjudicator decides where they disagree. Model: `claude-sonnet-5-5`.
- Result: 486 template, 2,514 not. The labelers agreed on 96.7% (kappa 0.88); the adjudicator decided 99 patterns. 20 minutes, $15.06.
- Output: `training_set_labels.csv` (final label plus each labeler's label and reason) and `runs/` (every prompt and answer).

## Step 4. Join the sample and the labels

Script: `join_labels.py`

```bash
python 3_training_set/how_it_was_made/join_labels.py
```

- Output: `../labeled_training_set.csv`, the file the classifier is trained on.

## Other files

- `sampling_rules.md`: the rules the sample had to follow.
