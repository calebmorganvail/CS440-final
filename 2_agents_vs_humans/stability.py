"""
How stable are the agents across repeated runs?

Compares the final (team) labels of every real agent run in 2_agents_vs_humans/predictions/
(files named <name>_team.csv, mock runs excluded) and prints, for each pair of runs,
how often they agree and Cohen's kappa, plus how many lines changed label in any run.
It does not look at the gold labels; use 2_agents_vs_humans/evaluate.py for accuracy.

Run from the repo folder, after two or more runs:
  python agents/run_agents.py --backend cli --name agent_run2
  python agents/run_agents.py --backend cli --name agent_run3
  python 2_agents_vs_humans/stability.py
"""

from itertools import combinations
from pathlib import Path

import pandas as pd

PREDICTIONS = Path("2_agents_vs_humans/predictions")


def kappa(a, b):
    observed = (a == b).mean()
    expected = sum((a == label).mean() * (b == label).mean() for label in ("template", "not"))
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


runs = {}
for path in sorted(PREDICTIONS.glob("*_team.csv")):
    if path.name.startswith("mock_"):
        continue
    labels = pd.read_csv(path, keep_default_na=False, dtype=str).set_index("id").prediction
    runs[path.name.removesuffix("_team.csv")] = labels

if len(runs) < 2:
    raise SystemExit(f"Need at least two runs, found {list(runs)}. Run run_agents.py again with --name.")

table = pd.DataFrame(runs)
print(f"Runs compared: {', '.join(runs)}  ({len(table)} lines each)\n")
for first, second in combinations(runs, 2):
    a, b = table[first], table[second]
    print(f"  {first} vs {second}: agreement {(a == b).mean():.1%}, kappa {kappa(a, b):.2f}")

changed = table.nunique(axis=1) > 1
print(f"\nLines that got a different label in at least one run: {changed.sum()} of {len(table)}")
for line_id in table.index[changed]:
    print(f"  id {line_id}: " + ", ".join(f"{run}={table.at[line_id, run]}" for run in runs))
