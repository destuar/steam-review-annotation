# M2 · Iterative prompt optimization

[Research results](RESULTS.md) · [F1 comparison](useful-f1.png) · [Development chart](development-useful-f1.png) · [Scores](scores.csv) · [Confidence bands](confidence.csv)

## Design

On December 2, 2026, the team restarted the study with an actionability criterion. [Reference data and reconciliation](../../results/m2/README.md) describe the 62 meeting decisions and 138 original unanimous labels. The two original stratified samples have distinct review IDs. Development includes 25 useful reviews and validation includes 29. Each contains 100 reviews. Human labels stay fixed throughout the search.

The [experiment manifest](experiment/protocol.json) records the reference fingerprints, exact baseline, model settings, revision instructions and stopping criterion. V1 contains the task, 0–20 confidence instructions and the entire [M2 codebook](../../results/m2/codebook.md). Every version classifies each review in a separate OpenAI Responses request with gpt-6.2-sol, low reasoning effort, a 1,024-token output limit, tools disabled, storage disabled and a strict two-field JSON schema. The text is the sole review input. Each call produces one binary label and an integer confidence in that label. The runner keeps up to 12 calls in flight. No sampling seed or temperature was specified. Each scored cell comes from one classification, so this design cannot isolate prompt effects from inference variability.

For V2 onward, a separate gpt-6.2-sol request uses medium reasoning effort and a 12,000-token output limit. It receives the preceding prompt, best development prompt, development matrix and F1 history, and every preceding development error with its text, predicted class and human class. It must assess every error by index, synthesize patterns, propose a hypothesis and return new guidance. The program replaces the prior guidance while retaining V1 verbatim. Each candidate is frozen before either split is scored. The optimizer receives no validation cases, labels, scores or matrices.

Useful F1 is 2TP / (2TP + FP + FN). Each version must have all 100 valid predictions per split. V1 sets the baseline. A strictly higher unrounded validation F1 resets patience to zero. Ties and declines count toward three consecutive rounds without a new maximum. The earliest maximum wins. This changes the earlier plan to postpone validation. The reused validation sample now controls both stopping and selection. A fresh independent test would be needed for an out-of-sample estimate after selection.

## Uncertainty and confidence

The shaded interval uses the earlier study's 2,000 paired bootstrap draws with seed 33206. Each draw resamples whole reviews with replacement within the original validation playtime strata, preserving stratum sizes. The same draws apply to every version. The limits are interpolated 2.5th and 97.5th percentiles. These pointwise intervals describe review sampling variability conditional on the predictions. They omit rerun variability, annotation uncertainty and selection effects. Bootstrap draws require no further model calls.

The separate confidence table reports observed accuracy within the planned 0–5, 6–10, 11–15 and 16–20 bands. Empty bands have undefined accuracy. A high self-rating expresses confidence in whichever label was chosen. Confidence never changes a prediction, weight, stopping decision or selection. [Scale rationale and research sources](../../results/m2/README.md#confidence)

## Audit and reproduction

Run from the repository root with Python 3.12 and Matplotlib 3.10.7.

- `python3 runs/m2/report.py` verifies archived responses, input hashes, error coverage, revision inputs, scores, stopping and selection offline. It recreates the figures and checks existing CSVs against regenerated values.
- `python3 runs/m2/loop.py` resumes an incomplete experiment using OPENAI_API_KEY or the saved macOS project key. With a completed selection file it prints the result and exits. For a paid replication, use a separate clean checkout with empty experiment and journal destinations. Preserve the original archive.
- The runner journals each request in `.local/m2/` before submission, saves the result atomically, and reuses completed classification attempts. It stops on an unresolved in-flight record. Inspect any such record before retrying. Transient errors have up to three attempts. Completed split journals are consolidated in attempts.jsonl.
- Each version directory contains prompt.txt and decision.json. Each split includes predictions.csv, metrics.json, errors.json and attempts.jsonl with model metadata, request and response identifiers, token usage, timestamps in UTC and raw classification text. Revision directories also contain the exact optimizer request, response and parsed revision. Match each assessment by index to the preceding development errors.json. Matrix rows represent human labels and columns represent model labels in order 0, 1.
