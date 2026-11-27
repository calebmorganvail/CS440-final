"""
Build ONE complete labels file: a label for every pattern in 4_full_dataset/patterns.parquet.

apply_labels.py needs a label for every pattern. The classifier only labels the eligible
patterns, so the gold and training patterns must get their labels from the sources that
already decided them:

  eligible (in_gold False, in_training False)  -> classifier output (final_labeled_patterns.csv)
  in_training True                              -> training labels (labeled_training_set.csv)
  in_gold True                                  -> gold labels (gold_set_final.csv, column final)

Matching is by the pattern text. Every row is matched exactly once, and the script stops if
a flagged row has no label, a label is in two sources, or a label is not template/not.
Output columns: pattern_id,label,confidence  (confidence is 1.0 for training and gold labels).

Run from the repo folder:
  python 4_full_dataset/build_complete_labels.py
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

ALLOWED = {"template", "not"}


def fail(message):
    sys.exit(f"ERROR: {message}")


def read_labels(path, text_col, label_col):
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    df[label_col] = df[label_col].str.strip().str.lower()
    bad = sorted(set(df[label_col]) - ALLOWED)
    if bad:
        fail(f"{path} has invalid labels: {bad}")
    conflicts = df.groupby(text_col)[label_col].nunique()
    conflicts = conflicts[conflicts > 1]
    if len(conflicts):
        fail(f"{path} gives two labels to the same pattern, e.g. {list(conflicts.index[:3])}")
    return df.drop_duplicates(subset=text_col)[[text_col, label_col]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--parquet", type=Path, default=Path("4_full_dataset/patterns.parquet"))
    parser.add_argument("--classifier", type=Path, default=Path("5_predictions_and_conclusions/final_labeled_patterns.csv"))
    parser.add_argument("--training", type=Path, default=Path("3_training_set/labeled_training_set.csv"))
    parser.add_argument("--gold", type=Path, default=Path("1_gold_set/gold_set_final.csv"))
    parser.add_argument("--out", type=Path, default=Path("5_predictions_and_conclusions/complete_labels.csv"))
    args = parser.parse_args()

    for path in (args.parquet, args.classifier, args.training, args.gold):
        if not path.is_file():
            fail(f"Cannot find {path}")

    full = pd.read_parquet(args.parquet, columns=["pattern_id", "pattern", "in_gold", "in_training"])
    if full.pattern_id.duplicated().any():
        fail("patterns.parquet has duplicate pattern_id values")
    for flag in ("in_gold", "in_training"):
        if full[flag].isna().any() or full[flag].dtype != bool:
            fail(f"patterns.parquet column {flag} must be a non-null boolean")
    is_gold, is_train = full.in_gold, full.in_training
    eligible = ~(is_gold | is_train)

    # 1. Classifier labels: must cover exactly the eligible patterns
    clf = pd.read_csv(args.classifier, dtype={"pattern_id": "int64"})
    clf["label"] = clf["label"].str.strip().str.lower()
    if not set(clf.label) <= ALLOWED:
        fail(f"classifier file has invalid labels: {sorted(set(clf.label) - ALLOWED)}")
    if clf.pattern_id.duplicated().any():
        fail("classifier file has duplicate pattern_id values")
    clf_ids = set(clf.pattern_id)
    elig_ids = set(full.loc[eligible, "pattern_id"])
    if clf_ids != elig_ids:
        fail(f"classifier file covers {len(clf_ids):,} patterns, but there are {len(elig_ids):,} eligible "
             f"patterns; {len(elig_ids - clf_ids):,} eligible patterns are missing and "
             f"{len(clf_ids - elig_ids):,} extra IDs are not eligible")
    clf_part = clf[["pattern_id", "label", "confidence"]].assign(source="classifier")

    # 2. Training labels: matched by pattern text to the in_training rows
    train = read_labels(args.training, "pattern", "label")
    train_rows = full.loc[is_train, ["pattern_id", "pattern"]]
    matched = train_rows.merge(train, on="pattern", how="left")
    if matched["label"].isna().any():
        fail(f"{int(matched['label'].isna().sum())} in_training patterns have no training label, "
             f"e.g. {matched.loc[matched['label'].isna(), 'pattern'].head(3).tolist()}")
    if len(matched) != len(train_rows):
        fail("some training patterns match more than one row in patterns.parquet")
    train_part = matched[["pattern_id", "label"]].assign(confidence=1.0, source="training")

    # 3. Gold labels: matched by pattern text to the in_gold rows
    gold = read_labels(args.gold, "pattern", "final")
    gold_rows = full.loc[is_gold, ["pattern_id", "pattern"]]
    matched = gold_rows.merge(gold.rename(columns={"final": "label"}), on="pattern", how="left")
    if matched["label"].isna().any():
        fail(f"{int(matched['label'].isna().sum())} in_gold patterns have no gold label, "
             f"e.g. {matched.loc[matched['label'].isna(), 'pattern'].head(3).tolist()}")
    gold_part = matched[["pattern_id", "label"]].assign(confidence=1.0, source="gold")

    # 4. Combine and check: one row per pattern, no overlaps
    combined = pd.concat([clf_part, train_part, gold_part], ignore_index=True)
    if combined.pattern_id.duplicated().any():
        fail("some patterns are labeled by more than one source")
    if set(combined.pattern_id) != set(full.pattern_id):
        fail(f"combined labels cover {len(set(combined.pattern_id)):,} patterns; patterns.parquet has {len(full):,}")

    out = combined.sort_values("pattern_id")[["pattern_id", "label", "confidence"]]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_suffix(".csv.tmp")
    out.to_csv(tmp, index=False)
    os.replace(tmp, args.out)

    print(f"Patterns in patterns.parquet: {len(full):,}")
    print(f"  classifier labels: {len(clf_part):,}  (template {int((clf_part.label == 'template').sum()):,})")
    print(f"  training labels:   {len(train_part):,}  (template {int((train_part.label == 'template').sum()):,})")
    print(f"  gold labels:       {len(gold_part):,}  (template {int((gold_part.label == 'template').sum()):,})")
    print(f"  total template:    {int((out.label == 'template').sum()):,} of {len(out):,}")
    print(f"Saved -> {args.out}")


if __name__ == "__main__":
    main()
