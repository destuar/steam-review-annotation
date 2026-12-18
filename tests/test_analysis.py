"""Fast, offline checks for the published annotation-to-training boundary."""

import csv
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"
OUTPUTS = ANALYSIS / "outputs"
SCORES = OUTPUTS / "08_stratified"
spec = importlib.util.spec_from_file_location("human_data", ANALYSIS / "src/human_data.py")
human = importlib.util.module_from_spec(spec)
spec.loader.exec_module(human)


def records(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class AnalysisTests(unittest.TestCase):
    def test_reconciled_reference_is_independent_of_checkout_name_and_row_order(self):
        self.assertEqual(human.ANNOTATION, ROOT)
        reference = {
            r["review_id"]: (r["fold"], int(r["useful"])) for r in records(SCORES / "reference.csv")
        }
        self.assertEqual(len(reference), 300)
        rows = human.human_rows()[::-1]
        assigned = {
            r["review_id"]: (fold, r["useful"])
            for r, fold in zip(rows, human.allocate(rows), strict=True)
        }
        self.assertEqual(assigned, reference)

    def test_selected_prompt_matches_both_searches_and_batch(self):
        cfg = json.loads((OUTPUTS / "10_corpus/config.json").read_text())
        for directory in ("09_search", "11_extension"):
            search = OUTPUTS / directory
            result = json.loads((search / "selection.json").read_text())
            best = max(records(search / "trajectory.csv"), key=lambda r: float(r["validation"]))
            self.assertEqual(best["incumbent"], result["selected"])
            prompt = search / result["selected"] / "prompt.txt"
            self.assertEqual(prompt.read_bytes(), (ANALYSIS / cfg["prompt_path"]).read_bytes())

    def test_readme_table_uses_the_same_human_test_denominator(self):
        screens = {r["model"]: r for r in records(SCORES / "screen.csv")}
        local = records(SCORES / "deployment/primary_human.csv")[0]
        expected = [
            screens[key] for key in ("negative_recommendation", "codebook", "selected", "max")
        ]
        rows = [
            line.strip("|").split("|")
            for line in (ROOT / "README.md").read_text().splitlines()
            if line.startswith("| ")
            and line.count("|") == 8
            and "Flagged" not in line
            and "---" not in line
        ]
        for row, result in zip(rows, [*expected, local], strict=True):
            self.assertEqual(sum(int(result[k]) for k in ("tp", "tn", "fp", "fn")), 100)
            self.assertEqual(
                [int(x) for x in row[1:4]], [int(result[k]) for k in ("read", "tp", "fn")]
            )
            for value, key in zip(row[4:], ("precision", "recall", "f1"), strict=True):
                self.assertAlmostEqual(float(value), float(result[key]), delta=0.0005)


if __name__ == "__main__":
    unittest.main()
