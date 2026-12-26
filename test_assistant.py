from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import json
import unittest

from assistant import answer, local_plan, retrieve
from evidence import Attempt, attempts, measure
from routing import Index


def call(name="timeouts", provider="cedar", **kwargs):
    return {"function": {"name": name, "arguments": {"provider": provider, **kwargs}}}


class Investigations(unittest.TestCase):
    def test_network_and_business_are_disjoint(self):
        sample = list(attempts("cedar", 1))
        self.assertEqual(6, measure("timeouts", sample)["count"])
        self.assertEqual(1, measure("rejections", sample)["count"])
        self.assertEqual(14, measure("latency", sample)["of"])

    def test_nearest_rank_and_no_data(self):
        self.assertIsNone(measure("latency", [Attempt("A", "timeout", None)])["p95_ms"])
        self.assertEqual(370, measure("latency", list(attempts("lumen", 1)))["p95_ms"])
        self.assertEqual(400, measure("latency", list(attempts("cedar", 1)))["p95_ms"])

    def test_equal_scores_and_unknowns_abstain(self):
        idx = Index([("one", "test red"), ("two", "test blue")])
        self.assertIsNone(idx.choose("test"))
        self.assertIsNone(idx.choose("nothing"))
        self.assertIsNone(retrieve("no such topic"))

    def test_each_guide(self):
        for metric, expected in (("timeouts", "NET-1"), ("latency", "PERF-3"),
                                 ("rejections", "BIZ-2")):
            result = answer(f"Pearl {metric}")
            self.assertEqual(expected, result["runbook"])

    def test_examples_are_traceable(self):
        result = answer("Cedar timeouts")
        for n, window in enumerate(("previous", "current")):
            by_ref = {r.ref: r for r in attempts("cedar", n)}
            samples = result["evidence"][window]["examples"]
            self.assertTrue(samples)
            for ref in samples:
                self.assertEqual("timeout", by_ref[ref].outcome)

    def test_scope_validation_happens_before_routing(self):
        for prompt in ("", "x" * 301, "Cedar and Pearl", "send a refund to Lumen",
                       "Cedar timeouts and p95", "Where is the incident?"):
            self.assertEqual("abstain", answer(prompt, "test", lambda *_: self.fail())["status"])

    def test_reject_bad_model_calls(self):
        for invalid in (None, [], [call(), call()], ["bad"], [call("write")],
                        [call(provider="lumen")], [call("latency")],
                        [call(path="ignored")], [{"function": {}}]):
            with self.subTest(invalid=invalid):
                response = answer("Cedar timeouts", "test", lambda *_: invalid)
                self.assertEqual("abstain", response["status"])
                self.assertNotIn("evidence", response)

    def test_model_timeout_never_silently_changes_modes(self):
        def unavailable(*_):
            raise TimeoutError
        self.assertEqual("abstain", answer("Cedar timeouts", "test", unavailable)["status"])

    def test_local_http_model_contract(self):
        captured = []

        class FakeModel(BaseHTTPRequestHandler):
            def do_POST(self):
                captured.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"message": {"content": "Invented total 9800",
                                                          "tool_calls": [call()]}}).encode())

            def log_message(self, *_):
                pass

        with HTTPServer(("127.0.0.1", 0), FakeModel) as server:
            worker = Thread(target=server.handle_request, daemon=True)
            worker.start()
            result = answer("Cedar timeouts", "demo", partial(local_plan, port=server.server_port))
            worker.join(timeout=3)
        path, request = captured[0]
        self.assertEqual("/api/chat", path)
        self.assertEqual(3, len(request["tools"]))
        self.assertNotIn("evidence", request)
        self.assertNotIn("9800", str(result))
        self.assertEqual(6, result["evidence"]["current"]["count"])


if __name__ == "__main__":
    unittest.main()
