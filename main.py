"""
SpecMine exploration: what repeats in a spec?

Prints six sections about the 500-repo SpecMine sample and a first,
simple measure of boilerplate. Nothing is saved.

Run:  python main.py      (needs the sample in data/specmine, see README)
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

DATA = Path("data/specmine")          # where the sample is downloaded to
MIN_REPOS = 5                         # a line in at least this many repos counts as boilerplate
MIN_LINE_LENGTH = 4                   # ignore lines shorter than this ("---", "", ...)
EXAMPLE_SPEC_ID = "0063046e2bd0e289"  # the Spec Kit spec used as a running example


def exact(line):
    """Lowercase and squash whitespace.  '## Requirements ' -> '## requirements'"""
    return re.sub(r"\s+", " ", line.strip().lower())


def masked(line):
    """Like exact(), but also hide filled-in values, so half-template lines match.
      '**Created**: 2026-04-08'  ->  '**created**: <n>-<n>-<n>'
    """
    line = exact(line)
    line = re.sub(r"\[[^\]]*\]", "<x>", line)  # [anything in brackets]
    line = re.sub(r"`[^`]*`", "<x>", line)     # `anything in backticks`
    line = re.sub(r"\d+", "<n>", line)         # numbers
    return line


def section(title):
    """Print a big header so the output is easy to scan."""
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


pd.set_option("display.width", 120)
pd.set_option("display.max_columns", 20)


# ---------------------------------------------------------------------------
# 0. Load the data
# ---------------------------------------------------------------------------
if not (DATA / "specs.jsonl.gz").exists():
    sys.exit(
        "Dataset not found. Run:\n"
        "  git clone --depth 1 https://github.com/shyamagarwal13/specmine-official data/specmine"
    )

# Spec text: one JSON object per line.
specs = pd.read_json(DATA / "specs.jsonl.gz", lines=True, dtype=False)

# Spec info (repo, tool, author, ...). Only the columns we need.
info = pd.read_parquet(
    DATA / "data/spec_files.parquet",
    columns=[
        "file_url_sha16",
        "file_first_commit_author_login",
        "file_first_commit_author_type",
        "file_content_bytes",
        "repo_language",
        "repo_stars",
    ],
)
specs = specs.merge(info, on="file_url_sha16", how="left")

# ---------------------------------------------------------------------------
# 1. What a raw row looks like
# ---------------------------------------------------------------------------
section("1. WHAT A RAW ROW LOOKS LIKE")

example = specs[specs.file_url_sha16 == EXAMPLE_SPEC_ID].iloc[0]
print("Every spec is one row. Columns other than the text:\n")
print(example.drop("content").to_string())
print("\nFirst 15 lines of its 'content' column (the raw Markdown):\n")
for line in example.content.splitlines()[:15]:
    print("   |", line[:100])

# ---------------------------------------------------------------------------
# 2. How big is the sample
# ---------------------------------------------------------------------------
section("2. HOW BIG IS THE SAMPLE")

kiro_count = len(pd.read_json(DATA / "kiro_specs.jsonl.gz", lines=True, dtype=False))
print(f"Specs:               {len(specs):,}")
print(f"Repos:               {specs.repo_name.nunique():,}")
print(f"Tool labels:         {specs.spec_tool.nunique()}")
print(f"Median spec size:    {specs.file_content_bytes.median():,.0f} bytes")
print(f"Kiro artifacts:      {kiro_count:,}  (stored separately in kiro_specs.jsonl.gz)")

# ---------------------------------------------------------------------------
# 3. Tools: very unbalanced
# ---------------------------------------------------------------------------
section("3. TOOLS ARE VERY UNBALANCED")

tools = specs.groupby("spec_tool").agg(
    specs=("file_url_sha16", "size"),
    repos=("repo_name", "nunique"),
)
tools["share_of_all_specs"] = (tools.specs / len(specs)).round(3)
# What fraction of a tool's specs come from its single biggest repo?
biggest_repo = specs.groupby(["spec_tool", "repo_name"]).size().groupby("spec_tool").max()
tools["biggest_repo_share"] = (biggest_repo / tools.specs).round(2)
print(tools.sort_values("specs", ascending=False).to_string())
print(
    "\nTakeaway: a few tools have most of the specs, and for some tools one repo"
    "\nholds nearly all of them. So we average PER REPO, not per spec."
)

# ---------------------------------------------------------------------------
# 4. Authors
# ---------------------------------------------------------------------------
section("4. AUTHORS (who first committed each spec)")

print(f"Distinct authors: {specs.file_first_commit_author_login.nunique():,}")
print("\nSpecs by author type:")
print(specs.file_first_commit_author_type.fillna("unknown").value_counts().to_string())
repos_per_author = specs.groupby("file_first_commit_author_login").repo_name.nunique()
print(f"\nAuthors who appear in only one repo: {(repos_per_author == 1).mean():.0%}")
print("Takeaway: author and repo are mostly the same thing in this sample.")

# ---------------------------------------------------------------------------
# 5. Split specs into lines and count how many repos each line appears in
# ---------------------------------------------------------------------------
section(f"5. BASELINE: A LINE IS BOILERPLATE IF IT APPEARS IN >= {MIN_REPOS} REPOS")


def boilerplate_ratios(normalize):
    """Return one row per spec with the share of its lines that are boilerplate."""
    spec_lines = [
        [normalize(l) for l in text.splitlines() if len(l.strip()) >= MIN_LINE_LENGTH]
        for text in specs.content
    ]
    repos_with_line = defaultdict(set)
    for lines, repo in zip(spec_lines, specs.repo_name):
        for l in set(lines):
            repos_with_line[l].add(repo)

    ratios = [
        sum(len(repos_with_line[l]) >= MIN_REPOS for l in lines) / len(lines) if lines else None
        for lines in spec_lines
    ]
    return pd.Series(ratios, index=specs.index), repos_with_line


specs["ratio_exact"], repos_with_line = boilerplate_ratios(exact)

print("Most repeated lines (number of repos it appears in):\n")
top = sorted(repos_with_line.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:15]  # ties: alphabetical
for line, repos in top:
    print(f"  {len(repos):>4}  {line[:80]}")


def per_tool_table(column):
    # spec -> repo median -> tool median, so one big repo can't dominate a tool
    per_repo = specs.groupby(["spec_tool", "repo_name"])[column].median()
    out = per_repo.groupby("spec_tool").agg(repos="size", median_ratio="median")
    out["per_spec_median"] = specs.groupby("spec_tool")[column].median()
    return out.round(3).sort_values("median_ratio", ascending=False)


print("\nShare of boilerplate lines per tool (median over repos):\n")
print(per_tool_table("ratio_exact").to_string())
print(
    "\nTakeaway: compare 'median_ratio' (per repo) with 'per_spec_median'. For codex,"
    "\none repo has 99% of the specs, so per spec it looks like ~18% boilerplate but"
    "\nper repo it is ~3%. This is why we average per repo."
)

# ---------------------------------------------------------------------------
# 6. Half-filled lines: mask the filled-in values and recount
# ---------------------------------------------------------------------------
section("6. HALF-FILLED LINES: MASK VALUES, THEN RECOUNT")

demo = ["**Created**: 2026-04-08", "**Feature Branch**: `[014-query-package-catalog]`"]
for d in demo:
    print(f"  {d!r:55} -> {masked(d)!r}")

specs["ratio_masked"], _ = boilerplate_ratios(masked)
compare = per_tool_table("ratio_exact")[["repos", "median_ratio"]].rename(
    columns={"median_ratio": "exact"}
)
compare["masked"] = per_tool_table("ratio_masked").median_ratio
print("\nMedian boilerplate share per tool, exact vs. masked matching:\n")
print(compare.sort_values("masked", ascending=False).to_string())
print(
    "\nTakeaway: masking catches template lines whose values were filled in,"
    "\nso the masked numbers are higher and closer to the truth."
    "\nThe main work of the project is making this step smarter (TF-IDF, embeddings)."
)

