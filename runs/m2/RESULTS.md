# M2 results · Identifying actionable player feedback

**December 2, 2026.** The baseline [V1 prompt](experiment/v1/prompt.txt) achieved the highest validation useful F1, **0.875**. Three revisions improved development F1 relative to V1. Each scored lower on validation. The prespecified stopping rule ended the search at V4. [Selection record](experiment/selection.json) · [Methods and reproduction](README.md)

![Useful F1 by version with validation bootstrap intervals](useful-f1.png)

## Score history

Each row covers 100 development reviews and the same 100 validation reviews. Precision and recall refer to the useful class on validation. The last column counts successive versions without a new validation high.

| Prompt | Dev F1 | Validation F1 | Validation 95% interval | Precision | Recall | Accuracy | Count |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [V1](experiment/v1/prompt.txt) | .820 | **.875** | .778–.951 | .800 | .966 | .920 | 0 |
| [V2](experiment/v2/prompt.txt) | .862 | .852 | .746–.937 | .813 | .897 | .910 | 1 |
| [V3](experiment/v3/prompt.txt) | .847 | .839 | .731–.928 | .788 | .897 | .900 | 2 |
| [V4](experiment/v4/prompt.txt) | **.877** | .852 | .746–.937 | .813 | .897 | .910 | 3 |

[Full-precision scores](scores.csv) · [Development chart](development-useful-f1.png) · [Vector comparison](useful-f1.svg)

## Confusion matrices and revision log

Each matrix cell below gives a count. Rows in the archived matrices are human codes and columns are predictions. Positive means useful.

| Version | Dev TN | FP | FN | TP | Validation TN | FP | FN | TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V1 | 64 | 11 | 0 | 25 | 64 | 7 | 1 | 28 |
| V2 | 67 | 8 | 0 | 25 | 65 | 6 | 3 | 26 |
| V3 | 66 | 9 | 0 | 25 | 64 | 7 | 3 | 26 |
| V4 | 68 | 7 | 0 | 25 | 65 | 6 | 3 | 26 |

- **V1** established the task, confidence instructions and actionability codebook. Development recall was 1.000, so the first revision addressed 11 false positives. [Development errors](experiment/v1/development/errors.json)
- **V2** asked the classifier to paraphrase the issue neutrally and check whether the review itself provided the substance of the problem. Development false positives fell to eight. [Assessments and hypothesis](experiment/v2/revision.json)
- **V3** emphasized whether the paraphrase identified a specific problem in the experience of playing the game. Development false positives rose to nine. [Assessments and hypothesis](experiment/v3/revision.json)
- **V4** distinguished an ambiguous complaint from a clearly observed symptom with an unknown cause. Development false positives fell to seven. [Assessments and hypothesis](experiment/v4/revision.json) · [Remaining errors](experiment/v4/development/errors.json)

All 28 development error occurrences across the three revision inputs received indexed assessments. Some cases recurred across versions. The team kept all reference labels fixed, including cases the optimizer found ambiguous.

## Interpretation

V4 raised development F1 by 0.058 relative to V1 while validation F1 fell by 0.023. Only three validation predictions changed between V1 and V4. V4 corrected one false positive and missed two additional useful reviews. V2 and V4 produced identical validation labels. The small number of changed decisions and one inference per case limit claims about a stable advantage. Validation informed stopping and selection and had already been used in M1. A fresh test sample would be needed to estimate generalization independently.

V1 assigned 20/20 confidence to 90 validation predictions, including three errors. Seven of its eight errors fell in the 16–20 band. Scores cluster near the top, limiting their value for triage. [Confidence bands](confidence.csv) · [V1 validation predictions](experiment/v1/validation/predictions.csv)

The audit verified 800 unique classification responses, 800 integer confidence scores and three optimizer responses. All classifications succeeded on the first attempt. Recorded usage totaled 687,648 input and 17,952 output tokens across 803 responses. The 2,000 bootstrap resamples used stored predictions.
