# SpecMine: Boilerplate vs. Project-Specific Content in Specs
### Repository Link: [https://github.com/calebmorganvail/CS440-final](https://github.com/calebmorganvail/CS440-final)
CS440 final project, MSR 2027 Mining Challenge. Dataset: [SpecMine sample](https://github.com/shyamagarwal13/specmine-official) (500-repo sample, v1.1) and [Full SpecMine Dataset](https://zenodo.org/records/22102780).

**Question:** how much of a spec is reused template boilerplate versus project-specific content, and does that ratio differ by tool or author?

## Definitions

- **Pattern:** a spec line after cleanup: lowercase, numbers → `<n>`, text in `[brackets]` or `` `backticks` `` → `<x>`. Lines under 4 characters are ignored.
- **Template:** a pattern that (1) appears in **2 or more repos** and (2) would make sense, word for word, in someone else's spec ([labeling guide](1_gold_set/HOW_TO_LABEL.md)).

Patterns found in only one repo are never template, so they are left out of the scored gold set and the training sample. The agents nevertheless label all 200 original gold lines before scoring is restricted to the eligible subset. The threshold is `MIN_REPOS = 2` in `common.py`.

## Plan

1. **Gold set** (done): two people labeled 200 lines by hand. The 140 lines whose pattern is in 2+ repos are the ground truth.
2. **Agents vs. humans** (done): a small team of agents labels the gold set, and we compare its labels with the human labels.
3. **Training set** (done): `3_training_set/how_it_was_made/make_training_set.py` cleans every line of the full SpecMine v1.0 (470,795 specs, 39.7M lines) the same way as the gold set and counts repos per pattern: of the 24.1M patterns, 1,023,203 are in 2+ repos and not in the gold set. From these it draws 3,000 at random, 750 from each repo band (2, 3-4, 5-19, 20+ repos), with no tool above a third of a band. The same agents then labeled them with `agents/label_subset.py`: 486 template, 2,514 not (20 min, $15.06; labeler A and B agreed on 96.7%, kappa 0.88, and the adjudicator decided 99 lines).
4. **Full dataset** (done): `4_full_dataset/` holds every pattern in 2+ repos of the full SpecMine (1,023,351), cleaned the same way, plus each spec's line counts and authors. About 24% of all lines belong to these patterns; the rest are in one repo only and are never template. See [4_full_dataset/README.md](4_full_dataset/README.md).
5. **Classification and analysis** (done, with a coverage limitation): `5_predictions_and_conclusions/classify_patterns.ipynb` trains on the agent-labeled data and predicts labels for patterns outside the gold and training sets. `4_full_dataset/apply_labels.py` aggregates those predictions into per-spec and per-group results. The excluded patterns are not incorporated in the saved results; see [Results](#results).

## Setup (once)

Use Python 3.13 and Git. The classifier also needs a Jupyter-capable environment.

```bash
cd CS440-final
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
git clone --depth 1 https://github.com/shyamagarwal13/specmine-official data/specmine_500
```

For Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`; alternatively select `.venv` as the Python interpreter in VS Code. `data/` is in `.gitignore`, so the downloaded dataset is not committed. Rebuilding the full dataset also requires the full SpecMine v1.0 release from [Zenodo](https://zenodo.org/records/22102780), including `specs.jsonl.gz` and `data/spec_files.parquet`; the 500-repo clone is not sufficient. The committed training and Parquet files can instead be used to rerun only the classifier and aggregation.

The agents need the [Claude Code CLI](https://code.claude.com/docs/en/setup) installed and signed in (`--backend cli`), or the Anthropic API (`--backend api`, set `ANTHROPIC_API_KEY`). The pinned Anthropic SDK is included in `requirements.txt`; the CLI and datasets must be installed separately. Real agent runs incur charges.

## Where things are

Each numbered folder corresponds to one step of the pipeline. Outputs can be overwritten by reruns.

```
README.md
requirements.txt             pinned direct Python dependencies and dataset links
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

4_full_dataset/              step 4: the full dataset and aggregated results
  patterns.parquet           CLASSIFIER INPUT: every pattern in 2+ repos
  specs.parquet              every spec: repo, tool, author, line count
  spec_patterns.parquet      how often each pattern occurs in each spec
  apply_labels.py            classifier labels -> template share per spec, by tool and author
  README.md                  what's in each file (one example row each)
  how_it_was_made/           everything that produced it:
    prepare_full_dataset.py    builds the three parquet files from the cleaned lines of step 3
    classifier_handoff_notes.md  original classifier handoff (see caveat below)
  results/                   initial, improved, and final aggregated results
    final_results/           final_spec_ratios.parquet and final_by_*.csv

5_predictions_and_conclusions/ step 5: classifier and saved outputs
  classify_patterns.ipynb    training, evaluation, review, and full eligible-pattern inference
  artifacts/
    final_results/           saved predictions, excluded-pattern inventory, reviews, run output
    initial_results/, improved_results/  earlier classifier outputs
    plan.md                  original classifier plan
    save_notebook_output.py  export saved notebook outputs as text
  ml_tests/                  model accuracy experiments
  review_queue/              proposed batches for optional human review

pipeline-tests/              data-access guide and exploratory connection tests
```

## How to run

Run commands from the repo root. These steps can overwrite committed outputs; back up any results or reviews you want to keep. To reproduce the saved aggregation without retraining, start at step 5b with the archived predictions.

```bash
# Steps 1-2: reproduce the human and agent comparisons from saved predictions
python 1_gold_set/update_gold_set.py           # gold_set_final.csv (200) -> gold_set.csv (140)
python 1_gold_set/agreement.py                 # human agreement on the gold set
python 2_agents_vs_humans/baselines.py         # repo-count baselines
python 2_agents_vs_humans/evaluate.py          # score every method -> results.csv
python 2_agents_vs_humans/stability.py         # agreement between the three agent runs
```

To run the agents on the gold set again, use `python agents/run_agents.py --backend cli --name NEW_RUN` for each run, then rerun the evaluation commands. Choose new names to avoid overwriting existing predictions; results and costs can differ.

### Steps 3-4: training and full dataset

To rebuild from the full release, replace the example path below with the actual release directory. In PowerShell, set `$env:SPECMINE_FULL = 'C:\path\to\specmine-v1.0'` and use `"$env:SPECMINE_FULL\specs.jsonl.gz"` and `"$env:SPECMINE_FULL\data\spec_files.parquet"` as the respective arguments.

```bash
# macOS/Linux (or Git Bash): set this to the downloaded full release
SPECMINE_FULL="/path/to/specmine-v1.0"
python 3_training_set/how_it_was_made/make_training_set.py --specs "$SPECMINE_FULL/specs.jsonl.gz"
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --mock
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --backend cli
python 3_training_set/how_it_was_made/join_labels.py
python 4_full_dataset/how_it_was_made/prepare_full_dataset.py --spec-files "$SPECMINE_FULL/data/spec_files.parquet"
```

The mock run writes a separate `mock_training_set_labels.csv`; it does not supply labels for the join. The real labeler checks `id, pattern, example, tool`, unique ids, no gold-set pattern, and, when present, `repos >= 2`. It saves progress every 200 lines to `training_set_labels.csv` and logs to `runs/`; rerunning resumes existing labels rather than relabeling them. Dataset preparation also skips existing outputs. See [training preparation](3_training_set/how_it_was_made/README.md) and [full-dataset preparation](4_full_dataset/how_it_was_made/README.md) for details.

### Step 5a: classify patterns

[classify_patterns.ipynb](5_predictions_and_conclusions/classify_patterns.ipynb) uses pattern text to compare TF-IDF/logistic-regression baselines and an XGBoost self-training candidate, evaluates the selected procedure on a held-out portion of the agent-labeled training set, refits, and predicts the eligible full-dataset patterns. It also proposes an optional human-review batch. It checks for gold/training overlap and excludes those patterns from inference.

1. Open the notebook in VS Code or launch `jupyter lab` from the repo root. Select the `.venv` Python kernel and run all cells in order. The notebook can locate the repo when started from the repo root or its own folder. The self-training and full inference steps can take substantial time.
2. The notebook writes `5_predictions_and_conclusions/final_labeled_patterns.csv` (`pattern_id,label,confidence`), `final_ineligible_patterns.csv`, `final_human_reviews.csv`, and a new `review_queue/final_review_batch_NNN.csv`. It rewrites the first three outputs on a rerun; archived files under `artifacts/final_results/` are separate and are not updated automatically. Confidence is the model's probability for the exported class, not a guarantee of correctness.
3. Optionally fill `reviewed_label` with `template` or `not` in a review batch and save it. Rerun from the notebook's Section 3.4 (load reviews) onward in the same live kernel, or rerun the whole notebook. Completed reviews are included in the refit and override predictions; each full run also creates another review batch. The saved final run had no completed reviews.

### Step 5b: aggregate predictions

Run the current notebook output, or use the archived predictions to reproduce the saved run:

```bash
# Newly generated predictions:
python 4_full_dataset/apply_labels.py --labels 5_predictions_and_conclusions/final_labeled_patterns.csv

# Alternatively, the archived final predictions:
python 4_full_dataset/apply_labels.py --labels 5_predictions_and_conclusions/artifacts/final_results/final_labeled_patterns.csv
```

The script reads `pattern_id`, `label`, and `confidence` from the CSV or Parquet input, and writes `4_full_dataset/results/final_results/final_spec_ratios.parquet` and `final_by_tool.csv`, `final_by_author_type.csv`, and `final_by_owner_type.csv`. These files are overwritten. Each group summary takes the median spec ratio within each repo, then the median and mean across repos.

**Coverage caveat:** the notebook deliberately omits the 3,148 gold/training patterns. Despite the older handoff notes saying all patterns are required, the current aggregation script does not reject missing labels: unmatched patterns contribute zero template lines. Thus these commands reproduce an analysis that treats those omitted patterns as non-template, not a fully labeled corpus. Integrating their existing labels and rerunning the analysis is a separate, unresolved step.

## Results

**Data:** in the 500-repo sample, 28,583 specs from 415 repos and 21 tool labels. Very unbalanced: OpenSpec is 77% of specs and most tools have only 3 repos, so results are averaged per repo. The full SpecMine v1.0 is much larger (470,795 specs, 73,030 repos), and the sample was chosen by stars, so it is not representative of it.

**Final classifier:** the saved run selected self-training after validation and evaluated it on 600 held-out agent-labeled patterns. Template precision was **0.603**, recall **0.722**, and F1 **0.657**; balanced accuracy was **0.815** and average precision **0.679**. These measure agreement with agent labels on the stratified training sample, not accuracy against human judgment or the full corpus. The final model was then refit on all 3,000 training labels. It labeled 1,020,203 eligible patterns: 155,794 template and 864,409 not. There were no completed human reviews; 129,706 predictions had confidence below 0.7. See the [saved run output](5_predictions_and_conclusions/artifacts/final_results/final_predictions_notebook_output.txt) and [predictions](5_predictions_and_conclusions/artifacts/final_results/final_labeled_patterns.csv).

**Final corpus results:** across 468,307 specs with at least one line of 4+ characters, the saved aggregation classified **7.56% of lines** as template; the median spec's share was **5.77%**. The other 2,488 specs have no qualifying lines and are excluded. The 3,148 omitted gold/training patterns occur in 303,771 qualifying lines; their labels are not included in these estimates. The saved per-spec data is [final_spec_ratios.parquet](4_full_dataset/results/final_results/final_spec_ratios.parquet).

The following are **median percentages across repos**, after taking each repo's median spec ratio. Repo counts can overlap across groups. Small groups, particularly those with only a few repos, should not be overinterpreted.

| Tool | Repos | Specs | Median template share |
|---|---:|---:|---:|
| gsd | 181 | 196 | 25.0% |
| codex | 69 | 550 | 20.6% |
| caffeine | 13,749 | 14,262 | 20.0% |
| conductor | 935 | 7,740 | 19.6% |
| specweave | 4 | 963 | 17.4% |
| kilocode | 3 | 3 | 17.1% |
| agent_os | 236 | 1,277 | 16.9% |
| kitty_specs | 67 | 840 | 16.7% |
| speckit | 10,576 | 54,421 | 15.9% |
| cursor | 65 | 80 | 15.8% |
| dot_specs | 247 | 1,615 | 12.3% |
| claude_code | 832 | 1,350 | 12.0% |
| opencode | 66 | 1,963 | 11.2% |
| specs_generic | 3,291 | 31,463 | 11.1% |
| moai | 61 | 1,144 | 10.1% |
| adhoc_other | 10,190 | 38,045 | 9.2% |
| zenflow | 64 | 234 | 9.1% |
| trae | 430 | 1,997 | 8.3% |
| docs_embedded | 8,608 | 19,334 | 7.6% |
| root_bare | 16,770 | 16,877 | 7.6% |
| openspec | 8,886 | 273,953 | 3.5% |

| Author type | Repos | Specs | Median template share |
|---|---:|---:|---:|
| unknown | 21,309 | 60,160 | 17.9% |
| Bot | 460 | 1,966 | 11.8% |
| User | 51,777 | 406,157 | 8.5% |
| Organization | 9 | 24 | 7.9% |

| Repo owner type | Repos | Specs | Median template share |
|---|---:|---:|---:|
| Organization | 21,336 | 101,651 | 17.6% |
| User | 51,175 | 366,656 | 8.7% |

These are author **types**, not individual-author comparisons, and are descriptive rather than causal. The complete tables, including mean repo ratios, are [by tool](4_full_dataset/results/final_results/final_by_tool.csv), [author type](4_full_dataset/results/final_results/final_by_author_type.csv), and [owner type](4_full_dataset/results/final_results/final_by_owner_type.csv).

**Gold set:** two people labeled 200 lines independently. Disagreements were settled by one team rule (a tool keyword followed by project text, e.g. `- **WHEN** the test runs`, is not template) and by discussion. Under the 2+ repos definition, 60 of the 200 lines drop out (4 of them had been labeled template). That leaves **140 lines: 55 template, 85 not**. Human agreement on these is 87.1%, Cohen's kappa 0.74 (substantial).

**Agent method:** labeler A and labeler B each label every line separately, and an adjudicator decides only where they disagree. They get the same labeling guide as the human labelers and see only the line, an example and the tool, never the labels. Each call starts from an empty folder. There were three runs with `claude-sonnet-5-5`, each about 90s and $0.95 for 200 lines. Scored on the 140-line gold set (`python 2_agents_vs_humans/evaluate.py`):

| Method | Precision | Recall | F1 |
|---|---:|---:|---:|
| Agents, team, mean of 3 runs | 0.87 | 0.83 | 0.85 (0.83-0.86) |
| Agents, single labeler, mean of 6 | 0.85 | 0.84 | 0.84 (0.82-0.86) |
| Every gold line is template | 0.39 | 1.00 | 0.56 |
| Exact match, 5+ repos | 0.55 | 0.55 | 0.55 |
| Masked match, 5+ repos | 0.45 | 0.65 | 0.53 |

- The agents beat the repo-count baselines by about 0.3 F1. 19 of the 55 template lines appear in fewer than 5 repos, so the 5+ baselines can never catch them.
- The agents are stable: the three runs agree on 97.5-98.5% of lines (kappa 0.94-0.96, `2_agents_vs_humans/stability.py`).
- The agent team matches the human labels on 87-89% of the gold lines, about as often as the two humans agree with each other (87.1%).

## Supplementary comparison: static word embeddings

`2_agents_vs_humans/embeddings.py` is a supplementary comparison, not part of the main pipeline. It learns word vectors (word2vec, 100 dimensions) from the distinct lines of the 500-repo sample, then scores the 140-line gold set. The team-rule variant is optimistic, because the rule was written from the same gold set.

**What the agent comparison does and doesn't show:** the gold set was drawn from the curated 500-repo sample, which is not representative of the full corpus, and the 200 lines were stratified by repo count. So these numbers show that the agents apply the labeling guide about as consistently as a human does on these 140 lines. They are **not** an estimate of how accurate the agents' labels are on the training set.
