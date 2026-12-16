import importlib.util
import json
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("analyze", Path(__file__).parents[1] / "scripts" / "analyze.py")
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


def event(kind, **payload):
    return json.dumps({"type": kind, "payload": payload})


def count(n):
    u = dict(input_tokens=n, cached_input_tokens=n // 2, output_tokens=10,
             reasoning_output_tokens=3, total_tokens=n + 10)
    return event("event_msg", type="token_count", info={"total_token_usage": u, "last_token_usage": u})


class AnalysisTest(unittest.TestCase):
    def test_cumulative(self):
        row = a.analyze([event("session_meta", id="a"), count(100), count(100), count(200)], "a.jsonl", {})
        self.assertEqual(210, row["tokens"]["total_tokens"])
        self.assertEqual(100, row["tokens"]["uncached_input_tokens"])
        self.assertEqual(3, row["tokens"]["reasoning_output_tokens"])

    def test_titles(self):
        meta = event("session_meta", id="a")
        msg = event("response_item", type="message", role="user", content=[{"text": "Task"}])
        self.assertEqual("Task", a.analyze([meta, msg], "a.jsonl", {})["title"])
        self.assertEqual("Index", a.analyze([meta, msg], "a.jsonl", {"a": "Index"})["title"])
        self.assertEqual("a.jsonl", a.analyze([], "a.jsonl", {})["title"])
        self.assertEqual("a", a.analyze([meta], "a.jsonl", {})["title"])
        self.assertEqual("Meta", a.analyze([event("session_meta", id="a", title="Meta"), msg], "a.jsonl", {"a": "Index"})["title"])

    def test_guardian_and_anonymize(self):
        main = a.analyze([event("session_meta", id="a", title="secret"), count(100)], "a.jsonl", {})
        guardian = a.analyze([event("session_meta", id="b", session_id="a", parent_thread_id="a",
                                    thread_source="guardian_review"), count(100)], "b.jsonl", {})
        result = a.report([main, main.copy(), guardian], True)
        self.assertEqual(2, result["session_count"])
        self.assertEqual(.5, result["guardian_share"])
        self.assertNotIn("secret", json.dumps(result))
        self.assertNotIn("filename", result["sessions"][0])

    def test_invalid_and_reset(self):
        row = a.analyze(["bad", count(200), count(100)], "a.jsonl", {})
        self.assertEqual(320, row["tokens"]["total_tokens"])
        self.assertTrue(row["warnings"])


if __name__ == "__main__":
    unittest.main()
