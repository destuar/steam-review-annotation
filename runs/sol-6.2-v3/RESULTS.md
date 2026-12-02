# Checkpoint 2 · Sol v3 development results

**December 1, 2026 (Pacific).** V3 marked 44 reviews useful. Of those, 26 matched the human majority and 18 were false positives. Compared with v2, useful precision rose from 56.25% to 59.09%, and useful recall fell from 96.43% to 92.86%. A developer using v3 would inspect four fewer reviews out of 100 and miss one additional useful review.

| Measure | V1 | V2 | V3 |
|---|---:|---:|---:|
| Accuracy | 70% | 78% | 80% |
| Predicted useful | 56 | 48 | 44 |
| False positives among 72 gold-zero reviews | 29 | 21 | 18 |
| False-positive rate | 40.28% | 29.17% | 25.00% |
| False negatives among 28 gold-one reviews | 1 | 1 | 2 |
| Useful precision | 48.21% | 56.25% | 59.09% |
| Useful recall | 96.43% | 96.43% | 92.86% |
| Useful F1 | 0.643 | 0.711 | 0.722 |
| Macro-F1 | 0.692 | 0.767 | 0.783 |

## V3 confusion matrix

| Human majority | Predicted not useful (0) | Predicted useful (1) |
|---|---:|---:|
| Not useful (0) | 54 | 18 |
| Useful (1) | 2 | 26 |

The constant-0 reference scored 72% accuracy and recovered none of the 28 useful reviews. V3 agreed with the gold label on 62/69 unanimous reviews and 18/31 split reviews. The approximate Wilson interval for the 80% accuracy was 71.1%–86.7%. This interval treats reviews as independent and does not account for prompt selection on this sample. [Metrics](metrics.json)

## All six changes from v2

V3 corrected four of the 21 v2 false positives, retained 17, and introduced one. It retained 26 of the 27 v2 true positives. The review already missed by v2 was also missed by v3. The other 94 model labels stayed the same.

| Review ID | Human useful votes | V2 → V3 | What the review says |
|---|---:|---|---|
| 1716740-146180020 | 0/3 | False positive → true negative | Lists completed activities, compares franchises, and speculates about mods and downloadable content. |
| 1716740-149894027 | 0/3 | False positive → true negative | Gives a favorable score and predicts long-term appeal with updates and mods. |
| 1716740-145845824 | 1/3 | False positive → true negative | Praises the mechanics, scale and stories in broad terms. |
| 1716740-148950956 | 0/3 | False positive → true negative | Recounts activities in a taunting account of having fun. |
| 1716740-170114261 | 3/3 | True positive → false negative | Mixes general praise with a preference for expansions that open up the game and opposition to microtransactions. All three raters marked it useful. |
| 1716740-147491289 | 0/3 | True negative → false positive | Reports playtime, boredom and the storage reclaimed by uninstalling. All three raters marked it not useful. |

The API returned binary labels only. The descriptions above identify the review content and observed label changes. [All 100 paired predictions](comparison.csv)

## Research record

The prompt and request configuration were frozen at `cecf7b5`. The runner sent the same 100 cleaned texts in the same order as v2. The model, low reasoning effort, strict binary schema, 1,024-token output limit and provider-default sampling were retained. Each request contained one review and the frozen v3 instructions. Gold labels, human notes and earlier model outputs stayed outside the requests. [Prompt](prompt.txt) · [Settings](config.json) · [Blinded inputs](../sol-6.2/inputs.jsonl)

OpenAI returned `gpt-6.2-sol` for all 100 requests. There were 100 valid responses, zero retries and zero invalid outputs. The successful requests ran from 03:07:46 through 03:09:48 UTC on December 2 (December 1 Pacific), using 61,125 input and 1,400 output tokens. Codex ran the experiment at Diego’s direction, verified the 100 request hashes and distinct response IDs, and locked the predictions at `dd16350` before scoring. V3 scores and paired changes were cross-checked against the final codes and locked v2 predictions by review ID. [API audit](attempts.jsonl) · [Locked predictions](predictions.csv)

Run `python3 runs/sol-6.2/compare.py --version v3` from the repository root to reproduce the comparison offline. The human gold set and v2 comparison are versioned with the project.

**Interpretation.** This was a development comparison on the 100 reviews used to design the stricter rule. The observed precision gain came with a recall cost, including one review that all three humans found useful. A fresh, independently human-coded sample is needed to estimate how often that tradeoff occurs elsewhere. [Revision rationale](CHANGELOG.md)
