# Checkpoint 2 · Sol v4 development results

**December 1, 2026 (Pacific).** V4 recovered both useful reviews missed by v3, keeping all 28 gold-positive reviews. It corrected two of v3’s 18 false positives but introduced four, leaving 20 false positives in total. Accuracy stayed at 80/100. The developer queue grew from 44 reviews to 48 for two additional useful reviews.

| Measure | V3 | V4 |
|---|---:|---:|
| Valid predictions | 100/100 | 100/100 |
| Predicted useful | 44 | 48 |
| False positives among 72 gold zeros | 18 | 20 |
| False-positive rate | 25.00% | 27.78% |
| False negatives among 28 gold ones | 2 | 0 |
| Useful precision | 59.09% | 58.33% |
| Useful recall | 92.86% | 100.00% |
| Useful F1 | 0.722 | 0.737 |
| Macro-F1 | 0.783 | 0.788 |

| Human majority | V4 predicted not useful | V4 predicted useful |
|---|---:|---:|
| Not useful | 52 | 20 |
| Useful | 0 | 28 |

V4 agreed on 63/69 unanimous reviews and 17/31 split reviews. The approximate Wilson interval for accuracy was 71.1%–86.7%. It treats reviews as independent and ignores stratification and prompt selection. [Scored metrics](metrics.json)

## Eight changes from v3

| Review ID | V3 → V4 | What the reviewer says |
|---|---|---|
| 1716740-170114261 | False negative → true positive | Names a preference for an expansion of the game over microtransactions amid general praise. |
| 1716740-153262129 | False negative → true positive | Connects the game’s breadth to a diluted science-fiction experience and criticizes reliance on modders. |
| 1716740-148376911 | False positive → true negative | Describes the familiar genre, potential hours of play and advice to take it slowly. |
| 1716740-147491289 | False positive → true negative | Reports boredom, hours played and the storage recovered by uninstalling. |
| 1716740-145808786 | True negative → false positive | Enjoys a resemblance to other games and the change of setting. |
| 1716740-146255172 | True negative → false positive | Expresses a preference for this setting over other genres. |
| 1716740-146746425 | True negative → false positive | Mentions narrowing narrative scope and briefly praises gunplay. |
| 1716740-148950956 | True negative → false positive | Recounts activities while taunting others about having fun. |

The other 92 predictions stayed the same. Sixteen of v3’s false positives persisted. The model returned binary labels, so the text descriptions support discussion of the changes without establishing what caused an individual prediction. [All 100 paired decisions](comparison.csv)

## Run record

The v4 prompt was frozen at `9ef5244` after the team had seen the v3 errors. The same 100 cleaned review texts were sent separately in the same order under M1. Only the decision guidance in the prompt changed. Low reasoning effort, the 1,024-token output cap, the strict binary schema and provider-default sampling were retained. The requests excluded gold labels, prior predictions and human notes. [Prompt](prompt.txt) · [Configuration](config.json) · [Rationale and error audit](CHANGELOG.md)

OpenAI returned `gpt-6.2-sol` for 100 distinct responses from 03:13:41 through 03:15:37 UTC on December 2 (December 1 Pacific). All were valid, with zero retries. Reported use was 64,625 input tokens and 1,400 output tokens. Codex executed the run at Diego’s direction and verified the request hashes, visible outputs and IDs before locking predictions at `503d02f`. The v3-to-v4 transitions and confusion counts were independently reconstructed from the two prediction files and the final gold CSV. [API audit](attempts.jsonl) · [Locked predictions](predictions.csv)

**Interpretation.** V3 still has the highest useful precision on these 100 reviews. V4 has the highest useful recall. This is a paired development comparison, and the prompts were revised using errors on this sample. An independent human-coded sample is needed to establish which version works better for a developer’s queue on unseen reviews. Replay the archived comparison offline with `python3 runs/sol-6.2/compare.py --version v4`.
