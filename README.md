# Identifying actionable player feedback in Steam reviews

Diego Estuar, Chen Yun Wen and Ninja coded Starfield reviews for feedback a developer could investigate or improve. The study uses 100 development reviews, 100 validation reviews and 118,663 production reviews. The test set contains 100 reviews sampled from production.

## Prompt selection and test set results

Across 15 prompt versions, development errors informed each revision. Validation useful-class F1 rose from 0.875 at baseline to 0.889 at V8, the earliest version to reach the maximum. The Batch repeat used the same 100 validation reviews to check the production pipeline.

| V8 evaluation | Useful precision | Useful recall | Useful F1 | Accuracy |
| --- | ---: | ---: | ---: | ---: |
| Development set | 71.4% | 100% | 0.833 | 90% |
| Validation set | 82.4% | 96.6% | 0.889 | 93% |
| Validation set, Batch repeat | 78.4% | 100% | 0.879 | 92% |
| Test set | 76.0% | 100% | 0.864 | 88% |

On the test set, V8 identified all 38 useful reviews and classified 12 of the 62 non-useful reviews as useful. Diego amended five ratings and gold codes based on the review text after the reviews were presented as V8 false positives. [Prompt optimization results](runs/experiment-4/README.md) · [Test set and reconciliation](runs/corpus-m2-v8/README.md#test-set)

### Reopen a rater assignment

From your own clone, pull the latest version once.

```sh
git pull --ff-only origin main
```

Run the command beside your name from the repository root. It opens your assignment in your default browser. On Windows, use `py -3` in place of `python3`.

| Rater | Command |
| --- | --- |
| Diego | `python3 run.py --rater diego` |
| Chen | `python3 run.py --rater chen` |
| Ninja | `python3 run.py --rater ninja` |

1. Check that the page shows **Test round** and your name. Everyone receives the same 100 blinded reviews in their own order. Keep the terminal open while labeling. If your browser doesn’t open, use the localhost URL printed in the terminal.
2. Use **Codebook** to read M2. Choose **Useful** if the review identifies an actionable problem, unmet need or specific change. Otherwise choose **Not useful**. Click **Save rating** after each review.
3. To pause, save your current rating and press Ctrl+C in the terminal. Run your command again in the same clone to resume. **Download progress** creates a backup you can restore in your own assignment.
4. At 100 of 100, choose **Finalize assignment**. Once everyone has finalized independently, follow the Git commands on the completion screen to share your return. Record agreement and reconcile the human labels before looking at the model’s predictions or confidence. [Test sampling and coverage](runs/corpus-m2-v8/README.md#coverage-and-test-sample)

## Production results · Experiment 4 V8

| Reviews labeled | Predicted useful | Predicted not useful | Unresolved |
| ---: | ---: | ---: | ---: |
| 118,663 | 48,477 (40.9%) | 70,186 (59.1%) | 0 |

To analyze the corpus, join `review_id` in the final CSV to `id` in the compressed review frame. Each prediction includes the binary label and the model's 0–20 confidence in that label. The export includes the 100 reserved test IDs. [Final labels CSV](results/corpus-m2-v8/labels.csv) · [Cleaned review frame](data/starfield.clean.jsonl.gz) · [Run summary and checksums](results/corpus-m2-v8/run-summary.json)

V8 tied V9 and V11 at **0.889 validation useful F1** and won under the earliest-version tie-break. A fresh Batch run on the same validation 100 scored **0.879**. All 266 production batches completed, and every review succeeded on its first attempt. Estimated cost including Batch validation was **$121.36**. [Selected prompt](runs/experiment-4/versions/v08/prompt.txt) · [Paired Batch validation](runs/corpus-m2-v8/validation-batch/README.md) · [Production methods and audit](runs/corpus-m2-v8/README.md)

## Research records

| Record | Contents |
| --- | --- |
| [Human reference and reconciliation](results/m2/README.md) | Team decisions on 62 disagreements and 138 originally unanimous votes. [Development](results/m2/development.csv) · [Validation](results/m2/validation.csv) |
| [Experiment 4](runs/experiment-4/README.md) | Selected study. Codebook plus a one-sentence baseline task, 14 revisions, predictions and confidence scores. [Metrics](runs/experiment-4/scores.csv) · [Figures](runs/experiment-4/figures/) |
| [Experiment 3](runs/experiment-3/README.md) | Developer-framed baseline and 14 revisions on the same samples. |
| [First M2 experiment](runs/m2/RESULTS.md) | Four prompt versions with validation-based early stopping. |
| [Corpus preparation and sampling](METHODS.md) | Cleaning, eligibility, sampling design and agreement methods. |
| [Earlier M1 study and localhost workflow](M1-WORKFLOW.md) | Original assignments, save and recovery instructions, checkpoint documents and historical V9 results. |

Python checks run with `python3 -m unittest discover -s tests`. Run `node scripts/test-core.cjs` for sampling, agreement and CSV checks. The production audit uses the coordinator's local SQLite journal and raw Batch downloads.
