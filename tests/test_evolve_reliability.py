#!/usr/bin/env python3
"""Offline reliability tests for bear_evolve.py: paid ledger, 1:1 slots, no fabricated bib, checkpoint/resume, bib/watchlist."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "shared" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import bear_evolve as be  # noqa: E402


def _zero_sources_ok(p_inputs: list[dict]):
    return {}, [], "ok"


def _mock_s2_timeout(*args, **kwargs):
    return {}, ["s2 timed out"], "timeout"


class TestEvolveReliability(unittest.TestCase):
    def test_openreview_near_titles_cannot_supply_another_papers_year(self):
        title = "LoRA: Low-Rank Adaptation of Large Language Models"
        other = {"id": "other", "content": {
            "title": {"value": "QA-LoRA: Quantization-Aware Low-Rank Adaptation of Large Language Models"},
            "venue": {"value": "ICLR 2024 poster"}, "authors": {"value": ["Yuhui Xu", "Xin Chen"]}}}
        authors = "Edward Hu and Weizhu Chen and Yelong Shen"
        with patch.object(be, "_get_json", return_value={"notes": [other]}):
            self.assertIsNone(be.search_openreview_forum(title, authors)[0])
            self.assertIsNone(be.search_openreview_forum(title)[0])
        good = {"id": "right", "content": {
            "title": title, "venue": "ICLR 2022 poster", "authors": ["Edward Hu", "Weizhu Chen"]}}
        with patch.object(be, "_get_json", return_value={"notes": [other, good]}):
            hit = be.search_openreview_forum(title, authors)[0]
            self.assertEqual((hit["forum_id"], hit["year"]), ("right", "2022"))

    def test_paid_ledger_reserves_before_http_and_prevents_double_bill_on_resume(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ledger_path = Path(td) / "paid_budget_ledger.json"
            with patch.dict("os.environ", {"HOME": td, "USERPROFILE": td, "BEAR_STATE_DIR": td, "EXA_API_KEY": "fake-exa-key-12345"}, clear=False):
                tracker1 = be.PaidBudgetTracker(
                    allow_paid=True,
                    max_searches=2,
                    max_extracts=1,
                    ledger_path=ledger_path,
                    resume=False,
                )
                lkey = tracker1.make_logical_key("conf_search", {"title": "Test Paper"}, "t1")
                self.assertEqual(tracker1.lookup_logical_op(lkey), ("miss", None))

                with patch.object(be, "_confirm_paid", return_value="confirmed"):
                    req_id = tracker1.reserve_attempt(be._PaidAttempt(tracker1, lkey, "t1"),
                                                      "https://api.exa.ai/search", {"query": "Test Paper"})
                self.assertIsNotNone(req_id)
                # Ledger must already reflect in_flight BEFORE HTTP finishes
                doc_mid = json.loads(ledger_path.read_text(encoding="utf-8"))
                self.assertEqual(doc_mid["record_type"], "bear_paid_budget_ledger")
                self.assertEqual(doc_mid["searches_used"], 1)
                self.assertEqual(doc_mid["logical_ops"][lkey]["status"], "in_flight")

                # If interrupted mid-flight and resumed, same logical op must be blocked_uncertain
                tracker_mid_resume = be.PaidBudgetTracker(
                    allow_paid=True,
                    max_searches=2,
                    max_extracts=1,
                    ledger_path=ledger_path,
                    resume=True,
                )
                self.assertEqual(tracker_mid_resume.searches_used, 1)
                self.assertEqual(tracker_mid_resume.lookup_logical_op(lkey), ("blocked_uncertain", None))

                # Once completed, resume returns cached result without re-reserving budget
                tracker1.finalize_attempt(req_id, lkey, "completed", result={"venue": "NeurIPS 2025"})
                tracker2 = be.PaidBudgetTracker(
                    allow_paid=True,
                    max_searches=2,
                    max_extracts=1,
                    ledger_path=ledger_path,
                    resume=True,
                )
                self.assertEqual(tracker2.searches_used, 1)
                status, cached = tracker2.lookup_logical_op(lkey)
                self.assertEqual(status, "cached")
                self.assertEqual(cached["venue"], "NeurIPS 2025")

    def test_all_failed_returns_exit3_and_never_fabricates_preprint_only_or_bib(self) -> None:
        parsed = [be._parse_identifier("2405.11111")]
        with tempfile.TemporaryDirectory() as td:
            ckpt = Path(td) / "evolve_checkpoint.json"
            budget = be.PaidBudgetTracker(allow_paid=False, max_searches=0, max_extracts=0)
            with (
                patch.object(be, "fetch_arxiv_batch", return_value=({}, "network_error", ["arxiv network_error"])),
                patch.object(be, "fetch_openalex_batch", return_value=({}, "timeout", ["oa timeout"])),
                patch.object(be, "fetch_s2_batch", return_value=({}, ["s2 http_429"], "http_429")),
                patch.object(be, "fetch_crossref_work", return_value=(None, "timeout", "cr timeout")),
                patch.object(be, "search_openreview_forum", return_value=(None, "network_error", "or network_error")),
            ):
                res = be.resolve_papers(
                    parsed,
                    budget=budget,
                    deep_diff=False,
                    checkpoint_path=ckpt,
                    return_slots=True,
                )
            self.assertEqual(res["status"], "all_failed")
            self.assertEqual(res["exit_code"], 3)
            self.assertEqual(res["verified_count"], 0)
            self.assertEqual(res["items"], [])
            self.assertEqual(res["slots"][0]["slot_status"], "unverified_network_failed")
            self.assertTrue(ckpt.is_file())

    def test_single_target_openalex_ok_empty_with_s2_timeout_is_partial_not_ok(self) -> None:
        parsed = [be._parse_identifier("10.1000/does-not-exist")]
        budget = be.PaidBudgetTracker(allow_paid=False, max_searches=0, max_extracts=0)
        with (
            patch.object(be, "fetch_arxiv_batch", return_value=({}, "ok", [])),
            patch.object(be, "fetch_biorxiv_lineage", return_value=(None, "ok", "")),
            patch.object(be, "fetch_openalex_batch", return_value=({}, "ok", [])),
            patch.object(be, "fetch_s2_batch", side_effect=_mock_s2_timeout),
            patch.object(be, "fetch_crossref_work", return_value=(None, "ok", "")),
            patch.object(be, "search_openreview_forum", return_value=(None, "ok", "")),
        ):
            res = be.resolve_papers(parsed, budget=budget, deep_diff=False, return_slots=True)
        self.assertEqual(res["status"], "partial")
        self.assertEqual(res["exit_code"], 0)
        self.assertEqual(res["slots"][0]["slot_status"], "not_found")
        self.assertEqual(res["slots"][0]["source_statuses"]["s2_batch"], "timeout")

    def test_max_targets_slots_and_checkpoint_resume(self) -> None:
        parsed = [
            be._parse_identifier("2401.00001"),
            be._parse_identifier("2401.00002"),
            be._parse_identifier("2401.00003"),
        ]
        oa_doc_1 = {
            "title": "Paper One Verified",
            "authors": "Alice Smith",
            "year": "2024",
            "venue": "ICML 2024",
            "doi": "10.1000/p1",
            "arxiv_id": "2401.00001",
            "is_preprint": False,
            "citations": 10,
            "source": "openalex",
            "url": "https://doi.org/10.1000/p1",
        }
        budget = be.PaidBudgetTracker(allow_paid=False, max_searches=0, max_extracts=0)
        with tempfile.TemporaryDirectory() as td:
            ckpt = Path(td) / "ckpt.json"

            def _oa_first(dois_list, **kw):
                if any("2401.00001" in d for d in dois_list):
                    return {"arxiv:2401.00001": oa_doc_1}, "ok", []
                return {}, "ok", []

            with (
                patch.object(be, "fetch_arxiv_batch", return_value=({}, "ok", [])),
                patch.object(be, "fetch_openalex_batch", side_effect=_oa_first),
                patch.object(be, "fetch_s2_batch", return_value=({}, [], "ok")),
                patch.object(be, "fetch_crossref_work", return_value=(None, "ok", "")),
                patch.object(be, "search_openreview_forum", return_value=(None, "ok", "")),
                patch.object(be, "search_arxiv_reverse", return_value=(None, "ok", "")),
                patch.object(be, "search_openalex_by_title", return_value=(None, "ok", "")),
            ):
                r1 = be.resolve_papers(
                    parsed,
                    budget=budget,
                    deep_diff=False,
                    max_targets=2,
                    checkpoint_path=ckpt,
                    return_slots=True,
                )
                self.assertEqual(len(r1["slots"]), 3)
                self.assertEqual(r1["slots"][0]["slot_status"], "verified")
                self.assertEqual(r1["slots"][1]["slot_status"], "not_found")
                self.assertEqual(r1["slots"][2]["slot_status"], "skipped_max_targets")

                # Resume with max_targets=3 must skip already verified/not_found slots
                with patch.object(be, "fetch_openalex_batch", return_value=({}, "ok", [])) as mock_oa:
                    r2 = be.resolve_papers(
                        parsed,
                        budget=budget,
                        deep_diff=False,
                        max_targets=3,
                        checkpoint_path=ckpt,
                        resume=True,
                        return_slots=True,
                    )
                    self.assertGreaterEqual(mock_oa.call_count, 1)
                    all_called = [d for call in mock_oa.call_args_list for d in call[0][0]]
                    self.assertTrue(all_called and all("2401.00003" in d for d in all_called))
                    self.assertEqual(r2["slots"][0]["slot_status"], "verified")

    def test_bib_upgrade_preserves_key_and_never_overwrites_input_or_failed_entry(self) -> None:
        bib_content = (
            "@article{myKeepKey2024,\n"
            "  title = {Exact Flow Matching},\n"
            "  author = {Chen, Ricky},\n"
            "  year = {2024},\n"
            "  eprint = {2405.11111},\n"
            "  journal = {arXiv preprint arXiv:2405.11111}\n"
            "}\n\n"
            "@misc{failKeepKey2025,\n"
            "  title = {Network Unreachable Paper},\n"
            "  author = {Lin, Wei},\n"
            "  year = {2025},\n"
            "  eprint = {2501.00009}\n"
            "}\n"
        )
        upgraded_item = {
            "item_id": "ev:1",
            "title": "Exact Flow Matching",
            "authors": "Chen, Ricky",
            "year": "2025",
            "venue": "NeurIPS 2025",
            "doi": "10.5555/neurips.2025.1",
            "arxiv_id": "2405.11111",
            "url": "https://doi.org/10.5555/neurips.2025.1",
            "evolve": {
                "lifecycle_stage": "published_confirmed",
                "formal_venue": "NeurIPS 2025",
                "formal_year": "2025",
                "formal_doi": "10.5555/neurips.2025.1",
                "preprint_id": "2405.11111",
                "preprint_latest_version": "v2",
            },
        }
        fake_res = {
            "ok": True,
            "status": "partial",
            "exit_code": 0,
            "verified_count": 1,
            "total_targets": 2,
            "truncated_targets": [],
            "warnings": [],
            "items": [upgraded_item],
            "slots": [
                {"input_index": 0, "target_id": "myKeepKey2024", "slot_status": "verified", "item": upgraded_item, "source_statuses": {}, "warnings": []},
                {"input_index": 1, "target_id": "failKeepKey2025", "slot_status": "unverified_network_failed", "item": None, "source_statuses": {"arxiv": "network_error"}, "warnings": []},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            bib_in = Path(td) / "refs.bib"
            bib_in.write_text(bib_content, encoding="utf-8")
            out_dir = Path(td) / "out"
            budget = be.PaidBudgetTracker(allow_paid=False, max_searches=0, max_extracts=0)
            with patch.object(be, "resolve_papers", return_value=fake_res):
                summary = be.run_bib_upgrade(bib_in, None, out_dir, budget=budget)
            self.assertEqual(bib_in.read_text(encoding="utf-8"), bib_content)
            upgraded_text = Path(summary["upgraded_bib"]).read_text(encoding="utf-8")
            self.assertIn("myKeepKey2024", upgraded_text)
            self.assertIn("10.5555/neurips.2025.1", upgraded_text)
            self.assertIn("@misc{failKeepKey2025", upgraded_text)

    def test_watchlist_preserves_last_checked_at_on_failed_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            wl_path = Path(td) / "watchlist.json"
            wl_path.write_text(
                json.dumps({
                    "version": "1.3.0",
                    "updated_at": "2026-12-01T00:00:00Z",
                    "entries": [
                        {
                            "track_key": "2501.00009",
                            "parsed_input": be._parse_identifier("2501.00009"),
                            "title": "Tracked Draft",
                            "lifecycle_stage": "preprint_only",
                            "version_count": 1,
                            "latest_version": "v1",
                            "formal_venue": "",
                            "formal_doi": "",
                            "last_checked_at": "2026-12-01T00:00:00Z",
                        }
                    ],
                }),
                encoding="utf-8",
            )
            fake_fail = {
                "ok": False,
                "status": "all_failed",
                "exit_code": 3,
                "verified_count": 0,
                "total_targets": 1,
                "truncated_targets": [],
                "warnings": [],
                "items": [],
                "slots": [
                    {"input_index": 0, "target_id": "2501.00009", "slot_status": "unverified_network_failed", "item": None, "source_statuses": {"arxiv": "timeout"}, "warnings": []},
                ],
            }
            out_dir = Path(td) / "out"
            budget = be.PaidBudgetTracker(allow_paid=False, max_searches=0, max_extracts=0)
            with patch.object(be, "resolve_papers", return_value=fake_fail):
                be.run_watchlist(wl_path, [be._parse_identifier("2501.00009")], refresh=True, force=False, budget=budget, deep_diff=False)
            saved = json.loads(wl_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["entries"][0]["last_checked_at"], "2026-12-01T00:00:00Z")

    def test_cli_paid_is_off_by_default_and_requires_allow_paid(self) -> None:
        import os
        import subprocess

        with tempfile.TemporaryDirectory() as td:
            bib_in = Path(td) / "refs.bib"
            bib_in.write_text("@article{k1, title={Already Published Paper}, year={2020}, journal={Nature}}", encoding="utf-8")
            env = dict(os.environ)
            env["EXA_API_KEY"] = "fake-exa-key-9999"
            env["HOME"] = td

            # Default run without --allow-paid: paid budget must be disabled (max_searches=0 / allow_paid=False)
            out1 = Path(td) / "out1"
            r1 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "bear_evolve.py"), "--bib", str(bib_in), "--out", str(out1)],
                capture_output=True, text=True, env=env, timeout=20,
            )
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            d1 = json.loads(r1.stdout)
            self.assertFalse(d1["paid_usage"]["paid_enabled"])

            # --allow-paid requests interactive confirmation, while --no-paid overrides --allow-paid
            out2 = Path(td) / "out2"
            r2 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "bear_evolve.py"), "--bib", str(bib_in), "--out", str(out2), "--allow-paid", "--no-paid"],
                capture_output=True, text=True, env=env, timeout=20,
            )
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            d2 = json.loads(r2.stdout)
            self.assertFalse(d2["paid_usage"]["paid_enabled"])

            out3 = Path(td) / "out3"
            r3 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "bear_evolve.py"), "--bib", str(bib_in), "--out", str(out3), "--allow-paid"],
                capture_output=True, text=True, env=env, timeout=20,
            )
            self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)
            d3 = json.loads(r3.stdout)
            self.assertTrue(d3["paid_usage"]["paid_requested"])
            self.assertFalse(d3["paid_usage"]["paid_enabled"])

    def test_portable_path_falls_back_to_basename_for_distant_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "a" / "b" / "c" / ".raw"
            base.mkdir(parents=True)
            distant = Path(td) / "other" / "references_upgraded.bib"
            self.assertEqual(be._portable_path(str(distant), base), "references_upgraded.bib")
            nearby = Path(td) / "a" / "b" / "c" / "references_upgraded.bib"
            self.assertEqual(be._portable_path(str(nearby), base), "../references_upgraded.bib")


if __name__ == "__main__":
    unittest.main()
