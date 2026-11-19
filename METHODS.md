# Corpus and sampling methods

| Frame | Supplied rows | Eligible | Excluded after cleaning |
| --- | ---: | ---: | ---: |
| Starfield | 119,183 | 118,863 | 320 empty texts |
| Slay the Spire 2 practice frame | 3 | 3 | 0 |

The Starfield collection state reports 1,193 pages and 119,183 saved reviews. The pipeline checked its saved count against the input. Eligibility uses Steam’s English tag and one nonempty review per valid review ID. The state file is collection metadata. Query-summary totals in the three-review file are platform statistics and do not add observations to that frame.

The cleaning script preserves the wording, emoji, negation and capitalization, removes common Steam markup and replaces links, email addresses and Steam account IDs. Stable review IDs allow reconciliation with the source snapshot. Within-corpus author groups and exact-text hashes support grouped model evaluation. Free text and review IDs can still lead back to public reviews. Review any excerpts before public sharing.

Starfield includes 739 symbol-only texts and 8,969 repeated-text rows beyond the first exact match, both retained as eligible review IDs. Exact-text groups can represent repeated short phrases as well as copies. Check for near duplicates and keep related groups within the same model partition. A pilot and main sample cannot share a review ID, but different review IDs can repeat the same wording. Preserve source files and hashes if reproducing the corpus.

The proportional design uses playtime **at posting**, in minutes. Bands are 0–120, 121–720, 721–1,440, over 1,440, and missing. No Starfield records in this snapshot have missing playtime at posting. A simple random sample is also available. The algorithm sorts review IDs lexicographically, allocates proportional integer quotas by largest remainder, and shuffles without replacement with the saved seed. The main draw takes priority. A separate pilot is drawn from the remainder. Small strata can receive zero slots due to rounding. See the draw preview before freezing.

## Interpreting agreement for publication

Report the eligible frame, study dates, inclusion decisions, exact band counts, actual labeled sample, codebook version, rater training, class frequencies and agreement before reconciliation. The bootstrap resamples whole reviews within sampled strata while keeping the three original ratings together. It estimates uncertainty conditional on these raters and the observed sample. It omits undefined replicates, reports their count and suppresses the interval when fewer than 95% are defined. With a single unit or nearly constant labels, the interval can be unavailable. Rater prevalence differences and small samples can materially affect kappa.

The displayed coefficients are unweighted descriptions of the realized sample. For inference to a larger population, consider unequal inclusion probabilities, repeated wording, finite-population corrections and the selection of people who post English-tagged Steam reviews. The sampling manifest records each represented stratum’s frame size and inclusion probability.

Use the pilot to evaluate ambiguity and workload. Specify the desired precision and study-specific decision criterion before main coding. Do not combine pilot ratings under a different rubric with main-study reliability. If the research claim concerns usefulness to actual game developers, collect independent developer judgments on a prespecified sample and report their correspondence with the research team’s labels. Inter-rater reliability alone measures consistency within this team.

The agreement calculations follow [Fleiss, 1971, Measuring nominal scale agreement among many raters](https://doi.org/10.1037/h0031619) and [Cohen, 1960, A coefficient of agreement for nominal scales](https://doi.org/10.1177/001316446002000104).
