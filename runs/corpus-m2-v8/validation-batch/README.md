# Experiment 4 V8 · Paired Batch validation

The same 100 human-coded validation reviews received fresh, independent Responses API classifications through one Batch file. Each request used the selected prompt and archived settings. The review text was the only review-specific model input. All 100 responses had a binary label and a 0–20 integer confidence score.

| Measure | Original V8 | Batch V8 |
| --- | ---: | ---: |
| Useful precision | 0.824 | 0.784 |
| Useful recall | 0.966 | 1.000 |
| Useful F1 | 0.889 | 0.879 |
| Accuracy | 0.930 | 0.920 |

Of 100 paired predictions, 97 labels and 91 confidence values matched. Of the 3 label changes, 1 corrected a previous error and 2 introduced a new one. The Batch confusion matrix had 29 true positives, 63 true negatives, eight false positives and zero false negatives. The estimated Batch cost was USD 0.1028.

One run per delivery mode combines normal inference variation with any delivery-mode difference. This comparison establishes successful end-to-end collection using the production settings. The independent production test remains pending human coding. [Comparison CSV](comparison.csv) · [Metrics](metrics.json)
