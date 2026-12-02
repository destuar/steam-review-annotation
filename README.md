# Steam review annotation

Diego, Chen and Ninja coded two separate sets of 100 Starfield reviews to evaluate which feedback is useful to game developers. The team developed 15 prompts on the first set and used useful-class F1 on the second to select **V9 for corpus labeling**. V9 achieved 0.852 validation F1, with 23 true positives, seven false positives and one false negative. V15 ended prompt development at 0.966 development F1 and scored 0.767 on validation. [Selection record and chart](runs/validation/RESULTS.md) · [All 15 scores](runs/validation/scores.csv) · [Validation gold](runs/validation/gold.csv)

## Completed Starfield corpus labels

On December 2, 2026, V9 labeled all 118,663 remaining reviews in 247 batches. It classified 46,581 (39.3%) as useful and 72,082 (60.7%) as not useful. All rows have a valid binary label. Estimated API cost was $122.51 including the 100-review Batch validation check. [Completed labels CSV](results/corpus-v9/labels.csv) · [Batch validation](runs/corpus-v9/validation-batch/RESULTS.md) · [Run and export instructions](runs/corpus-v9/README.md)

Run `git pull --ff-only origin main` to get the completed CSV. Join `review_id` in the CSV to `id` in `data/starfield.clean.jsonl.gz`. A label of `1` means useful and `0` means not useful. Keep the 200 human-coded reviews separate for evaluation. [Development gold](results/gold/final-codes.csv) · [Validation gold](runs/validation/gold.csv)

## Open the validation assignment

```sh
git pull --ff-only origin main
python3 run.py --rater diego
```

Stop any older server with Ctrl+C before pulling. Chen runs `python3 run.py --rater chen` and Ninja runs `python3 run.py --rater ninja`. Open the printed address (Diego 8101, Chen 8102, Ninja 8103), label the 100 reviews independently, and follow the completion screen to push your validation return when all three raters have finalized. The validation round has separate assignments and saved progress. [Validation instructions, sampling and F1 analysis](runs/validation/README.md)

## Final codes for the development study

After comparing the three independent submissions, Diego selected majority vote for reconciliation. A review received code `1` (useful) if at least two raters voted useful and code `0` (not useful) otherwise. This produced **28 useful** and **72 not useful** reviews. All 31 split votes and the one flagged unanimous vote have a recorded decision.

The [final codes CSV](results/gold/final-codes.csv) gives each review ID, the original Diego, Chen and Ninja votes, and the `final_code` used for evaluation. The [research ZIP](results/gold/research.zip) includes the review texts, decision reasons and agreement before reconciliation. Use that ZIP as the scorer’s `--gold` input.

## Original development assignment

You need Git, Python 3.9 or newer, a current desktop Chrome or Edge browser, and collaborator write access to this private repository. The app uses the Python standard library. Every researcher uses an individual clone and their own GitHub account.

```sh
git clone https://github.com/destuar/steam-review-annotation.git
cd steam-review-annotation
python3 run.py --development --rater diego
```

On Windows, use `py -3` in place of `python3`. Choose your own name from the table. The coordinator also uses their named assignment when coding.

| Researcher | Launch command | Browser address | Final return |
| --- | --- | --- | --- |
| Diego | `python3 run.py --development --rater diego` | http://127.0.0.1:8001 | `rater-1.json` |
| Chen | `python3 run.py --development --rater chen` | http://127.0.0.1:8002 | `rater-2.json` |
| Ninja | `python3 run.py --development --rater ninja` | http://127.0.0.1:8003 | `rater-3.json` |

Open the address for your name and read **Codebook**. Choose **Useful (1)** when the review contains a concrete observation about a feature, problem, or experience a developer could investigate or preserve. Choose **Not useful (0)** for reactions without such an observation. Praise and criticism can both qualify.

## Save, pause, and resume

1. **Save each review.** Choose a label, add any flag or coding note, and click **Save rating**. Wait for **Rating saved**. The local server has then written the label, note, flag and your place to disk. Edits marked **Unsaved edits** still need a click on **Save rating**. If you see an error, keep the tab open, restart the server if needed, and verify the review before moving on.
2. **Pause and back up.** Click **Download progress** at the end of each session. Keep the JSON somewhere private that survives loss of the computer, such as your individual backed-up drive. Then close the tab and stop the server with Ctrl+C.
3. **Resume.** In the **same clone**, rerun your named command from the table and open the printed address. Check the labeled count. Saved work lives in `.local/progress.sqlite3`, so a browser change, server restart or normal `git pull` preserves it. Git ignores this file. Deleting the clone also deletes its local copy.
4. **Recover on another computer or in a fresh clone.** Open the same round as the same rater, click **Restore progress**, and select your downloaded JSON. Check the labeled count before continuing. A backup contains the ratings saved through its download time. The app rejects conflicting ratings and preserves the existing work. Keep draft backups private while coding.

**Already started on the older browser-only version?** Before updating, download progress in the browser profile and address you used to code. Close the old tab, stop the server, pull the update, then restart with the same command and open that address in the original profile. The app copies old work from that profile if the clone has no checkpoint for that assignment. Check the count and use **Restore progress** if needed. Coordinators can do the same with **Research exports → Download study backup**.

## Finalize and send to GitHub

After all 100 are saved and you have checked your ratings, click **Finalize assignment**. This locks your return and writes `studies/<study-id>/main/returns/rater-N.json` in your clone. Tell the team you are finished. Once **all three** have finalized locally, each person runs the commands on their own completion screen. This keeps ratings independent. **GitHub receives your ratings only after a successful push.**

The completion screen uses the correct folder for the current assignment. The following manual example applies only to the original development study.

```sh
git add studies/d0e61dd4-84b7-4931-85c4-86438fc86587/main/returns/rater-1.json
git commit -m "Finalize Diego ratings"
git pull --rebase origin main
git push origin main
```

After pushing, open the study’s [returns folder on GitHub](https://github.com/destuar/steam-review-annotation/tree/main/studies/d0e61dd4-84b7-4931-85c4-86438fc86587/main/returns) and verify your own filename appears on `main`. If a teammate pushes between your pull and push, repeat the last two commands. A conflict on the same rater file means two people may have used the same slot. Preserve both local submissions and resolve that with the coordinator before continuing. Research data in a private Git repository is visible to collaborators. Independent coding relies on the team following the return procedure.

## Development study coordinator

**Use the included sample.** Review the frozen codebook and the labeling unit with the team before anyone starts. Everyone pulls the same commit. Keep a record of the assignment commit using `git rev-parse HEAD`. To open the coordinator dashboard, run:

```sh
python3 run.py --development
```

Open http://127.0.0.1:8000. The dashboard reopens the saved coordinator workspace for this clone. On first use it loads the active protocol. The rater command opens the independent coding screen.

**Change the sample, roster or codebook before coding.** In **Research exports**, choose **Start a new study**. Set the sample sizes, corpus, seed, design and names under **Study setup**, then save the codebook. **Draw and freeze sample** creates a new study ID. In **Rater assignments**, select **Write frozen round to checkout**, then commit and push the files named on screen. Teammates pull and restart their rater servers to enter the new round. If you want calibration, configure an additional pilot and use those separate reviews to refine the rubric. Keep the main 100 for evaluation.

**Build the gold set.**

1. After all three final files have been pushed, run `git pull --ff-only origin main` in your coordinator clone.
2. In **Rater assignments**, click **Import ratings from checkout**. The app verifies the study, version, slot and complete set of review IDs. The agreement view opens when it has all three final returns.
3. In **Agreement**, record the pre-adjudication results. Review every disagreement and every flagged review, including flagged unanimous cases. Save the team's decision, rationale and recorder. The original independent labels are retained.
4. In **Research exports**, select **Export research ZIP** and save the downloaded file as `results/gold/research.zip` in the clone. Create those folders if needed. The ZIP includes original judgments, decision history, consensus labels, agreement, sampling details, methods and a recoverable study backup. You can also download the study JSON separately.
5. Commit the completed research ZIP once your team has locked its model prompt and predictions. Use `git add results/gold/research.zip`, commit, pull with rebase, and push. Coordinator saves, including imports and adjudication decisions, also go to `.local/progress.sqlite3`. After each session, use **Research exports → Download study backup** and store the JSON privately off the computer. To recover in a new clone, start the coordinator and choose **Research exports → Restore study backup**.

## Evaluate an LLM

The team evaluated multiple versions of GPT-6.2 Sol on the same 100 reviews during iterative prompt optimization. The history links each frozen prompt to its predictions and scores. The CSV includes full-precision metrics and commit identifiers for figures and slides. [Prompt and performance history](runs/PROMPT-HISTORY.md) · [Comparison CSV](runs/prompt-history.csv) · [Round 15 development results](runs/sol-6.2-v15/RESULTS.md)

On macOS, run the selected development version once with `--remember-key` to save the OpenAI project key in the login Keychain. Subsequent development and validation runs use the item named **Steam Review Annotation - OpenAI**. Use the same Python installation when running the study. macOS may request permission to read the item. You can change or remove it in Keychain Access. The runner also accepts an existing `OPENAI_API_KEY` environment variable. Human annotation requires no API key.

Checkpoint 2 documents the constant baseline, prompt optimization on 100 reviews and evaluation against majority vote on 100 held-out reviews. It includes the F1 figure, rater agreement, representative errors and responsibilities before Module 13. [Submission PDF](results/checkpoint-2/checkpoint-two.pdf) · [Editable Word copy](results/checkpoint-2/checkpoint-two.docx) · [Experiment log and offline reproduction](runs/sol-6.2/CHECKPOINT-2.md)

Use the fixed main sample exactly once for the planned evaluation. Choose and record the model version, prompt, output mapping, decoding settings and invalid-output policy before seeing human labels. Develop prompts on different reviews. After a prompt is changed in light of these results, treat performance on these 100 as exploratory.

**Generate model inputs** from the frozen sample. This command creates the output directory and writes only review IDs and texts. The shared codebook defines the classification task.

```sh
python3 evaluate.py inputs --out runs/baseline/inputs.jsonl
```

Run your chosen model against each review text. Use the ID to join the response. The app works with any provider or local model. Save your exact prompt template as `runs/baseline/prompt.txt` and one prediction per input as `runs/baseline/predictions.csv`. Use the header `id,prediction`, a real input ID, and `1` for useful or `0` for non-useful. Record retries and invalid responses. The scorer requires complete coverage and rejects missing, duplicate, extra or invalid predictions. Commit the locked prompt, predictions and settings before analyzing errors.

**Score after adjudication.** Substitute your actual model version, date and settings in this command.

```sh
python3 evaluate.py score --gold results/gold/research.zip --predictions runs/baseline/predictions.csv --model "provider/model-version" --prompt runs/baseline/prompt.txt --settings "YYYY-MM-DD; temperature=0; exact decoding and retry policy" --out runs/baseline/score.json
```

The scorer verifies the frozen sample and three original submissions, reconstructs the human consensus, and refuses unresolved gold labels. The report records the confusion matrix, accuracy with an approximate 95% Wilson interval, per-class precision, recall and F1, macro-F1, observed majority-class accuracy and file fingerprints. The majority-class figure is a descriptive reference computed from the gold class counts. Report the sample size, class counts and uncertainty alongside the model result. Use a new run directory for each configuration. Both commands preserve existing output files.

## Data and reproducibility

The repository includes 118,863 eligible Starfield reviews in a 31 MiB compressed JSONL frame and three Slay the Spire 2 reviews for rehearsal. Each application runs on loopback. Git handles team synchronization. [Corpus preparation and statistical methods](METHODS.md)

- `data/` holds the cleaned frames and fingerprinted audit. `python3 scripts/clean.py /path/to/original/files` rebuilds them from the three source files.
- `studies/active.json` points to the development round. `studies/validation.json` selects the second round for the default launcher. Each immutable protocol includes the frozen sample, codebook and assignment identifiers. Each final return has a separate path.
- `run.py` serves the local workspace and writes protocol and final return files. `web/` contains the sampling, annotation and agreement implementation.
- Run `python3 -m unittest discover -s tests` for Python checks and `node scripts/test-core.cjs` for statistical and sampler checks. Optional Node.js 18+ verification can replay the draw and agreement from the research bundle’s `study-backup.json` using `node scripts/verify-study.cjs path/to/study-backup.json`.
- Software and corpus preparation were AI-assisted. Human researchers supply the reference labels. Agreement measures consistency among these raters. If claiming utility for working game developers, collect independent developer judgments as additional validity evidence.
