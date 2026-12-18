# Corpus preparation and original sampling

These records document how the 300 reviews were collected and the earlier V8 evaluation. The [current study](analysis/README.md) pools the reconciled decisions and assigns new roles by stratification. Use the [current reference](analysis/outputs/08_stratified/reference.csv) for model evaluation.

## Review frame

The Starfield collection supplied 119,183 review records across 1,193 pages. Eligibility required a valid review ID, Steam’s English language tag and nonempty text. Cleaning excluded 320 empty texts, leaving 118,863 distinct review IDs. The three Slay the Spire 2 records supplied with the project served as practice examples in the annotation app. All reported findings concern Starfield. [Cleaning report](data/cleaning-report.json) · [Cleaning script](scripts/clean.py)

Cleaning preserved wording, emoji, negation and capitalization. It removed common Steam markup and replaced links, email addresses and Steam account IDs. The frame retains 739 symbol-only texts and 8,969 repeated-text rows beyond the first exact match. Distinct review IDs can therefore contain the same wording. The language designation comes from Steam. [Cleaned review frame](data/starfield.clean.jsonl.gz)

## Human samples

| Sample | Eligible frame | Draw | Use |
| --- | ---: | ---: | --- |
| Development | 118,863 | 100 | Prompt revision using classification errors |
| Validation | 106,577 | 100 | Prompt selection and paired Batch comparison |
| Test | 118,663 | 100 | Evaluation of the selected prompt’s production labels |

Development and validation used proportional sampling without replacement by playtime at posting. The bands in minutes were 0–120, 121–720, 721–1,440, over 1,440, and missing. The development allocations were 3, 15, 12, 70 and 0. Validation excluded development IDs, known author groups and matching normalized texts, then retained the first eligible ID in lexical order per known author and normalized text. Validation allocations were 4, 14, 12, 70 and 0. Both frozen protocols record the seeds and selected IDs. [Development protocol](studies/d0e61dd4-84b7-4931-85c4-86438fc86587/main/protocol.json) · [Validation protocol](studies/0a9b17e7-b5f2-46c0-9b39-98190756e622/main/protocol.json)

The production frame excluded the 200 development and validation IDs. Sorting the remaining 118,663 IDs by a seeded SHA-256 hash and taking the first 100 fixed the test set independently of model output. Each test review has a distinct exact-text group. No test review shares an exact-text or known author group with development or validation. [Test sampling rule and checks](runs/corpus-m2-v8/README.md#coverage-and-test-sample)

## Measurement and evaluation

Three researchers supplied independent ratings. The primary outcome was F1 for the useful class, defined by the M2 actionability codebook. Human agreement is measured on individual submissions before reconciliation. Final human labels are the reference for model evaluation. [Codebook and adjudication](results/m2/README.md) · [Test set agreement](runs/corpus-m2-v8/README.md#test-set)

Prompt revisions used development errors. Validation scores determined selection and informed an intermediate stopping decision. The optimizer had no access to validation examples or scores. The team had used the same validation sample in earlier work. The test set was held out of prompt selection. The confidence scores are ordinal model self-reports. Findings apply to English-tagged Starfield reviews evaluated under the research team’s codebook. [Prompt study methods and uncertainty](runs/experiment-4/METHODS.md)
