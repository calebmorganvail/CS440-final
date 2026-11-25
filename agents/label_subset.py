"""
Label a new set of lines (the training set) with the agent team.

These are the same agents that were scored against the gold set: this script imports
agents/run_agents.py and uses its prompts, labeling guide, model, batch size and team setup
(labeler A and labeler B separately, the adjudicator only where they disagree).
It changes nothing about how they label; it only points them at a different input file.

Input: a CSV with columns id, pattern, example, tool (an optional repos column is checked too).
Checked before any model call:
  - ids are unique and nothing is blank
  - no pattern is one of the 200 hand-labeled gold-set lines (1_gold_set/gold_set_final.csv)
  - if there is a repos column, every pattern appears in 2+ repos (our template definition)

Writes next to the input file:  <input>_labels.csv
  id, label (the team's final label), label_A, reason_A, label_B, reason_B, adjudicated
Progress is saved every CHUNK lines; if a run stops, run the same command again to continue.
Every prompt and raw answer is saved in runs/<timestamp>-<name>/ next to the input file.

Run from the repo folder:
  python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --mock          # fake agents, free
  python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --backend cli   # the real run
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

import run_agents as agents  # the same agents as the gold-set runs, unchanged

CHUNK = 200       # lines per chunk (the size of one gold-set run); progress is saved after each
MIN_REPOS = 2     # same as common.MIN_REPOS


def check(lines):
    """Stop before spending anything if the input breaks the rules."""
    problems = []
    if missing := {"id", "pattern", "example", "tool"} - set(lines.columns):
        problems.append(f"missing columns {sorted(missing)}")
    else:
        if lines.id.duplicated().any():
            problems.append(f"{lines.id.duplicated().sum()} duplicate ids")
        if (lines[["id", "pattern"]] == "").any().any():
            problems.append("blank id or pattern")
        gold = pd.read_csv(agents.GOLD_SET / "gold_set_final.csv", keep_default_na=False, dtype=str)
        if overlap := set(lines.pattern) & set(gold.pattern):
            problems.append(f"{len(overlap)} gold-set patterns, e.g. {sorted(overlap)[:3]}")
        if "repos" in lines.columns and (pd.to_numeric(lines.repos) < MIN_REPOS).any():
            problems.append(f"{(pd.to_numeric(lines.repos) < MIN_REPOS).sum()} patterns in fewer than {MIN_REPOS} repos")
    if problems:
        raise SystemExit("Input not usable:\n  " + "\n  ".join(problems))
    if "repos" not in lines.columns:
        print(f"Note: no repos column, so the {MIN_REPOS}+ repos rule could not be checked.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True, help="CSV of lines to label")
    parser.add_argument("--backend", choices=["api", "cli"], default="api")
    parser.add_argument("--model", default=agents.DEFAULT_MODEL, help="model used for every agent call")
    parser.add_argument("--mock", action="store_true", help="fake agents, no model needed")
    args = parser.parse_args()
    backend = "mock" if args.mock else args.backend
    model = "none (mock)" if args.mock else args.model
    name = ("mock_" if args.mock else "") + args.input.stem + "_labels"
    out = args.input.with_name(name + ".csv")

    lines = pd.read_csv(args.input, keep_default_na=False, dtype=str)
    check(lines)
    done = set(pd.read_csv(out, dtype=str).id) if out.exists() else set()
    rows = [r for r in lines[["id", "pattern", "example", "tool"]].to_dict("records") if r["id"] not in done]

    guide = (agents.GOLD_SET / "HOW_TO_LABEL.md").read_text()
    labeler = (agents.AGENTS / "labeler.md").read_text().replace("{GUIDE}", guide)
    adjudicator = (agents.AGENTS / "adjudicator.md").read_text().replace("{GUIDE}", guide)

    log_dir = args.input.parent / "runs" / (datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{name}")
    log_dir.mkdir(parents=True)
    info = {"name": name, "input": str(args.input), "backend": backend, "model": model,
            "batch_size": agents.BATCH_SIZE, "lines": len(lines), "already_labeled": len(done),
            "started": datetime.now().isoformat()}
    (log_dir / "run_info.json").write_text(json.dumps(info, indent=2))
    print(f"Input: {args.input}  ({len(lines)} lines, {len(done)} already labeled, {len(rows)} to go)")
    print(f"Backend: {backend}   model: {model}   logs: {log_dir}\n")

    adjudicated = 0
    for k, start in enumerate(range(0, len(rows), CHUNK)):
        chunk = rows[start:start + CHUNK]
        a = agents.run_agent(f"c{k}_labeler_A", labeler, chunk, backend, model, log_dir, mock_as="A")
        b = agents.run_agent(f"c{k}_labeler_B", labeler, chunk, backend, model, log_dir, mock_as="B")
        disputed = [dict(r, label_A=a[r["id"]]["label"], reason_A=a[r["id"]].get("reason", ""),
                         label_B=b[r["id"]]["label"], reason_B=b[r["id"]].get("reason", ""))
                    for r in chunk if a[r["id"]]["label"] != b[r["id"]]["label"]]
        decided = agents.run_agent(f"c{k}_adjudicator", adjudicator, disputed, backend, model, log_dir,
                                   mock_as="adjudicator") if disputed else {}
        adjudicated += len(disputed)
        ids = [r["id"] for r in chunk]
        pd.DataFrame({"id": ids,
                      "label": [decided.get(i, a[i])["label"] for i in ids],
                      "label_A": [a[i]["label"] for i in ids], "reason_A": [a[i].get("reason", "") for i in ids],
                      "label_B": [b[i]["label"] for i in ids], "reason_B": [b[i].get("reason", "") for i in ids],
                      "adjudicated": [i in decided for i in ids]}
                     ).to_csv(out, mode="a", header=not out.exists(), index=False)
        print(f"Saved {len(done) + start + len(chunk)}/{len(lines)} -> {out}\n")

    info.update(finished=datetime.now().isoformat(), calls=agents.COST["calls"], adjudicated=adjudicated,
                total_cost_usd=round(agents.COST["total_cost_usd"], 4))
    (log_dir / "run_info.json").write_text(json.dumps(info, indent=2))
    labels = pd.read_csv(out, dtype=str)
    print(f"Done: {len(labels)} lines labeled, {(labels.label == 'template').sum()} template.")
    if agents.COST["total_cost_usd"]:
        print(f"Cost of this run (reported by the CLI): ${agents.COST['total_cost_usd']:.2f}")


if __name__ == "__main__":
    main()
