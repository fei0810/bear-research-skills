"""Run against source or either unpacked distribution. Network is always stubbed."""
import concurrent.futures
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.environ.get("BEAR_TEST_SCRIPTS", str(Path(__file__).resolve().parents[1] / "shared/scripts")))
import bear_evolve as be

URL = "https://api.exa.ai/search"


class PaidConfirmation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ledger = Path(temp.name) / "ledger.json"
        def start(p):
            mock = p.start()
            self.addCleanup(p.stop)
            return mock
        start(patch.dict(os.environ, {"HOME": temp.name, "EXA_API_KEY": "FixtureExa",
                                      "PARALLEL_API_KEY": "FixtureParallel"}, clear=True))
        start(patch.object(be.bs, "_pace_host"))
        start(patch.object(be.urllib.request, "urlopen", side_effect=AssertionError))
        self.send = start(patch.object(be.urllib.request, "build_opener")).return_value.open
        self.response = self.send.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"results":[]}'
        self.confirm = start(patch.object(be, "_confirm_paid", return_value="confirmed"))

    def budget(self, **kwargs):
        return be.PaidBudgetTracker(**dict(dict(allow_paid=True, max_searches=2, max_extracts=2,
                                                ledger_path=self.ledger), **kwargs))

    def test_no_implicit_grant(self):
        budget = self.budget(allow_paid=False)
        be._paid_exa_search("test", budget)
        for url in be._PAID_ENDPOINTS:
            self.assertEqual(be._http_post_json(url, {})[2], "paid_not_confirmed")
        self.assertEqual(be._http_post_json(URL+"?query=1", {})[2], "unexpected_post_endpoint")
        self.confirm.assert_not_called()
        self.send.assert_not_called()

    def test_every_endpoint_denies_before_reservation_or_transport(self):
        for url in be._PAID_ENDPOINTS:
            for result in ("declined_or_unavailable", "timeout", "unavailable", "yes", ""):
                self.confirm.return_value = result
                b = self.budget()
                a = be._PaidAttempt(b, "op", "target")
                self.assertEqual(be._http_post_json(url, {}, attempt=a)[2], "paid_not_confirmed")
                self.assertIsNone(a.request_id)
                self.assertFalse(b.has_paid_search() or b.has_paid_extract())
                self.assertEqual((b.searches_used, b.extracts_used), (0, 0))
        self.assertFalse(self.ledger.exists())
        self.send.assert_not_called()

    def test_approved_once_no_replay_or_budget_overrun(self):
        b = self.budget(max_searches=1)
        a = be._PaidAttempt(b, "one", "t")
        def send(*args, **kwargs):
            self.assertEqual(json.loads(self.ledger.read_text())["reservations"][0]["status"], "in_flight")
            return self.send.return_value
        self.send.side_effect = send
        for item in (a, a, be._PaidAttempt(b, "two", "t")):
            be._http_post_json(URL, {"query":"ctDNA"}, attempt=item)
        self.assertEqual((self.confirm.call_count, self.send.call_count), (1, 1))
        self.assertIn("ctDNA", self.confirm.call_args.args[0])
        self.assertNotIn("Fixture", self.confirm.call_args.args[0])
        self.assertNotIn("Fixture", self.ledger.read_text())

    def test_resume_and_next_task_reuse_confirmation(self):
        self.confirm.side_effect = ["confirmed", "declined_or_unavailable", "timeout"]
        be._paid_exa_search("original", self.budget())
        resumed = self.budget(resume=True)
        be._paid_exa_search("original", resumed)  # cached
        be._paid_exa_search("new", resumed)
        be._paid_exa_search("new", self.budget())
        self.assertEqual((self.confirm.call_count, self.send.call_count), (1, 3))

    def test_revocation_stops_queued_work_and_requires_new_consent(self):
        active = self.budget()
        be._paid_exa_search("original", active)
        marker = self.ledger.parent / ".bear-research/paid-consent.json"
        self.assertEqual(set(json.loads(marker.read_text())), {"version", "scope", "id"})
        self.assertNotIn("original", marker.read_text())
        self.assertNotIn("Fixture", marker.read_text())
        be._paid_parallel_search("blocked", "obj", self.budget(allow_paid=False))
        self.assertTrue(be.bs.revoke_paid_consent())
        be._paid_parallel_search("queued", "obj", active)
        self.assertEqual(active.confirmations[-1]["decision"], "revoked")
        self.assertEqual((self.confirm.call_count, self.send.call_count), (1, 1))
        be._paid_parallel_search("later", "obj", self.budget())
        self.assertEqual((self.confirm.call_count, self.send.call_count), (2, 2))

    def test_damaged_state_stays_closed(self):
        marker = self.ledger.parent / ".bear-research/paid-consent.json"
        marker.parent.mkdir(mode=0o700)
        marker.write_text('{"version":1,"id":"bad"}')
        marker.chmod(0o600)
        be._paid_exa_search("test", self.budget())
        self.send.assert_not_called()
        self.confirm.assert_not_called()

    def test_parallel_workers_stop_on_first_rejection(self):
        self.confirm.return_value = "declined_or_unavailable"
        budget = self.budget()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda i: be._paid_parallel_search(str(i), "obj", budget), range(12)))
        be._paid_extract_pages(["https://example.org/a"], "test", budget)
        self.confirm.assert_called_once()
        self.send.assert_not_called()

    def test_provider_filter_and_extract_limit(self):
        b = self.budget(provider="exa", max_extracts=1)
        be._paid_parallel_search("test", "test", b)
        be._paid_extract_pages(["https://example.org/a?key=hidden", "https://example.org/b"], "test", b)
        be._paid_extract_pages(["https://example.com/"], "test", b)
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[0].full_url, "https://api.exa.ai/contents")
        message = self.confirm.call_args.args[0]
        self.assertIn("2 个网页", message)
        self.assertNotIn("hidden", message)
        self.assertIn("Exa 正文提取", message)

    def test_fallback_and_retries_use_one_grant(self):
        self.confirm.side_effect = ["confirmed"]
        be._paid_extract_pages(["https://example.org"], "test", self.budget())
        self.assertEqual(self.send.call_count, 2)
        self.assertIn("Parallel", self.confirm.call_args_list[0].args[0])
        self.assertIn("Exa", self.confirm.call_args_list[0].args[0])
        b = self.budget()
        b.exa_keys = ["FixtureExa", "FixtureSecond"]
        self.response.status = 401
        be._paid_exa_search("test", b)
        self.assertEqual((self.confirm.call_count, self.send.call_count), (1, 4))

    def test_no_paid_curl_retry_or_redirect(self):
        self.send.side_effect = be.urllib.error.URLError(ssl.SSLError("SSL"))
        with patch.object(be, "_curl_post_json") as curl:
            be._paid_exa_search("test", self.budget())
            curl.assert_not_called()
        self.assertIsNone(be._NoPaidRedirect().redirect_request(None))
        self.assertEqual(self.send.call_count, 1)

    def test_confirmation_expired_before_send(self):
        self.confirm.side_effect = lambda *_: (time.sleep(.05) or "confirmed")
        be._paid_exa_search("test", self.budget(), deadline=time.monotonic()+.02)
        self.send.assert_not_called()


class NativePrompt(unittest.TestCase):
    def test_os_errors_and_missing_ui_never_grant(self):
        with patch.object(be.sys, "platform", "darwin"), patch.object(subprocess, "run") as run:
            for exc in (FileNotFoundError(), PermissionError(), subprocess.TimeoutExpired("cmd", 1)):
                run.side_effect = exc
                self.assertNotEqual(be._confirm_paid("example", 5), "confirmed")
            run.side_effect = None
            for result in (b"", b"yes", b"approved-once\n", b"timeout", b"true", b"OK", b"1", "仅同意这一次".encode()):
                run.return_value = subprocess.CompletedProcess([], 0, result)
                self.assertNotEqual(be._confirm_paid("example", 5), "confirmed")
            run.return_value = subprocess.CompletedProcess([], 0, b"approved-future\n")
            with patch.dict(os.environ, {"EXA_API_KEY": "never-forward"}):
                self.assertEqual(be._confirm_paid("example", 5), "confirmed")
            self.assertNotIn("EXA_API_KEY", run.call_args.kwargs["env"])
            self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)
            script = run.call_args.args[0][2]
            self.assertNotIn("example", script)
            self.assertIn('text returned of resultBox is "1"', script)
            self.assertIn('default button "取消"', script)
        with patch.object(be.sys, "platform", "other"):
            self.assertEqual(be._confirm_paid("example", 5), "unavailable")
