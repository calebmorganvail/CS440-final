"""
Make the blind labeling sheets (the "gold set").

Draws 200 random line patterns from the 500-repo sample, mixed across how
widely they repeat, and writes one identical sheet per labeler. The sheets
do NOT show how many repos a line appears in, so the labeling is blind.

Already run, kept as a record of how the 200 lines were drawn. Do NOT run it again:
it overwrites the labeled sheets. The 60 lines from the "1 repo" group are no longer
used (our template definition needs 2+ repos); 1_gold_set/update_gold_set.py removes them.
"""

import gzip
import json
import re
from pathlib import Path

import pandas as pd

DATA = Path("data/specmine_500")
OUT = Path("1_gold_set")
SEED = 2027
MIN_LINE_LENGTH = 4

# How many patterns to draw from each group (by number of repos the line appears in).
GROUPS = {"1 repo": (1, 1, 60), "2-4 repos": (2, 4, 60), "5+ repos": (5, 10**9, 80)}


def masked(line):
    """Same normalization as common.py: lowercase, squash spaces, hide filled-in values."""
    line = re.sub(r"\s+", " ", line.strip().lower())
    line = re.sub(r"\[[^\]]*\]", "<x>", line)
    line = re.sub(r"`[^`]*`", "<x>", line)
    return re.sub(r"\d+", "<n>", line)


# 1. Every line of every spec, with its masked pattern.
rows = []
with gzip.open(DATA / "specs.jsonl.gz", "rt") as f:
    for spec in map(json.loads, f):
        for line in spec["content"].splitlines():
            if len(line.strip()) >= MIN_LINE_LENGTH:
                rows.append((spec["repo_name"], spec["spec_tool"], line.strip(), masked(line)))
lines = pd.DataFrame(rows, columns=["repo_name", "tool", "line", "pattern"])

# 2. One row per pattern: how many repos it appears in.
patterns = lines.groupby("pattern").repo_name.nunique().rename("repos").reset_index()

# 3. Random draw from each group (fixed seed, so anyone gets the same sheet).
picked = []
for name, (low, high, n) in GROUPS.items():
    group = patterns[patterns.repos.between(low, high)]
    picked.append(group.sample(n, random_state=SEED).assign(group=name))
gold = pd.concat(picked).sample(frac=1, random_state=SEED).reset_index(drop=True)  # shuffle
gold.insert(0, "id", range(1, len(gold) + 1))

# For each picked pattern: its most common original line and most common tool.
chosen = lines[lines.pattern.isin(gold.pattern)].groupby("pattern")
gold["example"] = gold.pattern.map(chosen.line.agg(lambda s: s.mode().iloc[0]))
gold["tool"] = gold.pattern.map(chosen.tool.agg(lambda s: s.mode().iloc[0]))

# 4. Answer key (repo counts, kept for later analysis) and the blind sheets.
gold[["id", "pattern", "repos", "group"]].to_csv(OUT / "gold_set_key.csv", index=False)
sheet = gold[["id", "pattern", "example", "tool"]].assign(label="", note="")
for labeler in ["A", "B"]:
    sheet.to_csv(OUT / f"gold_set_labeler_{labeler}.csv", index=False)

print(f"Wrote {len(sheet)} patterns: " + ", ".join(f"{n} ({k})" for k, (_, _, n) in GROUPS.items()))
