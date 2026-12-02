# Iterative prompt optimization · Sol v12 development results

The frozen prompt classified 100/100 development reviews with 28 true positives, 3 false positives, 0 false negatives and 69 true negatives. Useful F1 was **0.949153**, useful precision **90.32%** and useful recall **100.00%**. Correct classifications totaled 97/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Sol reviewed the complete text of each missed development item. Its interpretations below informed the subsequent revision.

- 1716740-145916756 (FP) · The review describes the player getting sidetracked and taking time to learn two systems, but identifies no recurring trigger or obstacle. The frame-rate figure is the closest call: it adds technical context, but the broad performance verdict does not say what went wrong or when. Versions 9 and 10 rejected this review; version 12 returned to the earlier false positive.
- 1716740-157171659 (FP) · Every version kept this review. The production-method criticism hints at repetition without saying what repeats or how play is affected. The patch reaction and price comparison could suggest a preference, but neither clearly singles out a requirement for what updates should contain or how content should be sold. The positive monetization contrast explicitly chooses one way of offering content over another.
- 1716740-146642651 (FP) · The praise names activities and may hint at a relationship between side and main missions, but it does not clearly describe a deliberate structure worth preserving. The absence of encountered bugs is a broad personal report. By contrast, calling the main quest short evaluates a specific property of the quest, independently of where the player found their fun. Version 9 alone rejected this review.

The remaining false positives arise when a concrete detail makes a reaction more vivid without making it more informative about the game. A detail should count when it identifies what to inspect, preserve, or change—not merely what the player was reacting to.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `40a4a83`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `28d0535` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T03:57:13.189176+00:00. Last response: 2026-12-02T03:59:27.183318+00:00. Provider-reported tokens: 109,225 input and 1,400 output. Audit outcomes: {'valid': 100, 'transient': 1}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v12`.
