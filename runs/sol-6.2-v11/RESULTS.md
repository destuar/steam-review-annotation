# Iterative prompt optimization · Sol v11 development results

The frozen prompt classified 100/100 development reviews with 27 true positives, 6 false positives, 1 false negatives and 66 true negatives. Useful F1 was **0.885246**, useful precision **81.82%** and useful recall **96.43%**. Correct classifications totaled 93/100. The strict F1 stopping criterion was **missed**. The false-positive target of nine or fewer was **met**. [Metrics](metrics.json) · [Paired decisions](comparison.csv)

## Review of all errors

Sol reviewed the complete text of each missed development item. Its interpretations below informed the subsequent revision.

- 1716740-154361753 (FP) · The production-method discussion is mainly a prediction about future games. The current game's exploration is criticized, but the review does not clearly say what the method does to exploration in this game. The juxtaposition suggests a connection without establishing it.
- 1716740-175797792 (FP) · The exception for sneaking missions could imply that glitches persist there, making this borderline. But it qualifies a broad claim of improved polish without saying what still goes wrong in those missions. The visual comparison likewise gives a preference without identifying a visual issue.
- 1716740-145916756 (FP) · The performance figure is not presented as an unmet target or tied to a specific symptom. The review also says that building takes time to learn and that other activities draw the player away, but it does not identify a learning obstacle or a recurring game structure that explains the distraction.
- 1716740-157011567 (FP) · The inaccurate playtime display is a concrete symptom, but the writer attributes it to the storefront and does not connect it to the game's behavior. The remainder is generic praise and acknowledgment of unspecified problems.
- 1716740-157171659 (FP) · The copying language could imply literal reuse, but it does not identify what recurs or where. The update and price comments express frustration without clearly choosing a release or monetization approach; that is weaker than an explicit preference between alternatives.
- 1716740-153262129 (FN) · The critique connects an identifiable design priority—trying to cover many concepts—to a particular shortfall: the game fails to establish a convincing science-fiction identity. The claim is broad, but it is more than a complaint about shallow writing or a production method, and it does not need a specific scene to qualify.
- 1716740-146642651 (FP) · The reference to where the side missions are found may be factual, but the review does not clearly evaluate that placement or describe a consequential pattern. Its strongest reading is a preference for those missions. By contrast, the positive review about side activities also makes an independent claim about the main quest's length.

Retain the best earlier prompt's strongest-candidate test, but make explicit that the candidate must stand on its own as feedback about the game or how it is offered. This should reduce false positives from incidental detail without requiring incident-level evidence when a design contrast already explains a particular shortfall.

The full error table contains each review’s exact text, all three votes and its previous outcome. [All errors](errors.csv)

## Run record

The revision was frozen at `9ea0921`. The 100 responses were verified against request hashes, input order and the structured output schema, then locked at `236b70d` before scoring. The gold ZIP scorer and a separate reconstruction from the majority codes reproduced the metrics. Model returned: gpt-6.2-sol. First request: 2026-12-02T03:54:40.018839+00:00. Last response: 2026-12-02T03:56:46.276475+00:00. Provider-reported tokens: 108,925 input and 1,400 output. Audit outcomes: {'valid': 100}. [Prompt](prompt.txt) · [Rationale](CHANGELOG.md) · [Settings](config.json) · [Responses](attempts.jsonl)

This score describes adaptive optimization on the original development reviews. Replay it offline using `python3 runs/sol-6.2/compare.py --version v11`.
