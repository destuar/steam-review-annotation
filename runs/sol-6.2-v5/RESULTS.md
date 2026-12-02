# Checkpoint 2 · Iterative prompt optimization, round 5

**December 1, 2026 (Pacific).** GPT-6.2 Sol v5 flagged 41 of the 100 Starfield reviews. The human majority had labeled 26 of those 41 useful, giving **63.41% useful precision**. V5 retrieved 26 of the 28 useful reviews, giving **92.86% useful recall**. The target was 100% on both measures. Compared with v4, the shorter queue removed five false positives and two genuinely useful reviews. [Frozen revision and objective](CHANGELOG.md)

| Measure | V4 | V5 |
|---|---:|---:|
| Valid predictions | 100/100 | 100/100 |
| Correct classifications | 80/100 | 83/100 |
| Predicted useful | 48 | 41 |
| True positives | 28 | 26 |
| False positives | 20 | 15 |
| False-positive rate among 72 gold negatives | 27.78% | 20.83% |
| False negatives | 0 | 2 |
| Useful precision | 58.33% | 63.41% |
| Useful recall | 100.00% | 92.86% |
| Useful F1 | 0.737 | 0.754 |
| Macro-F1 | 0.788 | 0.812 |

## Confusion matrix

| Human majority | V5 predicted not useful | V5 predicted useful |
|---|---:|---:|
| Not useful | 57 | 15 |
| Useful | 2 | 26 |

V5 matched the majority on 64 of the 69 unanimous reviews and 19 of the 31 split decisions. The approximate 95% Wilson interval for accuracy was 74.5%–89.1%. It treats reviews as independent and omits the effects of sampling strata and repeated prompt selection. [Scored metrics](metrics.json)

## Which decisions changed

All seven changes were from useful to not useful. Five corrected a v4 false positive, two introduced a false negative, and 93 predictions stayed the same. The descriptions below summarize review content. The API returned a label only. [All 100 paired decisions](comparison.csv)

| Review ID | V5 result | Human useful votes | What the reviewer says |
|---|---|---:|---|
| 1716740-145749221 | Corrected false positive | 0/3 | Praises how much remains after nearly 50 hours. |
| 1716740-145808786 | Corrected false positive | 0/3 | Likes the resemblance to earlier games and the space setting. |
| 1716740-146255172 | Corrected false positive | 1/3 | Prefers the space setting to the publisher’s other settings. |
| 1716740-146921189 | Corrected false positive | 1/3 | Describes rough edges and many hours of sandbox play in general terms. |
| 1716740-146746425 | Corrected false positive | 1/3 | Says narrative scope keeps narrowing and briefly praises gunplay. |
| 1716740-151722584 | New false negative | 3/3 | Singles out side quests and exploration as enjoyable and describes the main quest as short. |
| 1716740-153262129 | New false negative | 2/3 | Connects a broad mix of concepts to a diluted science-fiction experience and criticizes reliance on modders. |

Of the 15 remaining false positives, 11 received one human useful vote and four received none. These include reactions to loading screens, descriptions of how controls feel, and a complaint that the game window fails to open. Such disagreements matter under a rubric that explicitly admits concrete symptoms. The false positives here are defined by the frozen majority codes. [Human votes and final codes](../../results/gold/final-codes.csv)

## Run record and interpretation

The v5 prompt added an evidence check for borderline positives and four synthetic illustrations. All other settings and input texts matched v4. Codex froze the prompt at `35340ae`, then sent each review text separately with the prompt, in the original order. Each request used low reasoning effort, a 1,024-token output cap, provider-default sampling and a strict binary schema. Human labels, notes and prior model predictions were excluded from the requests. [Prompt](prompt.txt) · [Configuration](config.json)

OpenAI returned 100 distinct valid responses under the model alias `gpt-6.2-sol`, with zero retries. The run spanned 03:19:54–03:21:59 UTC on December 2 and used 84,925 input tokens and 1,400 output tokens. Request hashes, review IDs and returned labels were verified before predictions were locked at `50e80fc`. The offline scorer reproduced the metrics using the gold research ZIP. A separate reconstruction using the final gold CSV matched the confusion matrix and every paired transition. [API audit](attempts.jsonl) · [Locked predictions](predictions.csv)

Across the five runs, v5 achieved the highest useful precision, useful F1 and accuracy on these reviews. V4 retained all 28 useful reviews. V5 was designed after reviewing earlier errors on the same 100 items, so the gains are development results. Estimating performance on unseen reviews requires freezing the chosen prompt and scoring it on a separately sampled, human-coded set.

Replay the score offline from the repository root with `python3 runs/sol-6.2/compare.py --version v5`.
