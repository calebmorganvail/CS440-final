"""
Join the training set with the agents' labels into one file for the classifier.

  In : 3_training_set/how_it_was_made/training_set.csv          id, pattern, example, tool, repos, band, lines
       3_training_set/how_it_was_made/training_set_labels.csv   id, label, label_A, reason_A, label_B, reason_B, adjudicated
  Out: 3_training_set/labeled_training_set.csv                  id, pattern, example, tool, repos, band, lines, label, adjudicated

`label` is the agent team's final label (template / not). The labelers' separate labels and
reasons stay in training_set_labels.csv.

Run from the repo folder:  python 3_training_set/how_it_was_made/join_labels.py
"""

from pathlib import Path

import pandas as pd

FOLDER = Path("3_training_set")
SOURCE = FOLDER / "how_it_was_made"

lines = pd.read_csv(SOURCE / "training_set.csv", keep_default_na=False, dtype={"id": str})
labels = pd.read_csv(SOURCE / "training_set_labels.csv", keep_default_na=False, dtype={"id": str})

missing = set(lines.id) - set(labels.id)
if missing or labels.id.duplicated().any():
    raise SystemExit(f"Labels incomplete: {len(missing)} ids without a label, "
                     f"{labels.id.duplicated().sum()} duplicate ids. Finish the labeling run first.")

joined = lines.merge(labels[["id", "label", "adjudicated"]], on="id", validate="one_to_one")
joined.to_csv(FOLDER / "labeled_training_set.csv", index=False)
print(f"{len(joined)} patterns: {(joined.label == 'template').sum()} template, {(joined.label == 'not').sum()} not")
print(f"Saved -> {FOLDER / 'labeled_training_set.csv'}")
