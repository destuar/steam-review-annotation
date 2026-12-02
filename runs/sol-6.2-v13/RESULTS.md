# Iterative prompt optimization · Sol v13 development results

The frozen prompt classified 100/100 development reviews with 28 true positives, 5 false positives, 0 false negatives and 67 true negatives. Useful F1 was **0.918033**, useful precision **84.85%** and useful recall **100.00%**. Correct classifications totaled 95/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Sol reviewed the complete text of each missed development item. Its interpretations below informed the subsequent revision.

- 1716740-146152491 (FP) · Versions 9–12 rejected this; version 13 revived the false positive. The loading-screen metaphor suggests friction but does not identify what repeatedly triggers a load or how loading structures play. The positive contrast describes a recurring sequence of transitions and destinations. General praise for launch functionality supplies no separate finding.
- 1716740-175797792 (FP) · Versions 7, 9, and 12 rejected this; version 13 did not. The mission exception narrows where the reviewer found the game less polished, but not what went wrong. Likewise, contrasting indoor and outdoor impressions locates the visual verdict without identifying a visual property. The exception could be read as a bug report, but it leaves the symptom unspecified.
- 1716740-145781159 (FP) · Versions 10–12 rejected this; version 13 did not. The flight remark sounds like a literal missing capability, but its qualification leaves open whether any particular maneuver, route, or form of control is unavailable. Unlike the positive contrast with an explicitly absent feature or a described exploration loop, it names the activity and gives a verdict without establishing the limitation.
- 1716740-157171659 (FP) · Every version accepted this, so it needs a distinction the champion did not reliably enforce. The production-method complaint implies repetition without saying what recurs, unlike the positive review that identifies a recurring mission structure. The patch aside may imply a desire for more content, but the review does not clearly take a position on how updates or expansions should be offered. The positive monetization contrast does: it prefers one delivery model over another.
- 1716740-146642651 (FP) · Only version 9 rejected this. The proximity wording could be read as a structural observation, but its role is unclear and the review mainly uses it to locate praise. The positive quest contrast independently identifies a property of the main quest—its short duration—rather than just identifying where the reviewer found the most fun. Reporting no encountered bugs does not add a specific finding.

The recurring error is treating a detail that makes a reaction sound specific as evidence that the review makes a specific claim. Requiring the candidate to establish either a game property or an identifiable design requirement should reduce false positives without excluding concise observations or design-level arguments.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `cf5ebeb`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `cb443b1` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T04:00:00.889837+00:00. Last response: 2026-12-02T04:02:03.010853+00:00. Provider-reported tokens: 129,325 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v13`.
