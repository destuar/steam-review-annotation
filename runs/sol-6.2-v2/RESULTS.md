# Checkpoint 2 · Sol v2 development comparison

**December 1, 2026 (Pacific).** On the same 100 Starfield reviews, v2 corrected **8 of v1’s 29 false positives** (27.6%) and kept every previously correct label. It retained 48 reviews for a developer to inspect, down from 56, while still finding the same 27 of the 28 majority-coded useful reviews. Of the 48 retained reviews, 21 were gold zero.

## Agreement with the human majority

| Measure | Constant 0 | Sol v1 | Sol v2 |
|---|---:|---:|---:|
| Valid predictions | 100/100 | 100/100 | 100/100 |
| Accuracy | 72% | 70% | 78% |
| Predicted useful | 0 | 56 | 48 |
| False positives | 0 | 29 | 21 |
| False-positive rate among 72 gold-zero reviews | 0% | 40.28% | 29.17% |
| False negatives among 28 gold-one reviews | 28 | 1 | 1 |
| Useful precision | Undefined | 48.21% | 56.25% |
| Useful recall | 0% | 96.43% | 96.43% |
| Useful F1 | 0.000 | 0.643 | 0.711 |
| Macro-F1 | 0.419 | 0.692 | 0.767 |

The approximate 95% Wilson interval for v2 accuracy is 68.9%–85.0%. It treats reviews as independent and does not account for stratification or selection of the revised prompt using this sample. It should not be interpreted as an estimate of v2’s accuracy on unseen games.

| Human majority | V2 predicted 0 (not useful) | V2 predicted 1 (useful) |
|---|---:|---:|
| 0 (not useful) | 51 | 21 |
| 1 (useful) | 1 | 27 |

## What changed at the review level

Eight labels moved from 1 to 0. All eight had gold 0. The other 92 predictions stayed the same, including the one missed useful review. V2 agreed with the majority on 61/69 unanimous reviews and 17/31 split reviews. V1 agreed on 57/69 and 13/31, respectively. [All 100 paired predictions](comparison.csv)

For example, v2 corrected review `1716740-172328455`, which expresses affection for the game through a comparison to two other games without identifying a particular mechanic. Both versions kept review `1716740-146610618` as useful. It reports that the game window fails to open, which supplies a concrete symptom even though the human majority voted zero. These are readings of the review text. The model returned only binary labels. [Original error audit](ERROR-REVIEW.md)

## Run record and replay

The v2 prompt was frozen at `aabab1a`; the request configuration was recorded at `338b786`. The shared runner sent the same 100 cleaned review texts individually, in the same order as v1, with the same strict binary schema and low reasoning effort. Only the prompt content changed. Each request excluded IDs, human votes, adjudications, and v1 predictions. OpenAI returned the model identifier `gpt-6.2-sol` for all 100 responses. The run used provider-default sampling and returned a model alias without a dated snapshot.

Requests ran from 02:57:08 to 02:59:09 UTC on December 2 (December 1 Pacific), with 100 valid responses, zero retries, and zero invalid outputs. The API reported 55,125 input tokens and 1,400 output tokens. The predictions were locked at `51f0aef` before the gold join. Checks reconstructed all request hashes, matched visible outputs to predictions, verified the gold IDs, and reproduced the confusion matrix using the repository scorer. [Prompt](prompt.txt) · [Configuration](config.json) · [API audit](attempts.jsonl) · [Locked predictions](predictions.csv) · [Metrics](metrics.json)

From the repository root, run `python3 runs/sol-6.2/compare.py --version v2` for an offline replay. The inference entry point used was `python3 runs/sol-6.2/run.py --version v2`. Codex executed the run and verified the outputs at Diego’s direction.

**Interpretation.** This was a paired development comparison. The team examined v1 errors on these 100 reviews before revising the prompt. V2 reduced the review queue without losing a useful item on this sample, but its 56.25% precision still leaves substantial human review work. A separate, independently human-coded sample is needed to measure whether the precision gain and recall carry over. [Change log and validation plan](CHANGELOG.md)

The [v3 prompt revision](../sol-6.2-v3/CHANGELOG.md) examines the 21 remaining false positives and documents the stricter evidence rule.
