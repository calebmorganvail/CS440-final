# SpecMine: Boilerplate vs. Project-Specific Content in Specs

CS440 final project, MSR 2027 Mining Challenge. Dataset: [SpecMine](https://github.com/shyamagarwal13/specmine-official) (500-repo sample, v1.1).

**Question:** how much of a spec is reused template boilerplate versus project-specific content, and does that ratio differ by tool or author?

**Approach:** decide for each spec line whether it is template or not, using several methods (exact matching, masking, bag-of-words / TF-IDF, static word embeddings, LLM agents). Score each method against a hand-labeled ground truth, then use the best one to measure boilerplate per spec and compare tools and authors.

## Setup (once)

Needs Python 3.9 or newer.

```bash
cd CS440-final
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install pandas pyarrow
git clone --depth 1 https://github.com/shyamagarwal13/specmine-official data/specmine
```

`data/` is in `.gitignore`, so the dataset is never committed. Run `source .venv/bin/activate` again in each new terminal. The agent method also needs the [Claude Code CLI](https://code.claude.com/docs/en/setup) installed and signed in.

## Files

| File | What it does |
|---|---|
| `main.py` | Explores the data and runs the two simple methods: a line is template if it appears in 5+ repos, matched exactly (section 5) or after masking numbers and filled-in values (section 6). Prints only. |
| `labeling/HOW_TO_LABEL.md` | The labeling guide: one question and 11 rules. |
| `labeling/make_gold_set.py` | Drew the 200 lines to label (random, fixed seed, 60 from 1 repo, 60 from 2-4 repos, 80 from 5+). Already run; no need to run again. |
| `labeling/gold_set_labeler_A.csv`, `_B.csv` | The two independent labelings. |
| `labeling/agreement.py` | Agreement between the two labelers (Cohen's kappa). |
| `labeling/gold_set_final.csv` | The ground truth: final label for each of the 200 lines, how many repos it appears in, and how the label was decided. |
| `labeling/predictions/` | **One CSV per method**: `id,prediction` (`template` or `not`) for each of the 200 lines. |
| `labeling/baselines.py` | Makes `predictions/exact.csv` and `predictions/masked.csv` (the two methods from `main.py`). |
| `labeling/evaluate.py` | Scores every CSV in `predictions/` against the ground truth: precision, recall, F1, and recall per group. |
| `agents/labeler.md`, `agents/adjudicator.md` | Instructions for the agent labelers and the adjudicator (the labeling guide is inserted automatically). |
| `agents/run_agents.py` | Runs the agent method (below) and writes `predictions/<name>_A.csv`, `_B.csv`, `_team.csv`. Every prompt, answer, model and cost is saved in `agents/runs/`. |
| `agents/stability.py` | How often repeated agent runs agree with each other. |

Run any script from the repo folder, e.g. `python main.py` or `python labeling/evaluate.py`.

## Results so far

**Data (main.py):** 28,583 specs from 415 repos, 21 tool labels. Very unbalanced: OpenSpec is 77% of specs, most tools have only 3 repos, so results are averaged per repo. The most repeated lines are template headings (`## requirements` appears in 188 repos). Spec Kit has about 14% repeated lines, OpenSpec about 3%.

**Ground truth:** two labelers labeled 200 lines independently. Agreement 87.5%, Cohen's kappa 0.73 (substantial). Disagreements were resolved with one team rule (a tool keyword followed by project text, e.g. `#### Scenario: empty state` or `- **WHEN** the test runs`, is not template) and by discussion. Final: 59 template, 141 not.

**Agent method:** a small team of single-task agents, mirroring the human process. Labeler A and labeler B each label every line separately, and an adjudicator decides only the lines where they disagree. They get the same labeling guide as the human labelers and see only the line, an example and the tool, never the gold labels; each call starts from an empty folder. Batching and merging are plain Python. Three runs with `claude-sonnet-5-5`, each about 90s.

**Methods scored so far** (`python labeling/evaluate.py`):

| Method | Precision | Recall | F1 |
|---|---:|---:|---:|
| Agents (team, mean of 3 runs) | 0.87 | 0.78 | 0.82 (0.80-0.84) |
| Exact match, 5+ repos | 0.55 | 0.51 | 0.53 |
| Masked match, 5+ repos | 0.45 | 0.61 | 0.52 |

- Exact and masked can only flag lines that appear in 5+ repos, and 23 of the 59 template lines appear in fewer, so their recall can't exceed 0.61. Masking finds more template lines but also more false ones.
- The agents beat both by about 0.3 F1, mostly by catching template lines that appear in fewer than 5 repos.
- The agents are stable: the three runs agree on 97.5-98.5% of lines (kappa 0.94-0.96). Labeler A and B agree far more than the humans did (kappa 0.83-0.96 vs. 0.73), but their accuracy against the ground truth is similar to the humans'.
- The adjudicator settles only 3-13 lines per run, and a majority vote over the three runs (F1 0.81) is no better than a single run, so one agent is nearly as good as the team.

## How to run the agent method

```bash
python agents/run_agents.py --mock                        # test with fake agents (no model, free)
python agents/run_agents.py --backend cli --name agent_run1   # real run (repeat with agent_run2, agent_run3)
python agents/stability.py                                # agreement between the runs
python labeling/evaluate.py                               # score them next to the other methods
```

The model is pinned with `--model` (default `claude-sonnet-5-5`). `--backend api` uses the Anthropic API instead (`pip install anthropic`, set `ANTHROPIC_API_KEY`).

## Next steps

Every method is added the same way: write its predictions for the 200 lines to `labeling/predictions/<method>.csv`, then run `python labeling/evaluate.py`.

1. Static word embeddings: `labeling/predictions/embeddings.csv` (in progress).
2. Bag-of-words / TF-IDF: `labeling/predictions/tfidf.csv` (not started).
3. Compare all methods with `labeling/evaluate.py` and pick the best.
4. Apply the best method to every line in the whole dataset, measure the boilerplate ratio per spec, and compare tools and authors.
5. Write the paper in Overleaf (ground-truth section drafted).
