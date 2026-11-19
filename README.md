# Steam review annotation

Three researchers independently label the same **100 Starfield reviews** for usefulness to a game developer. After all three finish, the team measures agreement and adjudicates disagreements. The resulting 100 human labels are the held-out reference for a binary LLM evaluation.

The initial sample and codebook are already frozen in this repository. The initial release contains zero ratings. All three slots use the same review IDs in different orders. The default sample is proportional by playtime at posting, uses the seed `IST332-2026`, and has no separate pilot.

## Start annotating

You need Git, Python 3.9 or newer, a current desktop Chrome or Edge browser, and collaborator write access to this private repository. The app uses the Python standard library. Every researcher uses an individual clone and their own GitHub account.

```sh
git clone https://github.com/destuar/steam-review-annotation.git
cd steam-review-annotation
python3 run.py --rater diego
```

On Windows, use `py -3` in place of `python3`. Choose your own name from the table. The coordinator also uses their named assignment when coding.

| Researcher | Launch command | Browser address | Final return |
| --- | --- | --- | --- |
| Diego | `python3 run.py --rater diego` | http://127.0.0.1:8001 | `rater-1.json` |
| Chen | `python3 run.py --rater chen` | http://127.0.0.1:8002 | `rater-2.json` |
| Ninja | `python3 run.py --rater ninja` | http://127.0.0.1:8003 | `rater-3.json` |

1. Open your browser address. Expand **Read the frozen codebook** before you begin. **Useful (1)** means the review contains at least one concrete observation about a feature, problem, or experience a developer could investigate or preserve. **Not useful (0)** covers reactions without such an observation. Praise and criticism can both qualify.
2. Choose a label and click **Save rating** for each review. You can flag ambiguous cases and add a note. Work independently until everyone finalizes. You can stop the server with Ctrl+C and resume using the same command, browser profile and URL. **Download progress** provides a portable backup of saved ratings.
3. After all 100 are saved, click **Finalize assignment**. This writes a single file inside your clone at `studies/<study-id>/main/returns/rater-N.json`. The completion screen gives the exact Git commands for your slot.
4. Have everyone finalize locally before anyone pushes or inspects another person's ratings. Then run the commands shown on the completion screen. Each person commits only their own file. The team uses the `main` branch for returns.

Diego can push completed ratings for the included study with these commands.

```sh
git add studies/d0e61dd4-84b7-4931-85c4-86438fc86587/main/returns/rater-1.json
git commit -m "Finalize Diego ratings"
git pull --rebase origin main
git push origin main
```

If a teammate pushes between your pull and push, repeat the last two commands. A conflict on the same rater file means two people may have used the same slot. Preserve both local submissions and resolve that with the coordinator before continuing. Research data in a private Git repository is visible to collaborators. Independent coding relies on the team following the return procedure.

## Coordinator

**Use the included sample.** Review the frozen codebook and the labeling unit with the team before anyone starts. Everyone pulls the same commit. Keep a record of the assignment commit using `git rev-parse HEAD`. To open the coordinator dashboard, run:

```sh
python3 run.py
```

Open http://127.0.0.1:8000. A new browser workspace loads the active protocol from this clone. The rater command opens the independent coding screen.

**Change the sample, roster or codebook before coding.** In **Research exports**, choose **Start a new study**. Set the sample sizes, corpus, seed, design and names under **Study setup**, then save the codebook. **Draw and freeze sample** creates a new study ID. In **Rater assignments**, select **Write frozen round to checkout**, then commit and push the files named on screen. Teammates pull and restart their rater servers to enter the new round. If you want calibration, configure an additional pilot and use those separate reviews to refine the rubric. Keep the main 100 for evaluation.

**Build the gold set.**

1. After all three final files have been pushed, run `git pull --ff-only origin main` in your coordinator clone.
2. In **Rater assignments**, click **Import ratings from checkout**. The app verifies the study, version, slot and complete set of review IDs. The agreement view opens when it has all three final returns.
3. In **Agreement**, record the pre-adjudication results. Review every disagreement and every flagged review, including flagged unanimous cases. Save the team's decision, rationale and recorder. The original independent labels are retained.
4. In **Research exports**, select **Export research ZIP** and save the downloaded file as `results/gold/research.zip` in the clone. Create those folders if needed. The ZIP includes original judgments, decision history, consensus labels, agreement, sampling details, methods and a recoverable study backup. You can also download the study JSON separately.
5. Commit the completed research ZIP once your team has locked its model prompt and predictions. Use `git add results/gold/research.zip`, commit, pull with rebase, and push. Coordinator work between imports and exports lives in that browser profile. Export a backup after each adjudication session.

## Evaluate an LLM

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
- `studies/active.json` points to the released round. Each immutable protocol includes the frozen sample, codebook and assignment identifiers. Each final return has a separate path.
- `run.py` serves the local workspace and writes protocol and final return files. `web/` contains the sampling, annotation and agreement implementation.
- Run `python3 -m unittest discover -s tests` for Python checks and `node scripts/test-core.cjs` for statistical and sampler checks. Optional Node.js 18+ verification can replay the draw and agreement from the research bundle’s `study-backup.json` using `node scripts/verify-study.cjs path/to/study-backup.json`.
- Software and corpus preparation were AI-assisted. Human researchers supply the reference labels. Agreement measures consistency among these raters. If claiming utility for working game developers, collect independent developer judgments as additional validity evidence.
