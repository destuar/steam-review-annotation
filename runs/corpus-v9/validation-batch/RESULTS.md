# V9 performance through the Batch API

On December 2, 2026, we classified the same 100 human-coded validation reviews using V9 through the Batch API. **All 100 Batch labels matched the archived V9 labels from individual Responses API calls.** The 100 new response IDs were distinct from the original 100 response IDs. We ran this check after a 25-review production pilot and before admitting more corpus batches.

| Validation measure | Individual calls | Batch |
|---|---:|---:|
| Valid responses | 100/100 | 100/100 |
| True positives | 23 | 23 |
| False positives | 7 | 7 |
| False negatives | 1 | 1 |
| True negatives | 69 | 69 |
| Useful precision | 0.7667 | 0.7667 |
| Useful recall | 0.9583 | 0.9583 |
| Useful F1 | 0.8519 | 0.8519 |

Each batch line carried one independent request. We used the archived V9 instructions, input text, model alias, reasoning effort, output cap and strict binary schema. We saved the provider output before joining by review ID to the archived predictions and human gold. Delivery mode and execution time differed between the two runs. The observed F1 difference was zero. This checks reproducibility on the existing validation reviews with one run per delivery mode. Generalization to additional reviews and variability over repeated calls remain separate questions.

[Paired labels](comparison.csv) · [Metrics and protocol hashes](metrics.json) · [Provider batch receipt](batch_6b105d3853a88190a96afc891250904d/batch.json) · [Original V9 validation archive](../../validation/validation-sol-6.2-v9)
