# Iterative prompt optimization · Sol prompt and performance history

9 prompt versions classified the same 100 Starfield reviews using GPT-6.2 Sol and M1 majority gold (28 useful, 72 not useful). Each version has a frozen prompt, a separate prediction lock before scoring, and a scored release. The archive links below point to immutable Git commits. [Download the comparison as CSV](prompt-history.csv)

| Version | Correct / 100 | Predicted useful | False positives | False negatives | Useful precision | Useful recall | Useful F1 | Macro-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 | 70 | 56 | 29 | 1 | 48.21% | 96.43% | 0.643 | 0.692 |
| v2 | 78 | 48 | 21 | 1 | 56.25% | 96.43% | 0.711 | 0.767 |
| v3 | 80 | 44 | 18 | 2 | 59.09% | 92.86% | 0.722 | 0.783 |
| v4 | 80 | 48 | 20 | 0 | 58.33% | 100.00% | 0.737 | 0.788 |
| v5 | 83 | 41 | 15 | 2 | 63.41% | 92.86% | 0.754 | 0.812 |
| v6 | 82 | 46 | 18 | 0 | 60.87% | 100.00% | 0.757 | 0.807 |
| v7 | 89 | 35 | 9 | 2 | 74.29% | 92.86% | 0.825 | 0.873 |
| v8 | 89 | 35 | 9 | 2 | 74.29% | 92.86% | 0.825 | 0.873 |
| v9 | 95 | 31 | 4 | 1 | 87.10% | 96.43% | 0.915 | 0.940 |

The constant-0 reference scored 72/100, retained no reviews and had macro-F1 0.419. Precision for its useful predictions is undefined.

![Development useful F1 across development prompt versions](development-useful-f1.png)

The independent validation assignment and prespecified F1 comparison are documented separately. [Validation protocol](validation/README.md)

## Versioned artifacts

| Version | Change being tested | Exact prompt | Locked predictions | Scored metrics | Research report |
|---|---|---|---|---|---|
| v1 | Frozen M1 rubric and original illustrative examples. | [95140e2](https://github.com/destuar/steam-review-annotation/blob/95140e2a0225961889b17b8ff3493d2a7eb1b56c/runs/sol-6.2/prompt.txt) | [6262913](https://github.com/destuar/steam-review-annotation/blob/6262913a9dc2fe7ba6164530a33d7b71056967aa/runs/sol-6.2/predictions.csv) | [dc4a8b1](https://github.com/destuar/steam-review-annotation/blob/dc4a8b1fce9575bcb57e8201ef32b1df66fa9c92/runs/sol-6.2/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/dc4a8b1fce9575bcb57e8201ef32b1df66fa9c92/runs/sol-6.2/CHECKPOINT-2.md) |
| v2 | Require a text-supported aspect and observation. | [aabab1a](https://github.com/destuar/steam-review-annotation/blob/aabab1a54581912e77ed1489c4275766c02430a3/runs/sol-6.2-v2/prompt.txt) | [51f0aef](https://github.com/destuar/steam-review-annotation/blob/51f0aef9543ac5e6ea6f06f8dc3a44e7ff0d55c4/runs/sol-6.2-v2/predictions.csv) | [8490167](https://github.com/destuar/steam-review-annotation/blob/84901673ab1d298bef30ec6d14e0eed6ceca9bfb/runs/sol-6.2-v2/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/84901673ab1d298bef30ec6d14e0eed6ceca9bfb/runs/sol-6.2-v2/RESULTS.md) |
| v3 | Check that the claim narrows the investigation beyond liking or disliking a feature. | [cecf7b5](https://github.com/destuar/steam-review-annotation/blob/cecf7b5615bad474c2d436444b10882b3a29ec36/runs/sol-6.2-v3/prompt.txt) | [dd16350](https://github.com/destuar/steam-review-annotation/blob/dd1635052d2e0c7f0196369716f7f99cee6de0b4/runs/sol-6.2-v3/predictions.csv) | [b6bdb91](https://github.com/destuar/steam-review-annotation/blob/b6bdb910524b4cf1da6fe1c721821353d7c2de95/runs/sol-6.2-v3/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/b6bdb910524b4cf1da6fe1c721821353d7c2de95/runs/sol-6.2-v3/RESULTS.md) |
| v4 | Ask for a developer note supported by the strongest passage, including a bounded proposal or a design–experience relationship. | [9ef5244](https://github.com/destuar/steam-review-annotation/blob/9ef5244fe7d428c9f701741f9b327a68e97473a2/runs/sol-6.2-v4/prompt.txt) | [503d02f](https://github.com/destuar/steam-review-annotation/blob/503d02f6592bf1164a6b50be0ab9509a2d30f762/runs/sol-6.2-v4/predictions.csv) | [2d736ac](https://github.com/destuar/steam-review-annotation/blob/2d736ac180a8e9ea6e8c9dbff94a8239b3e5409f/runs/sol-6.2-v4/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/2d736ac180a8e9ea6e8c9dbff94a8239b3e5409f/runs/sol-6.2-v4/RESULTS.md) |
| v5 | Apply an evidence check to borderline positives, illustrated with two synthetic pairs of reviews. | [35340ae](https://github.com/destuar/steam-review-annotation/blob/35340ae39ad849e0c266347253e998a73b404e37/runs/sol-6.2-v5/prompt.txt) | [50e80fc](https://github.com/destuar/steam-review-annotation/blob/50e80fc23e7421592ae7ffd0b51e85a619586a91/runs/sol-6.2-v5/predictions.csv) | [7b83e82](https://github.com/destuar/steam-review-annotation/blob/7b83e82c0a825995551bf42c826a26aa3a454ff5/runs/sol-6.2-v5/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/7b83e82c0a825995551bf42c826a26aa3a454ff5/runs/sol-6.2-v5/RESULTS.md) |
| v6 | Check briefly stated qualitative properties and design effects before applying the borderline exclusion. | [40a7e21](https://github.com/destuar/steam-review-annotation/blob/40a7e215563e43cf5e6e71c5dadb531a3b8ad309/runs/sol-6.2-v6/prompt.txt) | [69c8a10](https://github.com/destuar/steam-review-annotation/blob/69c8a10ec5ca1128eb20b3ed4afa714df0a472a3/runs/sol-6.2-v6/predictions.csv) | [ec74a74](https://github.com/destuar/steam-review-annotation/blob/ec74a74f81d5f94d3f48df5287dfdd45788bafb2/runs/sol-6.2-v6/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/ec74a74f81d5f94d3f48df5287dfdd45788bafb2/runs/sol-6.2-v6/RESULTS.md) |
| v7 | Require the reviewer to supply a decision-relevant observation, context or bounded request. Use six invented illustrations. | [556202f](https://github.com/destuar/steam-review-annotation/blob/556202ff9026483bf7733607600c426ce77f21d1/runs/sol-6.2-v7/prompt.txt) | [2fa9402](https://github.com/destuar/steam-review-annotation/blob/2fa940212850267f5088d1dfcb04dcc75fc97a2d/runs/sol-6.2-v7/predictions.csv) | [6ccdccb](https://github.com/destuar/steam-review-annotation/blob/6ccdccba747a06489f2f6450c9780e52183da827/runs/sol-6.2-v7/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/6ccdccba747a06489f2f6450c9780e52183da827/runs/sol-6.2-v7/RESULTS.md) |
| v8 | Test whether supporting details localize the reported problem or merely describe the player's circumstances. | [0dde26f](https://github.com/destuar/steam-review-annotation/blob/0dde26f51117d087a9e5dc3612478650543122e9/runs/sol-6.2-v8/prompt.txt) | [fa42a6c](https://github.com/destuar/steam-review-annotation/blob/fa42a6c9050c34822745324612f8d39091bf832a/runs/sol-6.2-v8/predictions.csv) | [ca98f6a](https://github.com/destuar/steam-review-annotation/blob/ca98f6ab1995a74ff29654802843790dffa1d27a/runs/sol-6.2-v8/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/ca98f6ab1995a74ff29654802843790dffa1d27a/runs/sol-6.2-v8/RESULTS.md) |
| v9 | Distinguish a substantive finding from incidental details and recognize structural observations about play. | [9ed08c2](https://github.com/destuar/steam-review-annotation/blob/9ed08c2bad79d2be1691ca1301a03e782668c212/runs/sol-6.2-v9/prompt.txt) | [55cd70f](https://github.com/destuar/steam-review-annotation/blob/55cd70ff765136b6ea64741d6da61930985c365a/runs/sol-6.2-v9/predictions.csv) | [c722f48](https://github.com/destuar/steam-review-annotation/blob/c722f48cc7c22e5f8b499e055bfaa338e801b6d3/runs/sol-6.2-v9/metrics.json) | [Report](https://github.com/destuar/steam-review-annotation/blob/c722f48cc7c22e5f8b499e055bfaa338e801b6d3/runs/sol-6.2-v9/RESULTS.md) |

## Reading the comparison

Each API request contained one review text and one frozen prompt. All versions used the same input order, low reasoning effort and strict binary output schema. The provider returned the model alias. Sampling used provider defaults, so a new API run may differ. Raw response records and per-review comparisons are stored beside each version’s metrics.

V1 was frozen before its first inference, after the human gold summaries were known. V2 through v9 used earlier errors on this sample for prompt development. The differences describe paired runs on these reviews. An independent human-coded sample is needed to assess performance on unseen reviews.

Replay an archived score offline with `python3 runs/sol-6.2/compare.py --version v9`, substituting the desired version.
