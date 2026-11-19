"""
Shared definitions used by every script, so they all agree on what a "line" and a "pattern" are.

  pattern   : a spec line after cleanup (lowercase, numbers -> <n>, [brackets]/`backticks` -> <x>)

Our definition of template: a line can only be template if its pattern appears in at least
MIN_REPOS (2) different repos. Patterns in one repo only are never template, so they are
left out of the gold set and of every set the agents label.
"""

import gzip
import json
import re
from pathlib import Path

import pandas as pd

DATA = Path("data/specmine_500")
CACHE = Path("data/lines_500.parquet")  # every spec line with its pattern (built once, gitignored)
MIN_REPOS = 2                       # a template pattern must appear in at least this many repos
MIN_LINE_LENGTH = 4                 # ignore lines shorter than this ("---", "", ...)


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
    return re.sub(r"\d+", "<n>", line)         # numbers


def load_lines():
    """One row per spec line: spec id, repo, tool, original line, pattern. Cached after the first run."""
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    if not (DATA / "specs.jsonl.gz").exists():
        raise SystemExit("Dataset not found. Run:\n"
                         "  git clone --depth 1 https://github.com/shyamagarwal13/specmine-official data/specmine_500")
    rows = []
    with gzip.open(DATA / "specs.jsonl.gz", "rt") as f:
        for spec in map(json.loads, f):
            for line in spec["content"].splitlines():
                if len(line.strip()) >= MIN_LINE_LENGTH:
                    rows.append((spec["file_url_sha16"], spec["repo_name"], spec["spec_tool"],
                                 line.strip(), masked(line)))
    lines = pd.DataFrame(rows, columns=["spec", "repo_name", "tool", "line", "pattern"])
    lines.to_parquet(CACHE, index=False)
    return lines


def load_patterns(lines=None):
    """One row per pattern: how many repos it appears in, its most common original line and tool."""
    lines = load_lines() if lines is None else lines
    patterns = lines.groupby("pattern").repo_name.nunique().rename("repos").to_frame()

    def most_common(column):
        counts = lines.groupby(["pattern", column]).size().reset_index(name="n")
        counts = counts.sort_values(["pattern", "n", column], ascending=[True, False, True])
        return counts.drop_duplicates("pattern").set_index("pattern")[column]

    patterns["example"] = most_common("line")
    patterns["tool"] = most_common("tool")
    return patterns.reset_index()

