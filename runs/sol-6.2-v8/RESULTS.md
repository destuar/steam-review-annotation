# Iterative prompt optimization · Sol v8 development results

The frozen prompt classified 100/100 development reviews with 26 true positives, 9 false positives, 2 false negatives and 63 true negatives. Useful F1 was **0.825397**, useful precision **74.29%** and useful recall **92.86%**. Correct classifications totaled 89/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

V8 and v7 reached identical aggregate scores but disagreed on eight reviews. V8 recovered the positive report about a specific configuration while losing the brief positive observation about the organizing mechanic of the game. The other missed positive connected a design strategy to a weakened experience. All nine false positives were reviewed. They included a joking summary of interruptions, a before-and-after impression with an unspecified exception, an undefined limit on an activity, a performance reading alongside praise, a list of favorite features including ease of use, a hardware detail incidental to an endorsement, a rhetorical demand for basic functioning, an accusation of repetition beside price news, and a description of preferred side activities. These cases motivate distinguishing an authored design finding from a technically plausible interpretation of an aside.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `0dde26f`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `fa42a6c` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T03:45:54.405799+00:00. Last response: 2026-12-02T03:48:12.893319+00:00. Provider-reported tokens: 102,025 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v8`.
