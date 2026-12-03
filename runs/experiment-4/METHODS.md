# Experiment 4 · Methods and reproduction

## Research question and design

Can development-error feedback improve a language model’s ability to identify actionable Steam reviews? The primary outcome is useful-class F1. The planned development target was 1.00. The starting plan allowed **one baseline plus 14 revisions**. After V7, the user authorized stopping at V10 if improvement had stalled. We carried forward the earlier three-round patience definition at this checkpoint. V8 exceeded the prior validation maximum, so the criterion for stopping at V10 failed. The planned endpoint remained V15. [Dated run records](versions/) · [Protocol amendment](amendment.json)

The runner was interrupted during V8 to apply that instruction. Its saved 100 development responses and first 24 validation responses were reused along with all prior versions. The optimizer completed the V8 analysis during shutdown. At V10 both splits were scored before the development analysis so the checkpoint could choose between a revision and the final audit. The optimizer payload remained development-only. Validation selects the earliest version with the highest unrounded validation useful F1. The development anchor follows the same earliest-maximum convention using development F1 alone.

The two fixed Starfield samples contain 100 distinct reviews each. Development has 25 useful and 75 non-useful reviews. Validation has 29 useful and 71 non-useful reviews. These samples were stratified by playtime at posting. The three researchers resolved 31 disagreements in each split. Each split carries forward 69 originally unanimous labels. The team supplied revised votes only for the disagreements. All reference decisions were held fixed, including those flagged by the optimizer for possible inconsistency. Compute independent inter-rater agreement from the original submissions only. [Sampling methods](../../METHODS.md) · [Reconciliation](../../results/m2/README.md) · [Development](../../results/m2/development.csv) · [Validation](../../results/m2/validation.csv)

## Model and prompt development

The [manifest](protocol.json) records the classification schema, task, codebook, optimizer instructions, strategy order and SHA-256 fingerprints. The model alias was gpt-6.2-sol in both roles. Each OpenAI Responses API request disabled tools and storage. No temperature or random seed was supplied to the model. Each classifier request used low reasoning effort, a 1,024-token output ceiling and exactly one review as input. The application used up to 24 concurrent review requests, each with its own context. The model returned label 0 or 1 and self-reported confidence in the chosen label from 0 (guessing) to 20 (certain). Confidence had no effect on scoring or selection.

[V1](versions/v01/prompt.txt) consisted of the exact sentence below, a blank line and the verbatim M2 codebook.

> Classify this review using the codebook and return its label (1 = useful, 0 = not useful) and your confidence in that label (integer from 0 = guessing to 20 = certain).

We initiated this rerun after observing [Experiment 3](../experiment-3/README.md). The user hypothesized that the developer investigation test could constrain the search. Comparing the two manifests, only the baseline changed. Each version was classified anew, so inference variation and the downstream revisions also influence the results. A single trajectory per condition cannot establish a local optimum.

For V2–V15, the optimizer generated a replacement guidance section appended to the same baseline. Specifying distinct strategies before running the search encouraged exploration across revisions. The runner applied the strategy order in the manifest. Each revision could also retain useful elements from earlier decisions via the development anchor. The search therefore combines investigator-specified strategies with model-generated guidance.

After development scoring, the optimizer received the current and strongest development prompts, all preceding development matrices and F1 scores, and the text, confidence, prediction and reference label of every current development error. For each miss, the runner identified the correctly classified example with the same predicted class and the greatest Jaccard overlap of unique lowercase word tokens. This pairs a false positive with a true positive and a false negative with a true negative. Ties follow sample order. The comparison measures word overlap, which may miss semantic similarity. The optimizer received no validation examples, predictions, scores or labels. Validation scoring and development analysis could proceed concurrently after freezing the prompt.

Optimizer calls used medium reasoning effort, a 12,000-token limit and a structured response. For each miss the optimizer assigned one category, identified a contributing rule, assessed the evidence and flagged possible label conflicts. The analysis also recorded patterns, hypothesis, change and rationale. The following round replaced the entire guidance section. V15 had a final audit with no next candidate. Error assessments are model-generated research notes. Repeated flags describe the same fixed reviews across prompts.

## Outcomes and uncertainty

With useful as positive, precision is TP/(TP+FP), recall is TP/(TP+FN) and useful F1 is 2TP/(2TP+FP+FN). Non-useful F1 swaps the class roles. Macro F1 averages both class F1 scores. Accuracy is (TP+TN)/100. False-positive and false-negative rates are FP/(TN+FP) and FN/(FN+TP). Matrices have human rows and prediction columns ordered 0, 1. Each F1 change is measured against the preceding and strongest earlier score on that split. The generalization gap is development F1 minus validation F1.

Validation intervals use 2,000 stratified bootstrap samples, preserving each playtime stratum’s size and resampling review IDs with replacement. The Python generator seed is 33206. The same draws are used for every prompt. The lower and upper limits are the interpolated 2.5th and 97.5th percentiles. Resampling requires no new API calls. Intervals quantify review sampling variation conditional on fixed predictions and human codes. They omit inference variation, annotation error and adaptive selection. The paired change table subtracts V1 F1 from each version’s F1 within each resample before taking percentiles. Each version has one prediction per review. No independent test set was scored.

Confidence is ordinal. The means in the score table are descriptive summaries of the recorded integers. The histogram divides each confidence count by its outcome group's size within each split. Repeated predictions across versions are dependent. See the [confidence scale rationale](../../results/m2/README.md#confidence) for the research basis.

## Accounting and reproducibility

Estimated USD per million tokens on December 2, 2026 were 2 for ordinary input, 0.10 for cached reads, 2.50 for 30-minute writes, 5 for 12-hour writes and 10 for output. The calculation substitutes each rate for the corresponding reported input subtype. Output includes reasoning tokens. Estimates use reported usage and exclude taxes and account-specific adjustments. [OpenAI standard short-context pricing](https://developers.openai.com/api/docs/pricing)

Both experiments share the runner and analysis code in runs/experiment-3. The STEAM_EXPERIMENT setting selects the new task, journal and archive. From the repository root, run these offline commands with Python 3.12, NumPy and Matplotlib 3.10.7.

```sh
STEAM_EXPERIMENT=4 python3 runs/experiment-3/audit.py
STEAM_EXPERIMENT=4 python3 runs/experiment-3/figures.py
```

Use standard Python with assertions enabled. The audit replays scoring, fingerprints each request, reconstructs optimizer payloads from development data, verifies indexed assessments and raw responses, and checks selection. Existing CSVs must match regenerated content byte for byte. Figure generation overwrites the derived PNG and SVG copies.

The live entry point is `STEAM_EXPERIMENT=4 python3 runs/experiment-3/study.py`. It uses OPENAI_API_KEY or the project's saved macOS Keychain entry. A completed selection file makes this command return the saved decision. During an incomplete run, the local journal under `.local/experiment-4` records each classification attempt before submission and atomically records its result. The runner reuses completed calls. It retries transient failures up to three attempts and stops for inspection if a classification remains in flight after interruption. A fresh paid replication requires a separate checkout with empty output and journal destinations. Keep the original study archive intact.

Each version stores the exact prompt, development and validation predictions with reference codes, confidence, response IDs, metrics and attempts. Successful response bodies are retained in the raw_response field, without authorization headers. The optimizer request, response and parsed analysis are filed with the version whose errors they examine. For example, the V1 analysis generates the V2 guidance. Journal times are UTC, with provider timestamps also available as Unix seconds. The archived run uses the model alias returned by the service, which may change over time.
