# Prompt v3 · Reducing false positives

**Status.** The 100-review development run is complete. V3 corrected four v2 false positives, introduced one new false positive, and missed one additional useful review. [Paired results and run record](RESULTS.md)

**Why revise it?** V2 called 48 of 100 reviews useful. Of those, 27 matched a useful majority label and 21 had a not-useful majority label. Useful precision was 56.25%. The false-positive rate was 21/72 (29.17%). This revision was informed by the 21 false positives. [Paired v2 results](../sol-6.2-v2/RESULTS.md)

**What changed.** V2 asked for a feature and an observation. V3 asks the classifier to state what a developer could look for in the game and to check whether the review actually supplies that claim. A long play history does not make a vague complaint more precise. A list of features does not explain which design choice created a good experience. If the classifier has to invent the symptom or benefit that would make the passage useful, the rule assigns 0. A specific experience may still qualify in one sentence or across several, without a diagnosis or proposed remedy. Only the decision-guidance passage changed. The M1 codebook, examples, output schema, model and inference settings are identical to v2. [V3 prompt](prompt.txt) · [V2 prompt](../sol-6.2-v2/prompt.txt) · [V3 configuration](config.json)

## What the 21 reviews show

Eight of the 21 received three human zeros. Thirteen received two zeros and one useful vote. None had a written rater note. The categories below are retrospective readings of the texts, not recorded explanations from raters or the model. Each item appears once. The final group identifies cases where the text itself gives some support for a useful label.

| Review ID | Useful votes out of 3 | Analyst reading |
|---|---:|---|
| **Play history, comparisons or preferences carry the detail (6)** | | |
| 1716740-145749221 | 0 | Many hours and a sense of barely scratching the surface convey scope. The source of that depth is unspecified. |
| 1716740-148376911 | 0 | Expected hours and advice on pacing describe how to approach the game. No specific system is tied to that advice. |
| 1716740-146180020 | 0 | The player lists completed activities and hopes for future changes. Completing a questline says little about the design of those quests. |
| 1716740-146921189 | 1 | A franchise comparison and projected hours of sandbox play leave the claimed rough edges unidentified. |
| 1716740-149894027 | 0 | A score, a prediction about future mods, and a description of the first playthrough convey an impression. The current design behind it is unclear. |
| 1716740-148950956 | 0 | The player recounts several in-game activities. The list supplies little about what worked particularly well or poorly in them. |
| **A feature is named but the judgment remains broad (5)** | | |
| 1716740-146627787 | 1 | The ending moved the player and the bugs were tolerable. The feature of the ending and the observed bug behavior are both unspecified. |
| 1716740-154361753 | 1 | The reviewer criticizes depth across several systems and speculates on future production choices. Most claims about the current game are broad verdicts. |
| 1716740-145818794 | 0 | Loading screens and immersion appear together. The reviewer leaves the relationship between them largely unexplained. |
| 1716740-147099443 | 1 | Graphics optimization and boredom are identified. The player gives a timeline for losing interest but little about the graphics symptom or what changed in play. |
| 1716740-145845824 | 1 | Scale, mechanics and stories are praised without identifying a particular behavior or a design choice worth preserving. |
| **A concrete or interpretable observation complicates the zero (10)** | | |
| 1716740-146152491 | 1 | A joking description suggests frequent loading interruptions. The rest of the review relies heavily on franchise comparisons. |
| 1716740-175797792 | 1 | The player reports improvement over time and singles out a mission type as an exception. The remaining glitch is unspecified. |
| 1716740-145781159 | 0 | The player identifies limited control over flight, though the specific constraint is unclear. |
| 1716740-145916756 | 1 | A frame rate at a stated resolution is a real observation. The reviewer also describes a learning curve without naming the difficult interaction. |
| 1716740-148368159 | 1 | A feature inventory is accompanied by a claim about ease of navigation. A reader could regard that as limited usability evidence. |
| 1716740-145977763 | 1 | The review links poor performance to particular hardware and names systems the player kept using. It gives little detail on the performance symptom. |
| 1716740-146736812 | 0 | A short metaphor conveys sluggish controls, although it does not localize the problem to a particular input. |
| 1716740-146610618 | 1 | A game window fails to open. The text supplies an observable failure under M1 even though the majority voted zero. |
| 1716740-157171659 | 1 | A complaint about procedural repetition may identify a genuine content pattern amid broader dissatisfaction. |
| 1716740-146642651 | 1 | The placement of side missions near main quests is a discernible design observation in an otherwise general positive review. |

For a cross-game illustration, “I finished every puzzle and loved the hints” supplies play history and a verdict. “The hint highlights the next move before I can try it myself” identifies what the system does and how it affects play. These invented examples illustrate the distinction for readers. Neither appears in the model prompt or the study data.

## Evaluation

On the development sample, compare v3 directly with v2. Count v2 false positives corrected, new false positives introduced, and previously correct useful reviews lost. Report useful precision, recall and predicted-useful count together. V2 recovered 27 of 28 useful reviews, which gives a concrete reference for the cost of a stricter rule. Inspect disagreements with the majority before interpreting every remaining false positive as model overreach.

This sample informed both revisions. To assess generalization, freeze v2 and v3, apply both to the same fresh reviews, and collect independent human ratings under M1 with the existing majority rule. Keep development review IDs out and check overlap in authors and repeated text. Use additional games to support any cross-game claim.

For a paired development run, use `python3 runs/sol-6.2/run.py --version v3` from the repository root. Lock the predictions before scoring with `python3 runs/sol-6.2/compare.py --version v3`. The scorer compares with the locked v2 predictions by review ID.
