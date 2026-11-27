"""
Turn the classifier's labels into the results: share of template lines per spec, by tool and by author.

  In : --labels  the classifier's output for 4_full_dataset/patterns.parquet, one row per pattern,
                 CSV or Parquet with columns pattern_id, label (template / not)
       4_full_dataset/specs.parquet, 4_full_dataset/spec_patterns.parquet
  Out: 4_full_dataset/results/
         spec_ratios.parquet   one row per spec: spec_id, repo, tool, author_type, owner_type,
                               n_lines, template_lines, ratio
         by_tool.csv           per tool: repos, specs, median and mean ratio over repos
         by_author_type.csv    the same per author type (User / Bot / unknown ...)
         by_owner_type.csv     the same per repo owner type (User / Organization)

Lines whose pattern is in one repo only count as not template (our definition). Specs without
any line of 4+ characters are left out. Groups are compared per repo: a repo's ratio is the median
of its specs, then the group's ratio is the median over its repos, so one big repo can't dominate.

Run from the repo folder:  python 4_full_dataset/apply_labels.py --labels 4_full_dataset/pattern_labels.csv
"""

import argparse
from pathlib import Path

import duckdb
import pandas as pd

FOLDER = Path("4_full_dataset")
OUT = FOLDER / "results/final_results"


def compare(specs, column):
    per_repo = specs.groupby([column, "repo"]).ratio.median()
    table = per_repo.groupby(column).agg(repos="size", median_ratio="median", mean_ratio="mean")
    table.insert(1, "specs", specs.groupby(column).size())
    return table.round(3).sort_values("median_ratio", ascending=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, required=True, help="CSV or Parquet: pattern_id, label")
    args = parser.parse_args()

    labels = (pd.read_parquet(args.labels) if args.labels.suffix == ".parquet"
              else pd.read_csv(args.labels))[["pattern_id", "label", "confidence"]]
    labels["label"] = labels.label.astype(str).str.strip().str.lower()
    patterns = pd.read_parquet(FOLDER / "patterns.parquet", columns=["pattern_id"])
    missing = set(patterns.pattern_id) - set(labels.pattern_id)
    bad = set(labels.label) - {"template", "not"}
    if not labels.pattern_id.is_unique:
        raise SystemExit("The labels file has duplicate pattern_id values. Fix it before running.")
    if bad:
        raise SystemExit(f"The labels file has invalid label values: {sorted(bad)}. Only 'template' and 'not' are allowed.")
    if missing:
        raise SystemExit(f"{len(missing):,} pattern(s) in patterns.parquet have no label "
                         f"(first IDs: {sorted(missing)[:5]}). Run build_complete_labels.py first, "
                         "so every pattern is labeled before the shares are computed.")

    db = duckdb.connect()
    db.register("labels", labels)
    specs = db.execute(f"""
      SELECT s.spec_id, s.repo, s.tool, s.author_type, s.owner_type, s.n_lines,
             coalesce(t.template_lines, 0) AS template_lines,
             coalesce(t.template_lines, 0) / s.n_lines AS ratio
      FROM '{FOLDER / "specs.parquet"}' s
      LEFT JOIN (SELECT sp.spec_id, sum(sp.count) AS template_lines
                 FROM '{FOLDER / "spec_patterns.parquet"}' sp JOIN labels USING (pattern_id)
                 WHERE labels.label = 'template' GROUP BY sp.spec_id) t USING (spec_id)
      WHERE s.n_lines > 0""").df()

    OUT.mkdir(exist_ok=True)
    specs.to_parquet(OUT / "final_spec_ratios.parquet", index=False)
    print(f"Patterns labeled template: {(labels.label == 'template').sum():,} of {len(labels):,}")
    print(f"Specs: {len(specs):,}; template lines: {specs.template_lines.sum() / specs.n_lines.sum():.1%} of all lines; "
          f"median spec: {specs.ratio.median():.1%}\n")
    for column in ("tool", "author_type", "owner_type"):
        table = compare(specs, column)
        table.to_csv(OUT / f"final_by_{column}.csv")
        print(f"By {column} (ratio = share of template lines; median over repos):\n{table.to_string()}\n")
    print(f"Saved -> {OUT}/final_spec_ratios.parquet, final_by_tool.csv, final_by_author_type.csv, final_by_owner_type.csv")


if __name__ == "__main__":
    main()
