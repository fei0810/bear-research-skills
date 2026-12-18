"""Plain references keep stable links and close reading metadata."""
import os
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, os.environ.get("BEAR_TEST_SCRIPTS", str(Path(__file__).resolve().parents[1] / "shared/scripts")))
import bear_render as renderer


class NumericCitations(unittest.TestCase):
    def test_grouped_citations_unique_even_when_ids_share_a_suffix(self):
        ids = {"sc-1": 1, "sp-1": 2, "ct-1": 3}
        prose = renderer._inline_md_to_html("结论[sc-1][sp-1][sc-1]。", set(ids))
        footer = "".join(renderer._tok(i) for i in ids)
        rendered = renderer._citation_html(
            '<article class="theme-card">' + prose + '<div class="theme-refs">' + footer + '</div></article>', ids)
        self.assertEqual(re.sub("<[^>]*>", "", rendered), "结论[1, 2]。另见 [3]")
        for key, n in ids.items():
            self.assertEqual(rendered.count(f'href="#{key}" aria-label="文献 {n}">{n}</a>'), 1)
        self.assertNotIn("theme-refs", rendered)

    def test_preserve_code_urls_and_scientific_numbers(self):
        ids = {"E2": 1, "E1": 2, "E3": 3}
        text = "HR10.62[E2][E1] 1E3 `[E1]` https://example.com/E1 [E1](https://example.com/E2)"
        self.assertEqual(renderer._citation_markdown(text, ids), text.replace("[E2][E1]", "[1, 2]"))
        self.assertEqual(renderer._citation_markdown("### E2. Author\n| E1 | Data |", ids), "### [1]. Author\n| [2] | Data |")
        self.assertEqual(renderer._citation_html('<span class="eid-chip">E1</span>', ids),
                         '<span class="ref-number">[2]</span>')
