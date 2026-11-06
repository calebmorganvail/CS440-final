# SpecMine: Boilerplate vs. Project-Specific Content in Specs

CS440 final project · MSR 2027 Mining Challenge · dataset: [SpecMine](https://github.com/shyamagarwal13/specmine-official)

**Our question:** how much of a spec is reused template boilerplate versus genuinely project-specific content, and does that ratio differ by tool or author?

This first step is just exploration: `main.py` looks at the data and tries the simplest possible measure, **a line is boilerplate if the same line shows up in 5 or more different repos.**

## 1. Setup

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

`data/` is in `.gitignore`

## 3. Run

```bash
python main.py
```

## 4. After I ran the script

| Section | Result |
|---|---|
| 1. A raw row | One row = one spec file: repo, tool (`spec_tool`), author, and the Markdown text (`content`) |
| 2. Size | 28,583 specs from 415 repos, 21 tool labels |
| 3. Tools | Very unbalanced: OpenSpec is 77% of specs, most tools have only 3 repos, and for some tools one repo holds 99% of the specs, so we **average per repo**, not per spec |
| 4. Authors | 566 authors, 94% in only one repo, so author ≈ repo in this sample |
| 5. Baseline | Most repeated lines are template headings (`## requirements` in 188 repos). Spec Kit ~14% boilerplate lines vs. OpenSpec ~3% |
| 6. Masking | Hiding filled-in values (`**Created**: 2026-04-08` → `**created**: <n>-<n>-<n>`) catches more template lines: Spec Kit 15.6%, OpenSpec 4.5% |

**Takeaway:** templates leave a visible, tool-dependent footprint (Spec Kit ≫ OpenSpec), but this simple count also picks up things that aren't template (e.g. `` ```json ``).
