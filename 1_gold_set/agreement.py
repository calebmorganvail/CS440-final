"""
How much do our two labelers agree?

Reads the two labeled sheets (only the lines in the gold set, i.e. patterns in 2+ repos) and prints:
  - the percentage of rows where A and B gave the same label
  - Cohen's kappa (agreement corrected for chance; 0.61-0.80 = "substantial")
  - every row where they disagree

Run from the repo folder:  python 1_gold_set/agreement.py
"""

from pathlib import Path

import pandas as pd

FOLDER = Path("1_gold_set")


def read(sheet):
    labels = pd.read_csv(FOLDER / sheet, keep_default_na=False, dtype=str, encoding="utf-8-sig")
    return labels.set_index("id").label.str.strip().str.lower()


def cohens_kappa(a, b):
    """Observed agreement, corrected for the agreement two random labelers would reach."""
    observed = (a == b).mean()
    expected = sum((a == label).mean() * (b == label).mean() for label in set(a) | set(b))
    return (observed - expected) / (1 - expected)


gold_ids = pd.read_csv(FOLDER / "gold_set.csv", dtype=str).id
a = read("gold_set_labeler_A.csv").loc[gold_ids]
b = read("gold_set_labeler_B.csv").loc[gold_ids]

both = (a != "") & (b != "")
print(f"Rows labeled by both: {both.sum()} of {len(a)}")
if (~both).any():
    print(f"Still blank: ids {list(a.index[~both])}")

agree = (a[both] == b[both]).mean()
kappa = cohens_kappa(a[both], b[both])
print(f"\nAgreement:     {agree:.1%}")
print(f"Cohen's kappa: {kappa:.2f}")

sheet = pd.read_csv(FOLDER / "gold_set_labeler_A.csv", keep_default_na=False, dtype=str, encoding="utf-8-sig")
differ = both & (a != b)
print(f"\nRows where A and B disagree: {differ.sum()}\n")
for row_id in a.index[differ]:
    pattern = sheet.loc[sheet.id == row_id, "pattern"].iloc[0]
    print(f"  {row_id:>4}  A={a[row_id]:<9} B={b[row_id]:<9} {pattern[:60]}")
