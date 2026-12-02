# Why v1 overcalled usefulness

Sol v1 labeled 56 reviews useful. The human majority labeled 29 of those 56 not useful. Twelve of those 29 received three human zeros; 17 received two zeros and one useful vote. None of the three raters left a coding note on any of the 29. The evidence supports reporting the votes and interpreting the text against M1. The raters’ individual reasons are unknown.

The question for v2 is whether a developer can tell **which aspect the reviewer means and what the reviewer observed about it**. A broad preference may identify an audience. An adjective may identify sentiment about a feature. Neither necessarily identifies a behavior, design choice or player effect worth investigating or preserving. Some gold-zero reviews do supply an observation, which limits how much of this disagreement a clearer prompt should resolve.

## Case audit

One row per v1 false positive, in the original sample order. Votes are useful votes out of three. All 29 received gold 0 and Sol 1. These are retrospective analyst readings. The last column gives the strongest plausible boundary or counterevidence, without attributing a motive to a rater.

| Review ID | Useful votes | What the review establishes and what is missing or debatable |
|---|---:|---|
| 1716740-172328455 | 0 | The comparison describes a familiar style and the player’s affection. It leaves the particular mechanic or experience behind that comparison unspecified. |
| 1716740-146627787 | 1 | The ending provoked emotion and unspecified bugs were tolerable. The reviewer gives little indication of what in the ending worked or what a bug did. The emotional outcome could still matter to a narrative designer. |
| 1716740-145749221 | 0 | Time spent and a sense of scope convey enthusiasm. No particular source of that depth is described. |
| 1716740-151712853 | 1 | The story is said to be rich and entertaining for hours. The text gives no story choice, interaction or feature that produced the effect. |
| 1716740-154361753 | 1 | Several aspects are called shallow or fun. The player also speculates about future production choices. The present-game critique describes little about how a particular system behaves. |
| 1716740-145818794 | 0 | The player mentions loading screens and overall immersion. Loading screens are an identifiable feature, but the review says little about when they intrude or what effect they have. |
| 1716740-145808786 | 0 | The reviewer likes the resemblance to other games and the setting. The dimension of resemblance is left open. |
| 1716740-146152491 | 1 | The nickname for the loading experience suggests frequent interruption. Most of the surrounding praise compares franchises or lists appealing elements. A reader could reasonably treat the implied interruption as concrete. |
| 1716740-175797792 | 1 | The player reports improvement over time and singles out sneaking missions as an exception. The failure in those missions is unspecified, but the feature and the reported change make this a credible boundary case. |
| 1716740-148376911 | 0 | Genre familiarity, expected hours and advice about pacing characterize the overall experience. The review identifies little about what makes that pace rewarding. |
| 1716740-146180020 | 0 | The reviewer recounts completed activities, compares titles and speculates about mods and downloadable content. Completion history alone says little about what worked or failed in those activities. |
| 1716740-145781159 | 0 | A broad complaint about lack of innovation includes a specific concern about limited spacecraft flight. The exact limitation is unclear, but the concern gives a developer a credible lead even though all raters chose zero. |
| 1716740-146255172 | 1 | The preference is for one setting over others. It gives little information about how the game implements that setting. |
| 1716740-147099443 | 1 | The reviewer names graphics performance and later boredom. The drop in engagement is clear, while the observed graphics symptom and source of the tedium remain unclear. |
| 1716740-145916756 | 1 | A reported frame rate at a stated resolution, diversion into side activities, and a learning curve for building give real evidence. The performance result does not identify a target or defect. The one useful vote is defensible. |
| 1716740-146921189 | 1 | A comparison, broad roughness and potential hours of play convey an impression. The review leaves the rough part and what makes the sandbox engaging unspecified. |
| 1716740-148368159 | 1 | The feature list mostly expresses preferences. The observation that the interface is easy to navigate is a plausible positive signal, though the helpful interaction or design choice is unspecified. |
| 1716740-145977763 | 1 | The reviewer reports poor performance on named hardware and sustained engagement with specific systems. The performance symptom is broad, but these details give a reasonable basis for a useful label. |
| 1716740-146746425 | 1 | Narrative scope is said to be narrowing and gunplay is praised. The text does not explain which storytelling choice narrowed or what about the gunplay worked. |
| 1716740-146736812 | 0 | The metaphor suggests sluggish controls. It leaves open which input or movement felt sluggish. A short metaphor can still convey a genuine symptom. |
| 1716740-146610618 | 1 | The review directly reports that the game window fails to open. That is an observable launch failure under M1. Its majority zero is a counterexample to explaining every false positive as model overreach. |
| 1716740-157171659 | 1 | Remarks about repeated procedural content, patch content and expansion pricing are mixed with broad dissatisfaction. The repeated-content claim may itself identify a design issue. |
| 1716740-149894027 | 0 | The score, enjoyment and prediction about future mods summarize an opinion. The reviewer gives little detail about what supported that enjoyment in the current game. |
| 1716740-147491289 | 0 | Play duration and the decision to uninstall establish dissatisfaction. The text offers little about which experience made play unrewarding. |
| 1716740-231614479 | 0 | The reviewer reports a shift from excitement to boredom but leaves the things that began to bother them unnamed. |
| 1716740-145832969 | 1 | Graphics, immersion and exploration are praised using broad adjectives. No visual detail, exploration behavior or source of immersion is specified. |
| 1716740-145845824 | 1 | The reviewer praises breadth, world size and stories. No particular mechanic, use of space or storytelling choice is described. |
| 1716740-146642651 | 1 | The reviewer praises nearby side missions and reports a bug-free experience. The placement of missions is a plausible design observation, while most other evaluative language stays general. |
| 1716740-148950956 | 0 | The player lists activities in a taunting account of having fun. There are details of play, but little about what those activities did well or poorly. |

The launch failure illustrates why v2 asks for an identifiable observation while accepting brief reports without steps to reproduce. The audit supplies no basis for automatically rejecting comparisons, humor, short reviews, positive feedback, or any particular game feature. The 29-item audit is conditional on v1 predicting useful and the majority assigning zero. It cannot establish how often these patterns occur in other reviews.
