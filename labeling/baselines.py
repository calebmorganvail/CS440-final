"""
The two simple methods from main.py, as prediction files for the gold set.

  exact  : a line is template if the exact line (lowercased) appears in >= 5 repos  (main.py section 5)
  masked : a line is template if its masked pattern appears in >= 5 repos          (main.py section 6)

Writes labeling/predictions/exact.csv and labeling/predictions/masked.csv
(columns id,prediction), the same format every other method uses.

Run from the repo folder:  python labeling/baselines.py
"""

import gzip
import json
import re
from pathlib import Path

import pandas as pd

DATA = Path("data/specmine")
FOLDER = Path("labeling")
MIN_REPOS = 5
MIN_LINE_LENGTH = 4


def exact(line):
    return re.sub(r"\s+", " ", line.strip().lower())


def masked(line):
    """Same normalization as main.py and make_gold_set.py."""
    line = exact(line)
    line = re.sub(r"\[[^\]]*\]", "<x>", line)
    line = re.sub(r"`[^`]*`", "<x>", line)
    return re.sub(r"\d+", "<n>", line)


# How many repos each exact line and each masked pattern appears in.
exact_repos, masked_repos = {}, {}
with gzip.open(DATA / "specs.jsonl.gz", "rt") as f:
    for spec in map(json.loads, f):
        for line in spec["content"].splitlines():
            if len(line.strip()) >= MIN_LINE_LENGTH:
                exact_repos.setdefault(exact(line), set()).add(spec["repo_name"])
                masked_repos.setdefault(masked(line), set()).add(spec["repo_name"])

gold = pd.read_csv(FOLDER / "gold_set_final.csv", keep_default_na=False, dtype=str)

# exact: the gold line's real example, matched exactly. masked: the gold pattern itself.
predictions = {
    "exact": gold.example.map(lambda line: len(exact_repos.get(exact(line), ())) >= MIN_REPOS),
    "masked": gold.pattern.map(lambda pattern: len(masked_repos.get(pattern, ())) >= MIN_REPOS),
}
for name, is_template in predictions.items():
    out = pd.DataFrame({"id": gold.id, "prediction": is_template.map({True: "template", False: "not"})})
    out.to_csv(FOLDER / "predictions" / f"{name}.csv", index=False)
    print(f"Saved -> labeling/predictions/{name}.csv  ({(out.prediction == 'template').sum()} template)")
