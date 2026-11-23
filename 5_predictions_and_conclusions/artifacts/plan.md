# Plan: classify full-dataset patterns

## Goal and scope

Create a reproducible notebook that learns from `3_training_set/labeled_training_set.csv`, classifies eligible rows in `4_full_dataset/patterns.parquet`, and writes `labeled_patterns.csv` with exactly `pattern_id,label,confidence`. This is a plan only; do not build or run the notebook yet.

The notebook and output will use the existing `5_predictions_and_conclusions` directory.

## What exists

- The training CSV has 3,000 rows, 486 `template` and 2,514 `not`. Its relevant columns are `pattern` and `label`; `id` is a training-set identifier, not the output `pattern_id`.
- The full-dataset README describes 1,023,351 patterns, already restricted to patterns appearing in at least two repositories, with `pattern_id`, `pattern`, `in_gold`, and `in_training`. These are documented counts, not counts verified from the Parquet file.
- The 140-row human gold set has no exact pattern overlap with the training CSV in the current files. Gold data must not be used for training, validation, threshold selection, or output predictions under this plan.
- `pipeline-tests/proofofconcept.ipynb` is an existing untracked experiment, not a production pipeline. Its gold-based demo and illustrative uncalibrated confidence threshold must not be copied as the evaluation or confidence policy.
- `4_full_dataset/apply_labels.py` requires a label for **every** pattern in the Parquet file. The requested eligible-only output will intentionally omit gold and training rows, so this script will reject it. Resolving downstream integration is a separate decision; do not alter the exclusion rule or fill in omitted rows silently.
- The currently available `python` lacks pandas, PyArrow, scikit-learn, and DuckDB. Verify the selected notebook kernel and dependencies during implementation; no packages were installed for this plan.

## Data and leakage contract

1. The initial supervised model uses only training `pattern` text and its `label`. Later training may also use eligible unlabeled patterns, their model-generated pseudo-labels, and explicitly human-reviewed labels. Model features remain pattern text only. `pattern_id` is carried separately for tracking and output; flags are used only for filtering and integrity checks. Never use `id`, `example`, `tool`, `repos`, `band`, `lines`, `adjudicated`, flags, confidence, or identifiers as features.
2. Before any model fitting or inference, exclude every full-dataset row where `in_gold` **or** `in_training` is true. Count total, gold-flagged, training-flagged, flagged by both, excluded by either, and eligible; assert `total = excluded + eligible`. Reject null or unrecognized flag values rather than treating them as false.
3. Validate required columns, nonempty string patterns, non-null unique full-dataset `pattern_id`, supported non-null labels (`template` or `not`), and duplicate/conflicting training patterns. Abort with actionable errors instead of dropping invalid data silently.
4. As integrity checks only, compare eligible text against both the training CSV and **all 200** patterns in `1_gold_set/gold_set_final.csv`, not just the 140-row eligible gold subset. Abort on any overlap, including flags inconsistent with a match; report counts rather than using these fields as features. Also report training/gold overlap. Investigate discrepancies in either direction before proceeding; do not silently relabel, reassign flags, or rewrite inputs. The filtering flags remain the primary eligibility rule.
5. Before fitting, split the labeled CSV into stratified train, validation, and untouched test sets. Start with a reproducible 60/20/20 split (approximately 1,800/600/600), subject to preserving group boundaries and both classes in all sets; report actual counts and class proportions. Check exact duplicates and conflicting labels first; group related/near-duplicate patterns where defensible and feasible, so variants do not cross splits. Grouping can make exact proportions impossible; report deviations and stop if a valid split cannot be made.
6. During model development, fit the initial preprocessing, vocabulary, IDF, model, and calibration using the training partition only. Later fits may additionally use eligible unlabeled patterns, pseudo-labels, and completed human reviews under the constraints above. Tune model settings, pseudo-label policy, and review strategy using validation results; if cross-validation is used within training, fit the complete pipeline separately in each fold. Validation and test rows or grouped variants must not enter model fitting, pseudo-label pools, or human-review training data. Freeze the full procedure before looking at test results.
7. Agent labels are imperfect and the training sample may not represent the full corpus. Validation/test scores estimate agreement with those agent labels under the split, not guaranteed accuracy against human judgment or the whole population. Gold remains untouched except for integrity checks. Repeated tuning after inspecting test results invalidates that test as an independent final assessment; use a new untouched, appropriately sourced test set for any later independent evaluation.

## Labels and confidence

- Encode `not = 0` and `template = 1` in memory, retaining the CSV unchanged. Scikit-learn already supports string labels for binary classification, so conversion is a convenient convention, not an expected accuracy or speed improvement. Decode to `not`/`template` for the output and existing downstream conventions.
- For each exported label, `confidence` is the final model's estimated probability of **that exported class**, in `[0, 1]`, after the selected calibration procedure. For ordinary model predictions this is the winning-class probability, not always `P(template)`. For a retained human correction that differs from the model prediction, it can be below 0.5; it does not represent confidence in the human's correctness.
- A score is not a guarantee of accuracy. Calibration is assessed on held-out labeled data and may not transfer to the full corpus; scores for human-reviewed or pseudo-labeled examples subsequently used in fitting are in-sample and can be optimistic.

## Proposed notebook structure and implementation tasks

### 1. Setup and input checks

- [ ] T001 [Plan:1.1] Create `5_predictions_and_conclusions\classify_patterns.ipynb` with purpose, data contract, reproducibility seed, dependency instructions, root-path discovery, and explicit input/output paths. Support launching from the repository root or notebook folder.
- [ ] T002 [Plan:1.2] Load the training CSV and inspect the Parquet schema using the selected local kernel; validate the contract above. Show training class balance, full-dataset exclusion counts including the flag overlap, and integrity-check results. Save an ineligible-pattern inventory separately as `5_predictions_and_conclusions\ineligible_patterns.csv` with `pattern_id,in_gold,in_training`, for later downstream work. Never print raw examples unnecessarily.
- [ ] T003 [Plan:1.3] Check that the input snapshot and flag/text agreement are suitable for the run, including uniqueness and eligible-versus-gold/training exact-text overlaps. On invalid inputs, stop with counts and remediation guidance.

### 2. Establish a leakage-safe supervised baseline

- [ ] T004 [Plan:2.1] Encode labels in memory; create reproducible stratified train/validation/test splits with the group and leakage controls above. Report split sizes and class counts; keep test data isolated until final evaluation.
- [ ] T005 [Plan:2.2] Fit the initial supervised baseline exclusively on the training partition of the labeled CSV, using a pattern-only TF-IDF and logistic regression pipeline. Explore word and/or character features and class weighting through training-only folds and/or validation comparisons; ensure tokenization retains useful markers such as `<x>`, `<n>`, and Markdown punctuation. Treat these as candidate settings, not assumed improvements.
- [ ] T006 [Plan:2.3] Compare the supervised candidates on validation data using balanced accuracy, per-class precision, recall and F1, confusion matrices, macro F1, and positive-class precision-recall curves and PR-AUC. Use `template = 1` as the positive class and compute scores from `P(template)`, not hard labels. Report scikit-learn average precision (AP) explicitly as the primary PR summary; if trapezoidal PR-AUC is also shown, name it separately. Include class prevalence and a majority-class baseline; account for the 16.2% template class rather than relying on accuracy alone.

### 3. Confidence, self-training, and human review

- [ ] T007 [Plan:3.1] Calibrate using training-only out-of-fold predictions or a separate training calibration partition, with the complete vectorizer/classifier fitted independently within each fold. Assess calibration on validation data using reliability diagnostics, Brier score, and per-class precision versus coverage; report sample sizes and uncertainty. Tune any thresholds on validation, never test.
- [ ] T008 [Plan:3.2] After the initial supervised baseline, compare a bounded self-training experiment using only eligible unlabeled pattern text. Exclude validation/test patterns and grouped variants from the pool, and do so per fold when cross-validating. Set a reproducible seed, confidence threshold, iteration/size limits, and stopping criteria; track pseudo-label counts by class and compare validation metrics against the baseline. Self-training automatically uses model-generated labels and does not inherently require human input; it can reinforce errors, so do not assume improvement.
- [ ] T009 [Plan:3.3] Provide a notebook section that proposes specific review batches from eligible patterns, including low-confidence cases and a reproducible random sample for context. Display `pattern_id`, pattern, predicted label, and confidence for the user to inspect; let the user provide `template`/`not` corrections or confirmations. Define a manageable batch size in the notebook and report selection criteria and counts. Keep review data separate from the original CSV and from the final output.
- [ ] T010 [Plan:3.4] Validate and persist completed reviews keyed by `pattern_id`, with reviewed label, status, and provenance; incomplete or invalid responses are not training labels. Resume without losing earlier reviews, detect conflicting duplicates, and exclude gold/training and validation/test matches or grouped variants. Show how to incorporate only explicitly completed reviews into later fitting, remove reviewed examples from the pseudo-label pool, and rerun validation metrics. Human-reviewed labels take precedence in the final output; never silently present pseudo-labels as human-reviewed. Do not change the original training CSV.
- [ ] T011 [Plan:3.5] Iterate review and model selection using validation only, then freeze the selected supervised or semi-supervised procedure, hyperparameters, calibration and review policy. Show changes in balanced accuracy, AP, per-class metrics, and confidence diagnostics; retain the supervised model if experiments do not help.

### 4. Final evaluation and inference

- [ ] T012 [Plan:4.1] Evaluate the frozen procedure once on the untouched test set. Report balanced accuracy, AP and PR curve for `template`, per-class precision/recall/F1, macro F1, confusion matrix, calibration, confidence coverage, high-confidence error rates, and sample sizes/uncertainty. A high probability is not proof of correctness, especially under dataset shift.
- [ ] T013 [Plan:4.2] Refit the frozen procedure using the available labeled CSV data and approved reviewed examples, plus pseudo-labels if selected. Keep calibration free of in-sample leakage. The reported test result estimates the frozen procedure before final refit, not an independent test of the refitted model. Do not use the test score to decide further tuning.
- [ ] T014 [Plan:4.3] Read only the required Parquet columns and predict all eligible rows in bounded batches using sparse features; keep IDs out of the model. Report progress, class distribution, confidence distribution, and high-/low-confidence counts. Keep resource limits practical for roughly one million documented rows; fail explicitly if processing cannot complete.
- [ ] T015 [Plan:4.4] Assign every eligible row a label even when confidence is low. Preserve completed human-reviewed labels over model predictions and calculate confidence for the exported class using the final model. Report low-confidence counts and limitations; do not gate complete output on a confidence threshold or imply universal correctness.

### 5. Output validation and handoff

- [ ] T016 [Plan:5.1] Write `5_predictions_and_conclusions\labeled_patterns.csv` with exactly `pattern_id,label,confidence`, no index, and labels limited to `template` and `not`. Write to a temporary file and publish only after validation so a failed run cannot leave a success-shaped partial output.
- [ ] T017 [Plan:5.2] Verify unique IDs, non-null supported labels, finite confidence in `[0, 1]`, exactly one output per eligible input ID, no excluded or unexpected IDs, correct row count, and a successful CSV read-back. Record the input snapshot, seed, package versions, settings, counts, metrics, and limitations in notebook output; keep review artifacts separate from the final CSV.
- [ ] T018 [Plan:5.3] Document how to run the notebook, conduct and resume reviews, and interpret confidence and metrics. Note the incompatibility with `apply_labels.py`, but defer downstream integration until the ML algorithm and ineligible-pattern inventory are available. Do not change that script or create a complete merged label file as part of this work.

## Decisions to make before implementation

1. **Review workflow:** refine the suggested review-batch size and whether to select additional representative or uncertain examples; the notebook will support explicit human corrections and resumable review.
2. **Evaluation targets:** decide which balanced accuracy, average precision, class-specific recall/precision, and calibration results are satisfactory. Every eligible row still gets a label even if results or confidence fall short.
3. **Downstream analysis:** defer the `apply_labels.py` integration decision until after implementation and the ineligible-pattern inventory, as requested.

## Requirement mapping

| Requirement | Plan items | Evidence after implementation |
|---|---|---|
| Initial training uses the labeled CSV and pattern text only | 1.2, 2.1-2.2 | Notebook validation and supervised training pipeline |
| Avoid leakage, including gold/training exclusion | 1.2-1.3, 2.1-2.2, 3.1-3.4 | Notebook filtering, overlap checks, split and fold setup |
| Show how many rows were ignored | 1.2 | Notebook exclusion-count output |
| Stratify train, validation and test; tune without using test | 2.1-2.3, 3.1-3.5, 4.1 | Split summary, validation and frozen test evaluation |
| Report balanced accuracy and precision-recall performance | 2.3, 3.5, 4.1 | Validation/test metrics and PR curves |
| Assess confidence; support self-training and human review | 3.1-3.5, 4.1-4.4 | Notebook diagnostics, experiments and review records |
| Classify eligible full-dataset patterns | 4.2-4.4 | Batched inference and coverage summary |
| Export only `pattern_id,label,confidence` to `labeled_patterns.csv` | 5.1-5.2 | Validated output file |
| Explain notebook structure and important ML considerations | 1-5 | This plan and subsequent notebook sections |
