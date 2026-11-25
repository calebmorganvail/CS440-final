"""
Prepare the full SpecMine v1.0 for the classifier, cleaned and filtered exactly like the training set.

Needs the cleaned lines from step 3 (data/full/lines/, made by 3_training_set/how_it_was_made/make_training_set.py).
Writes to 4_full_dataset/:

  patterns.parquet       CLASSIFIER INPUT. One row per pattern in 2+ repos (the gold-set patterns included):
                         pattern_id, pattern, example, tool, repos, lines, in_gold, in_training
                         (same columns as 3_training_set/labeled_training_set.csv, minus label)
  specs.parquet          one row per spec: spec_id, repo, tool, spec_role, author_login, author_type,
                         owner_type, n_lines (all its lines of 4+ characters)
  spec_patterns.parquet  how often each pattern occurs in each spec: spec_id, pattern_id, count
                         (only patterns in 2+ repos; lines in one repo only are never template)

Each part is saved as it finishes; if the script stops, run it again to continue (--max-minutes
makes it stop on its own; exit code 3 = not finished). About 5-10 minutes in total.

Run from the repo folder:
  python 4_full_dataset/how_it_was_made/prepare_full_dataset.py --spec-files <full SpecMine>/data/spec_files.parquet
"""

import argparse
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import MIN_REPOS  # noqa: E402

LINES = "read_parquet('data/full/lines/*.parquet')"
CANDIDATES = Path("data/full/candidates.parquet")    # step 3: patterns in 2+ repos, gold excluded
GOLD = Path("1_gold_set/gold_set_final.csv")
TRAINING = Path("3_training_set/how_it_was_made/training_set.csv")
OUT = Path("4_full_dataset")
PARTS = 8


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec-files", type=Path, required=True, help="full SpecMine data/spec_files.parquet")
    parser.add_argument("--max-minutes", type=float, help="stop after about this long (rerun to continue)")
    args = parser.parse_args()
    deadline = time.time() + args.max_minutes * 60 if args.max_minutes else float("inf")
    if not CANDIDATES.exists():
        raise SystemExit("Run 3_training_set/make_training_set.py first (it makes data/full/).")

    (OUT / "tmp").mkdir(parents=True, exist_ok=True)
    db = duckdb.connect()
    db.execute(f"SET memory_limit='1500MB'; SET temp_directory='{OUT / 'tmp'}'; SET preserve_insertion_order=false")
    db.register("gold", pd.read_csv(GOLD, keep_default_na=False, dtype=str)[["pattern"]])
    db.register("training", pd.read_csv(TRAINING, keep_default_na=False, dtype=str)[["pattern"]])

    # 1. patterns: the step-3 candidates plus the gold-set patterns that are in 2+ repos.
    patterns = OUT / "patterns.parquet"
    if not patterns.exists():
        db.execute(f"""
          COPY (
            WITH l AS (SELECT * FROM {LINES} WHERE pattern IN (SELECT pattern FROM gold)),
            g AS (SELECT pattern, count(DISTINCT repo) AS repos FROM l GROUP BY pattern HAVING count(DISTINCT repo) >= {MIN_REPOS}),
            ex AS (SELECT pattern, line, count(*) n FROM l GROUP BY pattern, line
                   QUALIFY row_number() OVER (PARTITION BY pattern ORDER BY n DESC, line) = 1),
            tl AS (SELECT pattern, tool, count(*) n FROM l GROUP BY pattern, tool
                   QUALIFY row_number() OVER (PARTITION BY pattern ORDER BY n DESC, tool) = 1),
            nl AS (SELECT pattern, count(*) AS lines FROM l GROUP BY pattern),
            allp AS (SELECT pattern, repos, example, tool, lines FROM '{CANDIDATES}'
                     UNION ALL
                     SELECT g.pattern, g.repos, ex.line, tl.tool, nl.lines
                     FROM g JOIN ex USING (pattern) JOIN tl USING (pattern) JOIN nl USING (pattern))
            SELECT row_number() OVER (ORDER BY repos DESC, pattern) AS pattern_id, *,
                   pattern IN (SELECT pattern FROM gold) AS in_gold,
                   pattern IN (SELECT pattern FROM training) AS in_training
            FROM allp ORDER BY pattern_id
          ) TO '{patterns}.tmp' (FORMAT parquet)""")
        Path(f"{patterns}.tmp").rename(patterns)
        print(f"1. patterns: {db.execute(f'SELECT count(*) FROM {chr(39)}{patterns}{chr(39)}').fetchone()[0]:,} -> {patterns}", flush=True)

    # 2. specs: every spec with its line count and author information.
    specs = OUT / "specs.parquet"
    if not specs.exists():
        if time.time() > deadline:
            return stop("specs")
        db.execute(f"""
          COPY (
            SELECT f.file_url_sha16 AS spec_id, f.repo_name AS repo, f.spec_tool AS tool, f.spec_role,
                   f.file_first_commit_author_login AS author_login,
                   coalesce(f.file_first_commit_author_type, 'unknown') AS author_type,
                   f.owner_type, coalesce(n.n_lines, 0) AS n_lines
            FROM read_parquet('{args.spec_files}') f
            LEFT JOIN (SELECT spec, count(*) AS n_lines FROM {LINES} GROUP BY spec) n ON n.spec = f.file_url_sha16
            ORDER BY spec_id
          ) TO '{specs}.tmp' (FORMAT parquet)""")
        Path(f"{specs}.tmp").rename(specs)
        print(f"2. specs: {db.execute(f'SELECT count(*) FROM {chr(39)}{specs}{chr(39)}').fetchone()[0]:,} -> {specs}", flush=True)

    # 3. spec_patterns: count of each pattern in each spec, in PARTS parts.
    final = OUT / "spec_patterns.parquet"
    if not final.exists():
        parts = OUT / "spec_pattern_parts"
        parts.mkdir(exist_ok=True)
        for k in range(PARTS):
            part = parts / f"part{k}.parquet"
            if part.exists():
                continue
            if time.time() > deadline:
                return stop(f"spec_patterns part {k + 1} of {PARTS}")
            db.execute(f"""
              COPY (
                SELECT l.spec AS spec_id, p.pattern_id, count(*) AS count
                FROM (SELECT spec, pattern FROM {LINES} WHERE hash(pattern) % {PARTS} = {k}) l
                JOIN (SELECT pattern, pattern_id FROM '{patterns}' WHERE hash(pattern) % {PARTS} = {k}) p USING (pattern)
                GROUP BY l.spec, p.pattern_id
              ) TO '{part}.tmp' (FORMAT parquet)""")
            Path(f"{part}.tmp").rename(part)
            print(f"   spec_patterns part {k + 1}/{PARTS} done", flush=True)
        db.execute(f"COPY (SELECT * FROM read_parquet('{parts}/*.parquet') ORDER BY spec_id, pattern_id) "
                   f"TO '{final}' (FORMAT parquet)")
        for part in parts.glob("*.parquet"):
            part.unlink()
        parts.rmdir()
        print(f"3. spec_patterns: {db.execute(f'SELECT count(*) FROM {chr(39)}{final}{chr(39)}').fetchone()[0]:,} rows -> {final}")
    print("Done. Classifier input: 4_full_dataset/patterns.parquet")


def stop(where):
    print(f"Stopped before {where}; run the same command again to continue.")
    sys.exit(3)


if __name__ == "__main__":
    main()
