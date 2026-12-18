# Identifying actionable player feedback in Steam reviews

Diego Estuar, Chen Yun Wen and Ninja · IST 332

A player can recommend a game and still describe a problem a developer could fix. In our sample of 300 *Starfield* reviews, **35 of the 92 reviews judged actionable recommended the game**. This repository contains the annotation app, the human decisions, the prompt search, and the models we trained to prioritize incoming reviews.

[Codebook](results/m2/codebook.md) · [Annotation app](studies/README.md) · [Current analysis](analysis/README.md) · [Selected prompt](analysis/outputs/11_extension/r5a/prompt.txt) · [Machine labels](analysis/outputs/10_corpus/labels.csv)

## Verify the results

From a clean checkout with Python 3.12, run the following commands. Both work offline with the standard library, without an API key or a second checkout.

```sh
python3 -B analysis/src/verify_study.py --checksums
python3 -B -m unittest discover -s tests
```

The verifier reconstructs the human split, checks all 20 prompt proposals and their selection, and reproduces the reported classification counts from saved scores. It also checks the corpus membership, model comparisons, short-review experiment, confidence filters, and topic assignments.

## What the team evaluated

Three researchers rated each review, then reconciled disagreements. We stratified the 300 decisions into three groups of 100. The development, validation and test groups contain 31, 31 and 30 actionable reviews respectively. The following results all use the same **100 human-coded test reviews**.

| Screening method | Flagged | Actionable found | Missed | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Negative Steam recommendation | 38 | 18 | 12 | .474 | .600 | .529 |
| Codebook prompt | 37 | 30 | 0 | .811 | 1.000 | .896 |
| Selected prompt (r5a) | 32 | 29 | 1 | .906 | .967 | .935 |
| Selected prompt, maximum confidence only | 24 | 22 | 8 | .917 | .733 | .815 |
| Validation-selected local classifier | 34 | 28 | 2 | .824 | .933 | .875 |

[Prompt and baseline counts](analysis/outputs/08_stratified/screen.csv) · [Local classifier on the human test](analysis/outputs/08_stratified/deployment/primary_human.csv) · [Paired uncertainty estimates](analysis/outputs/11_extension/test_uncertainty.json)

The local classifier averages two logistic regression scores, one using TF–IDF and one using a frozen BGE representation. Both include review length. Its 20 highest-ranked human test reviews were all actionable, yet those reviews accounted for 65.6% of the words. An opening quota and a reading budget measure different costs.

## Follow the analysis

| Step | What to inspect |
| --- | --- |
| Prepare the corpus | [Cleaning report](data/cleaning-report.json) and [cleaning code](scripts/clean.py). Of 119,183 records, 118,863 had eligible text. |
| Reconcile and stratify | [Human reference](analysis/outputs/08_stratified/reference.csv), [rater agreement](analysis/outputs/08_stratified/reference_summary.csv) and [split code](analysis/src/human_data.py). |
| Optimize the prompt | [Candidates](analysis/outputs/11_extension/candidates.csv) and [retained trajectory](analysis/outputs/11_extension/trajectory.csv). Strict development improvement determined retention. Validation F1 determined selection. |
| Label the other reviews | [Run summary](analysis/outputs/10_corpus/summary.json). The selected prompt flagged 42,638 of 118,563 reviews. We kept both classes at every confidence level. |
| Compare representations and classifiers | [Human evaluation](analysis/outputs/08_stratified/metrics.csv), [length effects](analysis/outputs/08_stratified/length_deltas.csv), [short reviews](analysis/outputs/08_stratified/short/) and [confidence-filtered training](analysis/outputs/08_stratified/deployment/confidence_training.csv). |
| Evaluate over time | [Period results](analysis/outputs/08_stratified/period_summary.csv) and [validation winners](analysis/outputs/08_stratified/period_selected.csv). These measure agreement with automated labels. |
| Examine the review queue | [Reading budgets](analysis/outputs/08_stratified/queues.csv), [release windows](analysis/outputs/08_stratified/deployment/topic_counts.csv), [topics](analysis/outputs/08_stratified/topics.csv) and [stability](analysis/outputs/08_stratified/topic_stability.csv). |

The 300 human judgments cover one game. The prompt search was extended after an initial evaluation, and the paired interval for the change from the codebook includes zero. The results support an exploratory case study. A topic can combine several issues, and word counts only approximate reading effort.

## Repository layout

Use [analysis/](analysis/) for the current experiment and [the reproduction guide](analysis/README.md) for dependencies, commands and output definitions. The project uses the cleaned corpus and annotation records already in this checkout.

The [collection notes](METHODS.md), [annotation returns](studies/), [earlier prompt experiment](runs/experiment-4/) and [V8 archive](runs/corpus-m2-v8/) preserve the original data collection and earlier evaluations. The old V8 labels and scores belong to a separate experiment. Use the current [r5a labels](analysis/outputs/10_corpus/labels.csv) for supervised training.
