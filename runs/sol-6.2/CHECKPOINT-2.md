# Checkpoint 2 · Identifying useful player feedback in Steam reviews

**Diego Estuar, Chen Yun Wen and Ninja · December 1, 2026 (Pacific)**

GPT-6.2 Sol recovered 27 of the 28 Starfield reviews the team labeled useful. It retained 56 reviews for a developer to inspect, including 29 the team labeled not useful. This run supports testing Sol as a first-pass filter with human review. Its 48.2% useful-class precision gives little support for automatically treating retained reviews as gold labels.

## 1. Working repository and methods

One observation was one English-tagged Starfield review. The frozen study drew 100 reviews from 118,863 eligible records, proportionally stratified by playtime at posting with seed `IST332-2026`. The five bands contributed 3, 15, 12, 70 and 0 reviews (up to 2 hours, over 2–12, over 12–24, over 24, and missing). Cleaning removed Steam markup and masked links and identifiers while retaining wording, punctuation and negation. Each rater independently saw the same review IDs in a different order. M1 assigns 1 when at least one concrete observation about a feature, problem or player experience could inform a developer decision. [Corpus preparation and sampling](../../METHODS.md)

Diego, Chen and Ninja independently coded all 100. The team used majority vote after examining agreement. Sixty-nine reviews were unanimous and 31 split 2–1. One unanimous review had a flag and kept its majority label. The gold set has 28 useful and 72 not useful. Before reconciliation, Diego–Chen agreed on 74% (Cohen’s κ 0.443), Diego–Ninja on 79% (κ 0.551), and Chen–Ninja on 85% (κ 0.570). Three-rater Fleiss’ κ was 0.505 (95% stratified bootstrap interval 0.338–0.639). These labels measure the team’s interpretation of usefulness to a developer. [Gold codes](../../results/gold/final-codes.csv)

**Experiment log.** The constant reference predicted 0 for every ID. Sol classified each complete cleaned text separately with the M1 rules and the original codebook examples. The ID stayed local. Both configurations used the same units, gold labels and scoring rules. There was no model fitting, prompt search or study-specific labeled demonstration. The team and protocol author had already seen human-label prevalence and agreement. No human judgments, notes, class counts or prior responses were included in the API requests. [Frozen protocol](PROTOCOL.md) · [Exact prompt](prompt.txt) · [Request settings](config.json)

| Stage | Record |
|---|---|
| Reference established | Human gold committed at `2f1a03c`. The constant-0 reference uses the known majority class and yields a descriptive benchmark. |
| Before inference | Prompt, inputs, request settings and analysis rules committed at `95140e2`. |
| Setup issue | The first three TLS handshakes failed before review transmission. The local Python had no trusted root certificates loaded. The runner then used the macOS CA bundle and verified the certificate. The research settings stayed fixed. |
| API execution | OpenAI Responses API, requested and returned model `gpt-6.2-sol`, low reasoning effort, 1,024 maximum output tokens, strict binary JSON output, no tools, provider-default sampling. The provider returned the model alias without a dated snapshot. |
| Recorded outputs | 100 successful responses, 100 distinct response IDs, zero refusals and zero invalid labels. Successful calls spanned 02:43:26–02:45:30 UTC December 2 (December 1 Pacific). Usage was 38,925 input tokens and 1,400 output tokens. |
| Before scoring | All predictions and attempt records were committed at `6262913`. The scoring step then joined results to gold by review ID. |

[Blinded inputs](inputs.jsonl) · [API attempts and outputs](attempts.jsonl) · [Locked predictions](predictions.csv)

## 2. Initial results

| Condition | Correct / 100 | Retained | Useful precision | Useful recall | Useful F1 | Macro-F1 |
|---|---:|---:|---:|---:|---:|---:|
| Always 0 | 72 | 0 | Undefined | 0.0% | 0.000 | 0.419 |
| GPT-6.2 Sol | 70 | 56 | 48.2% | 96.4% | 0.643 | 0.692 |

**Sol confusion matrix.** Rows give the human majority label. Columns give Sol’s prediction.

| Human gold | Sol 0 · not useful | Sol 1 · useful |
|---|---:|---:|
| 0 · not useful | 43 | 29 |
| 1 · useful | 1 | 27 |

Sol scored two percentage points below the constant reference on accuracy and 0.274 higher on macro-F1. The reference misses every useful review. Sol would let a developer skip 44 reviews and miss one useful review in this sample. Its approximate 95% Wilson interval for accuracy was 60.4%–78.1%. This interval treats reviews as independent and ignores stratification. In a supplementary descriptive check, Sol agreed with gold on 57/69 unanimous items (82.6%) and 13/31 split items (41.9%). These subsets differ in labeling ambiguity and sample size. [Metrics](metrics.json) · [All 100 paired results](comparison.csv)

**Representative outputs.** Each row summarizes the first review in frozen sample order for its outcome. Descriptions paraphrase the review text. The model returned only a binary label. Interpretations below are based on the texts and the codebook.

| Outcome | Review ID | Gold / Sol | What the review says |
|---|---|---|---|
| True positive | 1716740-194478977 | 1 / 1 | A player reports that the first character in a new game appeared with its head sideways. The developer could investigate a specific visual defect. |
| False positive | 1716740-172328455 | 0 / 1 | The player describes the game as Skyrim/Fallout in space and says they love it. The comparison conveys a broad impression with little detail about a particular feature. |
| False negative | 1716740-153262129 | 1 / 0 | The player criticizes reliance on modders, writing, narration and the science-fiction atmosphere. The team’s majority accepted this as useful feedback. |
| True negative | 1716740-176745601 | 0 / 0 | The cleaned text contains only a link placeholder. The approved sample retained this item through evaluation. |

## 3. Progress and next steps

**Midpoint status.** The corpus, annotation workflow, independent ratings, majority labels, constant reference and initial LLM labeling experiment are complete. The proposed downstream TF-IDF and sentence-embedding classifiers still need development and separate training data. This experiment evaluated the proposed labeling step. It did not train those classifiers or assign labels to the remaining corpus.

**Developer usefulness and data separation.** Checkpoint One feedback questioned whether agreement among researchers establishes value for developers. M1 now makes the target concrete and the review-level examples expose its boundaries. Independent developer validation remains open. Any follow-up prompt design or threshold selection should use separate development reviews. Keep these 100 human-coded reviews out of downstream training, and group repeated authors and duplicate texts before splitting. Accuracy against model-generated training labels alone cannot validate agreement with human judgment.

| Before Module 13 | Responsibility recorded in the team plan |
|---|---|
| Review the labeling tradeoff and decide whether a human check is required before expanding | Diego runs the labeling evaluation and reviews interpretation with Ninja. |
| Compare TF-IDF unigrams/bigrams and frozen sentence embeddings with logistic regression on common partitions | Chen leads the model runs. Ninja reviews split integrity and results. |
| Inspect false positives, false negatives and unstable themes | Ninja leads error analysis and theme stability. Diego reviews interpretation. |
| Proposed stability check | Repeat the fixed prompt on a separate, prespecified sample and report label flips. For clustering, the team plan proposes five seeds and adjusted Rand agreement. Neither check was run here. |

**Midpoint question.** What minimum precision would make the developer review queue worth using, and should a game developer independently code a stratified subset before any large-scale labeling?

**AI assistance and verification.** Codex implemented and ran the API and scoring workflow at Diego’s direction, prepared this summary and checked the files. Sol produced the 100 model labels. The human reference consists of the three researchers’ original ratings. Verification included matching all 100 IDs, checking the visible API outputs against the saved predictions, reconstructing request hashes from the blinded texts, reproducing the metric counts, and running the repository tests. Team review of the examples and instructor/TA repository access are pending. The audited run supports the checkpoint discussion and has not been submitted to Canvas.

**Offline replay.** From the repository root, run `python3 runs/sol-6.2/compare.py`. It reuses the project scorer, verifies the response and input records, and checks the saved tables byte for byte. It requires no API key. A new inference run can differ because the provider returned an alias and sampling uses provider defaults. [Scoring code](compare.py) · [Inference code](run.py)

**Follow-up prompt revision.** After inspecting these errors, the team requested a more conservative evidence rule. The [v2 change log](../sol-6.2-v2/CHANGELOG.md) identifies the change and the evidence behind it. Results above are for the locked v1 prompt. The [v2 development rerun](../sol-6.2-v2/RESULTS.md) corrected eight false positives on these same reviews.

The [v3 development results](../sol-6.2-v3/RESULTS.md) document the next precision–recall tradeoff, all six changes from v2 and the final confusion matrix.
