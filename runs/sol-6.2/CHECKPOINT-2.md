# Checkpoint 2 · Identifying useful player feedback in Steam reviews

**Diego Estuar, Chen Yun Wen and Ninja · December 1, 2026 (Pacific)**

We evaluated 15 versions of GPT-6.2 Sol for finding actionable developer feedback in Starfield reviews. Diego, Chen and Ninja each coded the same 200 distinct reviews. Majority vote produced separate reference sets of 100 for prompt development and 100 for held-out validation. The development-selected V15 found 23 of the 24 useful validation reviews and retained 13 of the 76 non-useful ones. A developer would read 36 reviews to find those 23.

[Checkpoint submission PDF](../../results/checkpoint-2/checkpoint-two.pdf) · [Editable Word copy](../../results/checkpoint-2/checkpoint-two.docx) · [Validation report](../validation/RESULTS.md) · [All 15 scores](../validation/scores.csv)

## Held-out validation

Both sets had 69 unanimous and 31 split votes. Development gold contained 28 useful reviews and validation gold contained 24. Before reconciliation, validation agreement was 72% for Diego–Chen (Cohen’s κ 0.323), 81% for Diego–Ninja (κ 0.573) and 85% for Chen–Ninja (κ 0.551). The validation draw excluded development IDs, known authors and matching normalized text. [Original validation votes and gold](../validation/gold.csv)

| Prompt | Development F1 | Validation F1 | Validation precision | Validation recall | False positives | False negatives |
|---|---:|---:|---:|---:|---:|---:|
| V1 · original | 0.643 | 0.545 | 37.5% | 100.0% | 40 | 0 |
| V6 · primary comparison | 0.757 | 0.686 | 52.2% | 100.0% | 22 | 0 |
| V9 · highest observed validation F1 | 0.915 | 0.852 | 76.7% | 95.8% | 7 | 1 |
| V15 · selected on development | 0.966 | 0.767 | 63.9% | 95.8% | 13 | 1 |

![Useful-class F1 on development and validation with pointwise validation intervals](../validation/useful-f1.png)

V6 improved held-out F1 over V1 by **0.140** (primary comparison, paired 95% interval +0.083 to +0.207). V15 improved it by **0.221** (secondary comparison, +0.129 to +0.313). We added the V7–V15 comparisons before validation inference and locked all 1,500 predictions before scoring. V9’s observed peak is descriptive. Selecting it after seeing this curve would require a fresh human-coded test.

The pale band describes sensitivity to which 100 reviews were sampled. We drew 2,000 bootstrap samples with replacement within playtime bands and recalculated F1 using the existing gold labels and predictions. The middle 95% of V15’s resampled scores ran from 0.630 to 0.871. We used the same draws for each prompt to estimate paired changes. This offline analysis involved 100 distinct validation reviews and 1,500 original model calls. [Scoring and offline reproduction](../validation/README.md)

## Development experiment log

The sections below preserve the original V1 baseline, predictions and examples. In subsequent rounds we revised the prompt after examining development errors while holding the model, rubric, scoring and 100 texts fixed. V15 first cleared the 0.95 development stopping criterion. [All 15 archived prompts and results](../PROMPT-HISTORY.md)

## 1. Working repository and methods

One observation was one English-tagged Starfield review. The frozen study drew 100 reviews from 118,863 eligible records, proportionally stratified by playtime at posting with seed `IST332-2026`. The five bands contributed 3, 15, 12, 70 and 0 reviews (up to 2 hours, over 2–12, over 12–24, over 24, and missing). Cleaning removed Steam markup and masked links and identifiers while retaining wording, punctuation and negation. Each rater independently saw the same review IDs in a different order. M1 assigns 1 when at least one concrete observation about a feature, problem or player experience could inform a developer decision. [Corpus preparation and sampling](../../METHODS.md)

Diego, Chen and Ninja independently coded all 100. The team used majority vote after examining agreement. Sixty-nine reviews were unanimous and 31 split 2–1. One unanimous review had a flag and kept its majority label. The gold set has 28 useful and 72 not useful. Before reconciliation, Diego–Chen agreed on 74% (Cohen’s κ 0.443), Diego–Ninja on 79% (κ 0.551), and Chen–Ninja on 85% (κ 0.570). Three-rater Fleiss’ κ was 0.505 (95% stratified bootstrap interval 0.338–0.639). These labels measure the team’s interpretation of usefulness to a developer. [Gold codes](../../results/gold/final-codes.csv)

**Experiment log.** The constant reference predicted 0 for every ID. Sol classified each complete cleaned text separately with the M1 rules and the original codebook examples. The ID stayed local. Both configurations used the same units, gold labels and scoring rules. For this initial run we used the codebook prompt directly, with no model fitting or study-specific labeled demonstrations. The team and protocol author had already seen human-label prevalence and agreement. No human judgments, notes, class counts or prior responses were included in the API requests. [Frozen protocol](PROTOCOL.md) · [Exact prompt](prompt.txt) · [Request settings](config.json)

| Stage | Record |
|---|---|
| Reference established | Human gold committed at `2f1a03c`. The constant-0 reference uses the known majority class and yields a descriptive benchmark. |
| Before inference | Prompt, inputs, request settings and analysis rules committed at `95140e2`. |
| Setup issue | The first three TLS handshakes failed before review transmission. The local Python had no trusted root certificates loaded. The runner then used the macOS CA bundle and verified the certificate. The research settings stayed fixed. |
| API execution | OpenAI Responses API, requested and returned model `gpt-6.2-sol`, low reasoning effort, 1,024 maximum output tokens, strict binary JSON output, no tools, provider-default sampling. The provider returned the model alias without a dated snapshot. |
| Recorded outputs | 100 successful responses, 100 distinct response IDs, zero refusals and zero invalid labels. Successful calls spanned 02:43:26–02:45:30 UTC December 2 (December 1 Pacific). Usage was 38,925 input tokens and 1,400 output tokens. |
| Before scoring | All predictions and attempt records were committed at `6262913`. The scoring step then joined results to gold by review ID. |

[Blinded inputs](inputs.jsonl) · [API attempts and outputs](attempts.jsonl) · [Locked predictions](predictions.csv)

## 2. Initial development results for V1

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

**Checkpoint One feedback.** We completed both rounds of independent coding, majority reconciliation, prompt optimization on development, and held-out evaluation. The reference labels capture the three researchers’ judgment about usefulness. An external developer can help establish whether a review points to a decision worth making. For example, V15 retained a report of repeated blue-screen crashes (1716740-146215295) that all three raters coded 0. Its one missed useful review mentioned sparse settings and a trading imbalance (1716740-146263461). [Validation texts](../validation/inputs.jsonl) · [V15 predictions](../validation/validation-sol-6.2-v15/predictions.csv)

| Before Module 13 | Responsibility and deliverable |
|---|---|
| Decide when to expand labeling | All three researchers will agree on tolerable reading workload and missed-feedback rates and seek a blinded developer assessment of retained and rejected reviews. |
| Check repeatability | Diego with Ninja will rerun a fixed prompt on a prespecified subset and count changed labels. The provider returned a model alias. |
| Compare downstream classifiers | Chen with Ninja will compare word unigram/bigram TF–IDF and frozen sentence embeddings with logistic regression and a training-majority baseline. Reserve both human sets, group authors and duplicate texts, split additional model-labeled data 60%/20%/20%, and fit preprocessing on training data only. |
| Interpret errors and prepare the evaluation matrix | Ninja with Diego will audit false positives and misses against split versus unanimous ratings. Any final prompt chosen using validation outcomes needs another independent human-coded test. |

**Midpoint questions.** What precision and recall would justify expanding the developer queue? Would independent developer judgments on both retained and rejected reviews establish whether this filter supports real decisions?

**AI assistance and verification.** Codex assisted with the app, inference, scoring, prompt revisions and checkpoint. Sol generated predictions and later proposed prompt changes. All three researchers supplied the human reference labels. We checked the inputs, prompt hashes, 1,500 validation responses, confusion counts and scores. One team member will submit in Canvas. Diego will confirm instructor and TA access to the private repository. Both actions still need confirmation.

**Offline replay.** From the repository root, run `python3 runs/sol-6.2/compare.py`. It reuses the project scorer, verifies the response and input records, and checks the saved tables byte for byte. It requires no API key. A new inference run can differ because the provider returned an alias and sampling uses provider defaults. [Scoring code](compare.py) · [Inference code](run.py)

**Follow-up prompt revision.** After inspecting these errors, the team requested a more conservative evidence rule. The [v2 change log](../sol-6.2-v2/CHANGELOG.md) identifies the change and the evidence behind it. Results above are for the locked v1 prompt. The [v2 development rerun](../sol-6.2-v2/RESULTS.md) corrected eight false positives on these same reviews.

The [v3 development results](../sol-6.2-v3/RESULTS.md) document the next precision–recall tradeoff, all six changes from v2 and the final confusion matrix.
