"""
A small team of single-task agents labels the gold-set lines.

  Labeler A    labels every line (template / not), in batches
  Labeler B    does the same, separately (never sees A's answers)
  Adjudicator  decides only the lines where A and B disagree

Everything else (batching, merging, saving) is plain Python.
The agents only ever see id, pattern, example and tool, never the gold labels.

Writes:
  2_agents_vs_humans/predictions/<name>_A.csv, _B.csv, _team.csv   (scored by 2_agents_vs_humans/evaluate.py)
  (with --mock: mock_<name>_A.csv etc., so fake results are never mistaken for real ones)
  2_agents_vs_humans/runs/<timestamp>-<name>/   every prompt, raw answer and reason, plus run_info.json
                                    (backend, model, and the run's total cost when the CLI reports it)

Run from the repo folder:
  python agents/run_agents.py --mock                        # no model: fake agents, to test the pipeline
  python agents/run_agents.py --backend cli                 # Claude Code CLI (`claude` installed, signed in)
  python agents/run_agents.py --backend api                 # Anthropic API (ANTHROPIC_API_KEY, pip install anthropic)
  python agents/run_agents.py --backend cli --name agent_run2   # a repeat run, saved under its own name
  python agents/run_agents.py --backend cli --model claude-opus-5-5   # a different model
"""

import argparse
import json
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd

AGENTS = Path("agents")
GOLD_SET = Path("1_gold_set")
PREDICTIONS = Path("2_agents_vs_humans/predictions")
RUNS = Path("2_agents_vs_humans/runs")

DEFAULT_MODEL = "claude-sonnet-5-5"  # pinned for every call; change with --model
BATCH_SIZE = 25
COST = {"total_cost_usd": 0.0, "calls": 0}  # filled in when the CLI reports cost


# ---------------------------------------------------------------------------
# Talking to a model (or pretending to)
# ---------------------------------------------------------------------------
def ask(backend, model, system, user):
    """Send one prompt to the pinned model, return the raw text answer."""
    COST["calls"] += 1
    if backend == "api":
        import anthropic

        client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        reply = client.messages.create(model=model, max_tokens=4096, system=system,
                                       messages=[{"role": "user", "content": user}])
        return reply.content[0].text
    if backend == "cli":
        # Run from an empty temporary folder: in -p mode Claude may read files in its working
        # folder without asking, and the repo contains the gold labels. Here there is nothing to read.
        with tempfile.TemporaryDirectory() as empty:
            result = subprocess.run(["claude", "-p", system + "\n\n" + user,
                                     "--model", model, "--output-format", "json"],
                                    capture_output=True, text=True, check=True, cwd=empty)
        reply = json.loads(result.stdout)  # {"result": "...answer...", "total_cost_usd": ..., ...}
        COST["total_cost_usd"] += reply.get("total_cost_usd") or 0.0
        return reply["result"]
    raise ValueError(backend)


def mock_label(rows, who):
    """Fake agents with simple rules, so the whole pipeline can be tested without a model.
    A and B use slightly different rules on purpose, so the adjudicator has work to do."""
    answers = []
    for row in rows:
        p = row["pattern"]
        words = re.findall(r"[a-z]{3,}", p.replace("<x>", "").replace("<n>", ""))
        keyword = re.search(r"\*\*(when|then|given|and)\*\*|^#+ (scenario|requirement):", p)
        heading = p.startswith("#") and len(words) <= (3 if who == "A" else 4)
        field = re.match(r"^\*\*[^*]+\*\*:? ?(<[xn]>|draft)?", p) is not None and len(words) <= 3
        label = "template" if (heading or field) and not keyword and words else "not"
        if who == "B" and len(words) == 1 and not keyword and not p.startswith(("-", "|", "<")):
            label = "template"  # B also calls short generic one-word lines template
        if who == "adjudicator":
            label = "template" if (heading or field) and not keyword and words and len(words) <= 3 else "not"
        answers.append({"id": row["id"], "label": label, "reason": "mock rule"})
    return json.dumps(answers)


def parse(text, expected_ids):
    """Pull the JSON array out of an answer and check it covers exactly the expected ids."""
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        raise ValueError("no JSON array in the answer")
    answers = {str(a["id"]): a for a in json.loads(match.group(0))}
    missing = set(expected_ids) - set(answers)
    if missing:
        raise ValueError(f"answer is missing ids {sorted(missing)[:5]}")
    for a in answers.values():
        a["label"] = str(a["label"]).strip().lower()
        if a["label"] not in ("template", "not"):
            raise ValueError(f"bad label {a['label']!r} for id {a['id']}")
    return answers


def run_agent(name, instructions, rows, backend, model, log_dir, mock_as=None):
    """One agent, one task: label `rows` in batches. Returns {id: {label, reason}}."""
    results = {}
    for start in range(0, len(rows), BATCH_SIZE):
        batch = rows[start:start + BATCH_SIZE]
        user = "Label these lines:\n\n" + json.dumps(batch, ensure_ascii=False, indent=1)
        ids = [r["id"] for r in batch]
        for attempt in (1, 2):  # one retry if the answer can't be parsed
            text = mock_label(batch, mock_as) if backend == "mock" else ask(backend, model, instructions, user)
            (log_dir / f"{name}_{start:03d}_try{attempt}.txt").write_text(f"{user}\n\n=== ANSWER ===\n{text}")
            try:
                results.update(parse(text, ids))
                break
            except ValueError as error:
                if attempt == 2:
                    raise RuntimeError(f"{name}, batch at row {start}: {error}") from error
        print(f"  {name}: {min(start + BATCH_SIZE, len(rows))}/{len(rows)}")
    return results


def kappa(a, b):
    observed = (a == b).mean()
    expected = sum((a == label).mean() * (b == label).mean() for label in ("template", "not"))
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


def save(name, ids, labels):
    pd.DataFrame({"id": ids, "prediction": [labels[i]["label"] for i in ids]}).to_csv(
        PREDICTIONS / f"{name}.csv", index=False)


# ---------------------------------------------------------------------------
# The pipeline
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["api", "cli"], default="api")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="model used for every agent call")
    parser.add_argument("--name", default="agent", help="name for this run's prediction files")
    parser.add_argument("--mock", action="store_true", help="fake agents, no model needed")
    args = parser.parse_args()
    backend = "mock" if args.mock else args.backend
    model = "none (mock)" if args.mock else args.model
    name = f"mock_{args.name}" if args.mock else args.name

    # Blind input: only what the agents are allowed to see.
    gold = pd.read_csv(GOLD_SET / "gold_set_final.csv", keep_default_na=False, dtype=str)
    rows = gold[["id", "pattern", "example", "tool"]].to_dict("records")
    guide = (GOLD_SET / "HOW_TO_LABEL.md").read_text()
    labeler = (AGENTS / "labeler.md").read_text().replace("{GUIDE}", guide)
    adjudicator = (AGENTS / "adjudicator.md").read_text().replace("{GUIDE}", guide)

    log_dir = RUNS / (datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{name}")
    log_dir.mkdir(parents=True)
    info = {"name": name, "backend": backend, "model": model, "batch_size": BATCH_SIZE,
            "lines": len(rows), "started": datetime.now().isoformat()}
    (log_dir / "run_info.json").write_text(json.dumps(info, indent=2))
    print(f"Run: {name}   backend: {backend}   model: {model}   lines: {len(rows)}   logs: {log_dir}\n")

    # 1. Two labelers, separately.
    a = run_agent("labeler_A", labeler, rows, backend, model, log_dir, mock_as="A")
    b = run_agent("labeler_B", labeler, rows, backend, model, log_dir, mock_as="B")

    # 2. Adjudicator, only for disagreements.
    ids = [r["id"] for r in rows]
    disputed = [dict(r, label_A=a[r["id"]]["label"], reason_A=a[r["id"]].get("reason", ""),
                     label_B=b[r["id"]]["label"], reason_B=b[r["id"]].get("reason", ""))
                for r in rows if a[r["id"]]["label"] != b[r["id"]]["label"]]
    decided = run_agent("adjudicator", adjudicator, disputed, backend, model, log_dir,
                        mock_as="adjudicator") if disputed else {}
    team = {i: decided.get(i, a[i]) for i in ids}

    # 3. Save the three prediction files and every reason.
    PREDICTIONS.mkdir(exist_ok=True)
    save(f"{name}_A", ids, a)
    save(f"{name}_B", ids, b)
    save(f"{name}_team", ids, team)
    pd.DataFrame({"id": ids,
                  "label_A": [a[i]["label"] for i in ids], "reason_A": [a[i].get("reason", "") for i in ids],
                  "label_B": [b[i]["label"] for i in ids], "reason_B": [b[i].get("reason", "") for i in ids],
                  "team": [team[i]["label"] for i in ids],
                  "adjudicated": [i in decided for i in ids]}).to_csv(log_dir / "all_labels.csv", index=False)

    la = pd.Series([a[i]["label"] for i in ids])
    lb = pd.Series([b[i]["label"] for i in ids])
    print(f"\nLabeler A vs B: agreement {(la == lb).mean():.1%}, kappa {kappa(la, lb):.2f}  "
          f"(humans: 87.5%, 0.73)")
    print(f"Lines sent to the adjudicator: {len(disputed)}  (humans: 25)")
    info.update(finished=datetime.now().isoformat(), calls=COST["calls"],
                adjudicated=len(disputed), total_cost_usd=round(COST["total_cost_usd"], 4))
    (log_dir / "run_info.json").write_text(json.dumps(info, indent=2))
    if COST["total_cost_usd"]:
        print(f"Cost of this run (reported by the CLI): ${COST['total_cost_usd']:.2f} for {COST['calls']} calls")
    print(f"Saved -> {PREDICTIONS}/{name}_A.csv, {name}_B.csv, {name}_team.csv")
    print("Next:  python 2_agents_vs_humans/evaluate.py")


if __name__ == "__main__":
    main()
