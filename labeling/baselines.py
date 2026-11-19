"""
Simple baselines that only count repos, as prediction files for the gold set.

  all_candidates : every line in the gold set is template (each is in 2+ repos by definition)
  exact          : template if the exact line (lowercased) appears in >= 5 repos   (main.py section 5)
  masked         : template if its masked pattern appears in >= 5 repos           (main.py section 6)

Writes labeling/predictions/<name>.csv (columns id,prediction), the format every method uses.

Run from the repo folder:  python labeling/baselines.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import exact, load_lines  # noqa: E402

FOLDER = Path("labeling")
THRESHOLD = 5  # repos needed for the exact / masked baselines

lines = load_lines()
exact_repos = lines.assign(key=lines.line.map(exact)).groupby("key").repo_name.nunique()
masked_repos = lines.groupby("pattern").repo_name.nunique()

gold = pd.read_csv(FOLDER / "gold_set.csv", keep_default_na=False, dtype=str)

# exact: the gold line's real example, matched exactly. masked: the gold pattern itself.
predictions = {
    "all_candidates": pd.Series(True, index=gold.index),
    "exact": gold.example.map(exact).map(exact_repos).fillna(0) >= THRESHOLD,
    "masked": gold.pattern.map(masked_repos).fillna(0) >= THRESHOLD,
}
for name, is_template in predictions.items():
    out = pd.DataFrame({"id": gold.id, "prediction": is_template.map({True: "template", False: "not"})})
    out.to_csv(FOLDER / "predictions" / f"{name}.csv", index=False)
    print(f"Saved -> labeling/predictions/{name}.csv  ({(out.prediction == 'template').sum()} template)")
