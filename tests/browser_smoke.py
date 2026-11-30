"""Exercise the loopback demo in Chromium; requires Playwright for testing only."""
import hashlib
import json
import shutil
import threading
import unittest
from http.server import ThreadingHTTPServer

from playwright.sync_api import expect, sync_playwright

from app import Handler


class BrowserSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = cls.playwright.chromium.launch(executable_path=shutil.which("chromium"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.goto(f"http://127.0.0.1:{self.server.server_port}")
        self.page.get_by_role("button", name="Load sample").click()
        expect(self.page.locator("#expected")).to_have_value("kits.csv")

    def evaluate(self, outcome):
        self.page.get_by_role("button", name="Evaluate attempt").click()
        expect(self.page.locator("#status")).to_contain_text("Latest: " + outcome)

    def upload(self, payload):
        self.page.locator("#file").set_input_files({
            "name": "kits.csv", "mimeType": "text/csv", "buffer": payload,
        })

    def test_upload_csv_recovery_and_download_evidence(self):
        self.evaluate("False done")
        expect(self.page.locator("#claim")).to_be_disabled()
        payload = b"\xef\xbb\xbfkit,count\r\nhammer,2\r\ndrill,1\r\nchisel,1\r\n"
        self.upload(payload)
        expect(self.page.locator("#file-note")).to_contain_text("Read kits.csv")
        self.evaluate("Verified")
        expect(self.page.locator("#attempts article")).to_have_count(2)
        expect(self.page.locator("#attempts article").first).to_contain_text(
            hashlib.sha256(payload).hexdigest()
        )
        with self.page.expect_download() as event:
            self.page.get_by_role("button", name="Download trace").click()
        result = json.loads(event.value.path().read_text())
        self.assertEqual([a["route"] for a in result["attempts"]], ["false_done", "verified"])
        self.assertEqual(result["attempts"][1]["digest"], hashlib.sha256(payload).hexdigest())
        self.assertNotIn("chisel", json.dumps(result))
        self.assertNotIn("csv_text", json.dumps(result))

    def test_manual_edit_replaces_uploaded_bytes(self):
        self.upload(b"kit,count\nhammer,2\ndrill,1\nchisel,1\n")
        expect(self.page.locator("#file-note")).to_contain_text("Read kits.csv")
        self.page.locator("#csv").fill("kit,count\nhammer,2\n")
        self.evaluate("False done")
        self.page.get_by_role("button", name="New run").click()
        expect(self.page.get_by_role("button", name="Download trace")).to_be_disabled()
        expect(self.page.locator("#attempts article")).to_have_count(0)

    def test_bad_utf8_preserves_previous_evidence(self):
        saved = self.page.locator("#csv").input_value()
        self.upload(b"\xff\xfe")
        expect(self.page.get_by_role("alert")).to_contain_text("valid UTF-8")
        expect(self.page.locator("#csv")).to_have_value(saved)
        self.evaluate("False done")


if __name__ == "__main__":
    unittest.main(verbosity=2)
