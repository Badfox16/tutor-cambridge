"""Full run loop offline: fake Lab (from fixtures) + fake model."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import config, run
from harness.lab import merge_scheme

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "smoke-open.json").read_text())


class FakeLab:
    base = "fake://lab"

    def __init__(self):
        self.submitted, self.closed, self.created = [], False, None
        self.items = FIXTURE["fixtures"]

    def create_run(self, **body):
        self.created = body
        return {"runId": 7, "datasetVersion": 1}

    def answers(self, run_id, question_id=""):
        return [f["answer"] for f in self.items
                if not question_id or f["answer"]["questionId"] == question_id]

    def question(self, qid, run_id, with_scheme=True):
        f = next(f for f in self.items if f["question"]["id"] == qid)
        if not with_scheme:
            self.public_only = True
            return f["question"]
        return merge_scheme(f["question"], f["scheme"])

    def submit(self, run_id, results):
        self.submitted += results
        return {"stored": len(results)}

    def close(self, run_id):
        self.closed = True

    def score(self, run_id):
        first = self.items[0]["answer"]["id"]
        return {**FIXTURE["score_summary"],
                "disagreements": [{"answerId": first, "repeat": 1, "reference": {}}]}


def full_marks_chat(text, **kw):
    """Fake model: fills the layout with 1 per point; totals get clamped by the parser."""
    layout = text.split("Reply ONLY in this layout (no extra text):\n\n", 1)[1].split("REASON")[0]
    reply = layout.replace("<0-1>", "1").replace("<total>", "99")
    return {"text": reply + "REASON: ok", "total_ms": 1000.0, "tokens_per_s": 5.0, "cut_off": False}


class TestRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(config, "RUNS_DIR", Path(tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.profile = config.load_profile("default", {"limit": 2, "repeats": 1,
                                                       "prompt": "marker-compact"})

    def test_run_submits_closes_and_saves(self):
        lab = FakeLab()
        rec = run.run(self.profile, lab=lab, chat=full_marks_chat, log=lambda *_: None)
        self.assertEqual(lab.created["split"], "open")
        self.assertTrue(lab.created["usedMarkingScheme"])
        self.assertEqual(len(lab.submitted), 2)
        self.assertTrue(all(not r["parseFailed"] for r in lab.submitted))
        self.assertTrue(lab.closed)
        self.assertEqual([a["agree"] for a in rec["answers"]], [False, True])
        saved = json.loads((config.RUNS_DIR / "0007.json").read_text())
        self.assertEqual(saved["lab_run_id"], 7)
        self.assertIsNotNone(saved["score"])

    def test_parallel_keeps_answer_order(self):
        import time
        lab = FakeLab()
        delays = iter([0.2, 0.0, 0.1, 0.0])

        def slow_chat(text, **kw):
            time.sleep(next(delays))  # earlier answers finish last
            return full_marks_chat(text)

        p = {**self.profile, "model": "together_ai/x", "concurrency": 4, "limit": 4}
        rec = run.run(p, lab=lab, chat=slow_chat, log=lambda *_: None)
        want = [a["id"] for a in run.spread(lab.answers(7), 4)]
        self.assertEqual([r["answerId"] for r in lab.submitted], want)
        self.assertEqual([a["answerId"] for a in rec["answers"]], want)

    def test_parse_failure_is_submitted_as_data(self):
        lab = FakeLab()
        rec = run.run(self.profile, lab=lab, log=lambda *_: None,
                      chat=lambda text, **kw: {"text": "I think it's fine", "total_ms": 1.0})
        self.assertTrue(all(r["parseFailed"] for r in lab.submitted))
        self.assertTrue(all("lines" not in r for r in lab.submitted))
        self.assertEqual(len(rec["answers"]), 2)

    def test_question_filter(self):
        lab = FakeLab()
        qid = FIXTURE["fixtures"][-1]["answer"]["questionId"]
        p = {**self.profile, "question": qid, "limit": 0}
        rec = run.run(p, lab=lab, chat=full_marks_chat, log=lambda *_: None)
        self.assertTrue(all(a["questionId"] == qid for a in rec["answers"]))

    def test_exact_answer_id_filter_ignores_limit(self):
        lab = FakeLab()
        answer_id = FIXTURE["fixtures"][1]["answer"]["id"]
        p = {**self.profile, "answer_ids": answer_id, "limit": 1}

        rec = run.run(p, lab=lab, chat=full_marks_chat, log=lambda *_: None)

        self.assertEqual([a["answerId"] for a in rec["answers"]], [answer_id])
        self.assertEqual(len(lab.submitted), 1)

    def test_b1_consensus_falls_back_to_primary_on_secondary_parse_failure(self):
        lab = FakeLab()
        answer_id = FIXTURE["fixtures"][0]["answer"]["id"]
        p = {**self.profile, "prompt": "marker-check", "b1_consensus": True,
             "answer_ids": answer_id, "limit": 0}
        calls = 0

        def secondary_parse_fails(text, **kw):
            nonlocal calls
            calls += 1
            if calls == 1:
                return {"text": "b.1: 1\nb.2: 1\nb.3: 1\nMARK b: 3/3\nREASON: ok",
                        "total_ms": 20.0}
            return {"text": "invalid output", "total_ms": 10.0}

        rec = run.run(p, lab=lab, chat=secondary_parse_fails, log=lambda *_: None)

        self.assertEqual(calls, 2)
        self.assertFalse(lab.submitted[0]["parseFailed"])
        self.assertIn("secondary parse failure", lab.submitted[0]["reason"])
        self.assertIsNone(rec["answers"][0]["secondary_parsed"])
        self.assertTrue(rec["answers"][0]["secondary_reason"])
        self.assertIn("marker_check", lab.submitted[0]["rawOutput"])
        self.assertIn("marker_statements", lab.submitted[0]["rawOutput"])

    def test_b1_consensus_changes_only_shared_b1_marks_in_full_run(self):
        lab = FakeLab()
        answer_id = FIXTURE["fixtures"][0]["answer"]["id"]
        original_question = lab.question

        def question_with_b1(qid, run_id, with_scheme=True):
            question = original_question(qid, run_id, with_scheme)
            question["lines"][1]["points"][0]["code"] = "B1"
            return question

        lab.question = question_with_b1
        p = {**self.profile, "prompt": "marker-check", "b1_consensus": True,
             "answer_ids": answer_id, "limit": 0}
        calls = 0

        def disagree_on_first_point(text, **kw):
            nonlocal calls
            calls += 1
            first = 1 if calls == 1 else 0
            marks = [first, 1, 1]
            return {"text": (f"b.1: {marks[0]}\nb.2: 1\nb.3: 1\n"
                             f"MARK b: {sum(marks)}/3\nREASON: ok"),
                    "total_ms": 10.0}

        rec = run.run(p, lab=lab, chat=disagree_on_first_point, log=lambda *_: None)

        self.assertEqual(calls, 2)
        self.assertEqual(lab.submitted[0]["lines"]["b"]["marks"], [0, 1, 1])
        self.assertEqual(rec["answers"][0]["consensus_changes"],
                         ["b.1 B1 1->0 (consensus)"])

    def test_replay_reuses_raw_outputs_without_model(self):
        first = run.run(self.profile, lab=FakeLab(), chat=full_marks_chat, log=lambda *_: None)
        lab = FakeLab()

        def no_model(*a, **kw):
            raise AssertionError("replay must not call the model")
        p = {**self.profile, "post": "sum"}
        rec = run.run(p, lab=lab, chat=no_model, log=lambda *_: None, replay=first)
        self.assertEqual([r["rawOutput"] for r in lab.submitted],
                         [a["raw"] for a in first["answers"]])
        self.assertEqual(lab.created["modelSettings"]["post"], "sum")
        self.assertEqual(rec["replay_of"], 7)

    def test_no_scheme_run_sends_totals_only(self):
        lab = FakeLab()
        p = {**self.profile, "scheme": "off", "prompt": "marker-noscheme", "post": ""}
        rec = run.run(p, lab=lab, chat=full_marks_chat, log=lambda *_: None)
        self.assertFalse(lab.created["usedMarkingScheme"])
        self.assertTrue(lab.public_only)
        scheme_texts = [pt["text"] for f in FIXTURE["fixtures"]
                        for line in f["scheme"]["lines"] for pt in line["points"]]
        for r in lab.submitted:
            self.assertFalse(r["parseFailed"])
            self.assertNotIn("MARK SCHEME", r["prompt"])
            self.assertFalse(any(t in r["prompt"] for t in scheme_texts))
            self.assertTrue(all(set(v) == {"total"} for v in r["lines"].values()))
        self.assertEqual(len(rec["answers"]), 2)

    def test_no_scheme_refuses_post_rules(self):
        p = {**self.profile, "scheme": "off", "post": "numeric"}
        with self.assertRaises(ValueError):
            run.run(p, lab=FakeLab(), chat=full_marks_chat, log=lambda *_: None)

    def test_spread_sample(self):
        self.assertEqual(run.spread(list(range(60)), 4), [0, 15, 30, 45])
        self.assertEqual(run.spread([1, 2], 5), [1, 2])
        self.assertEqual(run.spread([1, 2, 3], 0), [1, 2, 3])

    def test_profile_layers(self):
        p = config.load_profile("default", {"model": "x:1b", "limit": None})
        self.assertEqual(p["model"], "x:1b")
        self.assertIn("limit", p)
        with self.assertRaises(KeyError):
            config.load_profile("does-not-exist")


if __name__ == "__main__":
    unittest.main()
