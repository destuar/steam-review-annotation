# M2 · Human reference and evaluation plan

**December 2, 2026 · Actionability study.** [Codebook](codebook.md) · [Development](development.csv) · [Validation](validation.csv)

## Reconciliation

| Sample | Original unanimous | Discussed | Majority labels changed | Useful | Not useful |
| --- | ---: | ---: | --- | ---: | ---: |
| Development | 69 | 31 | 3 from 1 to 0 | 25 | 75 |
| Validation | 69 | 31 | 5 from 0 to 1 | 29 | 71 |

The team supplied revised votes for every original disagreement in Sheet1 of Codebook Agreement.xlsx, rows 2–63. The import matched split, review ID and text allowing whitespace differences. It checked the original votes against six frozen submissions and retained the sampled text. The workbook SHA-256 is `fd85c8262fea9d35e7f04a7ee798ca10f45dd389c9ad99b1adb50d2dd2b5447d`.

Use `final_code` for evaluation. The columns `diego`, `chen` and `ninja` reflect the team's final responses. For `meeting_consensus`, all three agreed in the recorded `workbook_row`. For `original_unanimous`, their original votes carry forward. The workbook covers only disagreements, so 138 reviews have no documented second assessment under M2. The `original_majority` field records the prior decision.

Calculate pre-discussion agreement from the original [development](../gold/final-codes.csv) and [validation](../../runs/validation/gold.csv) votes. The post-meeting votes are dependent. The earlier M1 experiments and V9 corpus labels are historical.

[Completed run and charts](../../runs/m2/RESULTS.md) · [Methods and reproduction](../../runs/m2/README.md)

## Experiment design

1. The [protocol](../../runs/m2/experiment/protocol.json) records the SHA-256 hashes of both reference files and the codebook. V1 combines the classification task, confidence instructions and verbatim codebook. Submit one review per request, with only its text as input. Keep model, reasoning effort and output format fixed. [M2 settings](../../runs/m2/protocol.py)
2. Score each complete development round using useful F1 = 2TP / (2TP + FP + FN). Review false positives and false negatives from development only. Revise general decision rules without copying reviews or IDs. Save each prompt, rationale, settings, responses, predictions, confidence and metrics.
3. Count a version as an improvement only if its unrounded validation useful F1 exceeds the best earlier score. Stop after three consecutive ties or declines relative to that best. V1 establishes the baseline.
4. Freeze each prompt before applying it to both splits. Only the stopping and selection logic uses validation scores. Select the highest validation useful F1, breaking ties in favor of the earliest version. The same 100 validation reviews were used for M1 selection. Describe this as reused validation and reserve a fresh human-coded test sample for an independent estimate of the selected model's performance.

### Design change before V1

The initial plan used development F1 for stopping and deferred all validation until the end. The team requested validation-based stopping before the first M2 inference. Each round now evaluates both splits. Only development data enter prompt revision. The stopping signal makes the length of the search adaptive to validation performance.

## Confidence

Require an integer label (0 or 1) and an integer confidence score from 0 (guessing) to 20 (certain) for that chosen label. A high score can accompany either label. The task instructions and response schema both specify the scale. Missing or out-of-range scores invalidate a response. Preserve raw values and use useful F1 alone for optimization and selection.

Dai and Wang found better discrimination between correct and incorrect answers with 0–20 than with 0–100 across the models and datasets they studied. This motivates testing the scale here. [Rescaling confidence](https://arxiv.org/abs/2603.09309)

Xiong et al. observed overconfidence in verbalized scores. Treat these as ordinal self-reports. On validation, report counts and observed accuracy for scores 0–5, 6–10, 11–15 and 16–20. Show empty bands and distinguish sparse estimates. A score of 18 does not establish 90% accuracy. [Can LLMs Express Their Uncertainty?](https://arxiv.org/abs/2306.13063)
