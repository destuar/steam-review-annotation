# Human reference labels and M2 codebook

**December 2, 2026 · Actionability study.** [Codebook](codebook.md) · [Development](development.csv) · [Validation](validation.csv)

## Reconciliation

| Sample | Original unanimous | Discussed | Majority labels changed | Useful | Not useful |
| --- | ---: | ---: | --- | ---: | ---: |
| Development | 69 | 31 | 3 from 1 to 0 | 25 | 75 |
| Validation | 69 | 31 | 5 from 0 to 1 | 29 | 71 |

The team supplied revised votes for every original disagreement in Sheet1 of Codebook Agreement.xlsx, rows 2–63. The import matched split, review ID and text allowing whitespace differences. It checked the original votes against six frozen submissions and retained the sampled text. The workbook SHA-256 is `fd85c8262fea9d35e7f04a7ee798ca10f45dd389c9ad99b1adb50d2dd2b5447d`.

Use `final_code` for evaluation. The columns `diego`, `chen` and `ninja` reflect the team's final responses. For `meeting_consensus`, all three agreed in the recorded `workbook_row`. For `original_unanimous`, their original votes carry forward. The workbook covers only disagreements, so 138 reviews have no documented second assessment under M2. The `original_majority` field records the prior decision.

Use independent submissions for pre-discussion agreement. The disagreement export identifies the review IDs and original votes for the meeting. [Development submissions](../../studies/d0e61dd4-84b7-4931-85c4-86438fc86587/main/returns/) · [Validation submissions](../../studies/0a9b17e7-b5f2-46c0-9b39-98190756e622/main/returns/) · [62 initial disagreements](initial-disagreements.csv)

## Use in the study

The optimizer used development errors to generate guidance. The earliest prompt with the highest validation useful F1 was selected for the separate production and test set evaluations. [Prompt methods](../../runs/experiment-4/METHODS.md) · [All 15 versions](../../runs/experiment-4/README.md) · [Test set reference](../corpus-m2-v8/test/gold.csv)

## Confidence

Each model response contains a binary label and an integer confidence score from 0 (guessing) to 20 (certain) for that label. The runner checked both fields and retained their raw values. Useful F1 determined prompt selection.

Dai and Wang found better discrimination between correct and incorrect answers with 0–20 than with 0–100 across the models and datasets they studied. This finding motivated the scale used here. [Rescaling confidence](https://arxiv.org/abs/2603.09309)

Xiong et al. observed overconfidence in verbalized scores. We interpret these scores as ordinal self-reports. The prompt study reports their distribution separately for correct and incorrect classifications. [Can LLMs Express Their Uncertainty?](https://arxiv.org/abs/2306.13063)
