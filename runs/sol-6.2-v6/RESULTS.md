# Checkpoint 2 · Iterative prompt optimization, round 6

**December 1, 2026 (Pacific).** V6 recovered both useful reviews missed by v5, bringing useful recall back to **28/28 (100%)**. Of the 46 reviews it flagged, 28 were useful and 18 were false positives. Useful precision was **60.87%** and useful F1 was **0.757**. At the same full recall, v6 had two fewer false positives than v4. [Paired decisions against v5](comparison.csv) · [Metrics](metrics.json)

| Development result, same 100 reviews | V4 | V5 | V6 |
|---|---:|---:|---:|
| True positives | 28 | 26 | 28 |
| False positives | 20 | 15 | 18 |
| False negatives | 0 | 2 | 0 |
| True negatives | 52 | 57 | 54 |
| Useful precision | 58.33% | 63.41% | 60.87% |
| Useful recall | 100.00% | 92.86% | 100.00% |
| Useful F1 | 0.737 | 0.754 | 0.757 |
| Correct / 100 | 80 | 83 | 82 |

## What changed from v5

The new rule checks for a briefly stated property of a particular part of the game or an effect of a design choice before dismissing a review as general sentiment. All seven changed classifications are listed here. The model returned labels only. [Rationale](CHANGELOG.md) · [Exact prompt](prompt.txt)

| Change | Review IDs | Content |
|---|---|---|
| Two false negatives corrected | 1716740-151722584, 1716740-153262129 | One describes the main quest as short. The other links a wide range of concepts to a weakened science-fiction experience. |
| One false positive corrected | 1716740-148950956 | Lists enjoyable activities while addressing other players. |
| Four new false positives | 1716740-151712853, 1716740-145808786, 1716740-146921189, 1716740-146746425 | Broad remarks about story depth and hours of play, resemblance to other games, sandbox scope, and a narrowing narrative. |

V6 matched 65/69 unanimous decisions and 17/31 split decisions. Across v1–v6 it produced the highest development useful F1. The 0.003 increase over v5 involved recovering two useful reviews while adding three net false positives. The six prompts were frozen for a separate validation comparison before seeing validation outcomes.

## Run record

The v6 prompt was frozen at `40a7e21`. GPT-6.2 Sol processed only the original 100 development texts with the same settings and order as v5. The provider returned 100 distinct valid responses under `gpt-6.2-sol` from 03:24:27–03:26:25 UTC on December 2 (December 1 Pacific), with zero retries, 90,225 input tokens and 1,400 output tokens. Request hashes and binary outputs were checked and committed at `69c8a10` before scoring. A separate reconstruction matched the paired changes and confusion counts. The repository’s standalone gold ZIP scorer reproduced the classification metrics. [Settings](config.json) · [Raw response records](attempts.jsonl) · [Locked predictions](predictions.csv)

Replay offline with `python3 runs/sol-6.2/compare.py --version v6`. Reuse of these 100 human labels for iterative prompt development limits what these results establish about new reviews.
