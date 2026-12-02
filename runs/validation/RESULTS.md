# Held-out validation of 15 usefulness prompts

V15 was the stopping version selected on the original 100 development reviews. Its useful-class F1 was **0.966 on development** and **0.767 on the 100 held-out reviews** (95% bootstrap CI 0.630–0.871). It identified 23 of the 24 useful reviews, missed 1, and classified 13 of the 76 non-useful reviews as useful.

## Prompt selected for corpus labeling

On December 2, 2026, the team used the second set of 100 human-coded reviews to choose among the 15 frozen prompts. **V9 had the highest validation useful-class F1 (0.852)**, with 76.7% precision and 95.8% recall. V9 flagged 30 reviews and V15 flagged 36. Both found 23 of the 24 gold-positive reviews. V9 produced seven false positives and V15 produced 13. We selected the archived V9 prompt and settings for labeling the remaining 118,663 Starfield reviews. The original 200 retain their human majority labels. [Selected prompt](validation-sol-6.2-v9/prompt.txt) · [Settings](validation-sol-6.2-v9/config.json)

The production delivery check repeated V9 on these 100 reviews through the Batch API. All 100 labels matched the individual-call run. [Batch comparison](../corpus-v9/validation-batch/RESULTS.md)

The 0.852 figure is V9’s validation score used for selection. An independently sampled human-coded test set would estimate its performance after selection.

![Useful-class F1 for 15 prompts. Validation peaks at V9 at 0.852. At V15, development reaches 0.966 and validation reaches 0.767. The pale band shows each validation score’s 95% confidence interval.](useful-f1.png)

[Download the vector figure for slides or print](useful-f1.svg)

## Results by frozen prompt

Both sets contain 100 reviews. The team used development scores and errors to revise the prompt. All validation predictions were locked before comparing them with the validation gold. Precision, recall and error counts below are for validation. Each version links to its complete metrics.

| Prompt | Development F1 | Validation F1 | 95% CI | Useful precision | Useful recall | False positives | False negatives |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [V1](validation-sol-6.2-v1/metrics.json) | 0.643 | **0.545** | 0.415–0.659 | 0.375 | 1.000 | 40 | 0 |
| [V2](validation-sol-6.2-v2/metrics.json) | 0.711 | **0.706** | 0.571–0.817 | 0.545 | 1.000 | 20 | 0 |
| [V3](validation-sol-6.2-v3/metrics.json) | 0.722 | **0.686** | 0.548–0.800 | 0.522 | 1.000 | 22 | 0 |
| [V4](validation-sol-6.2-v4/metrics.json) | 0.737 | **0.676** | 0.537–0.789 | 0.511 | 1.000 | 23 | 0 |
| [V5](validation-sol-6.2-v5/metrics.json) | 0.754 | **0.754** | 0.618–0.865 | 0.622 | 0.958 | 14 | 1 |
| [V6](validation-sol-6.2-v6/metrics.json) | 0.757 | **0.686** | 0.548–0.800 | 0.522 | 1.000 | 22 | 0 |
| [V7](validation-sol-6.2-v7/metrics.json) | 0.825 | **0.800** | 0.667–0.900 | 0.667 | 1.000 | 12 | 0 |
| [V8](validation-sol-6.2-v8/metrics.json) | 0.825 | **0.793** | 0.667–0.897 | 0.676 | 0.958 | 11 | 1 |
| [V9](validation-sol-6.2-v9/metrics.json) | 0.915 | **0.852** | 0.739–0.939 | 0.767 | 0.958 | 7 | 1 |
| [V10](validation-sol-6.2-v10/metrics.json) | 0.918 | **0.821** | 0.703–0.915 | 0.719 | 0.958 | 9 | 1 |
| [V11](validation-sol-6.2-v11/metrics.json) | 0.885 | **0.780** | 0.644–0.882 | 0.657 | 0.958 | 12 | 1 |
| [V12](validation-sol-6.2-v12/metrics.json) | 0.949 | **0.814** | 0.694–0.913 | 0.686 | 1.000 | 11 | 0 |
| [V13](validation-sol-6.2-v13/metrics.json) | 0.918 | **0.800** | 0.677–0.899 | 0.667 | 1.000 | 12 | 0 |
| [V14](validation-sol-6.2-v14/metrics.json) | 0.903 | **0.738** | 0.604–0.849 | 0.585 | 1.000 | 17 | 0 |
| [V15](validation-sol-6.2-v15/metrics.json) | 0.966 | **0.767** | 0.630–0.871 | 0.639 | 0.958 | 13 | 1 |

The original primary comparison, V6 minus V1, was **+0.140 (paired 95% CI +0.083 to +0.207)**. The secondary comparison of the development-selected V15 with V1 was **+0.221 (paired 95% CI +0.129 to +0.313)**.

## Reference labels and uncertainty

Diego, Chen and Ninja submitted 100 ratings apiece. Two or more votes for useful gave code 1. The resulting gold has **24 useful and 76 not useful**. The raters agreed unanimously on 69 reviews and split 2–1 on 31. Pairwise Cohen’s κ and raw agreement before reconciliation were Diego–Chen 0.323 (72/100), Diego–Ninja 0.573 (81/100) and Chen–Ninja 0.551 (85/100). The CSV preserves all three votes for every review. [Majority gold](gold.csv)

The draw reproduced from the cleaned Starfield frame and excluded development IDs, known authors and normalized duplicate text. The classifier received one review text per request. Every version used the same 100 reviews, archived prompt bytes and corresponding development settings. The provider reported `gpt-6.2-sol` with low reasoning effort and strict binary JSON output. Of 1,500 version–review pairs, 1,500 yielded valid predictions. The audit contains 1,500 attempt records. [Frozen protocol and inference procedure](README.md)

The pale band shows how much each validation F1 estimate can vary with the choice of reviews. For V15, the observed F1 was **0.767**. We drew 2,000 new samples of 100 from the validation reviews, sampling with replacement within each playtime band and preserving its original count. We kept the human labels and model predictions fixed and recalculated F1 each time. The middle 95% of those V15 scores ran from **0.630 to 0.871**. With only 24 useful reviews, missing one more changes recall by 4.17 percentage points.

Each prompt has its own interval. To compare versions, we used the same resampled reviews for both prompts and calculated the change in F1 on each draw (seed 33206). The paired intervals for V6 and V15 versus V1 appear above. The development curve shows the scores used to tune the prompts. The sampling intervals apply to the held-out Starfield evaluation.

## Data and reproduction

- [Plot-ready CSV](scores.csv) contains both F1 series, validation intervals, confusion counts, accuracy, precision, recall and macro-F1 for every prompt. [All metrics and paired contrasts](metrics.json)
- Each version directory preserves the exact prompt, request settings, response audit, review-level predictions and metrics. The validation gold was frozen in `1e755df` and the blinded predictions in `41a3765`. [V15 artifacts](validation-sol-6.2-v15/) · [Development archive](../PROMPT-HISTORY.md)
- From the repository root, run `python3 runs/validation/workflow.py score` and `python3 runs/validation/plot.py` to reproduce the metrics and figure offline. The chart requires Matplotlib.
