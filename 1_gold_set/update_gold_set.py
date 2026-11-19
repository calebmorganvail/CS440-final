"""
Apply our template definition to the labeled lines: keep only patterns in 2+ repos.

  In : 1_gold_set/gold_set_final.csv every line we labeled by hand (200, incl. 1-repo lines), never changed
  Out: 1_gold_set/gold_set.csv     the gold set every script uses: the same rows, labels and decisions,
                                   minus lines whose pattern appears in fewer than MIN_REPOS repos

Repo counts are recounted from the data, so the filter always matches common.MIN_REPOS.
Ids are kept, so prediction files made for the 200 lines still line up.

Run from the repo folder:  python 1_gold_set/update_gold_set.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import MIN_REPOS, load_patterns  # noqa: E402

FOLDER = Path("1_gold_set")

labeled = pd.read_csv(FOLDER / "gold_set_final.csv", keep_default_na=False, dtype=str)
repos = labeled.pattern.map(load_patterns().set_index("pattern").repos)
assert repos.notna().all(), "a labeled pattern is missing from the data"
labeled["repos"] = repos.astype(int)

gold = labeled[labeled.repos >= MIN_REPOS]
gold.to_csv(FOLDER / "gold_set.csv", index=False)

dropped = labeled[labeled.repos < MIN_REPOS]
print(f"Labeled lines: {len(labeled)}. Kept {len(gold)} (in {MIN_REPOS}+ repos), dropped {len(dropped)}.")
print(f"Gold set: {(gold.final == 'template').sum()} template, {(gold.final == 'not').sum()} not")
print(f"Dropped lines that had been labeled template: {(dropped.final == 'template').sum()}")
for _, row in dropped[dropped.final == "template"].iterrows():
    print(f"  id {row.id}: {row.pattern}")
print(f"\nSaved -> {FOLDER / 'gold_set.csv'}")
