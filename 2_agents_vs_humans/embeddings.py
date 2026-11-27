"""
Static word embedding method: a "fuzzy" repeat count, like tfidf.py, but with word vectors.

tfidf.py compares lines by weighted words. This script first learns a vector for every word
(static: one vector per word, no context), then represents each line as the average of its
word vectors. Lines with similar meaning get similar vectors, so reworded template lines
can match even when they share few exact words.

  1. Learn word vectors with word2vec (skip-gram, gensim) on every distinct word-line in the
     500-repo sample. No pretrained download is needed; the vectors come from this corpus.
     Lines with no words (formatting, code) get no vector and are `not`.
  2. Line vector = average of its word vectors, scaled to length 1.
  3. A gold line is template if lines with cosine similarity >= SIMILARITY to it appear in
     >= MIN_REPOS different repos (same rule as tfidf.py, same cutoff as the baselines).
  4. The gold labels are used only by evaluate.py, never here.
     `--sweep` prints scores for other similarity thresholds, to show the result is robust.

Writes 2_agents_vs_humans/predictions/embeddings.csv and embeddings_rule.csv (columns id,prediction).

Run from the repo folder:  python 2_agents_vs_humans/embeddings.py   (a few minutes)
                           python 2_agents_vs_humans/embeddings.py --sweep
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from gensim.models import Word2Vec
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import load_lines 

GOLD_SET = Path("1_gold_set")
PREDICTIONS = Path("2_agents_vs_humans/predictions")
MIN_REPOS = 5           
SIMILARITY = 0.9      
SEED = 42
DIM = 100

WORD = re.compile(r"[^\W\d_]+") 
SCENARIO_OR_ID = re.compile(r"\*\*(?:when|then|given|and|but)\*\*|^#+\s*(?:requirement|scenario)\s*:|\b[a-z]+-<n>\b")


def words(pattern):
    """'## <n>. Out of Scope (non-goals)' -> ['out', 'of', 'scope', 'non', 'goals']"""
    return WORD.findall(pattern.replace("<x>", " ").replace("<n>", " ").lower())


print("Reading spec lines ...")
repos_of = defaultdict(set)  # ('out', 'of', 'scope') -> {repo1, repo7, ...}
spec_lines = load_lines()
for pattern, repos in spec_lines.groupby("pattern").repo_name.unique().items():
    bag = tuple(words(pattern))
    if bag:
        repos_of[bag].update(repos)

lines = list(repos_of)
all_repos = sorted(set().union(*repos_of.values()))
print(f"{len(lines):,} distinct word-lines from {len(all_repos)} repos")

repo_index = {repo: i for i, repo in enumerate(all_repos)}
row, col = [], []
for i, bag in enumerate(lines):
    for repo in repos_of[bag]:
        row.append(i)
        col.append(repo_index[repo])
line_in_repo = sparse.csr_matrix((np.ones(len(row)), (row, col)), shape=(len(lines), len(all_repos)))

print("Training word2vec ...")
model = Word2Vec(
    sentences=[list(bag) for bag in lines],
    vector_size=DIM, window=5, min_count=2, sg=1, epochs=5, seed=SEED, workers=4,
)
vocab = model.wv
print(f"Vocabulary: {len(vocab.index_to_key):,} words, {DIM} dimensions")


def line_vectors(bags):
    """Average of the word vectors, scaled to length 1. A line with no known words is all zeros."""
    out = np.zeros((len(bags), DIM), dtype=np.float32)
    for i, bag in enumerate(bags):
        known = [vocab[w] for w in bag if w in vocab]
        if known:
            out[i] = np.mean(known, axis=0)
    norms = np.linalg.norm(out, axis=1, keepdims=True)
    return out / np.where(norms == 0, 1, norms)


all_vectors = line_vectors(lines)

gold = pd.read_csv(GOLD_SET / "gold_set.csv", keep_default_na=False, dtype=str)
gold_bags = [tuple(words(p)) for p in gold.pattern]
gold_vectors = line_vectors(gold_bags)


def repo_counts(threshold):
    """For each gold line: in how many repos does a line with cosine >= threshold appear?"""
    counts = []
    for start in range(0, len(gold_vectors), 20):  # chunks keep memory small
        sims = gold_vectors[start:start + 20] @ all_vectors.T
        for i, bag in enumerate(gold_bags[start:start + 20]):
            if not bag:  # no words in vocabulary: formatting or code (rules 8, 9)
                counts.append(0)
                continue
            close = np.flatnonzero(sims[i] >= threshold)
            counts.append(int((line_in_repo[close].sum(axis=0) > 0).sum()))
    return np.array(counts)


def predict(threshold, rule=False):
    is_template = repo_counts(threshold) >= MIN_REPOS
    if rule:
        is_template &= ~gold.pattern.str.contains(SCENARIO_OR_ID).to_numpy()
    return pd.Series(np.where(is_template, "template", "not"))


if "--sweep" in sys.argv:
    truth = gold.final
    print(f"\n{'method':12} {'similarity':>10} {'precision':>9} {'recall':>6} {'f1':>5}")
    for name, rule in [("embeddings", False), ("embeddings_rule", True)]:
        for threshold in [0.8, 0.85, 0.9, 0.95]:
            pred = predict(threshold, rule)
            tp = ((pred == "template") & (truth == "template")).sum()
            p = tp / max((pred == "template").sum(), 1)
            r = tp / (truth == "template").sum()
            f1 = 2 * p * r / (p + r) if p + r else 0
            print(f"{name:12} {threshold:>10} {p:>9.2f} {r:>6.2f} {f1:>5.2f}")
    sys.exit()

for name, rule in [("embeddings", False), ("embeddings_rule", True)]:
    pred = predict(SIMILARITY, rule)
    pd.DataFrame({"id": gold.id, "prediction": pred}).to_csv(PREDICTIONS / f"{name}.csv", index=False)
    print(f"Saved -> {PREDICTIONS}/{name}.csv  ({(pred == 'template').sum()} template)")
