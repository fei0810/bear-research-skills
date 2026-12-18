#!/usr/bin/env python3
"""Offline tests for bear_render.py: 9-skill contracts, hard gates, Union-Find bib dedup, CLI workflows & two-phase release."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "shared" / "scripts"
FIXTURES_DIR = ROOT / "tests" / "fixtures"
RENDER_SCRIPT = str(SCRIPTS_DIR / "bear_render.py")
SYNC_SCRIPT = str(ROOT / "scripts" / "sync_shared.py")


class TestRenderContractsAndRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.all_specs = json.loads((FIXTURES_DIR / "all_skill_specs.json").read_text(encoding="utf-8"))
        cls.common_raw = json.loads((FIXTURES_DIR / "common_raw.json").read_text(encoding="utf-8"))
        cls.evolve_raw = json.loads((FIXTURES_DIR / "evolve_raw.json").read_text(encoding="utf-8"))

    def _prepare_raw_dir(self, td: str, include_evolve: bool = False) -> Path:
        raw_dir = Path(td) / ".raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(FIXTURES_DIR / "common_raw.json", raw_dir / "common_raw.json")
        if include_evolve:
            shutil.copy2(FIXTURES_DIR / "evolve_raw.json", raw_dir / "evolve_raw.json")
        return raw_dir

    def _run_render(self, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", RENDER_SCRIPT, *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def test_all_9_skills_pass_strict_final_lint_render_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            for skill, spec in self.all_specs.items():
                case_dir = Path(td) / skill
                raw_dir = case_dir / ".raw"
                raw_dir.mkdir(parents=True)
                raw_file = "evolve_raw.json" if skill == "bear-paper-evolve" else "common_raw.json"
                shutil.copy2(FIXTURES_DIR / raw_file, raw_dir / raw_file)
                spec_path = raw_dir / "report_spec.json"
                spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

                lint_res = self._run_render(["--spec", str(spec_path), "--lint"])
                self.assertEqual(lint_res.returncode, 0, f"{skill} lint failed: {lint_res.stdout}\n{lint_res.stderr}")
                lint_doc = json.loads(lint_res.stdout)
                self.assertTrue(lint_doc["ok"])

                ren_res = self._run_render(["--spec", str(spec_path), "--out-dir", str(case_dir)])
                self.assertEqual(ren_res.returncode, 0, f"{skill} render failed: {ren_res.stdout}\n{ren_res.stderr}")

                ver_res = self._run_render(["--verify-output", str(case_dir)])
                self.assertEqual(ver_res.returncode, 0, f"{skill} verify failed: {ver_res.stdout}\n{ver_res.stderr}")

    def test_potential_energy_and_word_boundary_are_not_jargon(self):
        with tempfile.TemporaryDirectory() as td:
            spec = self._prepare_raw_dir(td) / "report_spec.json"
            data = copy.deepcopy(self.all_specs["bear-onboard"])
            for sentence, code in [
                ("它决定零样本优势能否被解释为泛化，而非数据重叠或单一指标选择。", 0),
                ("研究者沿反应坐标计算势能面并比较不同构象之间的能垒。", 0),
                ("本研究借助已有技术积累建立新的品牌势能。", 4),
            ]:
                with self.subTest(sentence=sentence):
                    data["hubs"][0]["why_hub"] = sentence
                    spec.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    result = self._run_render(["--spec", str(spec), "--lint"])
                    self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                    if code:
                        self.assertIn("品牌势能", result.stdout)

    def test_onboard_cards_keep_all_overlapping_memberships(self):
        with tempfile.TemporaryDirectory() as td:
            raw = self._prepare_raw_dir(td)
            data = self.all_specs["bear-onboard"]
            spec = raw / "report_spec.json"
            spec.write_text(json.dumps(data), encoding="utf-8")
            r = self._run_render(["--spec", str(spec), "--out-dir", td])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            page = (Path(td) / "report.html").read_text(encoding="utf-8")
            self.assertIn("篇证据，1 条查询，", page)
            self.assertIn("检索透明度账本 (1 条查询，", page)
            # The four sample papers are all hubs, neighbors and timeline nodes.
            self.assertEqual(page.count('data-obgrp="hub map trace"'), len(data["evidence"]))
            self.assertEqual(page.count('<details class="folio"'), len(data["evidence"]))

    def test_bad_synthesis_returns_field_error_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as td:
            spec_path = self._prepare_raw_dir(td) / "report_spec.json"
            for value in (["short paragraph"], [{"wrong": "shape"}], {"themes": 1}, {"overview": "plain text"}):
                spec = dict(self.all_specs["bear-support"], synthesis=value)
                spec_path.write_text(json.dumps(spec), encoding="utf-8")
                result = self._run_render(["--spec", str(spec_path), "--lint"])
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("synthesis", json.dumps(json.loads(result.stdout)))

    def test_two_phase_release_tamper_detection_and_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = self._prepare_raw_dir(td)
            out_dir = Path(td) / "out"
            spec_path = raw_dir / "report_spec.json"
            spec_path.write_text(json.dumps(self.all_specs["bear-support"], ensure_ascii=False), encoding="utf-8")

            self.assertEqual(self._run_render(["--spec", str(spec_path), "--out-dir", str(out_dir)]).returncode, 0)
            self.assertEqual(self._run_render(["--verify-output", str(out_dir)]).returncode, 0)

            orig_md = (out_dir / "report.md").read_text(encoding="utf-8")
            (out_dir / "report.md").write_text("# corrupted report\n", encoding="utf-8")
            v_fail = self._run_render(["--verify-output", str(out_dir)])
            self.assertEqual(v_fail.returncode, 5)

            rec = self._run_render(["--recover-output", str(out_dir)])
            self.assertEqual(rec.returncode, 0, rec.stdout)
            self.assertEqual((out_dir / "report.md").read_text(encoding="utf-8"), orig_md)
            self.assertEqual(self._run_render(["--verify-output", str(out_dir)]).returncode, 0)

    def test_ambiguous_ref_blocked_and_no_doi_fallback_on_explicit_ref(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td) / ".raw"
            raw_dir.mkdir()
            dup_title_raw = copy.deepcopy(self.common_raw)
            dup_title_raw["items"] = [
                {
                    "item_id": "r1_q1#1:1",
                    "title": "Shared Ambiguous Title Across Papers",
                    "authors": "Alpha, A.",
                    "year": "2023",
                    "doi": "10.1000/alpha",
                    "source": "openalex",
                    "abstract": "First distinct paper.",
                },
                {
                    "item_id": "r1_q1#1:2",
                    "title": "Shared Ambiguous Title Across Papers",
                    "authors": "Beta, B.",
                    "year": "2024",
                    "doi": "10.1000/beta",
                    "source": "openalex",
                    "abstract": "Second distinct paper.",
                },
            ]
            (raw_dir / "common_raw.json").write_text(json.dumps(dup_title_raw), encoding="utf-8")

            spec = copy.deepcopy(self.all_specs["bear-support"])
            spec["evidence"][0]["ref"] = "Shared Ambiguous Title Across Papers"
            spec_path = raw_dir / "spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            r_amb = self._run_render(["--spec", str(spec_path), "--raw-dir", str(raw_dir), "--lint"])
            self.assertEqual(r_amb.returncode, 4)
            err_txt = r_amb.stdout
            self.assertIn("Ambiguous reference", err_txt)
            self.assertIn("r1_q1#1:1", err_txt)
            self.assertIn("r1_q1#1:2", err_txt)

            # Explicit wrong ref must NOT silently fall back to ev["doi"]
            spec2 = copy.deepcopy(self.all_specs["bear-support"])
            spec2["evidence"][0]["ref"] = "nonexistent_id:99"
            spec2["evidence"][0]["doi"] = "10.1000/alpha"
            spec_path.write_text(json.dumps(spec2, ensure_ascii=False), encoding="utf-8")
            r_no_fb = self._run_render(["--spec", str(spec_path), "--raw-dir", str(raw_dir), "--lint"])
            self.assertEqual(r_no_fb.returncode, 4)
            self.assertIn("not found in raw search", r_no_fb.stdout)

    def test_em_dash_final_vs_partial_and_null_result_count_rendering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = self._prepare_raw_dir(td)
            skipped_raw = {
                "record_type": "bear_search_result",
                "version": "1.3.0",
                "query_id": "r1_q2",
                "attempt_id": "r1_q2#1",
                "query": "unexecuted timeout query",
                "backend_used": "open",
                "mode": "low",
                "status": "budget_exceeded",
                "count": None,
                "items": [],
            }
            (raw_dir / "q2.json").write_text(json.dumps(skipped_raw), encoding="utf-8")

            spec = copy.deepcopy(self.all_specs["bear-support"])
            spec["synthesis"]["overview"][0] = (
                "多项临床队列与随机对照试验已系统验证循环肿瘤 DNA 在结直肠癌中的关键分型价值——这一发现显著降低了 II 期人群不必要的全身化疗用药毒性，并持续维持了患者良好的两年无复发生存预后结局表现 [E1][E2]。"
            )
            # Also include q1 in spec.queries to verify union preserves r1_q2 from raw_dir!
            spec["queries"] = [{"id": "r1_q1", "label": "核心队列"}]
            spec_path = raw_dir / "report_spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

            res_final = self._run_render(["--spec", str(spec_path), "--lint"])
            self.assertEqual(res_final.returncode, 4)
            self.assertIn("中文破折号", res_final.stdout)

            out_dir = Path(td) / "out_partial"
            res_part = self._run_render(["--spec", str(spec_path), "--out-dir", str(out_dir), "--partial"])
            self.assertEqual(res_part.returncode, 0, res_part.stdout)
            md_txt = (out_dir / "report.md").read_text(encoding="utf-8")
            html_txt = (out_dir / "report.html").read_text(encoding="utf-8")
            self.assertIn("部分结果模式", md_txt)
            self.assertIn("部分结果模式", html_txt)
            self.assertIn("r1_q2", md_txt)
            self.assertIn("—（未执行/超时）", html_txt)
            self.assertIn("empty_result_count: 0", md_txt)

    def test_citation_integrity_and_invalid_angle_index_type(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = self._prepare_raw_dir(td)
            spec = copy.deepcopy(self.all_specs["bear-support"])
            spec["synthesis"]["overview"][0] += " 另附虚假编号参考 [E99]。"
            spec_path = raw_dir / "spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            r_cite = self._run_render(["--spec", str(spec_path), "--lint"])
            self.assertEqual(r_cite.returncode, 4)
            self.assertIn("Unknown evidence citation '[E99]'", r_cite.stdout)

            spec_ang = copy.deepcopy(self.all_specs["bear-scoop"])
            spec_ang["evidence"][0]["angle_index"] = "not-an-int"
            spec_path.write_text(json.dumps(spec_ang, ensure_ascii=False), encoding="utf-8")
            r_ang = self._run_render(["--spec", str(spec_path), "--lint"])
            self.assertEqual(r_ang.returncode, 4)
            self.assertIn("invalid angle_index", r_ang.stdout)

    def test_upgraded_citekeys_survive_cards_and_bib_export(self):
        with tempfile.TemporaryDirectory() as td:
            raw = self._prepare_raw_dir(td, include_evolve=True)
            data = copy.deepcopy(self.evolve_raw)
            keys = ["2021_hu:original", "lin_2022_preprint", "dao.2023+v1"]
            for item, key in zip(data["items"], keys):
                item["evolve"]["bib_key"] = key
                item["bib"] = "@article{legacy, title={Example}}"
            (raw / "evolve_raw.json").write_text(json.dumps(data), encoding="utf-8")
            spec = raw / "report_spec.json"
            spec.write_text(json.dumps(self.all_specs["bear-paper-evolve"]), encoding="utf-8")
            result = self._run_render(["--spec", str(spec), "--out-dir", td])
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for output in ("references.bib", "report.md", "report.html"):
                text = (Path(td) / output).read_text(encoding="utf-8")
                for key in keys:
                    self.assertIn(key, text, output)
                self.assertNotIn("@article{legacy,", text)

    def test_union_find_bib_dedup_across_duplicate_paper_ids(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td) / ".raw"
            raw_dir.mkdir()
            raw_doc = copy.deepcopy(self.common_raw)
            dup_entry = copy.deepcopy(raw_doc["items"][0])
            dup_entry["item_id"] = "r2_q1#1:1"
            raw_doc["items"].append(dup_entry)
            (raw_dir / "common_raw.json").write_text(json.dumps(raw_doc), encoding="utf-8")

            spec = copy.deepcopy(self.all_specs["bear-support"])
            ev_dup = copy.deepcopy(spec["evidence"][0])
            ev_dup["id"] = "E4"
            ev_dup["ref"] = "r2_q1#1:1"
            spec["evidence"].append(ev_dup)
            spec_path = raw_dir / "spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

            out_dir = Path(td) / "out_dedup"
            res = self._run_render(["--spec", str(spec_path), "--raw-dir", str(raw_dir), "--out-dir", str(out_dir)])
            self.assertEqual(res.returncode, 0, res.stdout)
            bib_text = (out_dir / "references.bib").read_text(encoding="utf-8")
            self.assertEqual(bib_text.count("@"), 3)
            self.assertEqual(bib_text.count("10.1056/NEJMoa2200075"), 2)

    def test_skill_contract_negative_gates_across_specialized_skills(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = self._prepare_raw_dir(td, include_evolve=True)
            spec_path = raw_dir / "bad_spec.json"

            # 1. bear-map > 8 neighbors
            s_map = copy.deepcopy(self.all_specs["bear-map"])
            while len(s_map["map"]["neighbors"]) <= 8:
                s_map["map"]["neighbors"].append(copy.deepcopy(s_map["map"]["neighbors"][0]))
            spec_path.write_text(json.dumps(s_map, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(self._run_render(["--spec", str(spec_path), "--lint"]).returncode, 4)

            # 2. bear-trace year mismatch against hydrated raw item
            s_tr = copy.deepcopy(self.all_specs["bear-trace"])
            s_tr["trace"]["nodes"][0]["year"] = "2020"
            spec_path.write_text(json.dumps(s_tr, ensure_ascii=False), encoding="utf-8")
            r_tr = self._run_render(["--spec", str(spec_path), "--lint"])
            self.assertEqual(r_tr.returncode, 4)
            self.assertIn("does not match hydrated paper year", r_tr.stdout)

            # 3. bear-review phase/stance contradiction
            s_rev = copy.deepcopy(self.all_specs["bear-review"])
            s_rev["evidence"][0]["stance"] = "counter"
            spec_path.write_text(json.dumps(s_rev, ensure_ascii=False), encoding="utf-8")
            r_rev = self._run_render(["--spec", str(spec_path), "--lint"])
            self.assertEqual(r_rev.returncode, 4)
            self.assertIn("contradicts itself", r_rev.stdout)

            # 4. bear-onboard < 2 hubs without exemption
            s_ob = copy.deepcopy(self.all_specs["bear-onboard"])
            s_ob["hubs"] = s_ob["hubs"][:1]
            spec_path.write_text(json.dumps(s_ob, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(self._run_render(["--spec", str(spec_path), "--lint"]).returncode, 4)

            # 5. bear-propose out-of-bounds quiet_angle_indices
            s_pr = copy.deepcopy(self.all_specs["bear-propose"])
            s_pr["scoop"]["quiet_angle_indices"] = [99]
            spec_path.write_text(json.dumps(s_pr, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(self._run_render(["--spec", str(spec_path), "--lint"]).returncode, 4)

            # 6. bear-paper-evolve invalid modified_axes enum & single_snapshot fabrication
            s_ev = copy.deepcopy(self.all_specs["bear-paper-evolve"])
            s_ev["evidence"][2]["evolve_analysis"]["modified_axes"] = {"added_baselines": "observed"}
            spec_path.write_text(json.dumps(s_ev, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(self._run_render(["--spec", str(spec_path), "--lint"]).returncode, 4)

            s_ev2 = copy.deepcopy(self.all_specs["bear-paper-evolve"])
            s_ev2["evidence"][0]["evolve_analysis"]["modified_axes"] = {"bogus_axis": "made_up"}
            spec_path.write_text(json.dumps(s_ev2, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(self._run_render(["--spec", str(spec_path), "--lint"]).returncode, 4)

            # 7. non-dict verdict triggers structured lint error rather than AttributeError
            s_bad_verdict = copy.deepcopy(self.all_specs["bear-support"])
            s_bad_verdict["verdict"] = ["not-a-dict"]
            spec_path.write_text(json.dumps(s_bad_verdict, ensure_ascii=False), encoding="utf-8")
            r_bad_v = self._run_render(["--spec", str(spec_path), "--lint"])
            self.assertEqual(r_bad_v.returncode, 4)
            err_fields = {e["field"] for e in json.loads(r_bad_v.stdout).get("errors", [])}
            self.assertIn("verdict", err_fields)

    def test_init_spec_merge_stdin_and_draft_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            raw_dir = self._prepare_raw_dir(td)
            spec_path = raw_dir / "init_spec.json"
            r_init = self._run_render([
                "--init-spec", "--skill", "bear-propose", "--topic", "Test Topic", "--out-spec", str(spec_path)
            ])
            self.assertEqual(r_init.returncode, 0, r_init.stdout)
            self.assertTrue(spec_path.is_file())

            # Refuses overwrite without --force
            self.assertEqual(
                self._run_render([
                    "--init-spec", "--skill", "bear-propose", "--topic", "Other", "--out-spec", str(spec_path)
                ]).returncode,
                2,
            )

            # Merge via --merge-stdin and render with --draft via --stdin
            patch_obj = {"evidence": [{"id": "E1", "ref": "r1_q1#1:1", "phase": "scoop"}]}
            r_merge = self._run_render(
                ["--spec", str(spec_path), "--merge-stdin"],
                stdin_text=json.dumps(patch_obj),
            )
            self.assertEqual(r_merge.returncode, 0, r_merge.stdout)

            merged = json.loads(spec_path.read_text(encoding="utf-8"))
            out_dir = Path(td) / "draft_out"
            r_draft = self._run_render(
                ["--stdin", "--raw-dir", str(raw_dir), "--out-dir", str(out_dir), "--draft"],
                stdin_text=json.dumps(merged, ensure_ascii=False),
            )
            self.assertEqual(r_draft.returncode, 0, r_draft.stdout + r_draft.stderr)
            self.assertEqual(self._run_render(["--verify-output", str(out_dir)]).returncode, 0)

    def test_sync_shared_check_passes(self) -> None:
        res = subprocess.run(
            [sys.executable, "-B", SYNC_SCRIPT, "--check"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


if __name__ == "__main__":
    unittest.main()
