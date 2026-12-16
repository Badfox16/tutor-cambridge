import unittest

from harness.evaluate import evaluate


class TestOfflineEvaluate(unittest.TestCase):
    def setUp(self):
        self.dataset = {
            "datasetVersion": 1,
            "questions": [{
                "id": "q1",
                "lines": [{
                    "label": "a",
                    "marks": 1,
                    "marked": True,
                    "answerLineUnit": "g/cm3",
                    "points": [{"code": "A1", "marks": 1, "text": "2.4 (g/cm3)"}],
                }],
            }],
            "answers": [
                {
                    "id": "a1",
                    "questionId": "q1",
                    "grey": False,
                    "tags": ["calculation"],
                    "lines": {"a": {"marks": [1], "total": 1, "text": "2.4 g/cm3"}},
                },
                {
                    "id": "a2",
                    "questionId": "q1",
                    "grey": True,
                    "tags": ["grey-case"],
                    "lines": {"a": {"marks": [0], "total": 0, "text": "unclear"}},
                },
            ],
        }
        self.run = {
            "lab_run_id": 1209,
            "dataset_version": 1,
            "profile": {"scheme": "on"},
            "answers": [
                {"answerId": "a1", "questionId": "q1",
                 "model_parsed": {"a": {"marks": [0], "total": 0}}},
                {"answerId": "a2", "questionId": "q1", "model_parsed": None},
            ],
        }

    def test_numeric_replay_scores_only_saved_outputs(self):
        result = evaluate(self.run, self.dataset, ["numeric", "sum"])
        baseline = result["baseline"]["overall"]
        processed = result["processed"]["overall"]

        self.assertEqual(baseline["exactTotalAgreement"], 0)
        self.assertEqual(processed["exactTotalAgreement"], 0.5)
        self.assertEqual(processed["parseFailures"], 1)
        self.assertEqual(processed["lineAgreement"], 0.5)
        self.assertEqual(processed["pointAgreement"], 1)
        self.assertNotIn("clearCases", result["processed"])
        self.assertNotIn("greyCases", result["processed"])
        self.assertEqual(result["changes"][0]["answerId"], "a1")
        self.assertTrue(result["changes"][0]["afterExact"])

    def test_rejects_dataset_version_mismatch(self):
        self.dataset["datasetVersion"] = 2
        with self.assertRaisesRegex(ValueError, "does not match"):
            evaluate(self.run, self.dataset, [])

    def test_rejects_missing_saved_answer(self):
        self.run["answers"][0]["answerId"] = "missing"
        with self.assertRaisesRegex(ValueError, "missing from the dataset"):
            evaluate(self.run, self.dataset, [])

    def test_post_requires_scheme(self):
        self.run["profile"]["scheme"] = "off"
        with self.assertRaisesRegex(ValueError, "require a run"):
            evaluate(self.run, self.dataset, ["numeric"])


if __name__ == "__main__":
    unittest.main()
