# Iterative prompt optimization · Sol v9 development results

The frozen prompt classified 100/100 development reviews with 27 true positives, 4 false positives, 1 false negatives and 68 true negatives. Useful F1 was **0.915254**, useful precision **87.10%** and useful recall **96.43%**. Correct classifications totaled 95/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Sol reviewed the complete text of each missed development item. Its interpretations below informed the subsequent revision.

- 1716740-154361753 (FP) · The review names several disappointments and suggests a shift in production approach, but it does not explain how that approach produces a recognizable pattern in the reviewed game. The implication is plausible; the link to experienced play is left to the reader.
- 1716740-145781159 (FP) · The aside about flying sounds like a missing capability, but the qualifier leaves open whether the complaint is about controls, destinations, activities, or purpose. It does not establish what the player cannot do or what requirement is unmet.
- 1716740-145977763 (FP) · The hardware detail makes the performance complaint sound diagnostic, but the review gives no symptom, behavior, or circumstance beyond the setup. The endorsements of other systems likewise do not identify what about their implementation should be retained.
- 1716740-157171659 (FP) · The copying metaphor could be read as a report of repetition, but the review never says what recurs or how repetition shapes play. Disappointment about update content and expansion pricing does not independently state a bounded design or delivery request.
- 1716740-153262129 (FN) · The comments about writing quality and modder reliance are weak candidates on their own. The stronger finding is the review's contrast between trying to cover many concepts and failing to deliver a distinct genre experience. The causal link is implicit in that contrast, but both the design tradeoff and what it compromises are stated.

Keep the highest-F1 prompt's candidate-extraction procedure and clarify what must survive it. A named technique, feature, or setup is not a finding unless the review says what happens, what should change, or what experience a design choice compromises. The correct positives support this distinction: a recurring mission structure, a specific reason characters fail to engage, or a preference between content-delivery models each gives the developer something to examine. Unlike the false positives, the missed design critique identifies both an approach and the particular experience it weakens, even without an incident or a fix.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `9ed08c2`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `55cd70f` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T03:49:11.580147+00:00. Last response: 2026-12-02T03:51:13.142443+00:00. Provider-reported tokens: 96,825 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v9`.
