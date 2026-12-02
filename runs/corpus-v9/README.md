# Label the remaining Starfield reviews with V9

The coordinator runs one copy of this worker for the 118,663 cleaned reviews outside the two 100-review human reference sets. Use the archived V9 instructions, GPT-6.2 Sol and the same request settings for every review. A Batch input line contains a single independent Responses request. The Steam review ID is the outer batch key. The classifier receives the text alone. [Selection record](../validation/RESULTS.md) · [Frozen configuration](../validation/validation-sol-6.2-v9/config.json) · [OpenAI Batch guide](https://developers.openai.com/api/docs/guides/batch)

## See progress

In the coordinator checkout on macOS, double-click **progress.command** or run the following from the repository root.

```sh
python3 runs/corpus-v9/corpus.py status
python3 runs/corpus-v9/corpus.py watch
```

**Labels saved** counts validated binary responses committed to SQLite. **Assigned** counts reviews reserved by an unfinished local or remote batch. **Provider complete** and **failed** show counts returned by OpenAI in the most recent poll of active batches. The provider releases individual outputs when a batch finishes or expires. The worker saves each available output and error file to disk before applying the labels in a transaction. The pilot contains 25 reviews. Later batches contain up to 500, with up to eight active. Progress refreshes locally every five seconds, while provider polls normally occur every 45 seconds. The heartbeat is UTC. Closing the progress display leaves the worker running.

## Start or resume

Use the same coordinator checkout and the same OpenAI project. For the online worker, use Python 3.9+ on macOS or Linux with the version of the OpenAI SDK listed in requirements.txt. The desktop launchers supplied for this study use /usr/local/bin/python3 on the coordinator Mac. The status, preparation and CSV export commands require only Python’s standard library.

```sh
python3 -m pip install -r runs/corpus-v9/requirements.txt
python3 runs/corpus-v9/corpus.py prepare
python3 runs/corpus-v9/credential.py
python3 runs/corpus-v9/corpus.py run
```

The private credential prompt is for first setup or replacement on macOS. It saves the new key in the login Keychain under **Steam Review Annotation - V9 Corpus**. Future runs reuse it. A coordinator using a private environment can instead supply `OPENAI_CORPUS_API_KEY`. Keep the key out of code, Git and shell history. The production worker uses a separate credential from the development runner.

On Diego’s Mac the worker can run in a detached tmux session. From the repository root, this starts or resumes the worker. If the named session already exists, inspect progress. A file lock also prevents two local workers from writing in this checkout. The worker log is `.local/corpus-v9/worker.log`.

```sh
tmux -L steam-v9 new-session -d -s corpus -c "$PWD" 'exec ./runs/corpus-v9/worker.command'
```

After a reboot, restart from this checkout with the same command. The coordinator’s SQLite database is the authority for ongoing work. Starting a second checkout against the same corpus would create a separate paid run. For backup, stop the worker and copy the entire `.local/corpus-v9/` directory, including SQLite sidecar files and raw downloads. Already acknowledged jobs continue at the provider during local outages.

## Cost and recovery

The coordinator authorized **$340** for this run and its Batch validation check. At the published short-context Batch rates, the original validation usage suggests roughly **$123** for the corpus. The estimate assumes one attempt per review. The worker accounts for this project’s submitted jobs, including retries. Separate API usage and taxes fall outside this journal. [Token prices](https://developers.openai.com/api/docs/pricing)

Before each batch the worker reserves its upper cost in nanodollars. It bounds input by the UTF-8 request-body byte count plus 2,048 tokens of framing allowance, prices all of those tokens at the highest listed short-context Batch input/cache-write rate ($2.50 per million), and reserves the configured 1,024 output tokens at $5 per million. On settlement, it uses actual reported token counts. The displayed ordinary estimate uses $1 per million input tokens. Missing usage retains the per-request reservation unless the provider establishes that the request never ran. The worker pauses new submissions if the next review does not fit within the remaining budget. Reservations for in-flight jobs and the separate validation check count against the same ceiling.

- **Dropped Wi-Fi or provider throttling.** The worker backs off and retries reads. It persists the uploaded file ID before submission and records a unique intent before the billable create call. If the acknowledgement is lost, it looks for the accepted batch by its metadata. It does not blindly repeat an uncertain POST. If reconciliation stays pending, inspect the Batch dashboard using the input file ID and the journal tag. Retain the database while investigating.
- **Expired or partial batch.** Save completed outputs first. Retry eligible unprocessed or transient-error IDs up to three review attempts. A capacity rejection backs off and reduces concurrency or batch size. Invalid binary outputs and exhausted retries remain explicit errors for review.
- **Stop or lost power.** The worker commits each file ID, provider batch ID and set of outcomes at a durable boundary. Restarting reattaches to acknowledged batches. An incomplete file download is retried. Provider output files have a retention period, so resume collection promptly after a long offline period.
- **Inspection and export.** Run `python3 runs/corpus-v9/corpus.py export` at any point. The CSV at `.local/corpus-v9/labels.csv` has one row per target review, including its state, label, source, prompt version, response ID and error. The worker writes this export automatically at completion. Keep the original 200 human-coded reviews as separate reference data. Raw per-batch records are under `.local/corpus-v9/raw/`. A numeric zero is a real model label. An unresolved review has a blank label.

## Compare Batch with the validation run

`python3 runs/corpus-v9/validation_batch.py` replays V9 on the same 100 validation texts through Batch. It holds new corpus submissions during collection, downloads any already accepted corpus results, and reserves its own costs inside the shared ceiling. The scorer joins both sets of predictions to the original human majority codes only after all Batch predictions are saved. It reports label flips, corrected and newly introduced errors, both confusion matrices, precision, recall and F1. Ordinary run-to-run variation can also change a prediction. [Paired validation results](validation-batch/RESULTS.md) · [Machine-readable metrics](validation-batch/metrics.json)
