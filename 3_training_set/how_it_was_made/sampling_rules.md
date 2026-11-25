# Building the training set

The agents label whatever is in `3_training_set/how_it_was_made/training_set.csv`. Make that file meet the rules below, and labeling is one command.

## 1. Output file

`3_training_set/how_it_was_made/training_set.csv`: UTF-8, one row per pattern.

```csv
id,pattern,example,tool,repos
s1,## requirements,## Requirements,openspec,188
s2,**created**: <n>-<n>-<n>,**Created**: 2026-05-13,speckit,84
s3,| factor | weight | description |,| Factor | Weight | Description |,speckit,2
```

| Column | Value |
|---|---|
| `id` | unique string (`s1`, `s2`, …) |
| `pattern` | the cleaned line (rule 2) |
| `example` | the most common original line for this pattern, stripped of surrounding spaces |
| `tool` | the most common `spec_tool` for this pattern |
| `repos` | number of distinct repos the pattern appears in, counted over the **full** SpecMine v1.0 |

## 2.

1. **Cleanup used on the gold set:** 
2. 
   ```python
   import re

   MIN_LINE_LENGTH = 4

   def masked(line):
       line = re.sub(r"\s+", " ", line.strip().lower())  # lowercase, trim, squash spaces
       line = re.sub(r"\[[^\]]*\]", "<x>", line)          # [anything in brackets] -> <x>
       line = re.sub(r"`[^`]*`", "<x>", line)             # `anything in backticks` -> <x>
       return re.sub(r"\d+", "<n>", line)                 # numbers -> <n>

   for line in content.splitlines():                     # content = one spec's raw Markdown
       if len(line.strip()) >= MIN_LINE_LENGTH:
           example = line.strip()                         # -> example column
           pattern = masked(line)                         # -> pattern column
   ```
3. **2+ repos only:** keep patterns with `repos >= 2`.
4. **No gold patterns:** drop every pattern that appears in the `pattern` column of `1_gold_set/gold_set_final.csv` (all 200 rows).

## 3. Counting with DuckDB ?

Python to split and clean each spec, writing `(repo, tool, line, pattern)` rows to Parquet in chunks. Then let DuckDB do the counting:

```python
import duckdb
duckdb.sql("""
  SELECT pattern, count(DISTINCT repo) AS repos, mode(line) AS example, mode(tool) AS tool
  FROM 'lines/*.parquet'
  GROUP BY pattern
  HAVING repos >= 2
""")
```

## 4. Checking:

```bash
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --mock
```


Then run the real labeling:

```bash
python agents/label_subset.py --input 3_training_set/how_it_was_made/training_set.csv --backend cli
```

The labels are written to `3_training_set/how_it_was_made/training_set_labels.csv`.
