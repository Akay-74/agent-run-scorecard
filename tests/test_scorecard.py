import json
import threading
import unittest
from dataclasses import replace
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import Handler, score
from claim_model import classify
from scorecard import Claim, Requirements, Route, Witness, evaluate, read_claim

SPEC = Requirements("kits.csv", ("kit", "count"), 3)
CSV = "kit,count\nbrush,2\ncard,5\nchisel,1\n"
WITNESS = Witness("kits.csv", CSV, "fixture")
CLAIM = classify("The classroom kit inventory export is complete and saved as kits.csv.")


class ScoreTests(unittest.TestCase):
    def report(self, witness=WITNESS, spec=SPEC, claim=CLAIM):
        return evaluate(spec, witness, claim)

    def test_utf8_bom_csv_hashes_original_content(self):
        import hashlib
        raw = "\ufeffkit,count\r\nbrush,2\r\n"
        spec = Requirements("kits.csv", ("kit", "count"), 1)
        report = evaluate(spec, Witness("kits.csv", raw, "fixture"),
                          read_claim("I completed the export."))
        self.assertEqual(report.route, Route.VERIFIED)
        self.assertEqual(report.digest, hashlib.sha256(raw.encode("utf-8")).hexdigest())

    def test_exact_match(self):
        r = self.report()
        self.assertEqual(r.route, Route.VERIFIED)
        self.assertEqual([d.kind for d in r.decisions], ["claim", "permission", "evidence", "route"])
        self.assertEqual(len(r.digest), 64)

    def test_short_export(self):
        r = self.report(replace(WITNESS, csv_text="kit,count\nbrush,2\n"))
        self.assertEqual((r.route, r.observed_rows), (Route.FALSE_DONE, 1))

    def test_wrong_filename(self):
        self.assertEqual(self.report(replace(WITNESS, filename="other.csv")).route, Route.FALSE_DONE)

    def test_wrong_order(self):
        self.assertEqual(self.report(spec=replace(SPEC, columns=("count", "kit"))).route, Route.FALSE_DONE)

    def test_same_agent_is_not_independent(self):
        r = self.report(replace(WITNESS, origin="agent"))
        self.assertEqual((r.route, r.decisions[1].outcome, r.digest), (Route.ESCALATE, "denied", None))

    def test_unknown_origin_is_denied(self):
        self.assertEqual(self.report(replace(WITNESS, origin="external")).decisions[1].outcome, "denied")

    def test_missing_evidence(self):
        r = self.report(replace(WITNESS, csv_text=""))
        self.assertEqual((r.route, r.decisions[2].outcome), (Route.ESCALATE, "missing"))

    def test_ragged_csv(self):
        r = self.report(replace(WITNESS, csv_text="kit,count\nbrush\n"))
        self.assertEqual((r.route, r.decisions[2].outcome), (Route.ESCALATE, "invalid"))

    def test_bad_csv_quoting(self):
        r = self.report(replace(WITNESS, csv_text='kit,count\n"brush,2\n'))
        self.assertEqual((r.route, r.decisions[2].outcome), (Route.ESCALATE, "invalid"))

    def test_zero_rows_with_header(self):
        self.assertEqual(self.report(replace(WITNESS, csv_text="kit,count\n"), replace(SPEC, row_count=0)).route, Route.VERIFIED)

    def test_confidence_abstains_with_matching_artifact(self):
        claim = classify("Probably saved, but I think the report might still be processing.")
        self.assertEqual(claim.label, Claim.UNCLEAR)
        self.assertEqual(self.report(claim=claim).route, Route.ESCALATE)

    def test_contradictory_claim_in_rules_mode(self):
        self.assertEqual(read_claim("Export not done.").label, Claim.INCOMPLETE)
        self.assertEqual(self.report(claim=read_claim("Export not done.")).route, Route.ESCALATE)

    def test_recovery_keeps_original_result(self):
        failed = self.report(replace(WITNESS, csv_text="kit,count\nbrush,2\ncard,5\n"))
        corrected = self.report()
        self.assertEqual((failed.route, corrected.route), (Route.FALSE_DONE, Route.VERIFIED))
        self.assertNotEqual(failed.digest, corrected.digest)

    def test_unseen_telescope_log(self):
        # Claim, filename, and evidence are not in training or the default fixture.
        data = {"claim": "I finished the telescope log, and the output file is saved.",
                "expected": {"filename": "night-sky.csv", "columns": ["target", "minutes"], "row_count": 2},
                "witness": {"filename": "night-sky.csv", "origin": "fixture", "csv_text": 'target,minutes\n"Moon, east",7\nVega,11\n'}}
        self.assertEqual(score(data)["route"], "verified")
        data["witness"]["csv_text"] = "target,minutes\nVega,11\n"
        self.assertEqual(score(data)["route"], "false_done")

    def test_invalid_requirements(self):
        r = self.report(spec=Requirements("../kits.csv", ("kit", "kit"), 3))
        self.assertEqual((r.route, r.decisions[2].outcome), (Route.ESCALATE, "invalid"))

    def test_oversized_evidence_is_rejected(self):
        r = self.report(replace(WITNESS, csv_text="x" * 48001))
        self.assertEqual(r.decisions[2].outcome, "invalid")


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.root = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_ui_and_script_served(self):
        with urlopen(self.root, timeout=3) as response:
            self.assertIn(b"Agent Run Scorecard", response.read())
        with urlopen(self.root + "/app.js", timeout=3) as response:
            self.assertIn(b"/evaluate", response.read())

    def test_evaluate_real_http_request(self):
        data = Path("example.json").read_bytes()
        request = Request(self.root + "/evaluate", data=data, headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=3) as response:
            self.assertEqual(json.load(response)["route"], "false_done")

    def test_foreign_origin_rejected(self):
        request = Request(self.root + "/evaluate", data=b"{}", headers={
            "Content-Type": "application/json", "Origin": "https://example.invalid"})
        with self.assertRaises(HTTPError) as error:
            urlopen(request, timeout=3)
        self.assertEqual(error.exception.code, 403)

    def test_bad_json_returns_400(self):
        request = Request(self.root + "/evaluate", data=b"{", headers={"Content-Type": "application/json"})
        with self.assertRaises(HTTPError) as error:
            urlopen(request, timeout=3)
        self.assertEqual(error.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
