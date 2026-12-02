# Iterative prompt optimization · Sol v14 development results

The frozen prompt classified 100/100 development reviews with 28 true positives, 6 false positives, 0 false negatives and 66 true negatives. Useful F1 was **0.903226**, useful precision **82.35%** and useful recall **100.00%**. Correct classifications totaled 94/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Sol reviewed the complete text of each missed development item. Its interpretations below informed the subsequent revision.

- 1716740-175797792 (FP) · Version 12 rejected this; version 14 accepted it. The exception to the broad improvement claim identifies where polish still feels lacking, but not what goes wrong there. The visual comparison likewise gives a location and a verdict, unlike the positive that reports a visibly misoriented character at startup.
- 1716740-145781159 (FP) · Version 12 rejected this; version 14 accepted it. The wording sounds like a capability denial, but the qualifier leaves open what the player cannot do. It does not identify an unavailable operation or describe how travel works, unlike the positive that spells out the recurring exploration loop.
- 1716740-145916756 (FP) · Both versions 12 and 14 accepted this, though some earlier versions rejected it. The performance measurement makes this borderline, but it is not identified as the symptom or tied to a reported failure. The detours and learning effort also do not explain what in the design produces either experience.
- 1716740-148368159 (FP) · Version 12 rejected this; version 14 accepted it. Ease of navigation sounds like a property worth preserving, but the review does not identify what the interface does to make navigation easy. The positive about save files, by contrast, singles out a particular missing interface element.
- 1716740-157171659 (FP) · Every version accepted this. The production-method criticism can suggest repetition, and the price ratio is specific, so both are plausible candidates. But the text does not say what recurs or establish a bounded update or pricing requirement. The positive about monetization explicitly chooses one offering over another.
- 1716740-145845824 (FP) · Version 12 rejected this; version 14 accepted it. Broad claims of novelty and scale support the endorsement without describing a mechanic, pattern, or choice. This resembles the champion's other false positive, where named activities and praise likewise do not explain what was distinctive about their implementation.

Version 14 appears to give too much weight to topic specificity: a feature name, narrow context, or precise number can make a verdict sound like a finding. Version 12 usually resisted that inference but still overcredited a performance aside, an implied repetition complaint, and praise attached to named activities. Require specificity in what is asserted, not merely in what it is about.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `80581b5`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `f0ce13c` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T04:02:24.774488+00:00. Last response: 2026-12-02T04:04:30.547499+00:00. Provider-reported tokens: 131,325 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v14`.
