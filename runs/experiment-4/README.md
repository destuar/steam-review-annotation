# Experiment 4 · Identifying actionable player feedback in Steam reviews

**December 2, 2026 · IST 332**

Diego Estuar, Chen Yun Wen and Ninja

**Selected prompt — [V8](versions/v08/prompt.txt).** Useful-class F1 on validation rose from 0.875 to 0.889. The selected version corrected one baseline false positive and introduced no new errors. Validation precision was 0.824, recall was 0.966 and accuracy was 0.930. The pointwise 95% bootstrap interval for validation F1 was 0.794–0.959.

![Development and validation F1](figures/01-useful-f1.png)

## Question and design

We tested whether iterative prompt revision could improve the identification of feedback that gives game developers something actionable to investigate or change. The three researchers used two fixed 100-review samples and reconciled 62 disagreements. The remaining 138 originally unanimous decisions carried forward. The development set contained 25 useful reviews and validation contained 29.

GPT-6.2 Sol evaluated each review individually. The baseline contained only the M2 codebook and one sentence requesting a label and a 0–20 confidence score. For each of 14 revisions, a separate Sol call examined every development error alongside a similar correct case, the confusion matrix, prior F1 scores and the strongest development prompt. It proposed one replacement guidance section for each next round. A final development audit closed V15. After V7, the user authorized stopping at V10 if the preceding three rounds showed no validation improvement. V8 set a new high, so all 15 versions ran. The earliest validation maximum won. [Full methods, settings, pricing and reproduction](METHODS.md)

## Performance by prompt

| Prompt | Guidance tested | Dev F1 | Val F1 | Val precision | Val recall | Val FP | Val FN |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [V1](versions/v01/prompt.txt) | Codebook, task and confidence | 0.820 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V2](versions/v02/prompt.txt) | Evidence and actionability checks | 0.847 | 0.885 | 0.844 | 0.931 | 5 | 2 |
| [V3](versions/v03/prompt.txt) | Inclusion and exclusion rules | 0.877 | 0.852 | 0.812 | 0.897 | 6 | 3 |
| [V4](versions/v04/prompt.txt) | Minimum evidence for short reports | 0.847 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V5](versions/v05/prompt.txt) | Counterfactual evidence test | 0.862 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V6](versions/v06/prompt.txt) | Fault and request branches | 0.833 | 0.839 | 0.788 | 0.897 | 7 | 3 |
| [V7](versions/v07/prompt.txt) | Design critique versus preference | 0.893 | 0.871 | 0.818 | 0.931 | 6 | 2 |
| [V8](versions/v08/prompt.txt) | Paired examples from another domain | 0.833 | 0.889 | 0.824 | 0.966 | 6 | 1 |
| [V9](versions/v09/prompt.txt) | Developer triage perspective | 0.862 | 0.889 | 0.824 | 0.966 | 6 | 1 |
| [V10](versions/v10/prompt.txt) | Description versus problem | 0.847 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V11](versions/v11/prompt.txt) | Links between symptoms and causes | 0.893 | 0.889 | 0.824 | 0.966 | 6 | 1 |
| [V12](versions/v12/prompt.txt) | Second check of positive labels | 0.877 | 0.857 | 0.794 | 0.931 | 7 | 2 |
| [V13](versions/v13/prompt.txt) | Borderline actionable cases | 0.847 | 0.875 | 0.800 | 0.966 | 7 | 1 |
| [V14](versions/v14/prompt.txt) | Simplification of strongest rules | 0.862 | 0.857 | 0.794 | 0.931 | 7 | 2 |
| [V15](versions/v15/prompt.txt) | Synthesis of prior distinctions | 0.893 | 0.875 | 0.800 | 0.966 | 7 | 1 |

[All metrics and changes](scores.csv) · [Revision hypotheses and rationales](revision-log.csv) · [Paired changes from V1](validation-change.csv)

## What changed across rounds

V8 used an original library self-checkout example to distinguish a broad complaint from a repeated step a developer could investigate. It reduced validation false positives from seven to six and kept one false negative. V9 and V11 tied V8. V9 fixed a different baseline error, while V11 matched all of V8’s validation decisions. V8 won the earliest tie. V11 also matched the development maximum. The tie-break was specified before observing these results.

![Precision and recall](figures/02-precision-recall.png)

![False positives and false negatives](figures/03-errors.png)

## Development fit and generalization

The highest development F1 was 0.893 at V7, with 6 false positives and 0 false negatives. Its validation F1 was 0.871. The development target of 1.00 remained out of reach. Over the full search, 5 development reviews and 5 validation reviews were misclassified in all 15 passes. Errors occurred at least once on 14 distinct development reviews and 10 distinct validation reviews. [Review histories](review-history.csv)

![Difference between development and validation F1](figures/04-f1-gap.png)

## Error patterns and reference uncertainty

All 123 development errors were false positives. The optimizer most often identified ambiguous symptoms (35), design critiques (23) and implicit requests (20). Four unique reviews drew possible label-conflict flags. The optimizer flagged 1716740-146610618 in every round. The team coded the sarcastic complaint about a game window failing to open as 0. The model interpreted it as a concrete launch failure. Five reviews were missed on every pass, including three resolved at the meeting and two originally unanimous cases. We kept all human decisions fixed.

[Indexed development assessments](development-errors.csv) · [Category counts](error-frequencies.csv) · [Potential discrepancies](possible-label-conflicts.csv)

## Confidence

V8 returned the maximum confidence on 89 validation reviews, including two mistakes. Mean confidence was 19.87 for correct classifications and 18.14 for errors. Across versions, 37 incorrect validation predictions received 20. The scores cluster near the top of the scale even on errors, which limits their value for triage.

![Confidence by outcome](figures/05-confidence.png)

[Confidence distributions](confidence.csv) · [Selected validation predictions](versions/v08/validation/predictions.csv)

## Baseline and selected decisions

![Confusion matrices](figures/06-matrices.png)

## Comparison with the developer-framed baseline

| Experiment | Starting dev F1 | Best dev F1 | Starting validation F1 | Best validation F1 |
| --- | ---: | ---: | ---: | ---: |
| [3 · Developer investigation test](../experiment-3/README.md) | .847 | .893 | .839 | .875 |
| 4 · Codebook and one task sentence | .820 | .893 | .875 | .889 |

The simpler baseline left more room for improvement on development. Both searches reached the same development maximum. V7, V11 and V15 reached it here, each with six false positives and zero false negatives. The final version returned to the baseline validation F1. Additional optimization did not yield a consistent validation gain. The two observed trajectories do not establish that the earlier starting prompt caused a local optimum. Each condition ran once, and the second was designed after viewing the first.

## Interpretation limits

The paired change in validation F1 was +0.014, with a descriptive 95% paired bootstrap interval of 0.000 to 0.047. We used the same 2,000 stratified draws for both prompts. The interval treats the selected prompt as fixed. It omits the uncertainty introduced by choosing among 15 candidates.

The validation reviews had already informed earlier experiments. Their scores also determined whether the V10 checkpoint would end this run. This run withheld their contents and metrics from the optimizer, then used validation to select a prompt. A fresh human-coded test set would be required for an independent performance estimate. One classification per review per version leaves inference variability mixed with prompt effects. A single game's English-language reviews also limit claims about other games and languages.

## Archive and usage

The audit matched all 3,000 classification responses and 15 development analyses to their saved records. The model processed 2,746,630 input and 83,122 output tokens. The estimated cost was **USD 6.14**. [Usage by version and stage](usage.csv) · [Frozen configuration](protocol.json) · [Raw responses, prompts and analyses](versions/) · [Print and vector figures](figures/)
