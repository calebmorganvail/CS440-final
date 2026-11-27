# SpecMine: Boilerplate vs. Project-Specific Content in Specs

CS440 final project, MSR 2027 Mining Challenge. Dataset: [SpecMine](https://github.com/shyamagarwal13/specmine-official) (500-repo sample, v1.1).

**Question:** how much of a spec is reused template boilerplate versus project-specific content, and does that ratio differ by tool or author?

## Definitions

- **Pattern:** a spec line after cleanup: lowercase, numbers → `<n>`, text in `[brackets]` or `` `backticks` `` → `<x>`. Lines under 4 characters are ignored.
- **Template:** a pattern that (1) appears in **2 or more repos** and (2) would make sense, word for word, in someone else's spec ([labeling guide](1_gold_set/HOW_TO_LABEL.md)).

Patterns found in only one repo are never template, so they are left out of the gold set and of everything the agents label. The threshold is `MIN_REPOS = 2` in `common.py`.

## Plan

1. **Gold set** (done): two people labeled 200 lines by hand. The 140 lines whose pattern is in 2+ repos are the ground truth.
2. **Agents vs. humans** (done): a small team of agents labels the gold set, and we compare its labels with the human labels.
3. **Training set** (done): `3_training_set/how_it_was_made/make_training_set.py` cleans every line of the full SpecMine v1.0 (470,795 specs, 39.7M lines) the same way as the gold set and counts repos per pattern: of the 24.1M patterns, 1,023,203 are in 2+ repos and not in the gold set. From these it draws 3,000 at random, 750 from each repo band (2, 3-4, 5-19, 20+ repos), with no tool above a third of a band. The same agents then labeled them with `agents/label_subset.py`: 486 template, 2,514 not (20 min, $15.06; labeler A and B agreed on 96.7%, kappa 0.88, and the adjudicator decided 99 lines).
4. **Full dataset** (ready for the classifier): `4_full_dataset/` holds every pattern in 2+ repos of the full SpecMine (1,023,351), cleaned the same way, plus each spec's line counts and authors. About 24% of all lines belong to these patterns; the rest are in one repo only and are never template. See [4_full_dataset/README.md](4_full_dataset/README.md).
5. **Later:** train a classifier on `3_training_set/labeled_training_set.csv`, label `4_full_dataset/patterns.parquet`, and run `4_full_dataset/apply_labels.py`.

## Setup (once)

Needs Python 3.9 or newer.

```bash
cd CS440-final
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install pandas pyarrow scikit-learn xgboost matplotlib gensim duckdb
git clone --depth 1 https://github.com/shyamagarwal13/specmine-official data/specmine_500
```

`data/` is in `.gitignore`, so the dataset is never committed. The agents need the [Claude Code CLI](https://code.claude.com/docs/en/setup) installed and signed in (`--backend cli`), or the Anthropic API (`--backend api`, `pip install anthropic`, set `ANTHROPIC_API_KEY`).

## Where things are

Each numbered folder is one step of the plan. Finished steps don't change.

```
README.md
common.py                    shared line cleanup and MIN_REPOS = 2
explore.py                   first look at the data (prints only)

1_gold_set/                  step 1: human labels (done)
  HOW_TO_LABEL.md            the labeling guide; the agents get it word for word
  gold_set_labeler_A.csv     labeler A, all 200 lines
  gold_set_labeler_B.csv     labeler B, all 200 lines
  gold_set_final.csv         final label + how it was decided, all 200 lines (unchanged)
  gold_set.csv               THE GOLD SET: the 140 lines in 2+ repos
  make_gold_set.py           drew the 200 lines (record only; don't rerun)
  update_gold_set.py         gold_set_final.csv -> gold_set.csv
  agreement.py               human agreement (Cohen's kappa)

2_agents_vs_humans/          step 2: agents and baselines scored on the gold set (done)
  predictions/               one CSV per method: id,prediction
  runs/                      every prompt, answer and cost of the three agent runs
  results.csv                the scores
  evaluate.py                scores every file in predictions/
  baselines.py               repo-count baselines
  embeddings.py              static word embeddings: word2vec on the spec lines (step 2 method)
  stability.py               agreement between agent runs

agents/                      the agents themselves
  labeler.md, adjudicator.md instructions (the labeling guide is inserted)
  run_agents.py              agent team on the gold set -> 2_agents_vs_humans/
  label_subset.py            same agents on any input file -> next to that file

3_training_set/              step 3: the training set (done)
  labeled_training_set.csv   READY FOR THE CLASSIFIER: id, pattern, example, tool, repos, band, lines, label
  README.md                  what's in labeled_training_set.csv (one example row)
  how_it_was_made/           everything that produced it:
    make_training_set.py       full SpecMine -> candidates (2+ repos) -> stratified sample of 3,000
    training_set.csv           the sample (unlabeled)
    sampling_summary.csv       candidates and sampled patterns per repo band
    training_set_labels.csv    the agents' labels, with each labeler's label and reason
    runs/                      every prompt, answer and cost of the labeling run
    join_labels.py             training_set.csv + labels -> ../labeled_training_set.csv
    sampling_rules.md          the rules the sample follows

4_full_dataset/              step 4: the full dataset, ready for the classifier
  patterns.parquet           CLASSIFIER INPUT: every pattern in 2+ repos
  specs.parquet              every spec: repo, tool, author, line count
  spec_patterns.parquet      how often each pattern occurs in each spec
  apply_labels.py            classifier labels -> template share per spec, by tool and author
  build_complete_labels.py   classifier + training + gold labels -> complete_labels.csv (every pattern labeled)
  complete_labels.csv        written by build_complete_labels.py (not in git; regenerate locally)
  README.md                  what's in each file (one example row each)
  how_it_was_made/           everything that produced it:
    prepare_full_dataset.py    builds the three parquet files from the cleaned lines of step 3
    classifier_handoff_notes.md  what the classifier must output
```

## How to run

Run everything from the repo folder.

```bash
# Steps 1-2 (done; these reproduce the numbers below)
python 1_gold_set/update_gold_set.py           # gold_set_final.csv (200) -> gold_set.csv (140)
python 1_gold_set/agreement.py                 # human agreement on the gold set
python 2_agents_vs_humans/baselines.py         # repo-count baselines
python 2_agents_vs_humans/evaluate.py          # score every method -> results.csv
python 2_agents_vs_humans/stability.py         # agreement between the three agent runs

# Step 3: build the training set (~10 min, resumable), then label it (done)
python 3_training_set/how_it_was_made/make_training_set.py --specs <full SpecMine>/specs.jsonl.gz
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --mock          # test first: fake agents, free
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --backend cli   # the real run

# Step 4: classify the full dataset, then compute the template shares (after the classifier has run)
python 4_full_dataset/build_complete_labels.py
python 4_full_dataset/apply_labels.py --labels 5_predictions_and_conclusions/complete_labels.csv
```

`label_subset.py` first checks the input: columns `id, pattern, example, tool` (plus `repos` if there), unique ids, no gold-set pattern and, if there is a `repos` column, every pattern in 2+ repos. It writes `3_training_set/how_it_was_made/training_set_labels.csv` with the team's final `label` plus each labeler's label and reason, and logs to `3_training_set/how_it_was_made/runs/`. Then `python 3_training_set/how_it_was_made/join_labels.py` writes `3_training_set/labeled_training_set.csv`. Progress is saved every 200 lines; if a run stops, run the same command again to continue.

## Results so far

**Data:** in the 500-repo sample, 28,583 specs from 415 repos and 21 tool labels. Very unbalanced: OpenSpec is 77% of specs and most tools have only 3 repos, so results are averaged per repo. The full SpecMine v1.0 is much larger (470,795 specs, 73,030 repos), and the sample was chosen by stars, so it is not representative of it.

**Gold set:** two people labeled 200 lines independently. Disagreements were settled by one team rule (a tool keyword followed by project text, e.g. `- **WHEN** the test runs`, is not template) and by discussion. Under the 2+ repos definition, 60 of the 200 lines drop out (4 of them had been labeled template). That leaves **140 lines: 55 template, 85 not**. Human agreement on these is 87.1%, Cohen's kappa 0.74 (substantial).

**Agent method:** labeler A and labeler B each label every line separately, and an adjudicator decides only where they disagree. They get the same labeling guide as the human labelers and see only the line, an example and the tool, never the labels. Each call starts from an empty folder. There were three runs with `claude-sonnet-5-5`, each about 90s and $0.95 for 200 lines. Scored on the 140-line gold set (`python 2_agents_vs_humans/evaluate.py`):

| Method | Precision | Recall | F1 |
|---|---:|---:|---:|
| Agents, team, mean of 3 runs | 0.87 | 0.83 | 0.85 (0.83-0.86) |
| Agents, single labeler, mean of 6 | 0.85 | 0.84 | 0.84 (0.82-0.86) |
| Every gold line is template | 0.39 | 1.00 | 0.56 |
| Exact match, 5+ repos | 0.55 | 0.55 | 0.55 |
| Masked match, 5+ repos | 0.45 | 0.65 | 0.53 |
| Static embeddings, 5+ repos | 0.46 | 0.93 | 0.61 |
| Static embeddings + team rule (optimistic) | 0.59 | 0.93 | 0.72 |

- The agents beat the repo-count baselines by about 0.3 F1. 19 of the 55 template lines appear in fewer than 5 repos, so the 5+ baselines can never catch them.
- The agents are stable: the three runs agree on 97.5-98.5% of lines (kappa 0.94-0.96, `2_agents_vs_humans/stability.py`).
- The agent team matches the human labels on 87-89% of the gold lines, about as often as the two humans agree with each other (87.1%).

**Static embeddings:** `2_agents_vs_humans/embeddings.py` learns word vectors (word2vec, 100 dimensions) from the distinct lines of the 500-repo sample, since pretrained vectors aren't available offline. A line's vector is the average of its word vectors, and a pattern is template if lines with cosine similarity ≥ 0.9 appear in 5+ repos. The rule variant adds the team rule, which was written from the same gold set, so its score is optimistic. The notebook also trains a classifier on averaged word vectors, which is a different experiment (validation only).

**What this does and doesn't show:** the gold set was drawn from the curated 500-repo sample, which is not representative of the full corpus, and the 200 lines were stratified by repo count. So these numbers show that the agents apply the labeling guide about as consistently as a human does on these 140 lines. They are **not** an estimate of how accurate the agents' labels are on the training set.
