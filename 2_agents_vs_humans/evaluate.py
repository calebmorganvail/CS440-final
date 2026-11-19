"""
Score every method against the gold set.

  Answer key : 1_gold_set/gold_set.csv (140 lines in 2+ repos, `final` = template / not)
  Methods    : every CSV in 2_agents_vs_humans/predictions/, columns id,prediction (template / not)
               e.g. the baselines (baselines.py) and agent runs (agents/run_agents.py)

Prints precision, recall and F1 for each method, overall and per group
(how many repos the line appears in), and saves 2_agents_vs_humans/results.csv.

Run from the repo folder:  python 2_agents_vs_humans/evaluate.py          (add --mock to include mock_* test files)
"""

import sys
from pathlib import Path

import pandas as pd

GOLD_SET = Path("1_gold_set")
FOLDER = Path("2_agents_vs_humans")
GROUPS = ["2-4 repos", "5+ repos"]


def scores(truth, predicted):
    """Precision, recall, F1 for the class 'template', plus accuracy."""
    tp = ((predicted == "template") & (truth == "template")).sum()
    fp = ((predicted == "template") & (truth == "not")).sum()
    fn = ((predicted == "not") & (truth == "template")).sum()
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "accuracy": (predicted == truth).mean()}


gold = pd.read_csv(GOLD_SET / "gold_set.csv", keep_default_na=False, dtype=str)
print(f"Gold set: {len(gold)} lines, {(gold.final == 'template').sum()} template, "
      f"{(gold.final == 'not').sum()} not\n")

rows = []
for path in sorted((FOLDER / "predictions").glob("*.csv")):
    if path.name.startswith("mock_") and "--mock" not in sys.argv:
        continue  # fake agents, only for testing the pipeline
    predicted = pd.read_csv(path, keep_default_na=False, dtype=str).set_index("id").prediction.str.strip().str.lower()
    if set(gold.id) - set(predicted.index):
        print(f"Skipping {path.name}: it doesn't have a prediction for every gold id")
        continue
    predicted = gold.id.map(predicted)
    row = {"method": path.stem, **scores(gold.final, predicted)}
    for group in GROUPS:
        part = gold.group == group
        row[f"recall {group}"] = scores(gold.final[part], predicted[part])["recall"]
    rows.append(row)

results = pd.DataFrame(rows).set_index("method").sort_values("f1", ascending=False)
print(results.round(2).to_string())
results.round(4).to_csv(FOLDER / "results.csv")
print(f"\nSaved -> {FOLDER / 'results.csv'}")
