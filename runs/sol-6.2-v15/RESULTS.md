# Iterative prompt optimization · Sol v15 development results

The frozen prompt classified 100/100 development reviews with 28 true positives, 2 false positives, 0 false negatives and 70 true negatives. Useful F1 was **0.965517**, useful precision **93.33%** and useful recall **100.00%**. Correct classifications totaled 98/100. The strict F1 stopping criterion was **met**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

V15 was the first frozen prompt to exceed the 0.95 useful-F1 stopping threshold. The useful-class score is 56/58 = 0.965517. It classified 30 reviews as useful, including all 28 majority-useful reviews. No later classifier or optimizer run was started.

Both remaining errors were false positives and both received one useful and two not-useful human votes:

| Review ID | Human votes (Diego / Chen / Ninja) | Reading of the review |
|---|---|---|
| 1716740-157171659 | 1 / 0 / 0 | Criticizes repeated procedural content, then comments on patches and expansion pricing. It leaves unspecified what content repeats and what development change the player wants. This was also a false positive in v14. |
| 1716740-146642651 | 1 / 0 / 0 | Praises exploration and describes the side missions near the main quests as especially interesting. It identifies where the player found enjoyment and gives little detail about the design that produced it. V14 classified this review as not useful. |

The model returned binary labels. These readings characterize the disagreements and do not establish why the model chose a label. The original majority labels are the reference for this score. The v15 addendum to v12 asks whether an apparently precise detail describes a finding or simply locates a reaction. The explicit target, review of all earlier errors and repeated scoring make this a development result. The independent 100-review validation assignment has not been used to estimate v15 performance.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `98842bf`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `64e9733` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T04:04:48.839393+00:00. Last response: 2026-12-02T04:06:47.990584+00:00. Provider-reported tokens: 129,725 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v15`.
