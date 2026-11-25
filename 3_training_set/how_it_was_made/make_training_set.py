"""
Build the training set from the full SpecMine v1.0, in three cached stages.

  1. lines   : every spec line (4+ characters) cleaned exactly like the gold set (common.masked),
               written as (spec, repo, tool, line, pattern) to Parquet: data/full/lines/*.parquet
  2. counts  : DuckDB counts the distinct repos of every pattern and keeps the candidates
               (2+ repos, not one of the 200 hand-labeled gold patterns), with the most common
               original line (example) and tool: data/full/candidates.parquet
               This is also the list the classifier is applied to later.
  3. sample  : SIZE candidates drawn at random (fixed seed), stratified by repo band
               (2 | 3-4 | 5-19 | 20+, equal shares) with no tool above TOOL_CAP of a band:
               3_training_set/how_it_was_made/training_set.csv       (input for agents/label_subset.py)
               3_training_set/how_it_was_made/sampling_summary.csv   (candidates and sample size per band)

Stages 1 and 2 save their progress and skip finished work, so the script can be stopped and
run again at any time (--max-minutes makes it stop on its own; exit code 3 = not finished yet).
Delete data/full/ to start over.

Run from the repo folder (needs pandas, pyarrow, duckdb; about 10-15 minutes in total):
  python 3_training_set/how_it_was_made/make_training_set.py --specs /path/to/specmine-zenodo/specs.jsonl.gz
"""

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import MIN_LINE_LENGTH, MIN_REPOS, masked  # noqa: E402

WORK = Path("data/full")                      # gitignored
OUT = Path("3_training_set/how_it_was_made")
GOLD = Path("1_gold_set/gold_set_final.csv")  # all 200 hand-labeled patterns are excluded
BANDS = [(2, 2, "2"), (3, 4, "3-4"), (5, 19, "5-19"), (20, 10**9, "20+")]
TOOL_CAP = 1 / 3                              # no tool may fill more than this share of a band
CHUNK = 1_000_000                             # lines per Parquet file
PARTS = 8                                     # stage 2 works on 1/PARTS of the patterns at a time
DEADLINE = float("inf")                       # set by --max-minutes


class OutOfTime(Exception):
    pass


def stage_lines(specs):
    """1. Clean every line of every spec and write them to Parquet in chunks (resumable)."""
    folder = WORK / "lines"
    progress = folder / "_progress.json"
    if (folder / "_DONE").exists():
        print(f"1. lines: already done ({folder})")
        return
    folder.mkdir(parents=True, exist_ok=True)
    done = json.loads(progress.read_text()) if progress.exists() else {"specs": 0, "lines": 0, "part": 0}
    rows = {"spec": [], "repo": [], "tool": [], "line": [], "pattern": []}
    n_specs, n_lines, part = done["specs"], done["lines"], done["part"]

    def flush():
        nonlocal rows, part
        pq.write_table(pa.table(rows), folder / f"part{part:04d}.parquet", compression="zstd")
        rows, part = {k: [] for k in rows}, part + 1
        progress.write_text(json.dumps({"specs": n_specs, "lines": n_lines, "part": part}))

    with gzip.open(specs, "rt") as f:
        for i, raw in enumerate(f):
            if i < done["specs"]:
                continue  # finished in an earlier round
            spec = json.loads(raw)
            n_specs += 1
            for line in (spec["content"] or "").splitlines():
                if len(line.strip()) >= MIN_LINE_LENGTH:
                    rows["spec"].append(spec["file_url_sha16"])
                    rows["repo"].append(spec["repo_name"])
                    rows["tool"].append(spec["spec_tool"])
                    rows["line"].append(line.strip())
                    rows["pattern"].append(masked(line))
                    n_lines += 1
            if len(rows["repo"]) >= CHUNK:
                flush()
                print(f"   {n_specs:,} specs, {n_lines:,} lines", flush=True)
                if time.time() > DEADLINE:
                    raise OutOfTime(f"stage 1 at {n_specs:,} specs")
    flush()
    (folder / "_DONE").write_text(json.dumps({"specs": n_specs, "lines": n_lines}))
    print(f"1. lines: {n_specs:,} specs, {n_lines:,} lines -> {folder}")


def stage_counts():
    """2. Repos per pattern; keep candidates (2+ repos, not gold) with their example and tool.
    Done in PARTS independent parts (by a hash of the pattern), each saved as it finishes."""
    out = WORK / "candidates.parquet"
    if out.exists():
        print(f"2. counts: already done ({out})")
        return
    parts = WORK / "candidate_parts"
    parts.mkdir(exist_ok=True)
    (WORK / "duckdb_tmp").mkdir(exist_ok=True)
    db = duckdb.connect()
    db.execute(f"SET memory_limit='1500MB'; SET temp_directory='{WORK / 'duckdb_tmp'}'; "
               "SET preserve_insertion_order=false")
    db.register("gold", pd.read_csv(GOLD, keep_default_na=False, dtype=str)[["pattern"]])
    for k in range(PARTS):
        part = parts / f"part{k}.parquet"
        if part.exists():
            continue
        if time.time() > DEADLINE:
            raise OutOfTime(f"stage 2 at part {k} of {PARTS}")
        lines = f"(SELECT * FROM read_parquet('{WORK / 'lines'}/*.parquet') WHERE hash(pattern) % {PARTS} = {k})"
        # ties for the most common line / tool: alphabetical, same as common.py
        db.execute(f"""
          COPY (
            WITH l AS {lines},
            cand AS (SELECT pattern, count(*) AS repos FROM (SELECT DISTINCT pattern, repo FROM l)
                     GROUP BY pattern HAVING count(*) >= {MIN_REPOS} AND pattern NOT IN (SELECT pattern FROM gold)),
            lc AS (SELECT * FROM l WHERE pattern IN (SELECT pattern FROM cand)),
            ex AS (SELECT pattern, line, count(*) n FROM lc GROUP BY pattern, line
                   QUALIFY row_number() OVER (PARTITION BY pattern ORDER BY n DESC, line) = 1),
            tl AS (SELECT pattern, tool, count(*) n FROM lc GROUP BY pattern, tool
                   QUALIFY row_number() OVER (PARTITION BY pattern ORDER BY n DESC, tool) = 1),
            nl AS (SELECT pattern, count(*) AS lines FROM lc GROUP BY pattern)
            SELECT cand.pattern, cand.repos, ex.line AS example, tl.tool, nl.lines
            FROM cand JOIN ex USING (pattern) JOIN tl USING (pattern) JOIN nl USING (pattern)
          ) TO '{part}.tmp' (FORMAT parquet)""")
        Path(f"{part}.tmp").rename(part)
        print(f"   part {k + 1}/{PARTS} done", flush=True)
    total = db.execute(f"SELECT count(DISTINCT pattern) FROM read_parquet('{WORK / 'lines'}/*.parquet')").fetchone()[0]
    db.execute(f"COPY (SELECT * FROM read_parquet('{parts}/*.parquet') ORDER BY repos DESC, pattern) "
               f"TO '{out}' (FORMAT parquet)")
    db.close()
    (WORK / "counts.json").write_text(json.dumps({"patterns": total, "candidates": len(pd.read_parquet(out))}))
    print(f"2. counts: {total:,} patterns -> {len(pd.read_parquet(out)):,} candidates -> {out}")


def stage_sample(size, seed):
    """3. Stratified random sample: equal share per repo band, no tool above TOOL_CAP of a band."""
    cand = pd.read_parquet(WORK / "candidates.parquet")
    cand["band"] = ""
    for low, high, name in BANDS:
        cand.loc[cand.repos.between(low, high), "band"] = name

    # Equal share per band; a band smaller than its share gives the rest to the other bands.
    sizes = cand.band.value_counts().to_dict()
    quotas, left = {}, size
    for i, name in enumerate(sorted(sizes, key=sizes.get)):                  # smallest band first
        quotas[name] = min(sizes[name], left // (len(sizes) - i))
        left -= quotas[name]

    picked, summary = [], []
    for _, _, name in BANDS:
        pool = cand[cand.band == name].sample(frac=1, random_state=seed)   # shuffled
        quota = quotas[name]
        cap = int(quota * TOOL_CAP) + 1
        take = pool[pool.groupby("tool").cumcount() < cap].head(quota)        # respect the tool cap...
        if len(take) < quota:                                                 # ...unless the band runs out
            take = pd.concat([take, pool.drop(take.index).head(quota - len(take))])
        picked.append(take)
        summary.append({"band": name, "candidates": len(pool), "sampled": len(take),
                        "top_tool_share": round(take.tool.value_counts(normalize=True).max(), 2)})

    sample = pd.concat(picked).sample(frac=1, random_state=seed).reset_index(drop=True)
    sample.insert(0, "id", [f"t{i}" for i in range(1, len(sample) + 1)])
    sample[["id", "pattern", "example", "tool", "repos", "band", "lines"]].to_csv(OUT / "training_set.csv", index=False)
    summary = pd.DataFrame(summary)
    summary.to_csv(OUT / "sampling_summary.csv", index=False)
    print(f"3. sample (seed {seed}):\n{summary.to_string(index=False)}")
    print(f"   tools: {sample.tool.value_counts().to_dict()}")
    print(f"Saved -> {OUT / 'training_set.csv'} ({len(sample)} patterns), {OUT / 'sampling_summary.csv'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--specs", type=Path, required=True, help="full SpecMine v1.0 specs.jsonl.gz")
    parser.add_argument("--size", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--work", type=Path, default=WORK, help="folder for the cached stages")
    parser.add_argument("--max-minutes", type=float, help="stop after about this long (rerun to continue)")
    args = parser.parse_args()
    WORK = args.work
    if args.max_minutes:
        DEADLINE = time.time() + args.max_minutes * 60
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        stage_lines(args.specs)
        stage_counts()
    except OutOfTime as stop:
        print(f"Stopped at {stop}; run the same command again to continue.")
        sys.exit(3)
    stage_sample(args.size, args.seed)
