#!/usr/bin/env python3
"""Offline tests for bear_search.py: read-only --check, CJK gate, recent filtering, _escape_bib, supervisor & run ledger."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "shared" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import bear_search as bs  # noqa: E402

SEARCH_SCRIPT = str(SCRIPTS_DIR / "bear_search.py")


def _make_fake_bohr(bin_dir: Path, delay_env: bool = False) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    bohr_path = bin_dir / "bohr"
    script = f"""#!{sys.executable} -B
import json, os, sys, time
args = sys.argv[1:]
if "quota" in args:
    print(json.dumps({{
        "ok": True,
        "data": {{"free_quota": 100, "mode_calls": {{"ultra_low": 50, "low": 50, "mid": 20}}}},
        "notice": {{"billing": {{"sufficient": True}}}},
        "meta": {{"cli_version": "1.0.0-test"}}
    }}))
    sys.exit(0)
delay = float(os.environ.get("BEAR_FAKE_BOHR_DELAY", "0"))
if delay > 0:
    time.sleep(delay)
print(json.dumps({{
    "ok": True,
    "data": {{
        "items": [
            {{
                "title": "Synthetic Supervised Paper Result",
                "authors": "Zhang, Wei; Smith, Alice",
                "year": "2025",
                "venue": "Nature Medicine",
                "doi": "10.1038/test.2025.001",
                "url": "https://doi.org/10.1038/test.2025.001",
                "abstract": "Controlled offline fixture paper returned by fake bohr.",
                "citations": 12
            }}
        ]
    }}
}}))
"""
    bohr_path.write_text(script, encoding="utf-8")
    bohr_path.chmod(bohr_path.stat().st_mode | stat.S_IEXEC)
    return bohr_path


class TestSearchSafetyAndBudgets(unittest.TestCase):
    def _clean_env(self, home_dir: Path, extra_path: Path | None = None) -> dict[str, str]:
        env = dict(os.environ)
        env["HOME"] = str(home_dir)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        for k in (
            "BOHR_ACCESS_KEY",
            "OPENALEX_API_KEY",
            "NCBI_API_KEY",
            "S2_API_KEY",
            "CROSSREF_MAILTO",
            "EXA_API_KEY",
            "PARALLEL_API_KEY",
            "BEAR_OUTPUT_DIR",
            "BEAR_RUN_DIR",
        ):
            env.pop(k, None)
        if extra_path is not None:
            env["PATH"] = f"{extra_path}{os.pathsep}{env.get('PATH', '')}"
        return env

    def test_check_is_strictly_read_only_and_rejects_init_env_combo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            home.mkdir()
            env = self._clean_env(home)

            res = subprocess.run(
                [sys.executable, "-B", SEARCH_SCRIPT, "--check"],
                capture_output=True,
                text=True,
                env=env,
                timeout=15,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["version"], "1.5.1")
            self.assertTrue(payload["read_only"])
            self.assertFalse((home / ".bear-research").exists(), "--check must not create ~/.bear-research")

            res_bad = subprocess.run(
                [sys.executable, "-B", SEARCH_SCRIPT, "--check", "--init-env"],
                capture_output=True,
                text=True,
                env=env,
                timeout=15,
            )
            self.assertNotEqual(res_bad.returncode, 0)

    def test_cjk_rejected_before_network_and_allow_cjk_bypasses(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            home.mkdir()
            fake_bin = Path(td) / "bin"
            _make_fake_bohr(fake_bin)
            env = self._clean_env(home, extra_path=fake_bin)

            res = subprocess.run(
                [sys.executable, "-B", SEARCH_SCRIPT, "结直肠癌 微小残留病灶"],
                capture_output=True,
                text=True,
                env=env,
                timeout=15,
            )
            self.assertEqual(res.returncode, 2)
            out = json.loads(res.stdout)
            self.assertEqual(out["status"], "invalid_arguments")

            out_dir = Path(td) / "raw"
            res_ok = subprocess.run(
                [
                    sys.executable, "-B", SEARCH_SCRIPT, "ctDNA 中文对照",
                    "--allow-cjk", "--backend", "bohr", "--out", str(out_dir), "--limit", "1",
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=15,
            )
            self.assertEqual(res_ok.returncode, 0, res_ok.stdout + res_ok.stderr)

    def test_escape_bib_single_pass_no_double_escaping(self) -> None:
        raw = r"Alpha & Beta 50% _sub {braces} \macro"
        escaped = bs._escape_bib(raw)
        self.assertEqual(
            escaped,
            r"Alpha \& Beta 50\% \_sub \{braces\} \textbackslash{}macro",
        )
        self.assertNotIn(r"\textbackslash\{\}", escaped)

    def test_recent_years_filtering_drops_undated_and_keeps_valid_arxiv(self) -> None:
        cur_yr = bs.dt.date.today().year
        cur_yy = cur_yr % 100
        old_yy = (cur_yr - 5) % 100
        fut_yy = (cur_yr + 2) % 100
        items = [
            {"title": "Fresh Published", "publication_date": f"{cur_yr}-01-15", "year": str(cur_yr)},
            {"title": "Stale Paper", "year": str(cur_yr - 5)},
            {"title": "Undated Junk Without Arxiv", "year": "", "arxiv_id": ""},
            {"title": "Fresh Arxiv ID Only", "year": "", "arxiv_id": f"{cur_yy:02d}01.12345v1"},
            {"title": "Old Arxiv ID Only", "year": "", "arxiv_id": f"{old_yy:02d}01.99999"},
            {"title": "Future Invalid Arxiv", "year": "", "arxiv_id": f"{fut_yy:02d}01.00001"},
        ]
        kept = bs._filter_recent_items(items, recent_years=2)
        titles = [x["title"] for x in kept]
        self.assertEqual(titles, ["Fresh Published", "Fresh Arxiv ID Only"])

    def test_max_queries_cross_round_ledger_and_attempt_id(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            home.mkdir()
            fake_bin = Path(td) / "bin"
            _make_fake_bohr(fake_bin)
            env = self._clean_env(home, extra_path=fake_bin)
            out_dir = Path(td) / "run_raw"
            out_dir.mkdir()

            q1_file = out_dir / "queries_r1.json"
            q1_file.write_text(
                json.dumps([
                    {"id": "q1", "query": "ctdna colorectal", "backend": "bohr"},
                    {"id": "q2", "query": "fragmentomics assay", "backend": "bohr"},
                    {"id": "q3", "query": "peritoneal metastasis", "backend": "bohr"},
                ]),
                encoding="utf-8",
            )
            res1 = subprocess.run(
                [
                    sys.executable, "-B", SEARCH_SCRIPT,
                    "--queries-file", str(q1_file),
                    "--backend", "bohr",
                    "--out", str(out_dir),
                    "--max-queries", "2",
                    "--max-total-queries", "3",
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=20,
            )
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            d1 = json.loads(res1.stdout)
            self.assertEqual(d1["status"], "budget_exceeded")
            by_qid = {q["query_id"]: q for q in d1["queries"]}
            self.assertEqual(by_qid["q1"]["attempt_id"], "q1")
            self.assertEqual(by_qid["q2"]["attempt_id"], "q2")
            self.assertEqual(by_qid["q3"]["status"], "skipped_max_queries")
            self.assertIsNone(by_qid["q3"]["count"])

            # Re-run q1 on second call: attempt_id should become q1#2, cumulative total cap should hit on q4
            q2_file = out_dir / "queries_r2.json"
            q2_file.write_text(
                json.dumps([
                    {"id": "q1", "query": "ctdna follow up", "backend": "bohr"},
                    {"id": "q4", "query": "excess fourth query", "backend": "bohr"},
                ]),
                encoding="utf-8",
            )
            res2 = subprocess.run(
                [
                    sys.executable, "-B", SEARCH_SCRIPT,
                    "--queries-file", str(q2_file),
                    "--backend", "bohr",
                    "--out", str(out_dir),
                    "--max-total-queries", "3",
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=20,
            )
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            d2 = json.loads(res2.stdout)
            self.assertEqual(d2["status"], "budget_exceeded")
            by_qid2 = {q["query_id"]: q for q in d2["queries"]}
            self.assertEqual(by_qid2["q1"]["attempt_id"], "q1#2")
            self.assertEqual(by_qid2["q4"]["status"], "skipped_max_queries")
            self.assertTrue((out_dir / "run_ledger.json").is_file())

    def test_wall_clock_supervisor_kills_hung_worker_within_budget(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            home.mkdir()
            fake_bin = Path(td) / "bin"
            _make_fake_bohr(fake_bin)
            env = self._clean_env(home, extra_path=fake_bin)
            env["BEAR_FAKE_BOHR_DELAY"] = "12.0"
            out_dir = Path(td) / "timeout_raw"
            out_dir.mkdir()

            res = subprocess.run(
                [
                    sys.executable, "-B", SEARCH_SCRIPT,
                    "ctdna minimal residual disease",
                    "--backend", "bohr",
                    "--out", str(out_dir),
                    "--time-budget", "1.2",
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=10,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            doc = json.loads(res.stdout)
            self.assertEqual(doc["status"], "budget_exceeded")
            self.assertIsNone(doc["count"])

    def test_reconcile_preserves_live_other_pid_inflight_and_recovers_dead_pid(self) -> None:
        import bear_search as bs

        now_epoch = 1_700_000_000.0
        dead_pid = 999_999_999
        live_pid = os.getpid() + 12345
        ledger = {
            "batches": [
                {
                    "batch_id": "b-live",
                    "owner_pid": live_pid,
                    "started_epoch": now_epoch - 5.0,
                    "time_budget": 180.0,
                    "reserved_queries": 3,
                    "queries_charged": 3,
                    "elapsed_s": 0.0,
                    "status": "in_flight",
                },
                {
                    "batch_id": "b-dead",
                    "owner_pid": dead_pid,
                    "started_epoch": now_epoch - 12.0,
                    "time_budget": 180.0,
                    "reserved_queries": 2,
                    "queries_charged": 2,
                    "elapsed_s": 0.0,
                    "status": "in_flight",
                },
            ]
        }

        def _fake_alive(pid: int) -> bool:
            return pid == live_pid

        with patch.object(bs, "_pid_is_alive", side_effect=_fake_alive):
            used_q, used_t = bs._reconcile_ledger_usage_unlocked(ledger, now_epoch)

        self.assertEqual(used_q, 5)
        self.assertAlmostEqual(used_t, 17.0, places=2)
        self.assertEqual(ledger["batches"][0]["status"], "in_flight")
        self.assertEqual(ledger["batches"][1]["status"], "recovered_killed")
        self.assertAlmostEqual(ledger["batches"][1]["elapsed_s"], 12.0, places=2)


if __name__ == "__main__":
    unittest.main()
