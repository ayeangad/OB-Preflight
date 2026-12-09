"""Run from the repo root with the venv interpreter: keyaudit/.venv/bin/python -m unittest discover -s keyaudit/tests -t ."""
import ast
import json
import re
import unittest

from keyaudit import core

GOLD = '''import os
import httpx
BASE = os.environ.get("X_BASE", "http://127.0.0.1:1")
TOKEN = os.environ.get("X_TOKEN", "sk-judge")

def run() -> dict:
    r = httpx.post(f"{BASE}/api/v1/things/id_hard/do?$format=json&$top=1",
                   headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/json"},
                   params={"a": "x"},
                   json={"name": "n", "when": "2025-01-01T00:00:00", "n": 1, "ok": True, "outer": {"inner": "v"}, "items": [{"q": 2}]})
    return r.json()
'''


def by_op(ms, op):
    return [m for m in ms if m["operator"] == op]


def call_of(src):
    return core.find_call(ast.parse(src))


class Mutator(unittest.TestCase):
    ms = core.mutants(GOLD)

    def test_counts_per_operator(self):
        self.assertEqual(len(by_op(self.ms, "drop_body_field")), 8)   # 6 top-level, outer.inner, items[0].q
        self.assertEqual(len(by_op(self.ms, "drop_query_param")), 3)  # a, $format, $top
        self.assertEqual(len(by_op(self.ms, "change_value")), 9)      # 6 body scalars, params a, $format, $top
        self.assertEqual(len(by_op(self.ms, "change_path_segment")), 5)
        self.assertEqual(len(by_op(self.ms, "change_method")), 4)
        self.assertEqual(len(by_op(self.ms, "drop_auth_header")), 1)

    def test_each_mutant_is_one_edit_and_parses(self):
        for m in self.ms:
            ast.parse(m["source"])
            self.assertNotEqual(m["source"], ast.unparse(ast.parse(GOLD)) + "\n", m["change"])

    def test_nested_drop(self):
        m = next(m for m in self.ms if m["change"].startswith("drop body outer.inner"))
        body = ast.literal_eval(core.kw(call_of(m["source"]), "json"))
        self.assertEqual(body["outer"], {})
        self.assertEqual(body["name"], "n")
        m = next(m for m in self.ms if m["change"].startswith("drop body items[0].q"))
        self.assertEqual(ast.literal_eval(core.kw(call_of(m["source"]), "json"))["items"], [{}])

    def test_query_in_url_and_params(self):
        m = next(m for m in self.ms if m["change"] == "drop query $top=1")
        self.assertIn("?$format=json'", m["source"])
        m = next(m for m in self.ms if m["change"].startswith("drop params a"))
        self.assertEqual(ast.literal_eval(core.kw(call_of(m["source"]), "params")), {})

    def test_method_change_keeps_body(self):
        m = next(m for m in self.ms if m["change"] == "method POST -> GET")
        c = next(n for n in ast.walk(ast.parse(m["source"])) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "request")
        self.assertEqual(c.args[0].value, "GET")
        self.assertIsNotNone(core.kw(c, "json"))

    def test_path_segment_keeps_query_and_base(self):
        m = next(m for m in self.ms if m["change"].startswith("path segment 2"))
        self.assertIn("{BASE}/api/v1/keyauditx/id_hard/do?$format=json&$top=1", m["source"])

    def test_auth_drop_keeps_other_headers(self):
        m = by_op(self.ms, "drop_auth_header")[0]
        h = core.kw(call_of(m["source"]), "headers")
        self.assertEqual([k.value for k in h.keys], ["Accept"])

    def test_changed_values_survive_normalization(self):
        for v in ("2025-01-01T00:00:00", "metered-power", "SCORE", "", "1.0", "100", 1, True, "json"):
            nv = core.new_value(v)
            self.assertNotEqual(core.norm(nv), core.norm(v), v)
            if isinstance(v, str) and re.match(r"\d{4}-", v):
                self.assertFalse(core.norm(nv).startswith(core.norm(v)[:8]))

    def test_unmutable_is_reported(self):
        with self.assertRaises(ValueError):
            core.mutants("import httpx\ndef run():\n    httpx.get(a)\n    httpx.get(b)\n")


class Upstream(unittest.TestCase):
    """The grader itself: every gold is accepted, every planted answer in judge/cases.jsonl gets upstream's verdict,
    and the extracted _sent_call is the vendored function, text for text."""

    @classmethod
    def setUpClass(cls):
        cls.J = core.load_judge(core.VENDOR / "judge", core.VENDOR / "harness/answer.py")
        cls.rows = core.load_rows(core.VENDOR / "data/questions.jsonl")

    def test_sent_call_is_vendored_text(self):
        text = (core.VENDOR / "harness/answer.py").read_text()
        self.assertIn('def _sent_call(request: dict) -> dict:\n    """A request the stand-in recorded', text)

    def test_every_gold_accepted(self):
        bad = [r["task_id"] for r in self.rows if core.verdict(self.J, r, r["gold_code"])["verdict"] != "accepted"]
        self.assertEqual(bad, [])

    def test_planted_cases(self):
        by_id = {r["task_id"]: r for r in self.rows}
        cases = [c for c in core.load_rows(core.VENDOR / "judge/cases.jsonl") if c["question"] in by_id]
        self.assertEqual(len(cases), 30)
        self.assertGreater(sum(not c["expected"] for c in cases), 0)
        wrong = [c for c in cases if self.J["grade"](by_id[c["question"]], c["answer"]) != c["expected"]]
        self.assertEqual(wrong, [])

    def test_known_negative_mutant_rejected(self):
        row = next(r for r in self.rows if r["task_id"] == "hard_sn_queue_uxa_export")
        m = next(m for m in core.mutants(row["gold_code"]) if m["change"].startswith("drop body from_date"))
        self.assertEqual(core.verdict(self.J, row, m["source"])["verdict"], "rejected")


if __name__ == "__main__":
    unittest.main()
