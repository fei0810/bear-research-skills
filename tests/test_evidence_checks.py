"""Offline checks for conflicts between narrative and raw study abstracts."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(FIXTURES.parent.parent / "shared/scripts"))
import bear_render
import bear_search


class EvidenceChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raw = Path(self.tmp.name)
        shutil.copyfile(FIXTURES / "common_raw.json", self.raw / "raw.json")
        self.spec = json.loads((FIXTURES / "all_skill_specs.json").read_text())["bear-support"]

    def errors(self, mode="final"):
        _, errors = bear_render.validate_and_hydrate(copy.deepcopy(self.spec), self.raw, mode=mode)
        return [e["field"] for e in errors]

    def test_card_counts_are_bound_to_one_abstract(self):
        entry = self.spec["evidence"][0]
        self.assertEqual(self.errors(), [])
        original = entry["study_design"]
        for wrong in ("9455 例", "9,455 例", "125 例", "n = 9,455", "9455 patients"):
            with self.subTest(wrong=wrong):
                entry["study_design"] = original.replace("455 例", wrong)
                self.assertIn("evidence[1].study_design", self.errors())
                self.assertIn("evidence[1].study_design", self.errors("partial"))
        entry["study_design"] = original
        entry["key_findings"][1] += "共 9455 人参加。"
        self.assertIn("evidence[1].key_findings[2]", self.errors())

    def test_single_citation_cannot_borrow_a_sample_size(self):
        self.spec["verdict"]["note"] = "纳入 125 例患者的试验报告了组间差异 [E1]。"
        self.assertIn("verdict.note", self.errors())
        self.spec["verdict"]["note"] = "纳入 125 例患者的研究报告了随访结果 [E2]。"
        self.assertEqual(self.errors(), [])

    def test_followup_cannot_inherit_a_different_endpoint_or_time(self):
        path = self.raw / "raw.json"
        doc = json.loads(path.read_text())
        doc["items"][0]["abstract"] = (
            "Of 455 patients, 302 were assigned to the intervention. "
            "At 2 years, recurrence-free survival was noninferior. "
            "At 5 years overall survival was similar. "
            "At 3 years noninferiority was not shown for overall survival."
        )
        path.write_text(json.dumps(doc))
        for claim in ("五年总生存达到非劣效标准 [E1]。", "2 年总生存非劣效 [E1]。",
                      "5 年随机非劣效确认 [E1][E2]。", "2 年无复发生存非劣效 [E2]。",
                      "5-year overall survival was noninferior [E1].", "3 年总生存达到非劣效标准 [E1]。"):
            self.spec["verdict"]["note"] = claim
            self.assertIn("verdict.note", self.errors())
        self.spec["verdict"]["note"] = "2 年无复发生存达到非劣效标准 [E1]。5 年总生存率相近 [E1]。"
        self.assertEqual(self.errors(), [])
        self.spec["verdict"]["note"] = "3 年无复发生存率未达到非劣效标准 [E1]。"
        self.assertEqual(self.errors(), [])
        self.spec["evidence"][0]["implication"] += "已证实 5 年总生存非劣效。"
        self.assertIn("evidence[1].implication", self.errors())
        theme = self.spec["synthesis"]["themes"][0]
        theme["takeaways"] = ["五年总生存非劣效 [E1]。"]
        self.assertIn("synthesis.themes[1].takeaways[1]", self.errors())

    def test_search_preserves_numeric_comparisons(self):
        s = bear_search._strip_markup("<jats:p>P<0.001 and BMI<=40</jats:p> n>10 &lt;i&gt;RFS&lt;/i&gt;")
        self.assertEqual(s, "P<0.001 and BMI<=40 n>10 RFS")
