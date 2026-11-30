"""Exercise the real HTTP adapter against a local fake, not a real model."""
import copy
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
import unittest
from unittest.mock import patch

import llm_claim
from app import score


class OllamaStub(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.received.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        raw = json.dumps(self.server.reply).encode()
        self.send_response(self.server.status)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


class LocalClaimIntegration(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), OllamaStub)
        self.server.received = []
        self.server.reply = dict(model=llm_claim.MODEL, done=True, done_reason="stop",
                                 response='{"label":"complete"}')
        self.server.status = 200
        self.addCleanup(self.server.server_close)
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        env = patch.dict("os.environ", {"SCORECARD_LOCAL_LLM": "1"})
        self.env = env.start()
        self.addCleanup(env.stop)
        connection = patch.object(
            llm_claim, "HTTPConnection",
            side_effect=lambda host, port, timeout: HTTPConnection(host, self.server.server_port, timeout)
        )
        self.connection = connection.start()
        self.addCleanup(connection.stop)
        self.case = json.loads((Path(__file__).resolve().parents[1] / "example.json").read_text())
        self.case["mode"] = "llm"

    def test_only_claim_sent_and_witness_still_decides(self):
        self.assertEqual(score(self.case)["route"], "false_done")
        path, sent = self.server.received[0]
        self.assertEqual(path, "/api/generate")
        self.assertEqual(json.loads(sent["prompt"]), {"text": self.case["claim"]})
        self.assertNotIn(self.case["witness"]["csv_text"], json.dumps(sent))
        self.connection.assert_called_with("127.0.0.1", 11434, timeout=15)
        corrected = copy.deepcopy(self.case)
        corrected["witness"]["csv_text"] += "chisel,1\n"
        self.assertEqual(score(corrected)["route"], "verified")
        corrected["witness"]["origin"] = "agent"
        self.assertEqual(score(corrected)["route"], "escalate")

    def test_explicit_opt_in_and_no_silent_fallback(self):
        self.env["SCORECARD_LOCAL_LLM"] = "0"
        result = score(self.case)
        self.assertEqual(result["route"], "escalate")
        self.assertIn("not enabled", result["decisions"][0]["reason"])
        self.assertEqual(self.server.received, [])

    def test_disagreement_and_abstention(self):
        for label in ("incomplete", "unclear"):
            with self.subTest(label=label):
                self.server.reply["response"] = json.dumps({"label": label})
                self.assertEqual(score(self.case)["route"], "escalate")

    def test_valid_label_never_overrides_hedging(self):
        self.case["claim"] = "Probably saved, but I think it might still be processing"
        self.assertEqual(score(self.case)["route"], "escalate")

    def test_malformed_or_extra_model_output_is_rejected(self):
        for payload in ('{"label":"complete","label":"unclear"}', '{"label":"complete","action":"publish"}',
                        '["complete"]', '"complete"', '{"label":["complete"]}', '{"label":{"label":"complete"}}', '{"label":"done"}',
                        'not JSON', " " * (llm_claim.MAX_REPLY + 1)):
            with self.subTest(payload=payload[:50]):
                self.server.reply["response"] = payload
                self.assertEqual(score(self.case)["route"], "escalate")

    def test_wrong_model_and_truncated_response_are_rejected(self):
        for key, bad in (("done", False), ("done_reason", "length"), ("model", "other")):
            with self.subTest(key=key):
                saved = self.server.reply[key]
                self.server.reply[key] = bad
                self.assertEqual(score(self.case)["route"], "escalate")
                self.server.reply[key] = saved

    def test_timeout_escalates_without_fallback(self):
        self.connection.side_effect = TimeoutError()
        self.assertEqual(score(self.case)["route"], "escalate")

    def test_http_error_cannot_trigger_fallback_or_redirect(self):
        for status in (302, 404, 503):
            with self.subTest(status=status):
                self.server.status = status
                self.assertEqual(score(self.case)["route"], "escalate")
        self.assertEqual(len(self.server.received), 3)
