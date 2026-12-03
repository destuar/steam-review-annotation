# Independent validation on 100 Starfield reviews

The validation unit is one previously uncoded English-tagged Steam review. Diego, Chen and Ninja submitted 100 ratings each under the original M1 codebook. Diego confirmed he personally coded all 100, including the final 88. The development set remains the original 100. The primary validation comparison is useful-class F1 for v6 versus v1. The validation analysis reports all 15 archived versions, including the original six, with useful precision, recall, confusion counts and coverage. Full recall was the v6 development target. [Development history](../PROMPT-HISTORY.md)

All 15 versions have now been scored against the frozen majority gold. The results and figure can be reproduced offline from this checkout. [Validation report and figure](RESULTS.md) · [Plot-ready CSV](scores.csv) · [Majority gold](gold.csv)

## Reopen your assignment

From your repository clone, run the following commands. Chen and Ninja replace `diego` with their own name.

```sh
git pull --ff-only origin main
python3 run.py --rater diego
```

Stop any older annotation server first. The same named command now selects validation by default. Open the printed localhost URL. Diego uses port 8101, Chen 8102 and Ninja 8103. Each assignment presents the same 100 reviews in the rater’s own order. Read M1, save each rating and download progress when pausing. The same command resumes your saved ratings. When finished, click **Finalize assignment**. Once everyone has finalized independently, use the Git commands on your completion screen to push your own return. The study ID for this round is `0a9b17e7-b5f2-46c0-9b39-98190756e622`. The original development returns have their own study ID. [Shared save and recovery instructions](../../M1-WORKFLOW.md#save-pause-and-resume)

## Sample and blinding

On December 1, 2026 (Pacific), we drew 100 from the Starfield frame of 118,863 cleaned reviews. We excluded development IDs, known authors and matching normalized wording. Normalization uses Unicode NFKC, lowercase, and removal of punctuation and spacing. From remaining eligible records we kept the first eligible ID in lexical order per known author and normalized text. This left 106,577 candidates. We reused the proportional playtime design with seed `IST332-2026-validation-01`. The draw selected 4, 14, 12, 70 and 0 reviews in the five original playtime bands. These performance estimates describe the resulting deduplicated frame. Steam supplies the English tag. Paraphrases and prior exposure during the provider’s model training cannot be ruled out. [Frozen human study](../../studies/0a9b17e7-b5f2-46c0-9b39-98190756e622/main/protocol.json) · [Corpus and band definitions](../../METHODS.md)

The local sampler used IDs, author groups, text normalization and playtime bands. No validation review text entered the study’s development API requests or prompt revisions. Raters receive only review text and M1. Preserve all three original votes, flags and notes. Two or three useful votes give majority code 1. A tied vote is impossible with three completed binary returns.

The first six candidate prompts and settings are pinned to commit `40a7e215563e43cf5e6e71c5dadb531a3b8ad309`. Score the complete family together once the human gold and all 15 prediction files are locked. Allow each frozen version one independent request per review, subject to the recorded retry policy. Each request contains the frozen prompt and one review text. Keep validation results closed until all 15 finish. Any prompt revised after inspecting this validation set needs a fresh holdout for an independent performance claim.

Reproduce the sampling frame, selected reviews and allocation locally using Node.js 18+.

```sh
node scripts/verify-study.cjs studies/0a9b17e7-b5f2-46c0-9b39-98190756e622/main/protocol.json
```

## Extension to all 15 prompts

Before creating the validation gold file or running inference, the team requested scoring every archived development prompt. The v6-minus-v1 contrast and original v1–v6 family remain as registered. V7–v15 are a secondary extension frozen at development commit `5564881b994b1bf5f40a9d81c2304edcc522ef4d`. V15 was selected on development F1 before these validation scores were available. Report the secondary v15-minus-v1 change with a paired interval. Treat the highest observed point across the 15 as descriptive. Use identical validation texts, gold, classifier settings and scoring rules for each version. Up to five versions collect predictions concurrently with independent journals and the original within-version input order.

## Reproduce the experiment

1. Pull the three finalized Git returns with `git pull --ff-only origin main`. The scorer reconstructs the majority from these original submissions. The coordinator dashboard at `python3 run.py --validation` also supports importing the returns and viewing pre-reconciliation agreement.
2. The following sequence documents the original collection. For an offline replay from the completed checkout, skip to step 4 and run the two Python commands. The first command reconstructs the majority from three complete, committed validation returns. Commit that reference before making a model request.

```sh
python3 runs/validation/workflow.py gold
git add runs/validation/gold.csv
git commit -m "Freeze validation majority gold from three independent returns"
```

3. Run the 15 frozen versions as a single batch. This step sends up to 1,500 initial requests and reuses the saved study credential on macOS or prompts privately for the API key once. The request runner records timestamps, provider responses, hashes, usage and retry outcomes separately for each version. Rerunning after an interruption reuses confirmed responses. An unconfirmed in-flight call requires inspecting the local journal before retrying.

```sh
python3 runs/validation/workflow.py predict
git add runs/validation/inputs.jsonl runs/validation/validation-sol-6.2-v*/
git commit -m "Lock all 15 blinded validation prediction files and response audits"
```

4. Score offline and make the chart. The scorer checks the prediction locks and request hashes against the frozen family. The chart command writes a PNG and a scalable SVG. Only the chart command requires Matplotlib (`python3 -m pip install matplotlib` in your environment).

```sh
python3 runs/validation/workflow.py score
python3 runs/validation/plot.py
git add runs/validation/scores.csv runs/validation/metrics.json runs/validation/validation-sol-6.2-v*/metrics.json runs/validation/useful-f1.png runs/validation/useful-f1.svg
git commit -m "Report 15-version validation scores and useful-class F1"
git pull --rebase origin main
git push origin main
```

The chart puts v1–v15 on the horizontal axis and useful F1 on the vertical axis, with separate lines for development and validation. F1 is `2TP / (2TP + FP + FN)`. Show a validation point only for a version with 100 valid predictions and a defined F1. Report coverage, invalid IDs and metrics on valid responses for every version. Validation intervals use 2,000 paired, within-playtime-band percentile bootstrap resamples (seed 33206). All 15 versions use the same review draws. Each version directory contains its prompt, configuration, API attempt log, predictions and metrics. `scores.csv` includes both plotted series, validation confusion counts, precision, recall, accuracy and macro-F1. The aggregate metrics JSON includes the primary v6-minus-v1 and secondary v15-minus-v1 paired differences and their 95% intervals. Intervals require at least 95% defined replicates. They describe sampling uncertainty conditional on the frozen prompts, raters, observed API run and sampled strata.
