# Production labeling · Experiment 4 V8

The team selected the earliest maximum validation useful F1. V8 tied V9 and V11 at 0.889 in Experiment 4. The production journal uses the selected prompt, M2 codebook and the original strict label-plus-confidence schema. [Selection](../experiment-4/README.md) · [Prompt](../experiment-4/versions/v08/prompt.txt) · [Batch request settings](config.json)

## Completed run

All 118,663 review IDs have one valid label and confidence score. V8 classified 48,477 as useful (40.9%) and 70,186 as not useful (59.1%). All 266 corpus batches completed and every review succeeded on its first attempt. Estimated costs were USD 121.26 for the corpus and USD 121.36 including paired validation. The model assigned 20/20 confidence on 96,136 reviews (81.0%). These counts describe model predictions.

The offline audit checked every exported label, confidence and response ID against the raw provider results and the eligible corpus. Reproduce it from the coordinator checkout with `python3 runs/corpus-m2-v8/verify.py`. [Final CSV](../../results/corpus-m2-v8/labels.csv) · [Counts and file fingerprints](../../results/corpus-m2-v8/run-summary.json)

## Coverage and test sample

The frozen cleaned Starfield frame has 118,863 rows. The worker verifies its fingerprint, then excludes the 100 development and 100 validation IDs from the M2 reference. Blinded test sampling uses the remaining 118,663 IDs, independent of any original or new model output. The 100 sampled IDs remain in the production frame. The test sample is fixed by ordering all frame IDs by the SHA-256 of the UTF-8 string `M2-test-100-20261202|` followed by the ID and taking the first 100. [Test IDs](test-ids.csv) · [M2 reference](../../results/m2/README.md)

The [blinded test file](test-reviews.csv) contains only review ID and cleaned text. All 100 have distinct exact-text groups, and none share an exact-text or author group with development or validation. For the human test, hide both the model labels and confidence through reconciliation, then compare the locked human reference with the already archived production predictions. The team can report text overlap and retain the sample IDs as an exclusion list for subsequent training.

## Held-out human test

Diego, Chen and Ninja each coded all 100 reviews under M2. At independent submission they agreed unanimously on 76, including one flagged review. Pairwise agreement and Cohen’s κ were 88% and 0.662 for Diego–Chen, 83% and 0.622 for Diego–Ninja, and 81% and 0.570 for Chen–Ninja. The five later corrections in Diego’s return carry a `previous_label` and a dated amendment so the independent votes can be reconstructed. [Rater submissions](../../studies/19a1328f-9981-5a90-b0e3-32d19e2a7e1a/main/returns/)

The team recorded codes for all 24 split votes and the one flagged unanimous review in the meeting workbook. The other 75 unanimous codes carried forward. Diego later requested five changes to his rating and the final gold code, based on rereading the review text. Those reviews had been presented as V8 false positives with split human votes. The revised reference contains 38 useful and 62 non-useful reviews. [Meeting workbook](../../results/corpus-m2-v8/test/reconciliation.xlsx) · [Current gold labels](../../results/corpus-m2-v8/test/gold.csv) · [Source hashes and amendment](../../results/corpus-m2-v8/test/gold-lock.json)

In the gold CSV, `diego` and `final_code` include the corrections. The five affected rows have `decision_source=diego_text_review`. The `original_majority` field uses the three votes at independent submission. Use the review ID to find the corresponding meeting entry in the workbook.

Each test ID matched one archived production prediction from Experiment 4 V8. Scoring used the archived binary label at every confidence level.

| Revised human code | V8 useful | V8 not useful | Total |
| --- | ---: | ---: | ---: |
| Useful | 38 | 0 | 38 |
| Not useful | 12 | 50 | 62 |

Against the revised reference, useful precision was 38/50 (0.760), recall was 38/38 (1.000), and F1 was 76/88 (0.864). Accuracy was 88/100 (88%). The test reviews were held out of prompt selection. The reported comparison uses five gold amendments made during model-error review. [Per-review comparison](../../results/corpus-m2-v8/test/comparison.csv) · [Full metrics](../../results/corpus-m2-v8/test/metrics.json)

To verify the saved files, run these commands from the repository root. The first uses Python with `openpyxl` to validate the original votes against the meeting workbook and apply Diego’s documented corrections. The second uses the Python standard library to verify the reference and production export, repeat the join, and recompute the scores.

```sh
python3 runs/corpus-m2-v8/test_reference.py freeze
python3 runs/corpus-m2-v8/test_reference.py score
```

## Run and monitor

Use the same coordinator checkout. Python 3.12 with the OpenAI SDK in `../corpus-v9/requirements.txt` runs the online commands. The status, watch and export commands use the Python standard library. The worker reads the existing corpus Keychain item or OPENAI_CORPUS_API_KEY.

```sh
python3 runs/corpus-m2-v8/run_batch.py prepare
python3 runs/corpus-m2-v8/run_batch.py check
python3 runs/corpus-m2-v8/run_batch.py run
```

The validation check issues 100 independent requests on the original validation reviews, verifies both response fields, and archives the comparison with synchronous V8. Review its output before corpus admission. The corpus starts with a 25-review pilot. Later jobs contain up to 500 independent Responses requests per file with up to eight active batches, subject to provider queue capacity and budget. Each request sends only one review's text and the frozen configuration.

```sh
python3 runs/corpus-m2-v8/run_batch.py status
python3 runs/corpus-m2-v8/run_batch.py watch
```

On the coordinator Mac, double-click `progress.command` for live counts. Closing its Terminal window leaves the worker running. The detached worker uses `worker.command`, journals under `.local/corpus-m2-v8/` and writes `worker.log` there. To start or resume it in a tmux server from the repository root:

```sh
tmux -L steam-m2-v8 new-session -d -s corpus -c "$PWD" 'exec ./runs/corpus-m2-v8/worker.command'
```

One local worker owns the file lock. On restart it reattaches to accepted provider jobs and resolves uncertain submissions by provider metadata. Completed outputs and errors are downloaded before the corresponding labels are committed to SQLite. The progress screen distinguishes provider completions from validated labels saved to disk. The loader checks response shape, model, batch IDs, confidence and review coverage. Retryable per-review failures have up to three attempts. The underlying 24-hour provider window applies per batch.

## Cost and export

The dedicated ceiling is USD 150 including the validation check, retries and reservations for in-flight work. The last V8 synchronous samples implied roughly USD 117 at Batch prices. Known token usage is priced at standard short-context Batch rates per million tokens: USD 1 ordinary input, 0.05 cached input, 1.25 short cache writes, 2.50 long cache writes and 5 output. Before submission the worker reserves a conservative byte-based input bound and the full output allowance. Missing or inconsistent usage retains a conservative charge. Journal estimates exclude account-level adjustments and taxes. [OpenAI pricing](https://developers.openai.com/api/docs/pricing)

The final CSV is `results/corpus-m2-v8/labels.csv`. It contains review ID, binary label, integer 0–20 confidence in that label, provenance, response ID, status and any error. A partial export can be created at any time with `python3 runs/corpus-m2-v8/run_batch.py export`. It writes `.local/corpus-m2-v8/labels.csv`. Raw provider results and full batch metadata are retained under the same local directory.
