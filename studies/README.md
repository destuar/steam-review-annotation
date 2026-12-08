# Human annotation records

The three raters each coded 100 development, 100 validation and 100 test reviews. Each frozen assignment has a study ID and a separate return for each person.

| Assignment | Source records | Evaluation labels |
| --- | --- | --- |
| Development | [Protocol and returns](d0e61dd4-84b7-4931-85c4-86438fc86587/main/) | [Development reference](../results/m2/development.csv) |
| Validation | [Protocol and returns](0a9b17e7-b5f2-46c0-9b39-98190756e622/main/) | [Validation reference](../results/m2/validation.csv) |
| Test | [Rater returns](19a1328f-9981-5a90-b0e3-32d19e2a7e1a/main/returns/) · [Frozen reviews](../runs/corpus-m2-v8/test-reviews.csv) | [Test reference](../results/corpus-m2-v8/test/gold.csv) |

## Open a test assignment locally

Use Python 3.9 or later. From the repository root, run your own command. On Windows use `py -3` in place of `python3`.

| Rater | Command |
| --- | --- |
| Diego | `python3 run.py --rater diego` |
| Chen | `python3 run.py --rater chen` |
| Ninja | `python3 run.py --rater ninja` |

The browser opens the test assignment in its rater-specific order. The server reads finalized returns from this checkout. During collection, **Save rating** wrote each rating to local storage in the checkout and **Download progress** created a backup. **Finalize assignment** wrote the rater’s return. Use the same checkout and command to resume a draft. The explicit flags `--development` and `--validation` open the earlier assignments. [Codebook](../results/m2/codebook.md) · [Reconciliation and test results](../runs/corpus-m2-v8/README.md#test-set)
