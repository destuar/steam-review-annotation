# Identifying actionable player feedback in Steam reviews

Diego Estuar, Chen Yun Wen and Ninja · IST 332

How well can a language model find Steam reviews that tell a developer what to investigate or change? We evaluated GPT-6.2 Sol against ratings from three researchers, then used the selected prompt to classify English-tagged *Starfield* reviews. On the **100-review test set**, V8 identified all **38** reviews coded useful and flagged **12** additional reviews. Useful precision was **76%**, recall **100%**, and F1 **0.864**. [Codebook](results/m2/codebook.md) · [Test set and reconciliation](runs/corpus-m2-v8/README.md#test-set)

## Process

1. **Prepare the corpus.** Of 119,183 source reviews, 118,863 had eligible, nonempty text. We sampled 100 reviews for development and a separate 100 for validation, stratifying by playtime. We reserved a further 100 from the production frame for the test set. [Sampling methods](METHODS.md)
2. **Establish the human reference.** Three researchers rated each review. A useful review identifies an actionable problem, unmet need, or specific change. The team resolved 62 split votes across development and validation. The test raters initially agreed unanimously on 76 reviews. [Development and validation labels](results/m2/README.md) · [Test labels](results/corpus-m2-v8/test/gold.csv)
3. **Optimize and select the prompt.** Starting with the codebook and one task sentence, a separate optimizer call used development errors to revise the prompt over 14 rounds. Validation useful F1 rose from 0.875 at baseline to 0.889, a gain of one correct classification. V8, V9 and V11 tied. The prespecified earliest-version rule selected V8. [All 15 prompts and scores](runs/experiment-4/README.md) · [Selected prompt](runs/experiment-4/versions/v08/prompt.txt)
4. **Label and evaluate the production corpus.** Each review received one binary prediction and a confidence score from 0 to 20. We repeated validation through the Batch pipeline and evaluated the archived production predictions on the test set. [Production methods and audit](runs/corpus-m2-v8/README.md)

## Findings

Precision, recall and F1 refer to the useful class. Each evaluation contains 100 reviews. The Batch repeat used the same validation reviews as prompt selection.

| V8 evaluation | Useful precision | Useful recall | Useful F1 | Accuracy | False positives | False negatives |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development set | 71.4% | 100% | 0.833 | 90% | 10 | 0 |
| Validation set | 82.4% | 96.6% | 0.889 | 93% | 6 | 1 |
| Validation set, Batch repeat | 78.4% | 100% | 0.879 | 92% | 8 | 0 |
| Test set | 76.0% | 100% | 0.864 | 88% | 12 | 0 |

On the test set, 38 of the 50 reviews flagged by V8 met the team’s definition. Across all **118,663 production reviews**, V8 classified **48,477 (40.9%)** as useful and **70,186 (59.1%)** as not useful. The test reviews are included in those counts. All 266 production batches completed with zero unresolved reviews. Estimated cost was **$121.36** including Batch validation. [Production labels](results/corpus-m2-v8/labels.csv) · [Run summary](results/corpus-m2-v8/run-summary.json) · [Test predictions and human codes](results/corpus-m2-v8/test/comparison.csv)

The 40.9% figure measures the share flagged by the model. The human evaluation covers one game, one language tag, and the research team’s definition of actionability. Validation informed prompt selection and had been used in preliminary work. [Interpretation and uncertainty](runs/experiment-4/README.md#interpretation-limits)

## Reproduce the findings

From the repository root, use Python 3.12 for the following offline checks. They use the files in this checkout and require no API key.

```sh
python3 runs/experiment-4/audit.py
python3 runs/corpus-m2-v8/test_reference.py score
python3 runs/corpus-m2-v8/verify.py --published
```

The checks replay the 15-version prompt study, score the test predictions against the locked human labels, and verify the production export and test sample against the review frame. To check the test labels against all three returns and the reconciliation workbook, install `openpyxl` in your Python environment and run `python3 runs/corpus-m2-v8/test_reference.py freeze`.

To analyze the production output, join `review_id` in the labels CSV to `id` in the [cleaned review frame](data/starfield.clean.jsonl.gz). The join supplies the text for each model decision. [Figure reproduction](runs/experiment-4/METHODS.md#accounting-and-reproducibility) · [Annotation app and original submissions](studies/README.md)
