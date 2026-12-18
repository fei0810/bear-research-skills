"""First-use, restricted-home and config safety regression tests."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
import bear_search as bs


class FirstUseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = {"HOME": str(self.home), "PATH": str(self.root), "PYTHONDONTWRITEBYTECODE": "1"}
        for key in ("SYSTEMROOT", "WINDIR", "USERPROFILE"):
            if key in os.environ:
                self.env[key] = str(self.home) if key == "USERPROFILE" else os.environ[key]

    def cli(self, *args, code=0, script="bear_search.py"):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "shared/scripts" / script), *args],
                                env=self.env, cwd=self.root, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout[:100])
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("FakeSecret", result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_fresh_check_and_explicit_template(self):
        check = self.cli("--check", "--onboarding")
        self.assertEqual(check["recommended_backend"], "open_fallback")
        self.assertTrue(check["first_run"])
        self.assertIsNone(check["onboarding"]["env_initialized"])
        self.assertEqual(check["credentials"]["config_file"]["status"], "missing")
        self.assertEqual(list(self.home.iterdir()), [])
        path = self.root / "private space" / ".env"
        path.parent.mkdir()
        path.write_text("OPENALEX_API_KEY=FakeSecret01", encoding="utf-8")
        self.assertNotIn("OPENALEX_API_KEY", self.cli("--init-env", "--env-file", str(path))["added_keys"])
        self.assertEqual(self.cli("--init-env", "--env-file", str(path))["added_keys"], [])
        self.assertEqual(path.read_text().count("OPENALEX_API_KEY=FakeSecret01"), 1)
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertFalse(self.cli("--check")["credentials"]["providers"]["openalex"]["configured"])
        check = self.cli("--check", "--env-file", str(path))
        self.assertEqual(check["credentials"]["config_file"]["status"], "readable")
        self.assertEqual(check["credentials"]["providers"]["openalex"]["source"], str(path))
        short = self.cli("--check", "--digest", "--env-file", str(path))
        self.assertEqual(short["credentials"]["detected_sources"], {"OPENALEX_API_KEY": str(path)})
        self.assertNotIn("install_bohr_hint", short)
        self.env["OPENALEX_API_KEY"] = "FakeSecret02"
        check = self.cli("--check", "--env-file", str(path))
        self.assertEqual(check["credentials"]["providers"]["openalex"]["source"], "process_env")

    def plugin_file(self, keys, directory=None):
        directory = directory or self.home / ".bear-research"
        directory.mkdir(exist_ok=True, mode=0o700)
        path = directory / "retrieval-keys.json"
        path.write_text(json.dumps({"version": 1, "revision": "7cff75da-e174-414d-91aa-c3dc8e06a4c9",
                                    "keys": keys}), encoding="utf-8")
        path.chmod(0o600)
        return path

    def test_plugin_precedence_is_per_provider_and_supports_key_pool_aliases(self):
        shared = self.plugin_file({"EXA_API_KEY": "FakeSecret1", "S2_API_KEY": "FakeSecret2",
                                   "PARALLEL_API_KEY": "FakeSecret3"})
        old = shared.parent / ".env"
        old.write_text("BEAR_EXA_API_KEYS=FakeSecret4,FakeSecret5\nNCBI_API_KEY=FakeSecret6\n")
        (self.home / ".env").write_text("NCBI_API_KEY=FakeSecret7\nOPENALEX_API_KEY=FakeSecret8\n")
        override = self.root / ".custom"
        override.write_text("PARALLEL_API_KEYS=FakeSecret9\nEXA_API_KEY=FakeSecret10\n")
        r = self.cli("--check", "--onboarding")
        self.assertEqual(r["credentials"]["providers"]["exa"]["pool_size"], 1)
        self.assertIn("付费增强默认关闭", r["onboarding_notice"])
        self.env["BEAR_EXA_API_KEYS"] = "FakeSecret11,FakeSecret12"
        r = self.cli("--check", "--digest", "--env-file", str(override))
        self.assertEqual(r["credentials"]["detected_sources"], {
            "BEAR_EXA_API_KEYS": "process_env", "PARALLEL_API_KEYS": str(override),
            "S2_API_KEY": "~/.bear-research/retrieval-keys.json",
            "NCBI_API_KEY": "~/.bear-research/.env", "OPENALEX_API_KEY": "~/.env"})
        with patch.dict(os.environ, self.env, clear=True):
            bs.load_credentials(str(override))
            self.assertEqual(bs.get_exa_keys()[0], ["FakeSecret11", "FakeSecret12"])
            self.assertEqual(bs.get_parallel_keys()[0], ["FakeSecret9"])
            self.assertFalse(set(bs._child_env()).intersection(bs.MANAGED_ENV_KEYS))
            self.assertEqual(bs._get_s2_key()[0], "FakeSecret2")
        self.assertFalse((self.root / ".env").exists())

    def test_plugin_permissions_schema_and_unknown_files(self):
        path = self.plugin_file({"EXA_API_KEY": "FakeSecret4"})
        original = path.read_bytes()
        self.cli("--init-env", "--env-file", str(path), code=2)
        self.assertEqual(path.read_bytes(), original)
        for data in [b"{", b"["*2000, b"x"*16385, original.replace(b"EXA_API_KEY", b"DSH_KEY"),
                     original.replace(b"FakeSecret4", b"a,b")]:
            path.write_bytes(data)
            r = self.cli("--check", "--digest")
            self.assertEqual(r["credentials"]["config_file"]["retrieval_status"], "unavailable")
            self.assertEqual(r["credentials"]["detected_sources"], {})
            self.assertEqual(path.read_bytes(), data)
        if os.name != "nt":
            path.write_bytes(original)
            path.chmod(0o644)
            self.assertEqual(bs._read_retrieval_keys(path), ("unavailable", {}))
            path.chmod(0o600)
            target = path.rename(path.with_name("private"))
            path.symlink_to(target)
            self.assertEqual(bs._read_retrieval_keys(path), ("unavailable", {}))

    def test_plugin_custom_home_no_implicit_dotenv_or_paid_requests(self):
        state = self.root / "other state"
        self.env["BEAR_STATE_DIR"] = str(state)
        path = self.plugin_file({"EXA_API_KEY": "FakeSecretExa", "PARALLEL_API_KEY": "FakeSecretParallel"}, state)
        r = self.cli("--check", "--onboarding", "--digest")
        self.assertEqual(r["credentials"]["config_file"]["retrieval_status"], "readable")
        self.assertNotIn("未找到", r["onboarding_notice"])
        self.assertEqual(r["credentials"]["detected_sources"]["EXA_API_KEY"], str(path))
        bib = self.root / "sample.bib"
        bib.write_text("@article{keep, title={Published}, year={2019}, journal={Test}}")
        for n, args in enumerate([[], ["--allow-paid"], ["--allow-paid", "--no-paid"]]):
            r = self.cli("--bib", str(bib), "--out", str(self.root / str(n)), *args, script="bear_evolve.py")
            usage = r["paid_usage"]
            self.assertTrue(usage["exa_key_configured"] and usage["parallel_key_configured"])
            self.assertEqual(usage["paid_requested"], n == 1)
            self.assertFalse(usage["paid_enabled"])
            self.assertEqual((usage["searches_used"], usage["extracts_used"], usage["calls"]), (0, 0, []))
        self.assertFalse((state / ".env").exists())

    def test_paid_transport_receives_only_the_selected_key_with_explicit_budget(self):
        import bear_evolve as evolve
        self.plugin_file({"EXA_API_KEY": "FakeSecretExa", "PARALLEL_API_KEY": "FakeSecretParallel"})
        with patch.dict(os.environ, self.env, clear=True), \
                patch.object(evolve, "_confirm_paid", return_value="confirmed"), \
                patch.object(bs, "_pace_host"), patch.object(evolve.urllib.request, "build_opener") as opener:
            post = opener.return_value.open
            response = post.return_value.__enter__.return_value
            response.status, response.read.return_value = 200, b'{"results":[]}'
            bs.load_credentials()
            for enabled in (False, True):
                post.reset_mock()
                budget = evolve.PaidBudgetTracker(allow_paid=enabled, max_searches=2, max_extracts=1)
                evolve._paid_parallel_search("evidence", "test", budget)
                evolve._paid_exa_search("evidence", budget)
                evolve._paid_extract_pages(["https://example.org/paper"], "test", budget)
                evolve._paid_exa_search("over the limit", budget)
                self.assertEqual(post.call_count, 3 if enabled else 0)
                self.assertNotIn("FakeSecret", json.dumps(budget.summary()))
                for call in post.call_args_list:
                    expected = "FakeSecretExa" if call.args[0].full_url.startswith("https://api.exa.ai/") else "FakeSecretParallel"
                    self.assertEqual(call.args[0].get_header("X-api-key"), expected)
                    self.assertNotIn("FakeSecret", str(call.args))

    def test_denied_home_and_caches_do_not_stop_search(self):
        with patch.dict(os.environ, self.env, clear=True), patch.object(Path, "stat", side_effect=PermissionError), \
             patch.object(Path, "is_file", side_effect=PermissionError), patch.object(bs, "_atomic_write_json", side_effect=PermissionError), \
             patch.object(bs.shutil, "which", return_value="fake"), patch.object(bs, "_run_bohr_cmd", return_value={
                 "returncode": 0, "stdout": '{"ok":true,"data":{"free_quota":2}}',
                 "stderr": "", "timeout": False, "os_error": None}):
            info = {}
            self.assertEqual(bs.load_credentials(config=info), [])
            self.assertEqual(info["status"], "unavailable")
            bohr = bs.probe_bohr()
            self.assertTrue(bohr["ready"])
            self.assertFalse(bs.probe_sci_legacy()["ready"])
            result = bs.evaluate_first_run_onboarding(bohr, {}, {"config_file": info}, force_show=True)
            self.assertIn("无法读取", result["notice"])
            self.assertIn("无需另填", result["notice"])
            self.assertIsNone(result["env_initialized"])

    def test_unknown_home_explicit_path_and_invalid_init(self):
        path = self.root / "keys"
        path.write_text("NCBI_API_KEY=FakeSecret03", encoding="utf-8")
        with patch.dict(os.environ, self.env, clear=True), patch.object(Path, "home", side_effect=RuntimeError):
            self.assertEqual(bs.load_credentials(str(path)), [str(path)])
            self.assertTrue(bs.probe_credentials([], {})["providers"]["pubmed"]["configured"])
            self.assertTrue(bs.evaluate_first_run_onboarding({}, {}, {})["first_run"])
        result = self.cli("--init-env", "--env-file", str(path / ".env"), code=2)
        self.assertEqual(result["error"], "config_unavailable")
        self.assertEqual(path.read_text(), "NCBI_API_KEY=FakeSecret03")

    def test_first_real_run_never_creates_dotenv_or_repeats_notice(self):
        with patch.dict(os.environ, self.env, clear=True):
            ready = {"ready": True, "installed": True}
            first = bs.evaluate_first_run_onboarding(ready, {}, {})
            self.assertTrue(first["first_run"])
            self.assertNotIn("安装", first["notice"])
            self.assertIsNone(bs.evaluate_first_run_onboarding(ready, {}, {})["notice"])
            self.assertFalse((self.home / ".bear-research/.env").exists())
            self.assertIsNotNone(bs.evaluate_first_run_onboarding(ready, {}, {}, force_show=True)["notice"])

    def test_auth_failure_no_secret_in_arguments_or_error(self):
        with patch.dict(os.environ, {**self.env, "BOHR_ACCESS_KEY": "FakeSecret04"}, clear=True), \
             patch.object(bs.shutil, "which", return_value="bohr"), patch.object(bs, "_run_bohr_cmd", return_value={
                 "returncode": 1, "stdout": "", "stderr": "401 invalid FakeSecret04", "timeout": False, "os_error": None}) as cmd:
            bs.load_credentials()
            result = bs.probe_bohr()
            self.assertEqual(result["status"], "auth_error")
            self.assertNotIn("FakeSecret", str(result) + str(cmd.call_args_list))
            self.assertEqual(cmd.call_count, 1)

    def test_bib_metadata_is_portable(self):
        bib = self.root / "draft.bib"
        bib.write_text("@article{keep, title={An already published paper}, year={2019}, journal={Test}}", encoding="utf-8")
        raw = self.root / "topic/.raw"
        res = self.cli("--bib", str(bib), "--out", str(raw), "--no-paid", script="bear_evolve.py")
        data = json.loads(Path(res["json_file"]).read_text())
        rel = data["extra_meta"]["upgraded_bib"]
        self.assertFalse(Path(rel).is_absolute())
        self.assertEqual((raw / rel).resolve(), Path(res["upgraded_bib"]).resolve())
        self.assertNotIn(str(self.root), json.dumps(data))

    def test_force_show_missing_config_without_path_never_prints_none(self):
        cred = {"config_file": {"status": "missing", "path": ""}, "recommended_env_file": None, "providers": {}}
        out = bs.evaluate_first_run_onboarding({}, {}, cred, force_show=True, read_only=True)
        self.assertNotIn("None", out["notice"])
        self.assertIn("未找到配置文件", out["notice"])
