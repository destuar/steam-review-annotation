# Reproduce the stratified Steam review analysis

This directory contains the current training and evaluation pipeline. It reads the [cleaned review frame](../data/starfield.clean.jsonl.gz), [annotation returns](../studies/), and [reconciled decisions](../results/) directly from this checkout. Run all commands on this page from `analysis/`.

## Check the saved results

```sh
python3 -B src/verify_study.py --checksums
```

Python 3.12 and its standard library are sufficient. The verifier checks all 208 archived output files against [SHA256SUMS](SHA256SUMS), rebuilds the human allocation, and checks IDs against the cleaned corpus. It recalculates confusion counts from individual predictions, including every candidate on each evaluation period. Use `--human-only` without `--checksums` for a quick check of the human evaluation. Neither path makes network calls.

## Which records belong to this experiment?

| Directory | Contents |
| --- | --- |
| [00_patches](outputs/00_patches/) | Release dates, major patch flags, labels and links to public Steam announcements. |
| [07_methods](outputs/07_methods/) | Paired confidence instructions and out-of-fold human-training scores for the reference comparisons. |
| [08_stratified](outputs/08_stratified/) | [Study design](outputs/08_stratified/design.md), human labels, split membership, model scores, paired comparisons, [short posts](outputs/08_stratified/short/), [queue analysis](outputs/08_stratified/deployment/) and topic assignments. |
| [09_search](outputs/09_search/) | First five rounds of the prompt search. The immutable batch configuration points to this copy of the winning prompt. |
| [10_corpus](outputs/10_corpus/) | The 118,563 machine decisions, request configuration, input and prompt hashes, counts and estimated cost. |
| [11_extension](outputs/11_extension/) | Complete ten-round search with all accepted and rejected candidates, stopping rule, validation selection and test results. The first five rounds reuse the saved predictions. |

Join `review_id` in the human and machine CSV files to `id` in the compressed JSON Lines frame. The two ID lists are disjoint. Their union is the set of 118,863 eligible reviews. The machine output gives the predicted binary label and self-reported confidence in that label. A score of 20 is the maximum on a 0–20 scale. The main analysis retains all scores.

### Human evaluation

[human_data.py](src/human_data.py) reads the three source groups as annotation records. Hashes of the seed and review IDs allocate examples within source group and reconciled label. Folds A, B and C contain 100 reviews each. The class counts are 31, 31 and 30. Review length enters a [separate balance check](outputs/08_stratified/stratification_check.csv). The [reference file](outputs/08_stratified/reference.csv) records the three ratings, final decision, split, length and recommendation for each ID.

The editor proposed two revisions per round using development errors and contrasting examples. The best revision replaced the incumbent only when useful-class F1 increased strictly. We evaluated retained prompts on validation and selected the earliest maximum. The first five-round run was evaluated before the search was extended, so this is a retrospective comparison. Both searches selected [r5a](outputs/11_extension/r5a/prompt.txt). The extension stopped after two rounds without improvement. It reused the same 100 test predictions.

[metrics.csv](outputs/08_stratified/metrics.csv) reports results on fold C. The human training regime fits A and B. The weak training regime uses 117,603 automated labels after removing 960 reviews whose normalized text matched a human-coded review. [primary_human.csv](outputs/08_stratified/deployment/primary_human.csv) tests a third fit, the validation winner trained on the 74,932 early training reviews of seed 0. These fits answer different questions.

### Time splits and review queues

For each of three seeds, pre-2025 posts are assigned by normalized text group to training, validation or test in roughly 70/15/15 proportions. The later period starts January 1, 2025. The final period starts June 12, 2026. The 19 configurations use the same held-out IDs within a seed. [Period performance](outputs/08_stratified/period_summary.csv) measures agreement with the machine labels. Only the human evaluation measures agreement with the team.

`surface` and `lemma` use TF–IDF on observed and lemmatized tokens. `glove` averages fixed word vectors. `prefix` uses one BGE input. `chunks` and `sentences` pool vectors across longer texts in the human experiment. `average` combines the surface and prefix logistic scores. The `plus` suffix adds standardized log word and character counts to each feature representation. `svm` denotes a linear SVM with a zero cutoff. Logistic regression uses .50.

- [Length comparisons](outputs/08_stratified/length_deltas.csv) hold the training and test IDs fixed. [Repeated assignments](outputs/08_stratified/stability_summary.csv) assess sensitivity to the particular 300-review split.
- For [short-review policies](outputs/08_stratified/short/corpus_policy_means.csv), compare the rows with group `long` across policies. The same posts longer than two words are evaluated in each. The all-post comparison also changes which short texts get screened.
- [Training at maximum confidence](outputs/08_stratified/deployment/confidence_training.csv) compares a frozen BGE classifier trained on all eligible cases, maximum-confidence cases and five samples matched on class counts.
- [Human reading budgets](outputs/08_stratified/queues.csv) and [automated-label quotas](outputs/08_stratified/deployment/budgets.csv) distinguish opening reviews from reading words. [Operating points](outputs/08_stratified/deployment/operating.csv) use cutoffs chosen on validation.
- [Topic selection](outputs/08_stratified/topic_search.csv) compares five NMF sizes by normalized pointwise mutual information. We fit on the earlier of the two post-2024 queues and project the last one onto that basis. [Term lists](outputs/08_stratified/topics.csv), [names](outputs/08_stratified/topic_names.csv), [assignment cutoffs](outputs/08_stratified/topic_thresholds.csv) and [refit stability](outputs/08_stratified/topic_stability.csv) support inspection of the 3,737 flags. A cluster can contain several distinct problems.

## Rebuild from the saved labels

Use a working copy because these commands replace derived tables. Run the checksum check first. For the numerical analysis, install [requirements.txt](requirements.txt) in a Python 3.12 virtual environment. The following steps use saved scores and require no model weights.

```sh
python -m pip install -r requirements.txt
python src/stratified_evaluate.py
python src/prompt_uncertainty.py
python src/annotation_sensitivity.py
python src/period_models.py summary --features .
python src/deployment_audit.py human
python src/deployment_audit.py period
python src/triage_topics.py
python src/deployment_audit.py topics
python src/retained_figure.py
python src/reading_figure.py
python src/release_figure.py
```

Plots are written locally to the ignored `figures/` directory. No rendered document is needed.

### Refit the classifiers

Use a separate Python 3.10 environment with [requirements-embeddings.txt](requirements-embeddings.txt) for the two encoding steps. Set `BGE` to a local [BGE snapshot](https://huggingface.co/BAAI/bge-base-en-v1.5/tree/a5beb1e3e68b9ab74eb54cfd186867f64f240e1a) with the tokenizer, configuration and safetensors weights. Set `GLOVE` to a local [GloVe snapshot](https://huggingface.co/NeuML/glove-2024-wikigiga/tree/7515d5ef89989fe848150bf0ed31aa681c06fb0f) with vocab.json and model.safetensors. Set `WORK` to a fresh directory outside the source tree with several GB free. Keep the same paths in both environments.

```sh
python -m pip install -r requirements-embeddings.txt
mkdir -p "$WORK"
python src/encode_human.py --model-dir "$BGE" --out "$WORK/human.npz"
python src/encode_corpus.py --model-dir "$BGE" --out "$WORK/corpus.npz" --device cpu
```

The archived corpus encoding used Apple Metal with half precision and single-precision normalization. Choose `--device mps` to use that path on supported Macs. Hardware differences may affect borderline predictions. Switch back to the numerical analysis environment for the remaining commands.

```sh
python src/human_cv.py --embeddings "$WORK/human.npz" --repeats 20
python src/stratified_models.py cache --features "$WORK" --glove "$GLOVE"
python src/stratified_models.py human --features "$WORK" --glove "$GLOVE"
python src/length_stability.py --features "$WORK"
python src/length_stability.py --features "$WORK" --balance-length
python src/short_reviews.py human --features "$WORK"
python src/stratified_models.py weak --features "$WORK" --glove "$GLOVE"
python src/period_models.py cache --features "$WORK"
for seed in 0 1 2
do
    python src/period_models.py fit --features "$WORK" --seed "$seed"
done
python src/period_models.py summary --features "$WORK"
python src/primary_human.py --features "$WORK"
python src/deployment_audit.py joint --features "$WORK"
python src/short_reviews.py corpus --features "$WORK"
python src/confidence_training.py --features "$WORK"
```

Repeat the saved-score analysis above, then run `python -B src/verify_study.py` for consistency checks. Use `--checksums` only when comparing to the exact archived files.

## Provenance

The team’s training project, `steam-review-model-training` at revision `a80e01fd5a8cb84b9586d62fa940ff9aaaa429dc`, supplied the lexical settings, GloVe tokenization, patch dates, playtime bins, domain stop words and topic evaluation procedure. The study-specific implementations are in [training.py](src/training.py), [topic_model.py](src/topic_model.py) and [triage_topics.py](src/triage_topics.py). We retained the settings needed for this analysis and replaced the original data loaders and split logic with the reconciled reference and the current label export. The [annotation snapshot](https://github.com/destuar/steam-review-annotation/tree/fd18d66cc74d6817b61e1f96c78e784e928212ef) supplies the source decisions and shared inference utilities.

[prompt_rerun.py](src/prompt_rerun.py), [retained_search.py](src/retained_search.py), [continue_search.py](src/continue_search.py), [production_batch.py](src/production_batch.py) and [retry_overload.py](src/retry_overload.py) record the original collection procedure. Live execution can submit review text to an external provider and incur charges. The offline commands above use the saved predictions. Private request journals, authentication material and model weights are excluded.
