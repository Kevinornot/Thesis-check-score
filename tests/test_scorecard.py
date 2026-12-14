"""Run from the repository root with python -m unittest discover -s tests -v."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from scorecard import markdown, review
from tally import tally, unique_keys


class TestScorecard(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/review.json").read_text("utf-8"))
        self.rubric = json.loads((ROOT / "references/rubric.json").read_text("utf-8"))

    def test_walkthrough(self):
        result = review(self.data)
        self.assertEqual(result[2:], ("可评小计", "20.25 / 27"))
        self.assertEqual(len(result[1]), 3)
        table = markdown(self.data, *result)
        self.assertIn("K02、K03", table)
        self.assertIn("### K01", table)
        basic = {k: self.data[k] for k in ("scope", "levels")}
        self.assertIn("20.25/27", tally(basic, self.rubric))

    def test_rubric_and_full_review(self):
        self.assertEqual([g["max"] for g in self.rubric], [20, 40, 30, 10])
        levels = {}
        for group in self.rubric:
            self.assertEqual(sum(i["max"] for i in group["items"]), group["max"])
            levels.update({i["id"]: 4 for i in group["items"]})
        self.assertEqual(len(levels), 14)
        data = dict(version="test", scope="full", levels=levels,
                    evidence={k: {"basis": "test"} for k in levels})
        self.assertEqual(review(data)[2:], ("整稿模拟总分", "100 / 100"))
        levels["A2"] = None
        del data["evidence"]["A2"]
        self.assertEqual(review(data)[2:], ("可评小计", "94 / 94"))
        del levels["A2"]
        with self.assertRaises(ValueError):
            review(data)

    def test_no_grade_vs_zero(self):
        blank = dict(version="test", scope="chapter", levels={"C3": None}, evidence={})
        self.assertEqual(review(blank)[3], "未评")
        self.data["levels"]["C3"] = 0
        self.assertEqual(review(self.data)[3], "16.25 / 27")

    def test_multiple_issues_count_once(self):
        items = self.data["evidence"]["C3"]["issues"]
        items.append(dict(items[0], id="K04", location="other section"))
        self.assertEqual(len(review(self.data)[1]), 4)
        self.assertEqual(review(self.data)[3], "20.25 / 27")

    def test_duplicate_keys_or_sources(self):
        with self.assertRaises(ValueError):
            json.loads('{"D1": 1, "D1": 2}', object_pairs_hook=unique_keys)
        issues = self.data["evidence"]["C3"]["issues"]
        for change in (dict(id="K05"), dict(location="other")):
            issues.append(dict(issues[0], **change))
            with self.assertRaises(ValueError):
                review(self.data)
            issues.pop()

    def test_required_trace_fields(self):
        for key in ("id", "reason", "location", "excerpt", "revision", "verify"):
            invalid = copy.deepcopy(self.data)
            del invalid["evidence"]["C3"]["issues"][0][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                review(invalid)

    def test_invalid_grades_and_conflicting_evidence(self):
        for value in (True, -1, 5, 1.5, "3", 4, None):
            self.data["levels"]["C3"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                review(self.data)


if __name__ == "__main__":
    unittest.main()
