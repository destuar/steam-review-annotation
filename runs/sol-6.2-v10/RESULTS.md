# Iterative prompt optimization · Sol v10 development results

The frozen prompt classified 100/100 development reviews with 28 true positives, 5 false positives, 0 false negatives and 67 true negatives. Useful F1 was **0.918033**, useful precision **84.85%** and useful recall **100.00%**. Correct classifications totaled 95/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Sol reviewed the complete text of each missed development item. Its interpretations below informed the subsequent revision.

- 1716740-154361753 (FP) · The strongest candidate is a tradeoff between procedural generation and handcrafted exploration. The review expresses dissatisfaction with exploration, but the discussion of generation mainly explains a fear about future design. It does not establish what that approach does to exploration in the reviewed game.
- 1716740-175797792 (FP) · The exception to improved polish identifies a part of the game to look at, but not what remains wrong there. The return after a year gives context for an overall impression, not for a described symptom.
- 1716740-146610618 (FP) · The wording plausibly implies a real startup failure, making this borderline. The fixed label distinguishes a rhetorical demand for normal operation from a report that the reviewer attempted to launch the game and observed the failure. A firsthand report could be equally brief.
- 1716740-157171659 (FP) · The copying metaphor plausibly suggests repeated content, but the review does not say what recurs or where. The rest expresses disappointment with content and expansion pricing without clearly proposing a development or release requirement.
- 1716740-146642651 (FP) · The reference to side missions near the main quests could be read as praise for their placement. But the review does not clearly make placement the point of the praise or explain an effect of that arrangement. The broad endorsement and absence of a personally encountered bug do not independently identify an implementation to preserve.

The highest-F1 prompt already preserves recall. Add one explicit claim-versus-cue check: the review must itself report an outcome or pattern, identify a design choice worth preserving or changing, or connect an approach to a particular experience. Do not supply that missing relationship from a topic reference, metaphor, aside, or rhetorical implication. This is not a requirement for more detail: a clear claim about scope or a direct requirement can be enough.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `df85d2f`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `b293fb2` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T03:52:06.429809+00:00. Last response: 2026-12-02T03:54:16.304186+00:00. Provider-reported tokens: 104,025 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v10`.
