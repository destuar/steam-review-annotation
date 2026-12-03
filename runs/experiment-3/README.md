# Experiment 3 · Identifying actionable player feedback in Steam reviews

**December 2, 2026 · IST 332**

Diego Estuar, Chen Yun Wen and Ninja

**Selected prompt — [V2](versions/v02/prompt.txt).** Useful-class F1 on validation rose from 0.839 to 0.875. The change came from correcting 2 reviews and introducing 0 new errors. Validation precision was 0.800, recall was 0.966 and accuracy was 0.920. The pointwise 95% bootstrap interval for validation F1 was 0.778–0.951.

![Development and validation F1](figures/01-useful-f1.png)

## Question and design

We tested whether iterative prompt revision could improve the identification of feedback that gives game developers something actionable to investigate or change. The three researchers used two fixed 100-review samples and reconciled 62 disagreements. The remaining 138 originally unanimous decisions carried forward. The development set contained 25 useful reviews and validation contained 29.

GPT-6.2 Sol evaluated each review individually. The baseline combined the M2 codebook with the developer investigation test and 0–20 confidence instructions. Across 14 revisions, a second Sol call examined every development error alongside a similar correct case, the confusion matrix, prior F1 scores and the strongest development prompt. It proposed one replacement guidance section for each next round. A final development audit closed V15. We fixed the number of rounds before inference and selected the earliest validation maximum. [Full methods, settings, pricing and reproduction](METHODS.md)

## Performance by prompt

| Prompt | Guidance tested | Dev F1 | Val F1 | Val precision | Val recall | Val FP | Val FN |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [V1](versions/v01/prompt.txt) | Developer investigation test | 0.847 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V2](versions/v02/prompt.txt) | Ordered scope and evidence checks | 0.833 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V3](versions/v03/prompt.txt) | Inclusion and exclusion rules | 0.862 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V4](versions/v04/prompt.txt) | Minimum evidence for short reports | 0.862 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V5](versions/v05/prompt.txt) | Counterfactual evidence test | 0.847 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V6](versions/v06/prompt.txt) | Fault and request branches | 0.833 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V7](versions/v07/prompt.txt) | Design critique versus preference | 0.847 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V8](versions/v08/prompt.txt) | Paired examples from another domain | 0.857 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V9](versions/v09/prompt.txt) | Developer triage perspective | 0.847 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V10](versions/v10/prompt.txt) | Description versus problem | 0.806 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V11](versions/v11/prompt.txt) | Links between symptoms and causes | 0.873 | 0.852 | 0.812 | 0.897 | 6 | 3 |
| [V12](versions/v12/prompt.txt) | Second check of positive labels | 0.847 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V13](versions/v13/prompt.txt) | Borderline actionable cases | 0.820 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V14](versions/v14/prompt.txt) | Simplification of strongest rules | 0.833 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V15](versions/v15/prompt.txt) | Synthesis of prior distinctions | 0.893 | 0.839 | 0.788 | 0.897 | 7 | 3 |

[All metrics and changes](scores.csv) · [Revision hypotheses and rationales](revision-log.csv) · [Paired changes from V1](validation-change.csv)

## What changed across rounds

V2 checked scope, evidence and actionability separately. V10 and V13 matched V2 on all 100 validation decisions. Each of the three corrected two baseline false negatives without adding new errors. V2 wins the earliest tie. Its development F1 declined by 0.014 relative to V1. V15 produced the strongest development score while returning to the baseline validation score. These results show that additional development gains did not transfer consistently to validation.

![Precision and recall](figures/02-precision-recall.png)

![False positives and false negatives](figures/03-errors.png)

## Development fit and generalization

The highest development F1 was 0.893 at V15, with 6 false positives and 0 false negatives. Its validation F1 was 0.839. The development target of 1.00 remained out of reach. Over the full search, 4 development reviews and 7 validation reviews were misclassified in all 15 passes. Errors occurred at least once on 15 distinct development reviews and 10 distinct validation reviews. [Review histories](review-history.csv)

![Difference between development and validation F1](figures/04-f1-gap.png)

## Error patterns and reference uncertainty

Across 135 development error occurrences, the optimizer most often identified ambiguous symptoms (37), mixed evidence (22) and implicit requests (20). It flagged review 1716740-146610618 in every round. The team coded the sarcastic complaint about a game window failing to open as 0. The optimizer read it as a specific launch failure. Review 1716740-157171659 was flagged twice for a possible design criticism obscured by broad dissatisfaction. Both retain the meeting decisions. Repeated flags measure persistence across prompts, not independent corroboration.

[Indexed development assessments](development-errors.csv) · [Category counts](error-frequencies.csv) · [Potential discrepancies](possible-label-conflicts.csv)

## Confidence

V2 returned the maximum score on 87 validation reviews, including two mistakes. Mean confidence was 19.82 on correct predictions and 18.25 on errors. Even the errors concentrated near the top of the scale. Across 15 versions, 33 incorrect validation predictions received 20. The confidence score offers limited separation and should be interpreted as a self-rating.

![Confidence by outcome](figures/05-confidence.png)

[Confidence distributions](confidence.csv) · [Selected validation predictions](versions/v02/validation/predictions.csv)

## Baseline and selected decisions

![Confusion matrices](figures/06-matrices.png)

## Interpretation limits

The paired change in validation F1 was +0.036, with a descriptive 95% paired bootstrap interval of 0.000 to 0.094. We used the same 2,000 stratified draws for both prompts. The interval treats the selected prompt as fixed. It omits the uncertainty introduced by choosing among 15 candidates.

The validation reviews had already informed earlier experiments. This run withheld their contents and metrics from the optimizer, then used validation to select a prompt. A fresh human-coded test set would be required for an independent performance estimate. One classification per review per version leaves inference variability mixed with prompt effects. A single game's English-language reviews also limit claims about other games and languages.

## Archive and usage

The audit matched all 3,000 classification responses and 15 development analyses to their saved records. The model processed 3,587,652 input and 83,710 output tokens. The estimated cost was **USD 7.84**. [Usage by version and stage](usage.csv) · [Frozen configuration](protocol.json) · [Raw responses, prompts and analyses](versions/) · [Print and vector figures](figures/)
