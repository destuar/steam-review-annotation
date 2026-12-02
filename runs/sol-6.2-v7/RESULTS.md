# Iterative prompt optimization · Sol v7 development results

The frozen prompt classified 100/100 development reviews with 26 true positives, 9 false positives, 2 false negatives and 63 true negatives. Useful F1 was **0.825397**, useful precision **74.29%** and useful recall **92.86%**. Correct classifications totaled 89/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Eleven of v6’s false positives became true negatives. Seven earlier false positives persisted and two new ones appeared. Across the nine false positives, two used shorthand for design complaints, one described a broad performance impression and loss of interest, one juxtaposed learning time and a performance reading with praise, one made a rhetorical demand for basic functionality, one mixed a generic design accusation with pricing commentary, one mocked the space freed by uninstalling, one listed enjoyable features and highlighted where preferred missions occur, and one listed activities as part of a taunt. The two false negatives were a design-versus-experience argument and a performance complaint localized to a named configuration. Three distinctions motivate the next revision: the purpose a particular detail serves, how it supports the alleged problem, and whether the writer connects a design choice to an outcome.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `556202f`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `2fa9402` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T03:42:25.765431+00:00. Last response: 2026-12-02T03:44:26.989824+00:00. Provider-reported tokens: 86,125 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v7`.
