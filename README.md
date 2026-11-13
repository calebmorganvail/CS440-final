# SpecMine: Boilerplate vs. Project-Specific Content in Specs

CS440 final project · MSR 2027 Mining Challenge · dataset: [SpecMine](https://github.com/shyamagarwal13/specmine-official)

**Our question:** how much of a spec is reused template boilerplate versus genuinely project-specific content, and does that ratio differ by tool or author?

This first step is just exploration: `main.py` looks at the data and tries the simplest possible measure, **a line is boilerplate if the same line shows up in 5 or more different repos.**

## 1. Setup (once)

Needs Python 3.9 or newer.

```bash
cd CS440-final
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install pandas pyarrow
```

## 2. Get the data (once, ~0.5 GB)

Download the official 500-repo sample into `data/specmine`:

```bash
git clone --depth 1 https://github.com/shyamagarwal13/specmine-official data/specmine
```

`data/` is in `.gitignore`, so the dataset never gets committed.

## 3. Run

```bash
python main.py
```

It takes about a minute and prints six sections.

## 4. What I got

| Section | Result |
|---|---|
| 1. A raw row | One row = one spec file: repo, tool (`spec_tool`), author, and the Markdown text (`content`) |
| 2. Size | 28,583 specs from 415 repos, 21 tool labels |
| 3. Tools | Very unbalanced: OpenSpec is 77% of specs, most tools have only 3 repos, and for some tools one repo holds 99% of the specs, so we **average per repo**, not per spec |
| 4. Authors | 566 authors, 94% in only one repo, so author ≈ repo in this sample |
| 5. Baseline | Most repeated lines are template headings (`## requirements` in 188 repos). Spec Kit ~14% boilerplate lines vs. OpenSpec ~3% |
| 6. Masking | Hiding filled-in values (`**Created**: 2026-04-08` → `**created**: <n>-<n>-<n>`) catches more template lines: Spec Kit 15.6%, OpenSpec 4.5% |

**Takeaway:** templates leave a visible, tool-dependent footprint (Spec Kit ≫ OpenSpec), but this simple count also picks up things that aren't template (e.g. `` ```json ``). That's what the next steps fix.

<details>
<summary>Full output</summary>

```

================================================================================
1. WHAT A RAW ROW LOOKS LIKE
================================================================================
Every spec is one row. Columns other than the text:

file_url_sha16                                           0063046e2bd0e289
repo_name                                           valence-works/nuplane
file_path                         specs/014-query-package-catalog/spec.md
spec_tool                                                         speckit
spec_role                                                         feature
file_first_commit_author_login                               sfmskywalker
file_first_commit_author_type                                        User
file_content_bytes                                                  22752
repo_language                                                          C#
repo_stars                                                             18

First 15 lines of its 'content' column (the raw Markdown):

   | # Feature Specification: Queryable Package Catalog
   | 
   | **Feature Branch**: `[014-query-package-catalog]`  
   | **Created**: 2026-04-08  
   | **Status**: Implemented  
   | **Input**: User description: "Create a specification for a queryable package catalog and loading sca
   | 
   | ## Clarifications
   | 
   | ### Session 2026-04-08
   | 
   | - Q: What lifecycle statuses does the active package catalog expose? → A: The active package catalog
   | - Q: How should hosts access the active package catalog? → A: Nuplane exposes a standalone active pa
   | - Q: How should hosts access the loading catalog? → A: Nuplane exposes a standalone loading catalog 
   | - Q: How far should the loading catalog go? → A: The loading catalog stops at loading status, diagno

================================================================================
2. HOW BIG IS THE SAMPLE
================================================================================
Specs:               28,583
Repos:               415
Tool labels:         21
Median spec size:    3,140 bytes
Kiro artifacts:      18,089  (stored separately in kiro_specs.jsonl.gz)

================================================================================
3. TOOLS ARE VERY UNBALANCED
================================================================================
               specs  repos  share_of_all_specs  biggest_repo_share
spec_tool                                                          
openspec       22132    147               0.774                0.12
speckit         1863     85               0.065                0.10
docs_embedded   1500     49               0.052                0.78
specweave        962      3               0.034                0.99
moai             648      3               0.023                0.68
specs_generic    484     36               0.017                0.23
codex            266      3               0.009                0.99
kitty_specs      260      3               0.009                0.95
adhoc_other      253     90               0.009                0.14
conductor        116      5               0.004                0.39
dot_specs         37      3               0.001                0.89
claude_code       14     12               0.000                0.14
root_bare         13     13               0.000                0.08
trae              10      3               0.000                0.60
agent_os           5      3               0.000                0.60
opencode           4      3               0.000                0.50
gsd                4      3               0.000                0.50
caffeine           3      3               0.000                0.33
cursor             3      3               0.000                0.33
kilocode           3      3               0.000                0.33
zenflow            3      3               0.000                0.33

Takeaway: a few tools have most of the specs, and for some tools one repo
holds nearly all of them. So we average PER REPO, not per spec.

================================================================================
4. AUTHORS (who first committed each spec)
================================================================================
Distinct authors: 566

Specs by author type:
file_first_commit_author_type
User       24839
unknown     3667
Bot           77

Authors who appear in only one repo: 94%
Takeaway: author and repo are mostly the same thing in this sample.

================================================================================
5. BASELINE: A LINE IS BOILERPLATE IF IT APPEARS IN >= 5 REPOS
================================================================================
Most repeated lines (number of repos it appears in):

   188  ## requirements
   144  ## added requirements
   130  ## purpose
   119  ## modified requirements
    96  ## overview
    91  ### functional requirements
    87  **status**: draft
    86  ```json
    85  ### edge cases
    82  ## assumptions
    75  **acceptance scenarios**:
    74  ### key entities
    74  ### measurable outcomes
    70  ## out of scope
    70  ## requirements *(mandatory)*

Share of boilerplate lines per tool (median over repos):

               repos  median_ratio  per_spec_median
spec_tool                                          
gsd                3         0.172            0.154
conductor          5         0.156            0.147
kitty_specs        3         0.141            0.110
speckit           85         0.137            0.133
trae               3         0.117            0.117
specweave          3         0.088            0.125
dot_specs          3         0.081            0.026
agent_os           3         0.079            0.079
caffeine           3         0.077            0.077
moai               3         0.056            0.024
specs_generic     36         0.051            0.057
adhoc_other       90         0.039            0.042
claude_code       12         0.038            0.039
zenflow            3         0.037            0.037
cursor             3         0.034            0.034
codex              3         0.032            0.179
openspec         147         0.031            0.039
docs_embedded     49         0.030            0.024
root_bare         13         0.027            0.027
opencode           3         0.027            0.014
kilocode           3         0.000            0.000

Takeaway: compare 'median_ratio' (per repo) with 'per_spec_median'. For codex,
one repo has 99% of the specs, so per spec it looks like ~18% boilerplate but
per repo it is ~3%. This is why we average per repo.

================================================================================
6. HALF-FILLED LINES: MASK VALUES, THEN RECOUNT
================================================================================
  '**Created**: 2026-04-08'                               -> '**created**: <n>-<n>-<n>'
  '**Feature Branch**: `[014-query-package-catalog]`'     -> '**feature branch**: <x>'

Median boilerplate share per tool, exact vs. masked matching:

               repos  exact  masked
spec_tool                          
gsd                3  0.172   0.172
conductor          5  0.156   0.156
speckit           85  0.137   0.156
kitty_specs        3  0.141   0.152
specweave          3  0.088   0.118
trae               3  0.117   0.117
claude_code       12  0.038   0.083
moai               3  0.056   0.081
dot_specs          3  0.081   0.081
agent_os           3  0.079   0.079
caffeine           3  0.077   0.077
specs_generic     36  0.051   0.077
cursor             3  0.034   0.059
adhoc_other       90  0.039   0.056
codex              3  0.032   0.056
opencode           3  0.027   0.055
zenflow            3  0.037   0.049
openspec         147  0.031   0.045
root_bare         13  0.027   0.045
docs_embedded     49  0.030   0.041
kilocode           3  0.000   0.029

Takeaway: masking catches template lines whose values were filled in,
so the masked numbers are higher and closer to the truth.
The main work of the project is making this step smarter (TF-IDF, embeddings).
```

</details>

## 5. Labeling (ground truth)

To measure how accurate each method is, two of us label the same 200 lines separately. Everything is in [`labeling/`](labeling/): read [`HOW_TO_LABEL.md`](labeling/HOW_TO_LABEL.md), then fill in your own sheet (`gold_set_labeler_A.csv` or `gold_set_labeler_B.csv`). The sheets are already made, so there's nothing to run. `labeling/make_gold_set.py` is only there to show how they were drawn.

