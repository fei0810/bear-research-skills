#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""
Deterministic, single-source-of-truth HTML/Markdown/BibTeX renderer for bear-research-skills.

Architecture (Bear Editorial System v2):
- Pure Python 3.9+ stdlib, offline zero-CDN HTML/CSS/SVG/JS output.
- Two orthogonal visual channels:
    1. Hue = 5 semantic evidence roles (--obs cobalt, --tes emerald double-rule,
       --conj amber dashed, --lac slate 45deg hatch, --con crimson) + paper/ink neutrals.
    2. Skill identity = 24x24 linear SVG sigil + 3px low-chroma masthead accent stripe.
- Single-source TOKENS dict -> Light / Dark / Auto / Print CSS + WCAG contrast check.
- Shared <details class="folio"> evidence/evolve dossier component across all 9 skills.
- Linear visualizations in HTML CSS Grid / percentage tracks (1280px & 390px overflow-free);
  polar radar and concept constellation in bounded SVG with _SvgLayout AABB collision guard.
"""

from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import hashlib
import html
import io
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import urlparse


BEAR_VERSION = "1.2.0"

# ---------------------------------------------------------------------------
# 1. Design Tokens, Skill Registry, SVG Sigils & WCAG Contrast Verification
# ---------------------------------------------------------------------------

TOKENS: dict[str, dict[str, str]] = {
    "light": {
        "canvas": "#f8f9fb",
        "paper": "#ffffff",
        "surface": "#f7f8fa",
        "rule": "#e5e7eb",
        "rule-2": "#d1d5db",
        "ink": "#111827",
        "ink-2": "#4b5563",
        "ink-3": "#646d7a",
        "obs": "#1f4fd1",
        "tes": "#0b7a50",
        "conj": "#945400",
        "lac": "#525c6a",
        "con": "#b3261e",
    },
    "dark": {
        "canvas": "#0d1016",
        "paper": "#131720",
        "surface": "#191e29",
        "rule": "#272e3b",
        "rule-2": "#384152",
        "ink": "#eceff4",
        "ink-2": "#a9b2c0",
        "ink-3": "#8c96a6",
        "obs": "#8aabff",
        "tes": "#5fd3a2",
        "conj": "#f0b45a",
        "lac": "#a6b0bf",
        "con": "#ff8f84",
    },
}

# Preserve existing SKILL_THEMES public keys + add unified tint_light/tint_dark/sigil/sections.
SKILL_THEMES: dict[str, dict[str, Any]] = {
    "bear-support": {
        "name": "证据阶梯报告",
        "label": "SUPPORT EVIDENCE LADDER",
        "fill": "#eaf4f0",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#5f7a68",
        "tint_dark": "#93b39e",
        "folio_title": "支持文献深度精读",
        "sigil": (
            '<path d="M5 18h6M5 12h10M5 6h14M17 14v5M14.5 16.5L17 19l2.5-2.5"/>'
        ),
    },
    "bear-counter": {
        "name": "反证五维对抗报告",
        "label": "COUNTER THREAT MATRIX",
        "fill": "#fbefec",
        "ink_light": "#b3261e",
        "ink_dark": "#ff8f84",
        "tint_light": "#8a5f5c",
        "tint_dark": "#c29690",
        "folio_title": "反对文献深度精读",
        "sigil": (
            '<path d="M12 3.5l7.5 3.2v5.6c0 4.5-3.1 7.9-7.5 9.2-4.4-1.3-7.5-4.7-7.5-9.2V6.7z"/>'
            '<path d="M9.5 9.5l5 5M14.5 9.5l-5 5"/>'
        ),
    },
    "bear-scoop": {
        "name": "极坐标查重与重叠度雷达",
        "label": "SCOOP NOVELTY RADAR",
        "fill": "#edf3f9",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#5d6f8f",
        "tint_dark": "#9aaacb",
        "folio_title": "分层撞车候选深度精读",
        "sigil": (
            '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/>'
            '<path d="M12 12l5.8-5.8"/>'
        ),
    },
    "bear-map": {
        "name": "概念邻域知识星图",
        "label": "CONCEPT NEIGHBOR CONSTELLATION",
        "fill": "#ecf4f4",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#557b7e",
        "tint_dark": "#8fb5b8",
        "folio_title": "邻域支撑文献深度精读",
        "sigil": (
            '<circle cx="12" cy="12" r="2.8"/>'
            '<circle cx="5.5" cy="6.5" r="1.8"/><circle cx="18.5" cy="6.5" r="1.8"/>'
            '<circle cx="6.5" cy="18" r="1.8"/><circle cx="18" cy="18" r="1.8"/>'
            '<path d="M9.8 10.3L6.9 7.8M14.2 10.3l2.9-2.5M10.1 14L7.7 16.5M14.1 13.8l2.5 2.8"/>'
        ),
    },
    "bear-trace": {
        "name": "演进脉络时间脊线",
        "label": "EVOLUTIONARY LINEAGE SPINE",
        "fill": "#faf2ea",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#82704f",
        "tint_dark": "#c0ad8a",
        "folio_title": "历史脉络关键文献精读",
        "sigil": (
            '<path d="M6.5 4.5v15"/><circle cx="6.5" cy="6.5" r="2"/>'
            '<circle cx="6.5" cy="12" r="2"/><circle cx="6.5" cy="17.5" r="2"/>'
            '<path d="M10.5 6.5h7M10.5 12h8.5M10.5 17.5h5.5"/>'
        ),
    },
    "bear-review": {
        "name": "正反双侧天平仲裁",
        "label": "BILATERAL EVIDENCE AUDIT",
        "fill": "#f4f1f8",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#6f6488",
        "tint_dark": "#aaa0c4",
        "folio_title": "全量证据卡片深度精读",
        "sigil": (
            '<path d="M12 4.5v15M6.5 19.5h11M5 7.5h14"/>'
            '<path d="M5 7.5l-2.2 5.2h4.4zM19 7.5l-2.2 5.2h4.4z"/>'
        ),
    },
    "bear-onboard": {
        "name": "跨界冷启动双维全景导航",
        "label": "DUAL-AXIS DOMAIN ONBOARDING",
        "fill": "#eef3f8",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#58758f",
        "tint_dark": "#93afc9",
        "folio_title": "核心文献卡片精读",
        "sigil": (
            '<circle cx="12" cy="12" r="8.5"/>'
            '<polygon points="15.2,8.8 10.6,10.6 8.8,15.2 13.4,13.4"/>'
        ),
    },
    "bear-propose": {
        "name": "三阶段开题可行性压力评审",
        "label": "THREE-STAGE PROPOSAL STRESS TEST",
        "fill": "#f2f5ea",
        "ink_light": "#0b7a50",
        "ink_dark": "#5fd3a2",
        "tint_light": "#6f7650",
        "tint_dark": "#a9b088",
        "folio_title": "全量验证文献深度精读",
        "sigil": (
            '<path d="M4.5 6.5h4.5v4.5H4.5zM9.8 11.5h4.5V16H9.8zM15 6.5h4.5v4.5H15z"/>'
            '<path d="M6.8 11v2.8h3M14.3 13.8h3V11"/>'
        ),
    },
    "bear-paper-evolve": {
        "name": "预印本到正式发表演化审计",
        "label": "PREPRINT-TO-PUBLICATION AUDIT",
        "fill": "#f7f3eb",
        "ink_light": "#1f4fd1",
        "ink_dark": "#8aabff",
        "tint_light": "#7d6273",
        "tint_dark": "#b998ab",
        "folio_title": "演化文献逐篇档案",
        "sigil": (
            '<circle cx="5.5" cy="12" r="2.3"/><circle cx="12" cy="12" r="2.3"/><circle cx="18.5" cy="12" r="2.3"/>'
            '<path d="M7.8 12h1.9M14.3 12h1.9"/>'
        ),
    },
}

EVOLVE_STAGES = [
    ("published_confirmed", "已正式发表"),
    ("accepted_signal", "已录用先行"),
    ("preprint_updated", "预印本迭代"),
    ("post_acceptance_preprint", "录用后归档"),
    ("preprint_only", "初版未变"),
    ("candidate_upgrade", "疑似改名待核"),
    ("withdrawn_or_retracted", "公开撤稿"),
]

EVOLVE_STAGE_ALIASES = {
    "published": "已正式发表",
    "accepted_in_press": "已录用 / 待刊",
    "under_review": "评审 / 迭代中",
}

EVOLVE_REVIEW_AXES = [
    ("claim_calibration", "主张收敛"),
    ("added_baselines", "补基线/新引"),
    ("added_ablations", "补消融/图表"),
    ("method_rigor", "方法/局限补丁"),
    ("narrative_pivot", "叙事重构"),
]

EVOLVE_DIFF_LABELS = {
    "fulltext_diff": "全文 HTML/TeX/XML 结构化 Diff",
    "abstract_and_refs_diff": "摘要与参考文献差集 Diff",
    "abstract_refs": "摘要与参考文献差集 Diff",
    "metadata_only": "双端仅元数据（无开放全文可比对）",
    "single_snapshot": "单版本快照（无早期对照）",
}

COUNTER_AXES = [
    ("contradiction", "直接矛盾"),
    ("boundary", "边界条件"),
    ("alternative", "替代解释"),
    ("method", "方法批评"),
    ("replication", "复制失败"),
]

SCOOP_LAYERS = [
    ("direct", "直接撞车"),
    ("method_twin", "方法孪生"),
    ("problem_twin", "问题孪生"),
    ("neighbor", "邻居"),
]


def _hex_to_luminance(hex_color: str) -> float:
    s = hex_color.strip().lstrip("#")
    if len(s) != 6:
        return 0.5
    vals = []
    for i in (0, 2, 4):
        c = int(s[i : i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _hex_to_luminance(fg_hex)
    l2 = _hex_to_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _verify_token_contrasts() -> list[dict[str, str]]:
    """Verify WCAG AA (>= 4.5:1) for every ink and semantic color on paper & surface."""
    failures: list[dict[str, str]] = []
    checked_keys = ("ink", "ink-2", "ink-3", "obs", "tes", "conj", "lac", "con")
    for mode in ("light", "dark"):
        pal = TOKENS[mode]
        for bg_key in ("paper", "surface"):
            bg = pal[bg_key]
            for fg_key in checked_keys:
                fg = pal[fg_key]
                cr = _contrast_ratio(fg, bg)
                if cr < 4.5:
                    failures.append({
                        "field": f"TOKENS.{mode}.{fg_key}",
                        "error": f"WCAG AA contrast failure: {mode}.{fg_key} ({fg}) vs {bg_key} ({bg}) = {cr:.2f}:1 (< 4.5:1)",
                        "fix": "Adjust token luminance in TOKENS dict",
                    })
    return failures


# ---------------------------------------------------------------------------
# 2. Text, Normalization, BibTeX & Raw-Record Helpers
# ---------------------------------------------------------------------------


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _clean(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val)).strip()


def _norm_doi(val: Any) -> str:
    s = _clean(val).lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if s.startswith(prefix):
            s = s[len(prefix) :]
    return s


def _norm_title(val: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _clean(val).lower()).strip()


def _safe_url(url: str) -> str:
    s = _clean(url)
    if not s:
        return ""
    p = urlparse(s)
    return s if p.scheme in ("http", "https") else ""


def _inline_md_to_html(text: str, valid_eids: set[str]) -> str:
    if not text:
        return ""
    raw = str(text)
    tokens: list[str] = []

    def _stash(html_frag: str) -> str:
        idx = len(tokens)
        tokens.append(html_frag)
        return f"\x00T{idx}T\x00"

    def _repl_link(m: re.Match[str]) -> str:
        url = _safe_url(m.group(2))
        label = _esc(m.group(1))
        return _stash(f'<a href="{_esc(url)}" target="_blank" rel="noopener">{label}</a>') if url else label

    def _repl_eid(m: re.Match[str]) -> str:
        eid = m.group(1)
        return _stash(f'<a class="eref" href="#{eid}">{eid}</a>') if eid in valid_eids else m.group(0)

    def _repl_code(m: re.Match[str]) -> str:
        return _stash(f"<code>{_esc(m.group(1))}</code>")

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _repl_link, raw)
    s = re.sub(r"`([^`]+)`", _repl_code, s)
    s = re.sub(r"\[?(E\d+)\]?", _repl_eid, s)
    s = _esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    for idx, frag in enumerate(tokens):
        s = s.replace(f"\x00T{idx}T\x00", frag)
    return s


def _split_authors(authors: str) -> list[str]:
    s = _clean(authors)
    if not s:
        return []
    if ";" in s or re.search(r"\s+and\s+", s, flags=re.I):
        return [p.strip() for p in re.split(r"\s*;\s*|\s+and\s+", s, flags=re.I) if p.strip()]
    if "," in s:
        comma_parts = [p.strip() for p in s.split(",") if p.strip()]
        if len(comma_parts) == 2 and len(comma_parts[0].split()) == 1 and len(comma_parts[1].split()) <= 2:
            return [s]
        return comma_parts
    return [s]


def _extract_surname(author_token: str) -> str:
    t = _clean(author_token)
    if not t:
        return "Unknown"
    if "," in t:
        return t.split(",", 1)[0].strip() or "Unknown"
    toks = t.split()
    return toks[-1].rstrip(",") if toks else t


def _short_authors(authors: str) -> str:
    parts = _split_authors(authors)
    if not parts:
        return "Unknown"
    surname = _extract_surname(parts[0])
    if len(parts) == 1:
        return surname
    if len(parts) == 2:
        if parts[1].lower() in ("et al.", "et al", "others"):
            return f"{surname} et al."
        return f"{surname} & {_extract_surname(parts[1])}"
    return f"{surname} et al."


def _escape_bib(text: str) -> str:
    return (
        _clean(text)
        .replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("&", "\\&")
        .replace("%", "\\%")
    )


_PREPRINT_DOI_PREFIXES = (
    "10.48550/arxiv.",
    "10.1101/",
    "10.26434/chemrxiv",
    "10.21203/rs.",
    "10.20944/preprints",
    "10.31219/osf.io",
    "10.31234/osf.io",
    "10.2139/ssrn.",
)


def _is_preprint_doi(val: str) -> bool:
    d = _norm_doi(val)
    return bool(d) and d.startswith(_PREPRINT_DOI_PREFIXES)


def _build_bib_entry(raw_item: dict[str, Any], key: str) -> str:
    existing = _clean(raw_item.get("bib") or raw_item.get("bibtex"))
    if existing and existing.startswith("@"):
        return re.sub(r"^(@\w+\{)[^,]+,", rf"\1{key},", existing, count=1)

    title = _clean(raw_item.get("title"))
    authors = _clean(raw_item.get("authors"))
    year = _clean(raw_item.get("year"))
    raw_venue = _clean(raw_item.get("venue"))
    venue = re.sub(r"\s*\((?:Oral|Spotlight|Poster|Notable|Award)\)\s*$", "", raw_venue, flags=re.IGNORECASE).strip()
    doi = _norm_doi(raw_item.get("doi"))
    url = _safe_url(raw_item.get("url"))
    arxiv_id = _clean(raw_item.get("arxiv_id"))

    v_low = venue.lower()
    is_preprint = bool(raw_item.get("is_preprint")) or not venue or v_low in {"arxiv", "biorxiv", "medrxiv", "chemrxiv", "corr", "preprint"} or v_low.startswith(("arxiv", "biorxiv", "medrxiv"))
    if is_preprint:
        entry_type = "misc"
    elif any(k in v_low for k in ("proceedings", "conference", "neurips", "icml", "iclr", "cvpr", "iccv", "eccv", "acl", "emnlp", "aaai", "ijcai", "kdd", "sigir", "colm", "mlsys", "workshop", "symposium")):
        entry_type = "inproceedings"
    else:
        entry_type = "article"

    doi_for_entry = "" if (entry_type != "misc" and _is_preprint_doi(doi)) else doi

    lines = [f"@{entry_type}{{{key},"]
    if title:
        lines.append(f"  title = {{{_escape_bib(title)}}},")
    if authors:
        a_parts = _split_authors(authors)
        lines.append(f"  author = {{{_escape_bib(' and '.join(a_parts) if a_parts else authors)}}},")
    if year:
        lines.append(f"  year = {{{_escape_bib(year)}}},")
    if entry_type == "inproceedings" and venue:
        lines.append(f"  booktitle = {{{_escape_bib(venue)}}},")
    elif entry_type == "article" and venue:
        lines.append(f"  journal = {{{_escape_bib(venue)}}},")
    elif venue:
        lines.append(f"  howpublished = {{{_escape_bib(venue)}}},")
    if doi_for_entry:
        lines.append(f"  doi = {{{doi_for_entry}}},")
    if arxiv_id:
        lines.append(f"  eprint = {{{_escape_bib(arxiv_id)}}},")
        lines.append("  archivePrefix = {arXiv},")
    if url:
        lines.append(f"  url = {{{url}}},")
    if len(lines) > 1 and lines[-1].endswith(","):
        lines[-1] = lines[-1][:-1]
    lines.append("}")
    return "\n".join(lines)


def _unique_bib_key(raw_item: dict[str, Any], used_keys: set[str], idx: int) -> str:
    parts = _split_authors(_clean(raw_item.get("authors")))
    raw_surname = _extract_surname(parts[0]) if parts else "ref"
    surname = re.sub(r"[^a-z0-9]", "", raw_surname.lower()) or f"ref{idx}"
    year = re.sub(r"[^0-9]", "", _clean(raw_item.get("year")))[:4] or "0000"
    stop = {"a", "an", "the", "of", "for", "and", "in", "on", "to", "with", "via", "by", "from"}
    words = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in _clean(raw_item.get("title")).split()]
    first_word = next((w for w in words if w and w not in stop), f"p{idx}")
    base = f"{surname}{year}{first_word}"
    key = base
    suffix_ord = ord("b")
    while key in used_keys:
        key = f"{base}{chr(suffix_ord)}"
        suffix_ord += 1
    used_keys.add(key)
    return key


def load_raw_index(raw_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_ref: dict[str, dict[str, Any]] = {}
    queries_meta: dict[str, dict[str, Any]] = {}
    if not raw_dir.exists():
        return by_ref, queries_meta

    for path in sorted(raw_dir.glob("*.json")):
        if path.name == "report_spec.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and ("items" in data or "results" in data):
            raw_items = data.get("items") if "items" in data else (data.get("results") or [])
            qid = _clean(data.get("query_id")) or path.stem
            queries_meta[qid] = {
                "query_id": qid,
                "query": _clean(data.get("query")),
                "backend_used": _clean(data.get("backend_used") or data.get("backend")),
                "mode": _clean(data.get("mode")),
                "count": int(data.get("count") or len(raw_items or [])),
                "status": _clean(data.get("status") or "ok"),
                "retrieved_at": _clean(data.get("retrieved_at")),
                "paid_usage": data.get("paid_usage") if isinstance(data.get("paid_usage"), dict) else None,
                "extra_meta": data.get("extra_meta") if isinstance(data.get("extra_meta"), dict) else None,
            }
            items = raw_items or []
        elif isinstance(data, list):
            items = data
        else:
            continue

        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue
            item_id = _clean(item.get("item_id")) or f"{path.stem}:{idx}"
            item.setdefault("item_id", item_id)
            by_ref[item_id] = item
            doi = _norm_doi(item.get("doi"))
            if doi:
                by_ref[doi] = item
            arx = _clean(item.get("arxiv_id")).lower()
            if arx:
                by_ref[f"arxiv:{arx}"] = item
            nt = _norm_title(item.get("title"))
            if nt:
                by_ref[f"title:{nt}"] = item
    return by_ref, queries_meta


def classify_scoop_axes(axes: dict[str, Any]) -> str:
    """Deterministic 4-axis collision classifier without score-gap dead zones."""
    p = int(axes.get("problem", axes.get("p", 0)))
    m = int(axes.get("method", axes.get("m", 0)))
    c = int(axes.get("conclusion", axes.get("c", 0)))
    s = int(axes.get("setting", axes.get("s", 0)))
    total = p + m + c + s
    if total >= 7 and p >= 1 and m >= 1 and c >= 1:
        return "direct"
    if m == 2 and p <= 1:
        return "method_twin"
    if p == 2 and m <= 1:
        return "problem_twin"
    if m == 2 and p == 2:
        return "direct" if c >= 1 else "problem_twin"
    return "neighbor"


# ---------------------------------------------------------------------------
# 3. Validation & Hydration (Honest Missing Data, Zero Silent Fabrication)
# ---------------------------------------------------------------------------


def _normalize_stance(ev: dict[str, Any], kind: str, cat: str) -> str:
    raw_st = _clean(ev.get("stance")).lower()
    if raw_st in ("support", "pro", "supporting"):
        return "support"
    if raw_st in ("counter", "con", "oppose", "opposing", "against", "threat"):
        return "counter"
    if raw_st in ("neutral", "mixed"):
        return "neutral"
    ph = _clean(ev.get("phase")).lower()
    if ph == "support":
        return "support"
    if ph == "counter":
        return "counter"
    if cat in {k for k, _ in COUNTER_AXES}:
        return "counter"
    kl = kind.lower()
    if kl in ("support", "supporting", "pro"):
        return "support"
    if kl in ("counter", "contra", "oppose", "anti", "threat", "contradict", "contradiction"):
        return "counter"
    if kl in ("direct", "partial", "indirect"):
        return "support"
    return "unclassified"


def validate_and_hydrate(
    spec: dict[str, Any], raw_dir: Path, allow_minimal: bool = False
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    skill = _clean(spec.get("skill"))
    if skill not in SKILL_THEMES:
        errors.append({"field": "skill", "error": f"Unknown skill '{skill}'", "fix": f"Use one of {', '.join(SKILL_THEMES)}"})

    topic = _clean(spec.get("topic"))
    if not topic:
        errors.append({"field": "topic", "error": "Missing topic", "fix": "Provide non-empty topic string"})

    raw_by_ref, raw_queries = load_raw_index(raw_dir)
    if not raw_by_ref and spec.get("evidence"):
        errors.append({"field": "raw_dir", "error": f"No raw search JSON items found in {raw_dir}", "fix": "Run bear_search.py writing to --raw-dir first"})

    hydrated_evidence: list[dict[str, Any]] = []
    seen_eids: set[str] = set()
    used_bib_keys: set[str] = set()

    for idx, ev in enumerate(spec.get("evidence") or [], start=1):
        eid = _clean(ev.get("id")) or f"E{idx}"
        if eid in seen_eids:
            errors.append({"field": f"evidence[{idx}].id", "error": f"Duplicate evidence ID '{eid}'", "fix": "Ensure unique E1, E2, ..."})
        seen_eids.add(eid)

        ref = _clean(ev.get("ref"))
        raw_item = None
        if ref:
            raw_item = (
                raw_by_ref.get(ref)
                or raw_by_ref.get(_norm_doi(ref))
                or raw_by_ref.get(f"arxiv:{ref.lower().removeprefix('arxiv:')}")
                or raw_by_ref.get(f"title:{_norm_title(ref)}")
            )
        if raw_item is None and ev.get("doi"):
            raw_item = raw_by_ref.get(_norm_doi(ev.get("doi")))
        if raw_item is None:
            errors.append({
                "field": f"evidence[{idx}].ref",
                "error": f"Reference '{ref or ev.get('doi')}' not found in raw search JSON files",
                "fix": "Set ref to exact item_id (e.g. 'q1:1') or DOI from raw search output",
            })
            continue

        bib_key = _unique_bib_key(raw_item, used_bib_keys, idx)
        bib_entry = _build_bib_entry(raw_item, bib_key)
        authors_full = _clean(raw_item.get("authors"))
        year = _clean(raw_item.get("year"))
        authors_year = f"{_short_authors(authors_full)} {year}".strip()

        scoop_axes = ev.get("axes")
        scoop_layer = _clean(ev.get("scoop_layer"))
        if not scoop_layer and isinstance(scoop_axes, dict):
            scoop_layer = classify_scoop_axes(scoop_axes)

        # Honest missing-level policy: never silently promote missing level to 2.
        level_val = ev.get("level")
        strength_map = {"strong": 3, "high": 3, "direct": 3, "medium": 2, "mid": 2, "partial": 2, "weak": 1, "low": 1, "indirect": 1}
        if level_val is None:
            st_raw = _clean(ev.get("strength")).lower()
            if st_raw in strength_map:
                level_num = strength_map[st_raw]
                level_explicit = True
            else:
                level_num = 0
                level_explicit = False
                warnings.append({"field": f"evidence[{idx}].level", "warning": f"Evidence '{eid}' missing explicit level/strength; rendered as 未分级 (0)"})
        else:
            try:
                level_num = max(1, min(3, int(level_val)))
                level_explicit = True
            except (TypeError, ValueError):
                level_num = 0
                level_explicit = False
                warnings.append({"field": f"evidence[{idx}].level", "warning": f"Evidence '{eid}' has non-integer level '{level_val}'; rendered as 未分级"})

        level_label = _clean(ev.get("level_label")) or ({3: "强", 2: "中", 1: "弱", 0: "未分级"}[level_num])

        study_design = _clean(ev.get("study_design"))
        key_findings = [_clean(x) for x in (ev.get("key_findings") or []) if _clean(x)]
        implication = _clean(ev.get("implication"))

        if not allow_minimal:
            if len(study_design) < 12:
                errors.append({"field": f"evidence[{idx}].study_design", "error": f"Evidence '{eid}' missing substantive study_design (>= 12 chars)", "fix": "Describe cohort size, model system, assay/benchmark or review scope"})
            if len(key_findings) < 2:
                errors.append({"field": f"evidence[{idx}].key_findings", "error": f"Evidence '{eid}' requires >= 2 concrete key_findings bullets", "fix": "Add 2-4 specific findings or mechanisms grounded in the paper abstract"})
            if len(implication) < 45:
                errors.append({"field": f"evidence[{idx}].implication", "error": f"Evidence '{eid}' missing detailed implication (>= 45 chars)", "fix": "Explain relevance to user's topic, boundary conditions, and citation guidance"})

        raw_cites = raw_item.get("citations")
        citations_val = int(raw_cites) if isinstance(raw_cites, (int, float)) and raw_cites >= 0 else None

        raw_evolve = raw_item.get("evolve") if isinstance(raw_item.get("evolve"), dict) else None
        agent_evolve = ev.get("evolve_analysis") if isinstance(ev.get("evolve_analysis"), dict) else (ev.get("evolve") if isinstance(ev.get("evolve"), dict) else {})
        verified_pts = [_clean(x) for x in (agent_evolve.get("verified_review_points") or []) if _clean(x)]
        inferred_pts: list[str] = []
        structured_inferred: list[dict[str, Any]] = []
        for raw_pt in (agent_evolve.get("inferred_reviewer_pushback") or []):
            if isinstance(raw_pt, dict):
                hyp = _clean(raw_pt.get("hypothesis") or raw_pt.get("text"))
                if not hyp:
                    continue
                grs = [_clean(g) for g in (raw_pt.get("grounds") or []) if _clean(g)]
                riv = _clean(raw_pt.get("rival"))
                inferred_pts.append(hyp)
                structured_inferred.append({"hypothesis": hyp, "grounds": grs, "rival": riv})
            else:
                hyp = _clean(raw_pt)
                if hyp:
                    inferred_pts.append(hyp)
                    structured_inferred.append({"hypothesis": hyp, "grounds": [], "rival": ""})

        raw_axes = agent_evolve.get("modified_axes") or {}
        if isinstance(raw_axes, list):
            axes_map = {str(k): "observed" for k in raw_axes}
        elif isinstance(raw_axes, dict):
            axes_map = {str(k): _clean(v) for k, v in raw_axes.items() if _clean(v)}
        else:
            axes_map = {}

        if skill == "bear-paper-evolve":
            if not raw_evolve:
                errors.append({"field": f"evidence[{idx}].ref", "error": f"Evidence '{eid}' missing raw evolve metadata (use bear_evolve.py outputs in --raw-dir)", "fix": "Run bear_evolve.py to populate raw evolve records"})
            else:
                rtier = raw_evolve.get("review_evidence_tier")
                dtier = raw_evolve.get("diff_tier")
                if verified_pts and rtier != "verified_review_record":
                    errors.append({
                        "field": f"evidence[{idx}].evolve_analysis.verified_review_points",
                        "error": f"Evidence '{eid}' claims verified_review_points, but raw review_evidence_tier is '{rtier}'",
                        "fix": "Move analytical inferences to inferred_reviewer_pushback; verified_review_points is allowed only when OpenReview/transparent peer review text was extracted",
                    })
                if dtier in ("single_snapshot", "metadata_only") and axes_map:
                    errors.append({
                        "field": f"evidence[{idx}].evolve_analysis.modified_axes",
                        "error": f"Evidence '{eid}' has diff_tier='{dtier}' (no observable revision diff to derive axes from)",
                        "fix": "Clear modified_axes for single_snapshot / metadata_only entries instead of fabricating revision axes",
                    })

        merged_evolve = None
        if raw_evolve is not None or agent_evolve:
            merged_evolve = dict(raw_evolve or {})
            merged_evolve["observed_summary"] = _clean(agent_evolve.get("observed_summary"))
            merged_evolve["verified_review_points"] = verified_pts
            merged_evolve["inferred_reviewer_pushback"] = inferred_pts
            merged_evolve["inferred_structured"] = structured_inferred
            merged_evolve["modified_axes"] = axes_map

        raw_item_id = _clean(raw_item.get("item_id"))
        qid_derived = raw_item_id.split(":")[0] if ":" in raw_item_id else ""
        query_id = _clean(ev.get("query_id")) or qid_derived
        if not query_id:
            warnings.append({"field": f"evidence[{idx}].query_id", "warning": f"Evidence '{eid}' has no query_id or colon-delimited raw item_id"})

        raw_kind = _clean(ev.get("kind"))
        if skill == "bear-paper-evolve":
            kind_val = (merged_evolve or {}).get("lifecycle_stage") or raw_kind or "unclassified"
        else:
            kind_val = raw_kind or "unclassified"
            if kind_val == "unclassified" and skill in ("bear-support", "bear-review", "bear-map"):
                warnings.append({"field": f"evidence[{idx}].kind", "warning": f"Evidence '{eid}' missing explicit kind; rendered as 'unclassified'"})

        category_val = _clean(ev.get("category"))
        if category_val == "methodology":
            category_val = "method"
        stance_val = _normalize_stance(ev, kind_val, category_val)

        hydrated_evidence.append({
            "id": eid,
            "ref": ref or raw_item_id,
            "bib_key": bib_key,
            "bib": bib_entry,
            "title": _clean(raw_item.get("title")),
            "authors": authors_full,
            "authors_year": authors_year,
            "year": year,
            "venue": _clean(raw_item.get("venue")),
            "doi": _norm_doi(raw_item.get("doi")),
            "pmid": _clean(raw_item.get("pmid")),
            "arxiv_id": _clean(raw_item.get("arxiv_id")),
            "url": _safe_url(raw_item.get("url")) or (f"https://doi.org/{_norm_doi(raw_item.get('doi'))}" if raw_item.get("doi") else ""),
            "source": _clean(raw_item.get("source")),
            "citations": citations_val,
            "is_preprint": bool(raw_item.get("is_preprint")),
            "abstract_en": _clean(raw_item.get("abstract")),
            "tldr_en": _clean(raw_item.get("tldr")),
            "abstract_zh": _clean(ev.get("abstract_zh")),
            "kind": kind_val,
            "category": category_val,
            "stance": stance_val,
            "level": level_num,
            "level_explicit": level_explicit,
            "level_label": level_label,
            "relation": _clean(ev.get("relation")),
            "study_design": study_design,
            "key_findings": key_findings,
            "implication": implication,
            "response": _clean(ev.get("response")),
            "query_id": query_id,
            "claim_ids": [str(c) for c in (ev.get("claim_ids") or [])],
            "primary": bool(ev.get("primary")),
            "phase": _clean(ev.get("phase")),
            "scoop_layer": scoop_layer or "unclassified",
            "angle_index": int(ev.get("angle_index", 0)),
            "axes": scoop_axes if isinstance(scoop_axes, dict) else None,
            "evolve": merged_evolve,
        })

    # Hydrate synthesis
    raw_syn = spec.get("synthesis") or {}
    syn_overview = [_clean(p) for p in (raw_syn.get("overview") or []) if _clean(p)]
    syn_themes = []
    for th in (raw_syn.get("themes") or []):
        if not isinstance(th, dict):
            continue
        syn_themes.append({
            "title": _clean(th.get("title")),
            "tag": _clean(th.get("tag")),
            "analysis": _clean(th.get("analysis")),
            "takeaways": [_clean(x) for x in (th.get("takeaways") or []) if _clean(x)],
            "eids": [_clean(x) for x in (th.get("eids") or []) if _clean(x)],
        })
    hydrated_syn = {
        "title": _clean(raw_syn.get("title")) or "研究进展综合评述与专题脉络",
        "overview": syn_overview,
        "themes": syn_themes,
    }

    # Hydrate actions
    hydrated_actions = []
    for a in (spec.get("actions") or []):
        if not isinstance(a, dict):
            continue
        hydrated_actions.append({
            "priority": _clean(a.get("priority")),
            "scene": _clean(a.get("scene")),
            "action": _clean(a.get("action")),
            "detail": _clean(a.get("detail")),
            "steps": [_clean(s) for s in (a.get("steps") or []) if _clean(s)],
            "basis": _clean(a.get("basis")),
        })

    # Hydrate research directions
    hydrated_dirs = []
    for d_item in (spec.get("research_directions") or []):
        if not isinstance(d_item, dict):
            continue
        hydrated_dirs.append({
            "title": _clean(d_item.get("title")),
            "type": _clean(d_item.get("type")),
            "rationale": _clean(d_item.get("rationale")),
            "approach": _clean(d_item.get("approach")),
            "pitfall": _clean(d_item.get("pitfall")),
            "eids": [_clean(x) for x in (d_item.get("eids") or []) if _clean(x)],
        })

    # Richness lint checks when evidence exists
    if hydrated_evidence and not allow_minimal:
        if len(syn_overview) < 2 or any(len(p) < 80 for p in syn_overview):
            errors.append({"field": "synthesis.overview", "error": "Requires >= 2 narrative overview paragraphs (each >= 80 chars)", "fix": "Synthesize cross-paper progression, consensus, and gaps with inline [E*] citations"})
        if len(syn_themes) < 2 or any(len(th["analysis"]) < 80 or not th["title"] for th in syn_themes):
            errors.append({"field": "synthesis.themes", "error": "Requires >= 2 thematic blocks (each with title and analysis >= 80 chars)", "fix": "Add skill-tailored thematic breakdowns referencing [E*] evidence"})
        if len(hydrated_actions) < 2 or any(len(a["detail"]) < 45 for a in hydrated_actions):
            errors.append({"field": "actions", "error": "Requires >= 2 detailed action playbook items (each with detail >= 45 chars)", "fix": "Provide actionable next steps with execution details and [E*] basis"})
        if len(hydrated_dirs) < 2 or any(not d_item["rationale"] or not d_item["approach"] for d_item in hydrated_dirs):
            errors.append({"field": "research_directions", "error": "Requires >= 2 future research directions (each with rationale and approach)", "fix": "Propose literature-grounded open research topics, approach paths, and pitfalls"})

    # Merge query ledger from spec + raw metadata
    hydrated_queries: list[dict[str, Any]] = []
    spec_queries = spec.get("queries") or []
    if spec_queries:
        for i, q in enumerate(spec_queries, start=1):
            qid = _clean(q.get("id")) or f"q{i}"
            rm = raw_queries.get(qid, {})
            adopted = sum(1 for e in hydrated_evidence if e["query_id"] == qid)
            hydrated_queries.append({
                "id": qid,
                "label": _clean(q.get("label")) or qid,
                "query": _clean(q.get("query")) or rm.get("query") or "",
                "query_original": _clean(q.get("query_original")),
                "backend": _clean(q.get("backend")) or rm.get("backend_used") or "open",
                "mode": _clean(q.get("mode")) or rm.get("mode") or "",
                "status": _clean(q.get("status")) or rm.get("status") or "ok",
                "result_count": int(q.get("result_count") if q.get("result_count") is not None else rm.get("count", 0)),
                "useful_count": int(q.get("useful_count") if q.get("useful_count") is not None else adopted),
                "note": _clean(q.get("note")),
                "phase": _clean(q.get("phase")),
                "retrieved_at": rm.get("retrieved_at") or "",
                "paid_usage": rm.get("paid_usage") or None,
            })
    else:
        for qid, rm in raw_queries.items():
            adopted = sum(1 for e in hydrated_evidence if e["query_id"] == qid)
            hydrated_queries.append({
                "id": qid,
                "label": qid,
                "query": rm.get("query", ""),
                "query_original": "",
                "backend": rm.get("backend_used", "open"),
                "mode": rm.get("mode", ""),
                "status": rm.get("status", "ok"),
                "result_count": rm.get("count", 0),
                "useful_count": adopted,
                "note": "",
                "phase": "",
                "retrieved_at": rm.get("retrieved_at", ""),
                "paid_usage": rm.get("paid_usage") or None,
            })

    backends = sorted({q["backend"] for q in hydrated_queries if q.get("backend")})
    paid_searches = sum(int((q.get("paid_usage") or {}).get("searches_used") or 0) for q in hydrated_queries)
    paid_extracts = sum(int((q.get("paid_usage") or {}).get("extracts_used") or 0) for q in hydrated_queries)
    wl_deltas: list[dict[str, Any]] = []
    bib_rows: list[dict[str, Any]] = []
    paid_calls: list[dict[str, Any]] = []
    for qm in hydrated_queries:
        ex = raw_queries.get(qm["id"], {}).get("extra_meta") or {}
        for d_it in (ex.get("deltas") or []):
            if isinstance(d_it, dict):
                wl_deltas.append(d_it)
        for r_it in (ex.get("rows") or []):
            if isinstance(r_it, dict):
                bib_rows.append(r_it)
        for c_it in ((qm.get("paid_usage") or {}).get("calls") or []):
            if isinstance(c_it, dict):
                paid_calls.append(c_it)
    ops = spec.get("evolve_ops") if isinstance(spec.get("evolve_ops"), dict) else {}
    if ops.get("watchlist_deltas"):
        wl_deltas = list(ops["watchlist_deltas"])
    if ops.get("bib_upgrade_rows"):
        bib_rows = list(ops["bib_upgrade_rows"])

    hydrated = dict(spec)
    hydrated["skill"] = skill
    hydrated["topic"] = topic
    hydrated["evidence"] = hydrated_evidence
    hydrated["queries"] = hydrated_queries
    hydrated["synthesis"] = hydrated_syn
    hydrated["actions"] = hydrated_actions
    hydrated["research_directions"] = hydrated_dirs
    hydrated["search_backends"] = backends or ["unknown"]
    hydrated["paid_usage_summary"] = {"searches_used": paid_searches, "extracts_used": paid_extracts, "calls": paid_calls}
    hydrated["evolve_extra"] = {"watchlist_deltas": wl_deltas, "bib_upgrade_rows": bib_rows}
    hydrated["generated_at"] = _clean(spec.get("generated_at")) or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hydrated["date"] = _clean(spec.get("date")) or dt.date.today().isoformat()

    if not allow_minimal and hydrated_evidence:
        style_errs, style_warns = _lint_prose_style(hydrated, hydrated_evidence, hydrated_syn, hydrated_actions, hydrated_dirs)
        errors.extend(style_errs)
        warnings.extend(style_warns)

    hydrated["_warnings"] = warnings
    return hydrated, errors


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

_PROSE_TYPOS: dict[str, str] = {
    "阀值": "阈值",
    "布署": "部署",
    "做为": "作为",
    "回朔": "回溯",
    "反回": "返回",
    "以经": "已经",
    "既使": "即使",
    "即然": "既然",
}

_PROSE_BANNED_JARGON: dict[str, str] = {
    "赋能": "写明给谁提供什么具体能力",
    "抓手": "直接写具体方法或指标",
    "组合拳": "直接列出具体步骤",
    "护城河": "写明具体技术壁垒或门槛",
    "飞轮": "写明具体正反馈过程",
    "势能": "删去空词，写具体趋势数据",
    "心智": "删去营销词",
    "一站式": "写明包含哪些具体环节",
    "拉通": "写明关联了哪些数据或流程",
    "颗粒度": "写明细化到哪一级（如按章节/按样本）",
    "落盘": "改为「保存到本地文件」",
    "收口": "改为「确定边界 / 完成收敛」",
    "透传": "改为「原样传递」",
    "兜底": "改为「备选方案 / 失败后降级处理」",
    "坐实": "改为「经实测确认 / 证实」",
    "撞墙早退": "改为「报错中止」",
    "词元": "统一写作 Token",
    "计费点": "写具体计费单位",
}

_PROSE_CLICHES = (
    "值得注意的是",
    "综上所述",
    "不难发现",
    "众所周知",
    "毋庸置疑",
    "总而言之",
)

_PROSE_SOFT_WARNINGS: dict[str, str] = {
    "鲁棒性": "除非作为控制论/统计学专业术语，否则建议改写为「面对异常输入或跨数据集时的稳定性」",
    "范式转移": "建议直写具体研究方法或实验标准发生了什么变化",
    "解耦": "非硬件/架构耦合场景建议改写为「彼此独立 / 互不干扰」",
}


def _strip_non_prose(text: str) -> str:
    s = _clean(text)
    s = re.sub(r"`[^`]+`", " ", s)
    s = re.sub(r"https?://[^\s)\]>\"']+", " ", s)
    s = re.sub(r"\[E\d+\]", " ", s)
    # Strip quoted long English paper/section titles (>20 ASCII chars) from prose scanning
    s = re.sub(r'"[A-Za-z0-9\s:;,.?!\'()\-/]{20,}"', " ", s)
    return s


def _count_cjk(text: str) -> int:
    return len(_CJK_RE.findall(text or ""))


def _collect_prose_fields(
    spec: dict[str, Any],
    hydrated_evidence: list[dict[str, Any]],
    hydrated_syn: dict[str, Any],
    hydrated_actions: list[dict[str, Any]],
    hydrated_dirs: list[dict[str, Any]],
) -> list[tuple[str, str, int]]:
    """Return (field_path, text, min_cjk_required) for authored narrative fields."""
    out: list[tuple[str, str, int]] = []
    verdict = spec.get("verdict") or {}
    if isinstance(verdict.get("tri"), list) and len(verdict["tri"]) == 3:
        for i, tc in enumerate(verdict["tri"]):
            if _clean(tc.get("title")):
                out.append((f"verdict.tri[{i}].title", _clean(tc["title"]), 2))
            if _clean(tc.get("note")):
                out.append((f"verdict.tri[{i}].note", _clean(tc["note"]), 4))
    else:
        if _clean(verdict.get("title")):
            out.append(("verdict.title", _clean(verdict["title"]), 2))
        if _clean(verdict.get("note")):
            out.append(("verdict.note", _clean(verdict["note"]), 4))

    for i, p in enumerate(hydrated_syn.get("overview") or [], start=1):
        out.append((f"synthesis.overview[{i}]", p, 15))
    for i, th in enumerate(hydrated_syn.get("themes") or [], start=1):
        if th.get("analysis"):
            out.append((f"synthesis.themes[{i}].analysis", th["analysis"], 15))

    for i, ev in enumerate(hydrated_evidence, start=1):
        if ev.get("relation"):
            out.append((f"evidence[{i}].relation", ev["relation"], 4))
        if ev.get("study_design"):
            out.append((f"evidence[{i}].study_design", ev["study_design"], 6))
        for j, kf in enumerate(ev.get("key_findings") or [], start=1):
            out.append((f"evidence[{i}].key_findings[{j}]", kf, 4))
        if ev.get("implication"):
            out.append((f"evidence[{i}].implication", ev["implication"], 15))
        if ev.get("response"):
            out.append((f"evidence[{i}].response", ev["response"], 6))
        evo = ev.get("evolve") or {}
        if evo.get("observed_summary"):
            out.append((f"evidence[{i}].evolve_analysis.observed_summary", evo["observed_summary"], 8))
        for j, cj in enumerate(evo.get("inferred_structured") or [], start=1):
            if cj.get("hypothesis"):
                out.append((f"evidence[{i}].evolve_analysis.inferred_reviewer_pushback[{j}]", cj["hypothesis"], 6))

    for i, a in enumerate(hydrated_actions, start=1):
        if a.get("action"):
            out.append((f"actions[{i}].action", a["action"], 2))
        if a.get("detail"):
            out.append((f"actions[{i}].detail", a["detail"], 12))

    for i, d_item in enumerate(hydrated_dirs, start=1):
        if d_item.get("title"):
            out.append((f"research_directions[{i}].title", d_item["title"], 2))
        if d_item.get("rationale"):
            out.append((f"research_directions[{i}].rationale", d_item["rationale"], 10))
        if d_item.get("approach"):
            out.append((f"research_directions[{i}].approach", d_item["approach"], 8))
    return out


def _lint_prose_style(
    spec: dict[str, Any],
    hydrated_evidence: list[dict[str, Any]],
    hydrated_syn: dict[str, Any],
    hydrated_actions: list[dict[str, Any]],
    hydrated_dirs: list[dict[str, Any]],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Enforce Chinese default + plain-Chinese STE prose rules unless lang=='en' is explicitly requested."""
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    lang = _clean(spec.get("lang")).lower() or "zh"
    if lang == "en":
        return errors, warnings

    fields = _collect_prose_fields(spec, hydrated_evidence, hydrated_syn, hydrated_actions, hydrated_dirs)
    non_zh_fields: list[str] = []
    for fpath, txt, min_cjk in fields:
        clean_p = _strip_non_prose(txt)
        if _count_cjk(txt) < min_cjk:
            non_zh_fields.append(fpath)

        for typo, fix in _PROSE_TYPOS.items():
            if typo in clean_p:
                errors.append({"field": fpath, "error": f"中文常见错词「{typo}」", "fix": f"请核对并改为「{fix}」"})

        for word, hint in _PROSE_BANNED_JARGON.items():
            if word in clean_p:
                errors.append({"field": fpath, "error": f"禁用汇报黑话/内部俚语「{word}」", "fix": f"请说人话：{hint}"})

        for cliche in _PROSE_CLICHES:
            if cliche in clean_p:
                errors.append({"field": fpath, "error": f"禁用零信息过渡套话「{cliche}」", "fix": "直接删去套话，直写具体事实、条件或结论"})

        for clause in re.split(r"[。！？；\n]+", clean_p):
            c_len = _count_cjk(clause)
            if c_len > 95:
                errors.append({
                    "field": fpath,
                    "error": f"单句过长（含 {c_len} 汉字，超过 95 字硬上限）",
                    "fix": "按 STE 简明表达拆为 2–3 个清晰短句（建议每句 35–55 汉字），先写事实，再写条件与影响",
                })
            elif c_len > 70:
                warnings.append({"field": fpath, "warning": f"单句较长（{c_len} 汉字），建议核查是否可拆短以提高可读性"})

        if "——" in clean_p:
            warnings.append({"field": fpath, "warning": "正文含中文破折号「——」，建议改用冒号、括号或两个短句"})

        for soft_w, soft_h in _PROSE_SOFT_WARNINGS.items():
            if soft_w in clean_p:
                warnings.append({"field": fpath, "warning": f"谨慎用词「{soft_w}」：{soft_h}"})

    if non_zh_fields:
        sample = ", ".join(non_zh_fields[:4]) + (f" 等 {len(non_zh_fields)} 处" if len(non_zh_fields) > 4 else "")
        errors.insert(0, {
            "field": "lang",
            "error": (
                f"Default report language is Simplified Chinese even when input is an English paper title, DOI, or keyword; "
                f"found English-only prose in {sample}"
            ),
            "fix": (
                "Rewrite all analytical fields (verdict, synthesis, study_design, key_findings, implication, actions, research_directions) "
                "in natural Simplified Chinese (keep paper titles, proper nouns, metrics, and Original Abstract in English). "
                "Set \"lang\": \"en\" ONLY when the user explicitly asked for an English report."
            ),
        })
    return errors, warnings


# ---------------------------------------------------------------------------
# 4. SVG Layout Guard & Polar/Constellation Renderers
# ---------------------------------------------------------------------------


def _text_visual_width(text: str, font_px: float = 13.0) -> float:
    w = 0.0
    for ch in text:
        if ord(ch) > 127:
            w += font_px * 1.04
        elif ch in "ilI.,:;!'|()[] ":
            w += font_px * 0.36
        else:
            w += font_px * 0.62
    return w


def _wrap_label_lines(text: str, max_units: float = 10.5) -> list[str]:
    clean = _clean(text)
    if not clean:
        return [""]
    lines: list[str] = []
    cur = ""
    cur_u = 0.0
    for ch in clean:
        u = 1.0 if ord(ch) > 127 else 0.56
        if cur and (cur_u + u > max_units):
            if " " in cur and ord(ch) <= 127:
                head, tail = cur.rsplit(" ", 1)
                if head:
                    lines.append(head)
                    cur = tail + ch
                    cur_u = sum(1.0 if ord(c) > 127 else 0.56 for c in cur)
                    continue
            lines.append(cur.rstrip())
            cur = ch.lstrip()
            cur_u = sum(1.0 if ord(c) > 127 else 0.56 for c in cur)
        else:
            cur += ch
            cur_u += u
    if cur:
        lines.append(cur.strip())
    if len(lines) > 2:
        last = lines[1]
        if len(last) > 2:
            last = last[:-1] + "…"
        lines = [lines[0], last]
    return lines


def _ray_rect_edge(cx: float, cy: float, tx: float, ty: float, rw: float, rh: float) -> tuple[float, float]:
    dx, dy = tx - cx, ty - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return cx, cy
    sx = (rw / 2.0) / abs(dx) if abs(dx) > 1e-6 else 1e9
    sy = (rh / 2.0) / abs(dy) if abs(dy) > 1e-6 else 1e9
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


class _SvgLayout:
    """Tracks positioned AABB rectangles in SVG viewBox space to detect/resolve collisions."""

    def __init__(self, width: float, height: float, pad: float = 4.0) -> None:
        self.width = width
        self.height = height
        self.pad = pad
        self.boxes: list[tuple[float, float, float, float, str]] = []

    def _hits(self, x1: float, y1: float, x2: float, y2: float) -> bool:
        if x1 < 4 or y1 < 4 or x2 > self.width - 4 or y2 > self.height - 4:
            return True
        p = self.pad
        for bx1, by1, bx2, by2, _ in self.boxes:
            if not (x2 + p <= bx1 or x1 - p >= bx2 or y2 + p <= by1 or y1 - p >= by2):
                return True
        return False

    def reserve(self, x1: float, y1: float, x2: float, y2: float, tag: str) -> None:
        self.boxes.append((x1, y1, x2, y2, tag))

    def place_centered(
        self, cx: float, cy: float, w: float, h: float, tag: str, rings: int = 8
    ) -> tuple[float, float]:
        hw, hh = w / 2.0, h / 2.0
        for ring in range(rings):
            step = ring * 10.0
            candidates = [(0.0, 0.0)] if ring == 0 else [
                (step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step),
                (step * 0.72, -step * 0.72), (-step * 0.72, -step * 0.72),
                (step * 0.72, step * 0.72), (-step * 0.72, step * 0.72),
            ]
            for ox, oy in candidates:
                tx = max(hw + 6.0, min(self.width - hw - 6.0, cx + ox))
                ty = max(hh + 6.0, min(self.height - hh - 6.0, cy + oy))
                if not self._hits(tx - hw, ty - hh, tx + hw, ty + hh):
                    self.boxes.append((tx - hw, ty - hh, tx + hw, ty + hh, tag))
                    return tx, ty
        tx = max(hw + 6.0, min(self.width - hw - 6.0, cx))
        ty = max(hh + 6.0, min(self.height - hh - 6.0, cy))
        self.boxes.append((tx - hw, ty - hh, tx + hw, ty + hh, tag))
        return tx, ty

    def collisions(self) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for i in range(len(self.boxes)):
            ax1, ay1, ax2, ay2, atag = self.boxes[i]
            for j in range(i + 1, len(self.boxes)):
                bx1, by1, bx2, by2, btag = self.boxes[j]
                if not (ax2 <= bx1 or ax1 >= bx2 or ay2 <= by1 or ay1 >= by2):
                    out.append((atag, btag))
        return out


def render_svg_constellation(
    map_data: dict[str, Any],
    evidence: list[dict[str, Any]],
    is_onboard: bool = False,
    layout_errors: list[tuple[str, str]] | None = None,
) -> str:
    W, H = 840.0, 510.0
    cx, cy = W / 2.0, H / 2.0
    center = map_data.get("center") or {}
    neighbors = (map_data.get("neighbors") or [])[:8]
    hub_nodes = {str(h) for h in (map_data.get("hub_node_ids") or [])}
    valid_eids = {e["id"] for e in evidence}
    n = len(neighbors)
    layout = _SvgLayout(W, H, pad=6.0)

    c_lines = _wrap_label_lines(center.get("label") or "核心主题", max_units=9.5)
    cw = max(144.0, min(206.0, max(_text_visual_width(l, 14.5) for l in c_lines) + 34.0))
    ch = 44.0 + (len(c_lines) - 1) * 18.0
    layout.reserve(cx - cw / 2.0, cy - ch / 2.0, cx + cw / 2.0, cy + ch / 2.0, "center")

    nodes: list[dict[str, Any]] = []
    for idx, nb in enumerate(neighbors):
        angle = -math.pi / 2.0 + (2.0 * math.pi * idx / max(1, n))
        rx, ry = 285.0, 178.0
        nx = cx + rx * math.cos(angle)
        ny = cy + ry * math.sin(angle)
        lines = _wrap_label_lines(nb.get("label") or f"邻域{idx + 1}", max_units=9.5)
        nw = max(122.0, min(180.0, max(_text_visual_width(l, 13.0) for l in lines) + 28.0))
        nh = 44.0 + (len(lines) - 1) * 18.0
        px, py = layout.place_centered(nx, ny, nw, nh, f"N{idx + 1}")
        eids = [e for e in (nb.get("eids") or []) if e in valid_eids]
        rel = _clean(nb.get("relation") or "相关")
        strength = _clean(nb.get("strength")).lower()
        nodes.append({
            "idx": idx + 1,
            "nx": px,
            "ny": py,
            "nw": nw,
            "nh": nh,
            "lines": lines,
            "relation": rel[:12] + ("…" if len(rel) > 12 else ""),
            "eids": eids,
            "is_hub": is_onboard and (f"N{idx + 1}" in hub_nodes or bool(nb.get("is_hub"))),
            "strength": strength,
            "unanchored": len(eids) == 0,
        })

    edge_svg: list[str] = []
    pill_svg: list[str] = []
    for nd in nodes:
        sx, sy = _ray_rect_edge(cx, cy, nd["nx"], nd["ny"], cw + 4.0, ch + 4.0)
        ex, ey = _ray_rect_edge(nd["nx"], nd["ny"], cx, cy, nd["nw"] + 4.0, nd["nh"] + 4.0)
        if nd["unanchored"]:
            sw = 1.4
            stroke = "var(--conj)"
            dash = ' stroke-dasharray="4 3"'
        else:
            sw = 2.6 if (nd["strength"] == "strong" or len(nd["eids"]) >= 2) else (1.8 if len(nd["eids"]) == 1 else 1.2)
            stroke = "var(--obs)" if len(nd["eids"]) >= 2 else "var(--rule-2)"
            dash = ""
        edge_svg.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{stroke}" stroke-width="{sw}"{dash}/>')

        t = 0.50 if nd["idx"] % 2 == 1 else 0.42
        mx = sx + (ex - sx) * t
        my = sy + (ey - sy) * t
        pw = max(62.0, _text_visual_width(nd["relation"], 11.0) + 18.0)
        ph = 21.0
        pmx, pmy = layout.place_centered(mx, my, pw, ph, f"pill-N{nd['idx']}")
        pill_stroke = "var(--conj)" if nd["unanchored"] else "var(--rule-2)"
        pill_svg.append(
            f'<g class="cx-relpill"><rect x="{pmx - pw / 2:.1f}" y="{pmy - ph / 2:.1f}" width="{pw:.1f}" height="{ph}" rx="10.5" '
            f'fill="var(--paper)" stroke="{pill_stroke}" stroke-width="1"/>'
            f'<text x="{pmx:.1f}" y="{pmy + 3.6:.1f}" text-anchor="middle" font-size="11" fill="var(--ink-2)">{_esc(nd["relation"])}</text></g>'
        )

    node_svg: list[str] = []
    for nd in nodes:
        x0, y0 = nd["nx"] - nd["nw"] / 2.0, nd["ny"] - nd["nh"] / 2.0
        stroke = "var(--ink)" if nd["is_hub"] else ("var(--conj)" if nd["unanchored"] else ("var(--obs)" if nd["eids"] else "var(--rule-2)"))
        sw = 2.4 if nd["is_hub"] else (1.5 if nd["eids"] or nd["unanchored"] else 1.1)
        dash = ' stroke-dasharray="4 3"' if nd["unanchored"] else ""
        if len(nd["lines"]) == 1:
            txt_svg = f'<text class="cx-lbl" x="{nd["nx"]:.1f}" y="{nd["ny"] - 1:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="var(--ink)">{_esc(nd["lines"][0])}</text>'
        else:
            txt_svg = (
                f'<text class="cx-lbl" x="{nd["nx"]:.1f}" y="{nd["ny"] - 12:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="var(--ink)">{_esc(nd["lines"][0])}</text>'
                f'<text class="cx-lbl" x="{nd["nx"]:.1f}" y="{nd["ny"] + 4:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="var(--ink)">{_esc(nd["lines"][1])}</text>'
            )
        sub = f"N{nd['idx']} · " + (", ".join(nd["eids"][:2]) if nd["eids"] else "未锚定文献")
        sub_col = "var(--obs)" if nd["eids"] else "var(--conj)"
        node_svg.append(
            f'<a href="#N{nd["idx"]}" class="cx-node">'
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{nd["nw"]:.1f}" height="{nd["nh"]:.1f}" rx="8" '
            f'fill="var(--paper)" stroke="{stroke}" stroke-width="{sw}"{dash}/>'
            f'{txt_svg}'
            f'<text class="cx-num" x="{nd["nx"]:.1f}" y="{nd["ny"] + nd["nh"] / 2 - 8:.1f}" text-anchor="middle" font-size="10.5" font-weight="600" fill="{sub_col}">{_esc(sub)}</text>'
            f'<text class="cx-num-only" x="{nd["nx"]:.1f}" y="{nd["ny"] + 5:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{sub_col}">N{nd["idx"]}</text>'
            f'</a>'
        )

    cx0, cy0 = cx - cw / 2.0, cy - ch / 2.0
    if len(c_lines) == 1:
        c_txt = f'<text x="{cx:.1f}" y="{cy + 5:.1f}" text-anchor="middle" font-size="14.5" font-weight="700" fill="var(--paper)">{_esc(c_lines[0])}</text>'
    else:
        c_txt = (
            f'<text x="{cx:.1f}" y="{cy - 4:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="var(--paper)">{_esc(c_lines[0])}</text>'
            f'<text x="{cx:.1f}" y="{cy + 15:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="var(--paper)">{_esc(c_lines[1])}</text>'
        )
    center_svg = f'<rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="10" fill="var(--ink)"/>{c_txt}'

    if layout_errors is not None:
        layout_errors.extend(layout.collisions())

    legend_bits = [
        '<span><i class="lg-dot" style="background:var(--obs)"></i>实线为已锚定文献（粗细示关联篇数）</span>',
        '<span><i class="lg-dot" style="border:1.5px dashed var(--conj);background:transparent"></i>琥珀虚线为未锚定推测邻域</span>',
    ]
    if is_onboard:
        legend_bits.append('<span><i class="lg-dot" style="border:2px solid var(--ink);background:var(--paper)"></i>加粗墨框为跨域枢纽概念</span>')

    return (
        f'<div class="svg-wrap"><svg class="bear-svg cx-svg" viewBox="0 0 {int(W)} {int(H)}" role="img" aria-label="概念知识星图">'
        f'{"".join(edge_svg)}{"".join(pill_svg)}{"".join(node_svg)}{center_svg}'
        f'</svg><div class="cap">{"".join(legend_bits)}</div></div>'
    )


def render_svg_radar(
    scoop_data: dict[str, Any],
    evidence: list[dict[str, Any]],
    quiet_angles: list[int] | None = None,
    layout_errors: list[tuple[str, str]] | None = None,
) -> str:
    W, H = 430.0, 420.0
    cx, cy = 215.0, 210.0
    R_OUT = 134.0
    angles = (scoop_data.get("angles") or ["方向一", "方向二", "方向三", "方向四", "方向五", "方向六"])[:6]
    k = max(3, len(angles))
    rings = [42.0, 88.0, R_OUT]  # inner (direct), mid (method/problem twin), outer (neighbor)
    ring_colors = {"direct": "var(--con)", "method_twin": "var(--obs)", "problem_twin": "var(--conj)", "neighbor": "var(--lac)", "unclassified": "var(--lac)"}
    quiet_set = set(quiet_angles or [])

    ev_by_angle: dict[int, list[dict[str, Any]]] = {i: [] for i in range(k)}
    for ev in evidence:
        aidx = int(ev.get("angle_index", 0)) % k
        ev_by_angle[aidx].append(ev)

    layout = _SvgLayout(W, H, pad=4.0)
    layout.reserve(cx - 26, cy - 26, cx + 26, cy + 26, "radar-core")

    parts: list[str] = [
        # Subtle core zone tint (6%) + hatched zero-hit wedges only
        f'<circle cx="{cx}" cy="{cy}" r="{rings[0]}" fill="var(--con)" fill-opacity="0.06" stroke="none"/>',
    ]

    for i in range(k):
        a0 = -math.pi / 2.0 + (2.0 * math.pi * (i - 0.5) / k)
        a1 = -math.pi / 2.0 + (2.0 * math.pi * (i + 0.5) / k)
        x1, y1 = cx + R_OUT * math.cos(a0), cy + R_OUT * math.sin(a0)
        x2, y2 = cx + R_OUT * math.cos(a1), cy + R_OUT * math.sin(a1)
        wedge_d = f"M {cx} {cy} L {x1:.1f} {y1:.1f} A {R_OUT} {R_OUT} 0 0 1 {x2:.1f} {y2:.1f} Z"
        hits = ev_by_angle.get(i) or []
        if not hits:
            parts.append(f'<path d="{wedge_d}" fill="url(#bear-hatch)" fill-opacity="0.65"/>')
        if i in quiet_set:
            parts.append(f'<path d="{wedge_d}" fill="none" stroke="var(--ink)" stroke-width="2" stroke-dasharray="5 3"/>')

    for r in rings:
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="var(--rule-2)" stroke-width="1" stroke-dasharray="3 3"/>')

    for i, ang_lbl in enumerate(angles):
        a = -math.pi / 2.0 + (2.0 * math.pi * i / k)
        ex, ey = cx + R_OUT * math.cos(a), cy + R_OUT * math.sin(a)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="var(--rule)" stroke-width="1"/>')
        lx = cx + (R_OUT + 28.0) * math.cos(a)
        ly = cy + (R_OUT + 24.0) * math.sin(a)
        lbl_str = str(ang_lbl)[:10] + ("…" if len(str(ang_lbl)) > 10 else "")
        lw = max(48.0, _text_visual_width(lbl_str, 11.0) + 12.0)
        plx, ply = layout.place_centered(lx, ly, lw, 18.0, f"ang-{i}")
        is_q = i in quiet_set
        fw = "700" if is_q else "500"
        col = "var(--ink)" if is_q else "var(--ink-2)"
        parts.append(f'<text x="{plx:.1f}" y="{ply + 3.5:.1f}" text-anchor="middle" font-size="11" font-weight="{fw}" fill="{col}">{_esc(lbl_str)}</text>')

    parts.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="var(--ink)"/><text x="{cx}" y="{cy + 4:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--paper)">选题</text>')

    for idx_e, ev in enumerate(evidence):
        aidx = int(ev.get("angle_index", idx_e)) % k
        layer = ev.get("scoop_layer") or "neighbor"
        base_r = {"direct": 30.0, "method_twin": 66.0, "problem_twin": 76.0, "neighbor": 112.0}.get(layer, 118.0)
        same_ang = ev_by_angle[aidx]
        pos_in_ang = same_ang.index(ev) if ev in same_ang else 0
        offset_a = ((pos_in_ang - (len(same_ang) - 1) / 2.0) * 0.14) if len(same_ang) > 1 else 0.0
        a = -math.pi / 2.0 + (2.0 * math.pi * aidx / k) + offset_a
        dx = cx + base_r * math.cos(a)
        dy = cy + base_r * math.sin(a)
        col = ring_colors.get(layer, "var(--lac)")
        parts.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="4.8" fill="{col}" stroke="var(--paper)" stroke-width="1.5"/>')
        pw = 26.0 if len(ev["id"]) <= 2 else 32.0
        px, py = layout.place_centered(dx + 14.0 * math.cos(a), dy + 14.0 * math.sin(a), pw, 16.0, f"pt-{ev['id']}")
        parts.append(
            f'<a href="#{_esc(ev["id"])}"><rect x="{px - pw / 2:.1f}" y="{py - 8:.1f}" width="{pw:.1f}" height="16" rx="8" '
            f'fill="var(--paper)" stroke="{col}" stroke-width="1.2"/>'
            f'<text x="{px:.1f}" y="{py + 3.4:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="{col}">{_esc(ev["id"])}</text></a>'
        )

    if layout_errors is not None:
        layout_errors.extend(layout.collisions())

    cap_bits = [
        '<span><i class="lg-dot" style="background:var(--con)"></i>内环 直接重叠</span>',
        '<span><i class="lg-dot" style="background:var(--obs)"></i>中环 方法同构</span>',
        '<span><i class="lg-dot" style="background:var(--conj)"></i>中环 问题重叠</span>',
        '<span><i class="lg-dot" style="background:var(--lac)"></i>外环 近邻</span>',
        '<span><i class="lg-dot hatch"></i>斜纹 零命中扇区</span>',
    ]
    if quiet_set:
        cap_bits.append('<span><i class="lg-dot" style="border:2px dashed var(--ink);background:transparent"></i>粗虚线框 建议切入安静区</span>')
    return (
        f'<div class="radar-wrap"><svg class="bear-svg" viewBox="0 0 {int(W)} {int(H)}" role="img" aria-label="撞车极坐标雷达图">'
        f'{"".join(parts)}</svg><div class="cap">{"".join(cap_bits)}</div></div>'
    )


# ---------------------------------------------------------------------------
# 5. Evolve Data Models, Text Diffs & HTML Percentage Diagrams
# ---------------------------------------------------------------------------


def _truncate_label(text: str, max_chars: int = 34) -> str:
    s = _clean(text)
    if len(s) <= max_chars:
        return s
    return s[: max_chars - 1].rstrip() + "…"


def _parse_iso_date(val: Any) -> dt.date | None:
    s = _clean(val)
    if not s:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def _evolve_bounds(
    v1n: int | None,
    fn: int | None,
    added: list[str] | None,
    removed: list[str] | None = None,
    added_total: int | None = None,
    removed_total: int | None = None,
) -> dict[str, int | None]:
    """Compute exact or arithmetic lower-bound churn stats from counts and itemized lists."""
    a_shown = len(added or [])
    r_shown = len(removed or []) if removed is not None else 0
    a_lb_in = int(added_total) if isinstance(added_total, int) and added_total >= a_shown else a_shown
    r_lb_in = (int(removed_total) if isinstance(removed_total, int) and removed_total >= r_shown else r_shown) if removed is not None else 0
    if v1n is None or fn is None:
        return {"v1": v1n, "fin": fn, "a": a_shown, "r": r_shown if removed is not None else None, "add_lb": a_lb_in, "rem_lb": r_lb_in, "unlisted": max(0, a_lb_in - a_shown)}
    kept_ub = max(0, min(v1n - r_lb_in, fn - a_lb_in))
    add_lb = max(a_lb_in, fn - kept_ub)
    rem_lb = max(r_lb_in, v1n - kept_ub)
    unlisted = max(0, (add_lb - a_shown) + (rem_lb - r_shown))
    return {
        "v1": v1n,
        "fin": fn,
        "a": a_shown,
        "r": r_shown if removed is not None else None,
        "add_lb": add_lb,
        "rem_lb": rem_lb,
        "unlisted": unlisted,
    }


def _parse_abs_snippet(s: str) -> tuple[str, str, str]:
    txt = _clean(s)
    m = re.match(r"^(?:\[|\【)?([+\-~]|新增|删改|改动|added|removed|changed)(?:\]|\】)?\s*:?\s*(.*)$", txt, re.I)
    if m:
        tag = m.group(1)
        body = m.group(2)
        if tag in ("+", "新增", "added"):
            return "+", "新增", body
        if tag in ("-", "删改", "removed"):
            return "-", "删去", body
        return "~", "微调", body
    return "~", "摘要变动", txt


def _title_word_diff(a: str, b: str) -> list[tuple[str, str]]:
    wa = a.split()
    wb = b.split()
    # Simple LCS word diff
    la, lb = len(wa), len(wb)
    dp = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la - 1, -1, -1):
        for j in range(lb - 1, -1, -1):
            dp[i][j] = 1 + dp[i + 1][j + 1] if wa[i].lower() == wb[j].lower() else max(dp[i + 1][j], dp[i][j + 1])
    out: list[tuple[str, str]] = []
    i = j = 0
    while i < la and j < lb:
        if wa[i].lower() == wb[j].lower():
            out.append(("eq", wb[j]))
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            out.append(("del", wa[i]))
            i += 1
        else:
            out.append(("ins", wb[j]))
            j += 1
    while i < la:
        out.append(("del", wa[i]))
        i += 1
    while j < lb:
        out.append(("ins", wb[j]))
        j += 1
    return out


def _derive_evolve_conjectures(m: dict[str, Any]) -> list[dict[str, Any]]:
    """Return explicit conjectures only; never invent filler prose when no delta exists."""
    evo = m["evo"]
    if evo.get("review_evidence_tier") == "verified_review_record":
        return []
    structured = evo.get("inferred_structured") or []
    if structured:
        return [
            {
                "hypothesis": _clean(item.get("hypothesis")),
                "grounds": [_clean(g) for g in (item.get("grounds") or []) if _clean(g)],
                "rival": _clean(item.get("rival")),
            }
            for item in structured
            if _clean(item.get("hypothesis"))
        ]
    d = evo.get("diff") or {}
    out: list[dict[str, Any]] = []
    if d.get("sections_added"):
        out.append({
            "hypothesis": f"正文增补独立章节（{'、'.join(d['sections_added'][:3])}），通常对应审稿人对实验边界或消融完整性的追问。",
            "grounds": [f"实测新增章节：{', '.join(d['sections_added'][:4])}"],
            "rival": "亦可能是作者定稿前的常规补充与结构梳理。",
        })
    if d.get("added_references") or (d.get("added_references_count") or 0) >= 3:
        cnt = d.get("added_references_total") or d.get("added_references_count") or len(d.get("added_references") or [])
        out.append({
            "hypothesis": f"终版新增 {cnt} 处引用，常见于回应“漏引同期/相关工作”的定位质疑。",
            "grounds": [f"新增引文条目：{'; '.join((d.get('added_references') or [])[:3])}"] if d.get("added_references") else [f"新增参考文献 {cnt} 处"],
            "rival": "亦可能是投稿期新近见刊论文的正常补引。",
        })
    fig_v1, fig_fin = d.get("captions_v1_count"), d.get("captions_final_count")
    if isinstance(fig_v1, int) and isinstance(fig_fin, int) and fig_fin > fig_v1:
        out.append({
            "hypothesis": f"图表数量由 {fig_v1} 增至 {fig_fin}，指向审稿人要求补做定量可视化或案例误差分析。",
            "grounds": [f"图表变化：{fig_v1} → {fig_fin}"],
            "rival": "或为期刊排版阶段对复合图表的拆图调整。",
        })
    return out


def _build_evolve_models(evidence: list[dict[str, Any]], generated_date: str) -> tuple[list[dict[str, Any]], dt.date]:
    today = _parse_iso_date(generated_date) or dt.date.today()
    models: list[dict[str, Any]] = []
    for e in evidence:
        evo = e.get("evolve") or {}
        d = evo.get("diff") or {}
        stage = _clean(evo.get("lifecycle_stage")) or _clean(e.get("kind")) or "preprint_only"
        vc = int(evo.get("version_count") or evo.get("preprint_version_count") or len(evo.get("preprint_versions") or []) or (1 if evo.get("preprint_id") else 0))
        latest_v = _clean(evo.get("preprint_latest_version")) or (f"v{vc}" if vc else "")

        v1_date = _parse_iso_date(evo.get("preprint_v1_date"))
        lat_date = _parse_iso_date(evo.get("preprint_latest_date")) if vc >= 2 else None
        v_dates: list[tuple[str, dt.date]] = []
        raw_versions = evo.get("dated_versions") or evo.get("preprint_versions") or []
        undated_from_list = 0
        for row in raw_versions:
            if not isinstance(row, dict):
                continue
            v_lbl = _clean(row.get("version"))
            v_dt = _parse_iso_date(row.get("date"))
            if v_dt:
                v_dates.append((v_lbl or f"v{len(v_dates) + 1}", v_dt))
            else:
                undated_from_list += 1
        if not v_dates:
            if v1_date:
                v_dates.append(("v1", v1_date))
            if lat_date and lat_date != v1_date:
                v_dates.append((latest_v or f"v{vc}", lat_date))
        v_dates.sort(key=lambda x: x[1])
        first_preprint_dt = v_dates[0][1] if v_dates else v1_date
        last_preprint_dt = lat_date or (v_dates[-1][1] if v_dates else first_preprint_dt)

        if isinstance(evo.get("undated_intermediate_count"), int):
            undated_cnt = max(0, int(evo["undated_intermediate_count"]))
        elif undated_from_list:
            undated_cnt = undated_from_list
        elif vc > len(v_dates) and first_preprint_dt:
            undated_cnt = max(0, vc - len(v_dates))
        else:
            undated_cnt = 0

        formal_dt = _parse_iso_date(evo.get("formal_date"))
        if formal_dt is None and not evo.get("formal_date_missing") and stage in ("published_confirmed", "published") and evo.get("formal_year"):
            try:
                formal_dt = dt.date(int(str(evo["formal_year"])[:4]), 7, 1)
            except ValueError:
                formal_dt = None

        cal_end = formal_dt or last_preprint_dt or first_preprint_dt or today
        d_lat = (last_preprint_dt - first_preprint_dt).days if (last_preprint_dt and first_preprint_dt and vc >= 2) else None
        d_for = (formal_dt - first_preprint_dt).days if (formal_dt and first_preprint_dt) else None
        raw_p_days = evo.get("preprint_revision_days") if isinstance(evo.get("preprint_revision_days"), int) else d_lat
        raw_l_days = evo.get("publication_lag_days") if isinstance(evo.get("publication_lag_days"), int) else d_for

        anchor = _clean(evo.get("iteration_anchor"))
        if anchor not in ("publication", "latest_preprint", "single_snapshot"):
            anchor = "publication" if raw_l_days is not None else ("latest_preprint" if raw_p_days is not None else "single_snapshot")

        if anchor == "publication" and raw_l_days is not None:
            span_days = int(raw_l_days)
            span_label = f"{span_days}d · v1→出版"
        elif anchor == "latest_preprint" and raw_p_days is not None:
            span_days = int(raw_p_days)
            span_label = f"{span_days}d · v1→{latest_v or '最新'}"
        elif isinstance(evo.get("iteration_days"), int):
            span_days = int(evo["iteration_days"])
            span_label = f"{span_days}d"
        else:
            span_days = 0 if first_preprint_dt else None
            span_label = "单版无跨度" if first_preprint_dt else "未记录日期"

        has_ft = bool(d.get("has_fulltext_diff"))
        has_obs_delta = bool(
            evo.get("has_observable_delta")
            or d.get("has_observable_delta")
            or d.get("title_changed")
            or d.get("abstract_diff_snippets")
            or d.get("added_references")
            or d.get("sections_added")
            or d.get("captions_added")
        )
        raw_dtier = _clean(evo.get("diff_tier")) or "single_snapshot"
        if raw_dtier == "fulltext_diff" and has_ft:
            tier_eff = "fulltext"
        elif raw_dtier in ("abstract_and_refs_diff", "abstract_refs") and has_obs_delta:
            tier_eff = "abstract_refs"
        elif raw_dtier == "single_snapshot":
            tier_eff = "single"
        else:
            tier_eff = "metadata_only"

        sec_v1 = int(d["sections_v1_count"]) if (tier_eff == "fulltext" and isinstance(d.get("sections_v1_count"), (int, float))) else None
        sec_fin = int(d["sections_final_count"]) if (tier_eff == "fulltext" and isinstance(d.get("sections_final_count"), (int, float))) else None
        fig_v1 = int(d["captions_v1_count"]) if (tier_eff == "fulltext" and isinstance(d.get("captions_v1_count"), (int, float))) else None
        fig_fin = int(d["captions_final_count"]) if (tier_eff == "fulltext" and isinstance(d.get("captions_final_count"), (int, float))) else None
        has_refs_cnt = isinstance(d.get("refs_v1_count"), (int, float)) and isinstance(d.get("refs_final_count"), (int, float))
        ref_v1 = int(d["refs_v1_count"]) if (tier_eff in ("fulltext", "abstract_refs") and has_refs_cnt) else None
        ref_fin = int(d["refs_final_count"]) if (tier_eff in ("fulltext", "abstract_refs") and has_refs_cnt) else None

        item_m = {
            "card": e,
            "evo": evo,
            "diff": d,
            "stage": stage,
            "anchor": anchor,
            "v1_date": first_preprint_dt,
            "last_preprint_dt": last_preprint_dt,
            "v_dates": v_dates,
            "undated_cnt": undated_cnt,
            "formal_dt": formal_dt,
            "cal_end": cal_end,
            "vc": vc,
            "latest_v": latest_v,
            "span_days": span_days,
            "span_label": span_label,
            "has_ft": has_ft,
            "has_obs_delta": has_obs_delta,
            "tier_eff": tier_eff,
            "sec_v1": sec_v1,
            "sec_fin": sec_fin,
            "fig_v1": fig_v1,
            "fig_fin": fig_fin,
            "ref_v1": ref_v1,
            "ref_fin": ref_fin,
            "b_sec": _evolve_bounds(sec_v1, sec_fin, d.get("sections_added"), d.get("sections_removed"), d.get("sections_added_total"), d.get("sections_removed_total")),
            "b_cap": _evolve_bounds(fig_v1, fig_fin, d.get("captions_added"), None, d.get("captions_added_total"), d.get("captions_removed_total")),
            "b_ref": _evolve_bounds(ref_v1, ref_fin, d.get("added_references"), None, d.get("refs_added_total") or d.get("added_references_total"), d.get("refs_removed_total")),
            "rtier": _clean(evo.get("review_evidence_tier")) or "none",
            "dtier": raw_dtier,
        }
        item_m["conjectures"] = _derive_evolve_conjectures(item_m)
        models.append(item_m)
    return models, today


def _render_evolve_passage(models: list[dict[str, Any]], today: dt.date) -> str:
    """HTML-percentage version lifecycle passage diagram (1280px & 390px responsive)."""
    dated = [m for m in models if m["v1_date"] is not None]
    min_dt = min((m["v1_date"] for m in dated), default=today - dt.timedelta(days=180))
    max_dt = max((m["cal_end"] for m in dated), default=today)
    if max_dt <= min_dt:
        max_dt = min_dt + dt.timedelta(days=180)
    cal_span = max(30, (max_dt - min_dt).days)
    max_rel = max([m["span_days"] or 0 for m in models] + [90])

    # Calendar year/quarter ticks (minimum 12% gap to avoid overlap)
    cal_ticks: list[tuple[float, str]] = []
    cur_yr = min_dt.year
    while cur_yr <= max_dt.year + 1:
        yr_dt = dt.date(cur_yr, 1, 1)
        if min_dt <= yr_dt <= max_dt:
            pct = (yr_dt - min_dt).days / cal_span * 100.0
            if not cal_ticks or abs(pct - cal_ticks[-1][0]) >= 12.0:
                cal_ticks.append((pct, str(cur_yr)))
        cur_yr += 1
    if not cal_ticks:
        cal_ticks = [(0.0, min_dt.strftime("%Y-%m")), (100.0, max_dt.strftime("%Y-%m"))]

    # Relative day ticks (0d .. max_rel)
    step_d = 90 if max_rel <= 360 else (180 if max_rel <= 900 else 365)
    rel_ticks: list[tuple[float, str]] = [(0.0, "v1 (0d)")]
    t_d = step_d
    while t_d <= max_rel:
        pct = t_d / max_rel * 100.0
        if pct >= 14.0 and (100.0 - pct) >= 8.0:
            rel_ticks.append((pct, f"+{t_d}d"))
        t_d += step_d
    rel_ticks.append((100.0, f"+{max_rel}d"))

    cal_axis_html = "".join(f'<span style="left:{p:.2f}%">{_esc(lbl)}</span>' for p, lbl in cal_ticks)
    rel_axis_html = "".join(f'<span style="left:{p:.2f}%">{_esc(lbl)}</span>' for p, lbl in rel_ticks)

    rows_html: list[str] = []
    for m in models:
        e = m["card"]
        evo = m["evo"]
        is_entry = bool(e.get("primary"))
        badge_entry = '<span class="pill obs sm">▸ 入口</span>' if is_entry else ""
        badge_undated = f'<span class="pill lac sm">+{m["undated_cnt"]} 无日期版</span>' if m["undated_cnt"] > 0 else ""

        if m["v1_date"] is None:
            track_inner = (
                '<div class="psg-seg psg-undated hatch"></div>'
                '<span class="psg-tag" style="left:50%">日期未记录 · 仅元数据 Π</span>'
            )
            dur_txt = m["span_label"]
        else:
            cal_s = max(0.0, min(97.0, (m["v1_date"] - min_dt).days / cal_span * 100.0))
            last_p_dt = m["last_preprint_dt"] or m["v1_date"]
            cal_p_end = max(cal_s, min(99.0, (last_p_dt - min_dt).days / cal_span * 100.0))
            cal_f_end = max(cal_p_end, min(99.0, ((m["formal_dt"] or last_p_dt) - min_dt).days / cal_span * 100.0))

            p_span = max(0, (last_p_dt - m["v1_date"]).days)
            tot_span = m["span_days"] if m["span_days"] is not None else p_span
            rel_p_end = max(1.5, min(99.0, p_span / max_rel * 100.0))
            rel_f_end = max(rel_p_end, min(99.0, tot_span / max_rel * 100.0))

            # Default initial mode is "rel" (Since v1)
            v_dots: list[str] = []
            for v_lbl, v_dt in m["v_dates"][:4]:
                rp = min(99.0, (v_dt - m["v1_date"]).days / max_rel * 100.0)
                cp = max(0.0, min(99.0, (v_dt - min_dt).days / cal_span * 100.0))
                v_dots.append(
                    f'<i class="psg-dot obs psg-pos" style="left:{rp:.2f}%" '
                    f'data-rel="{rp:.2f}" data-cal="{cp:.2f}" title="{_esc(v_lbl)} ({v_dt.isoformat()})"></i>'
                )
            fin_html = ""
            if m["formal_dt"] is not None:
                fin_html = (
                    f'<span class="psg-seg dbl psg-span" style="left:{rel_p_end:.2f}%;width:{max(0.8, rel_f_end - rel_p_end):.2f}%" '
                    f'data-rel-l="{rel_p_end:.2f}" data-rel-w="{max(0.8, rel_f_end - rel_p_end):.2f}" '
                    f'data-cal-l="{cal_p_end:.2f}" data-cal-w="{max(0.8, cal_f_end - cal_p_end):.2f}"></span>'
                    f'<i class="psg-dot tes psg-pos" style="left:{rel_f_end:.2f}%" '
                    f'data-rel="{rel_f_end:.2f}" data-cal="{cal_f_end:.2f}" title="{_esc(evo.get("formal_venue") or e["venue"])}"></i>'
                )

            track_inner = (
                f'<span class="psg-seg obs psg-span" style="left:0.00%;width:{max(0.8, rel_p_end):.2f}%" '
                f'data-rel-l="0.00" data-rel-w="{max(0.8, rel_p_end):.2f}" '
                f'data-cal-l="{cal_s:.2f}" data-cal-w="{max(0.8, cal_p_end - cal_s):.2f}"></span>'
                f'{"".join(v_dots)}{fin_html}'
            )
            dur_txt = m["span_label"]

        rows_html.append(
            f'<a href="#{_esc(e["id"])}" class="psg-row" data-eid="{_esc(e["id"])}">'
            f'<div class="psg-id"><span class="eid-chip">{_esc(e["id"])}</span></div>'
            f'<div class="psg-name"><div class="psg-title">{_esc(e["title"])}</div>'
            f'<div class="psg-sub">{_esc(e["authors_year"])} {badge_entry}{badge_undated}</div></div>'
            f'<div class="psg-track">{track_inner}</div>'
            f'<div class="psg-dur">{_esc(dur_txt)}</div></a>'
        )

    return (
        '<div class="plate psg" data-psg-mode="rel">'
        '<div class="psg-head">'
        '<div class="seg" role="group" aria-label="时间标尺切换">'
        '<button type="button" data-psg-set="rel" aria-pressed="true">Since v1 (相对天)</button>'
        '<button type="button" data-psg-set="cal" aria-pressed="false">Calendar (日历轴)</button>'
        '</div>'
        '<span class="muted sm">点击任意泳道直达对应档案卡</span></div>'
        '<div class="psg-ruler">'
        f'<div class="psg-axis axis-rel">{rel_axis_html}</div>'
        f'<div class="psg-axis axis-cal" hidden>{cal_axis_html}</div>'
        '</div>'
        f'<div class="psg-list">{"".join(rows_html)}</div>'
        '<div class="cap">'
        '<span><i class="lg-dot" style="background:var(--obs)"></i>实测预印本修订期</span>'
        '<span><i class="lg-dot" style="border:2px solid var(--tes);background:var(--paper)"></i>正式录用/刊出节点</span>'
        '<span><i class="lg-dot hatch"></i>日期未记录 / 仅元数据 Π</span>'
        '</div></div>'
    )


def _render_evolve_dumbbell(models: list[dict[str, Any]]) -> str:
    """HTML-percentage dumbbell chart: Cobalt for ALL measured change (growth & contraction)."""
    metrics = [
        ("sec", "章节结构", "sec_v1", "sec_fin", "节", "b_sec"),
        ("fig", "图表题注", "fig_v1", "fig_fin", "条", "b_cap"),
        ("ref", "参考文献", "ref_v1", "ref_fin", "篇", "b_ref"),
    ]
    scales: dict[str, int] = {}
    for mk, _, k0, k1, _, _ in metrics:
        vals = [v for m in models for v in (m[k0], m[k1]) if isinstance(v, int) and v > 0]
        scales[mk] = max(vals) if vals else 1

    rows: list[str] = []
    if not models:
        return ""

    for m in models:
        e = m["card"]
        tier_eff = m["tier_eff"]
        cells: list[str] = []
        if tier_eff in ("single", "metadata_only"):
            msg = "单版本快照（无早期对照 · Π）" if tier_eff == "single" else "双端仅元数据（无开放全文可比对 · Π）"
            cells.append(f'<div class="db-void hatch">{msg}</div>')
        else:
            for mk, mlbl, k0, k1, unit, b_key in metrics:
                v0, v1 = m[k0], m[k1]
                b = m[b_key]
                if v0 is None or v1 is None:
                    if mk == "ref" and (b.get("add_lb") or 0) > 0:
                        cells.append(
                            f'<div class="db-cell"><span class="db-m">{mlbl}</span>'
                            f'<div class="db-bar-na hatch"></div><small>+{b["add_lb"]} 篇新增引文</small></div>'
                        )
                    else:
                        cells.append(
                            f'<div class="db-cell"><span class="db-m">{mlbl}</span>'
                            f'<div class="db-bar-na hatch"></div><small class="muted">无全文 Π</small></div>'
                        )
                    continue
                sc = max(1, scales[mk])
                p0 = max(4.0, min(94.0, v0 / sc * 88.0 + 4.0))
                p1 = max(4.0, min(94.0, v1 / sc * 88.0 + 4.0))
                lo, hi = min(p0, p1), max(p0, p1)
                delta = v1 - v0
                d_str = f"+{delta}" if delta > 0 else ("0" if delta == 0 else f"−{abs(delta)}")
                bound_note = ""
                if (b.get("add_lb") or 0) > 0 and (b.get("unlisted") or 0) > 0:
                    bound_note = f" · ≥+{b['add_lb']}变"
                bar_style = f"left:{lo:.1f}%;width:{max(1.0, hi - lo):.1f}%"
                cells.append(
                    f'<div class="db-cell"><span class="db-m">{mlbl}</span>'
                    f'<div class="db-line"><span class="db-rng" style="{bar_style}"></span>'
                    f'<i class="db-p0" style="left:{p0:.1f}%" title="v1: {v0}{unit}"></i>'
                    f'<i class="db-p1" style="left:{p1:.1f}%" title="终版: {v1}{unit}"></i></div>'
                    f'<small>{v0}→{v1} ({d_str}{bound_note})</small></div>'
                )
        rows.append(
            f'<div class="db-row"><div class="db-head"><a class="eref" href="#{_esc(e["id"])}">{_esc(e["id"])}</a> '
            f'<span class="db-name">{_esc(_truncate_label(e["title"], 46))}</span></div>'
            f'<div class="db-cols">{"".join(cells)}</div></div>'
        )

    return (
        '<div class="plate db">'
        f'<div class="db-list">{"".join(rows)}</div>'
        '<div class="cap">'
        '<span><i class="lg-dot" style="border:2px solid var(--obs);background:var(--paper)"></i>空心点 早期版本 (v1)</span>'
        '<span><i class="lg-dot" style="background:var(--obs)"></i>实心点 终版/正式版（增长与精简同用 Cobalt 观测色）</span>'
        '<span><i class="lg-dot hatch"></i>斜纹 无全文结构对照 / 单版快照 Π</span>'
        '</div></div>'
    )


def render_svg_evolve_matrix(evidence: list[dict[str, Any]]) -> str:
    """Backward-compatible wrapper returning unified HTML dumbbell chart."""
    models, _ = _build_evolve_models(evidence, dt.date.today().isoformat())
    return _render_evolve_dumbbell(models)


# ---------------------------------------------------------------------------
# 6. Unified HTML Components & All 9 Signature Visuals
# ---------------------------------------------------------------------------


def _tok(
    eid: str,
    level: int = 0,
    tone: str = "obs",
    href: str = "",
    title: str = "",
) -> str:
    """Compact semantic unit token: E-code + 0..3 discrete strength ticks."""
    target = href or f"#{eid}"
    cls = f"tok tok-{tone}"
    t_attr = f' title="{_esc(title)}"' if title else ""
    d_attr = f' data-d="{level}"' if level in (1, 2, 3) else ""
    bars = ('<i></i>' * level) if level in (1, 2, 3) else '<i class="u"></i>'
    return f'<a class="{cls}" href="{_esc(target)}"{d_attr}{t_attr}><b>{_esc(eid)}</b><span class="tbars" aria-hidden="true">{bars}</span></a>'


def _void(label: str) -> str:
    return f'<div class="void hatch">{_esc(label)}</div>'


def _render_masthead(spec: dict[str, Any]) -> str:
    skill = spec["skill"]
    meta = SKILL_THEMES[skill]
    n_ev = len(spec["evidence"])
    n_q = len(spec["queries"])
    backends = " / ".join(spec["search_backends"])
    return (
        '<header class="mast">'
        '<div class="mast-top">'
        '<div class="brand-lockup">'
        f'<svg class="sigil" aria-hidden="true"><use href="#sg-{_esc(skill)}"/></svg>'
        f'<span class="kicker">BEAR RESEARCH · {_esc(skill.upper())} · {_esc(spec["date"])}</span>'
        '</div>'
        f'<div class="meta">{n_ev} 篇证据 · {n_q} 轮检索 · {_esc(backends)}</div>'
        '</div>'
        f'<h1 class="h1">{_esc(spec["topic"])}</h1>'
        f'<p class="subkicker">{_esc(meta["name"])}</p>'
        '</header>'
    )


def _render_verdict(spec: dict[str, Any], valid_eids: set[str]) -> str:
    verdict = spec.get("verdict") or {}
    metrics = spec.get("metrics") or []
    sig_val = verdict.get("signal")
    sig_html = ""
    if isinstance(sig_val, int) and 1 <= sig_val <= 3:
        bars = "".join(f'<i class="{"on" if i <= sig_val else ""}"></i>' for i in range(1, 4))
        sig_html = f'<span class="vsig" title="综合信号强度 {sig_val}/3">{bars}</span>'
    elif _clean(sig_val):
        s_str = _clean(sig_val)
        n_bars = 3 if any(k in s_str for k in ("强", "高", "strong", "high", "确认", "充分")) else (2 if any(k in s_str for k in ("中", "混合", "部分", "mid", "mixed")) else 1)
        bars = "".join(f'<i class="{"on" if i <= n_bars else ""}"></i>' for i in range(1, 4))
        sig_html = f'<span class="vsig" title="{_esc(s_str)}">{bars}</span><span class="pill sm">{_esc(s_str)}</span>'

    tri = verdict.get("tri")
    if isinstance(tri, list) and len(tri) == 3:
        cards = []
        for idx, card in enumerate(tri):
            tone_cls = ("obs", "tes", "con")[idx]
            cards.append(
                f'<div class="tri-card {tone_cls}">'
                f'<div class="eyebrow">{_esc(card.get("eyebrow"))}</div>'
                f'<div class="tri-t">{_inline_md_to_html(card.get("title") or "", valid_eids)}</div>'
                f'<p class="tri-n">{_inline_md_to_html(card.get("note") or "", valid_eids)}</p>'
                '</div>'
            )
        tri_html = f'<div class="tri-grid">{"".join(cards)}</div>'
    else:
        eyebrow = _clean(verdict.get("eyebrow")) or "核心判据"
        v_title = _clean(verdict.get("title")) or "暂无综合判断"
        v_note = _clean(verdict.get("note"))
        tri_html = (
            '<div class="verdict-main">'
            f'<div class="eyebrow-row"><span class="eyebrow">{_esc(eyebrow)}</span>{sig_html}</div>'
            f'<div class="v-title">{_inline_md_to_html(v_title, valid_eids)}</div>'
            + (f'<p class="v-note">{_inline_md_to_html(v_note, valid_eids)}</p>' if v_note else "")
            + '</div>'
        )

    m_html = ""
    if metrics:
        items = []
        for m in metrics[:4]:
            m_class = "m-val" + (" m-na" if str(m.get("value") or "").strip() in ("—", "0/0", "待补充") else "")
            items.append(
                f'<div class="metric"><div class="{m_class}">{_esc(m.get("value"))}</div>'
                f'<div class="m-lbl">{_esc(m.get("label"))}</div>'
                + (f'<div class="m-sub">{_esc(m.get("sub"))}</div>' if m.get("sub") else "")
                + '</div>'
            )
        m_html = f'<div class="metrics-2x2">{"".join(items)}</div>'

    grid_cls = "verdict has-metrics" if m_html else "verdict"
    return f'<section class="{grid_cls}">{tri_html}{m_html}</section>'


def _render_folio(
    ev: dict[str, Any],
    valid_eids: set[str],
    open_default: bool,
    is_evolve: bool = False,
    show_response: bool = False,
    extra_attrs: str = "",
) -> str:
    eid = ev["id"]
    open_attr = " open" if open_default else ""
    lvl_txt = ev["level_label"] if ev.get("level_explicit") else "未分级"
    cites_txt = f' · 被引 {ev["citations"]}' if ev.get("citations") is not None else ""
    ppr_txt = " · 预印本" if ev.get("is_preprint") else ""
    venue_txt = ev["venue"] or ev["source"] or "出处未详"
    q_txt = f' · {ev["query_id"]}' if ev.get("query_id") else ""

    # Tone badge on EID
    if ev.get("stance") == "counter":
        eid_cls = "eid-chip con"
    elif ev.get("evolve"):
        eid_cls = "eid-chip obs"
    else:
        eid_cls = "eid-chip obs"

    # Evolve header tags (1 concise pill inside summary; full diff details in body)
    evo = ev.get("evolve")
    evo_tags = ""
    data_lens = ""
    if is_evolve and evo:
        d = evo.get("diff") or {}
        rtier = _clean(evo.get("review_evidence_tier")) or "none"
        dtier = _clean(evo.get("diff_tier")) or "single_snapshot"
        has_obs_flag = bool(
            evo.get("has_observable_delta")
            or d.get("has_observable_delta")
            or d.get("has_fulltext_diff")
            or d.get("title_changed")
            or d.get("abstract_diff_snippets")
            or d.get("added_references")
            or d.get("sections_added")
            or d.get("captions_added")
        )
        tags = []
        if rtier == "verified_review_record":
            tags.append('<span class="pill tes sm">公开审稿</span>')
        elif has_obs_flag:
            tags.append('<span class="pill obs sm">观测差异</span>')
        elif evo.get("inferred_reviewer_pushback"):
            tags.append('<span class="pill conj sm">Diff 推演</span>')
        else:
            tags.append(f'<span class="pill lac sm">{_esc("单版快照" if dtier == "single_snapshot" else "仅元数据")}</span>')
        evo_tags = f' <span class="f-tags">{"".join(tags)}</span>'
        has_obs = "1" if has_obs_flag else "0"
        has_rev = "1" if rtier == "verified_review_record" else "0"
        has_conj = "1" if evo.get("inferred_reviewer_pushback") else "0"
        data_lens = f' data-obs="{has_obs}" data-rev="{has_rev}" data-conj="{has_conj}"'

    # Summary contains ONLY pure title + meta + chevron (zero nested buttons!)
    summary_html = (
        f'<summary class="f-sum">'
        f'<span class="{eid_cls}">{_esc(eid)}</span>'
        f'<span class="f-main">'
        f'<span class="f-title">{_esc(ev["title"])}{evo_tags}</span>'
        f'<span class="f-meta">{_esc(ev["authors_year"])} · {_esc(venue_txt)}{ppr_txt}{cites_txt} · {_esc(lvl_txt)}{_esc(q_txt)}</span>'
        f'</span>'
        f'<span class="chev" aria-hidden="true">▾</span>'
        f'</summary>'
    )

    # Links + Copy BibTeX INSIDE .f-body
    links: list[str] = []
    if ev.get("url"):
        links.append(f'<a class="link-btn" href="{_esc(ev["url"])}" target="_blank" rel="noopener">原文链接 ↗</a>')
    if ev.get("doi"):
        links.append(f'<a class="link-btn" href="https://doi.org/{_esc(ev["doi"])}" target="_blank" rel="noopener">DOI ↗</a>')
    if ev.get("arxiv_id"):
        links.append(f'<a class="link-btn" href="https://arxiv.org/abs/{_esc(ev["arxiv_id"])}" target="_blank" rel="noopener">arXiv:{_esc(ev["arxiv_id"])} ↗</a>')

    strip_html = (
        '<div class="fb-strip">'
        f'<div class="rel-line"><strong>核心定位：</strong>{_inline_md_to_html(ev["relation"] or "—", valid_eids)}</div>'
        '<div class="fb-acts">'
        f'{"".join(links)}'
        f'<button type="button" class="btn sm" data-copy-bib="{_esc(eid)}">复制 BibTeX</button>'
        '</div></div>'
    )

    blocks: list[str] = []
    if ev.get("study_design"):
        blocks.append(f'<div class="fb"><h5>研究设计与对象</h5><p>{_inline_md_to_html(ev["study_design"], valid_eids)}</p></div>')
    if ev.get("key_findings"):
        lis = "".join(f'<li>{_inline_md_to_html(kf, valid_eids)}</li>' for kf in ev["key_findings"])
        blocks.append(f'<div class="fb"><h5>核心发现与证据</h5><ul>{lis}</ul></div>')
    if ev.get("implication"):
        blocks.append(f'<div class="fb obs"><h5>对本主题的启示与边界</h5><p>{_inline_md_to_html(ev["implication"], valid_eids)}</p></div>')

    if evo:
        d = evo.get("diff") or {}
        dtier = _clean(evo.get("diff_tier")) or "single_snapshot"
        rtier = _clean(evo.get("review_evidence_tier")) or "none"
        trace_parts = [f'<code>{_esc(evo.get("preprint_id") or "无预印本ID")}</code> ({_esc(evo.get("preprint_v1_date") or "?")})']
        if evo.get("preprint_latest_version"):
            trace_parts.append(f'→ <code>{_esc(evo["preprint_latest_version"])}</code>')
        if evo.get("formal_venue"):
            trace_parts.append(f'→ <strong>{_esc(evo["formal_venue"])}</strong> ({_esc(evo.get("formal_year") or ev["year"])})')

        diff_items: list[str] = []
        if d.get("title_changed") and evo.get("preprint_v1_title"):
            diff_chunks = []
            for op, w in _title_word_diff(evo["preprint_v1_title"], ev["title"]):
                if op == "eq":
                    diff_chunks.append(_esc(w))
                elif op == "del":
                    diff_chunks.append(f'<del class="td-del">{_esc(w)}</del>')
                else:
                    diff_chunks.append(f'<ins class="td-ins">{_esc(w)}</ins>')
            diff_items.append(f'<div class="ed-row"><span class="ed-k">标题演变</span><span>{" ".join(diff_chunks)}</span></div>')
        for snip in (d.get("abstract_diff_snippets") or [])[:4]:
            sym, lbl, body = _parse_abs_snippet(snip)
            diff_items.append(f'<div class="ed-row"><span class="ed-k">{_esc(lbl)}</span><span>{_esc(body)}</span></div>')
        if d.get("sections_added"):
            chips = " ".join(f'<span class="pill sm">{_esc(s)}</span>' for s in d["sections_added"][:10])
            diff_items.append(f'<div class="ed-row"><span class="ed-k">新增章节</span><span>{chips}</span></div>')
        if d.get("captions_added"):
            cap_txt = "；".join(d["captions_added"][:3])
            fig_v1, fig_fin = d.get("captions_v1_count"), d.get("captions_final_count")
            fig_pre = f"{fig_v1}→{fig_fin} 条（含子图题注；代表新增：" if (isinstance(fig_v1, int) and isinstance(fig_fin, int)) else "新增题注："
            fig_suf = "）" if fig_pre.endswith("：") else ""
            diff_items.append(f'<div class="ed-row"><span class="ed-k">图表题注</span><span>{_esc(fig_pre)}{_esc(cap_txt)}{fig_suf}</span></div>')
        c_refs = len(d.get("added_references") or [])
        t_refs = d.get("refs_added_total") or d.get("added_references_total") or d.get("added_references_count")
        tot_r = int(t_refs) if isinstance(t_refs, (int, float)) else c_refs
        if c_refs > 0 or tot_r > 0:
            ex_txt = "；".join((d.get("added_references") or [])[:4])
            cnt_txt = f"{tot_r} 条（展示代表 {c_refs} 条）" if (tot_r > c_refs and c_refs > 0) else f"{tot_r} 条"
            tail_r = f"：{_esc(ex_txt)}" if ex_txt else ""
            diff_items.append(f'<div class="ed-row"><span class="ed-k">新增引用</span><span>{_esc(cnt_txt)}{tail_r}</span></div>')
        if evo.get("modified_axes"):
            ax_labels = dict(EVOLVE_REVIEW_AXES)
            ax_chips = " ".join(f'<span class="pill obs sm">{_esc(ax_labels.get(k, k))}</span>' for k in evo["modified_axes"])
            diff_items.append(f'<div class="ed-row"><span class="ed-k">改动轴向</span><span>{ax_chips}</span></div>')
        if evo.get("observed_summary"):
            diff_items.append(f'<div class="ed-row"><span class="ed-k">演化综述</span><span>{_inline_md_to_html(evo["observed_summary"], valid_eids)}</span></div>')
        if not diff_items:
            diff_items.append(f'<div class="ed-row"><span class="ed-k">对比边界</span><span class="muted">{_esc(EVOLVE_DIFF_LABELS.get(dtier, dtier))}</span></div>')

        blocks.append(
            f'<div class="fb obs"><h5>版本演变与实测差异 · {_esc(EVOLVE_DIFF_LABELS.get(dtier, dtier))}</h5>'
            f'<div class="ed-trace">{" ".join(trace_parts)}</div>'
            f'<div class="ed-list">{"".join(diff_items)}</div></div>'
        )

        if rtier == "verified_review_record" and (evo.get("verified_review_points") or evo.get("verified_review_excerpts")):
            pts = evo.get("verified_review_points") or evo.get("verified_review_excerpts")
            lis = "".join(f'<li>{_inline_md_to_html(p, valid_eids)}</li>' for p in pts[:5])
            blocks.append(f'<div class="fb tes"><h5>公开审稿实录 ({_esc(evo.get("review_transport") or "OpenReview")})</h5><ul>{lis}</ul></div>')

        conjs = evo.get("inferred_structured") or [{"hypothesis": x, "grounds": [], "rival": ""} for x in (evo.get("inferred_reviewer_pushback") or [])]
        if conjs:
            c_lis = []
            for cj in conjs[:4]:
                hyp = _inline_md_to_html(cj.get("hypothesis") or "", valid_eids)
                gr = "; ".join(cj.get("grounds") or [])
                rv = cj.get("rival") or ""
                meta_s = []
                if gr:
                    meta_s.append(f"依据：{_esc(gr)}")
                if rv:
                    meta_s.append(f"替代解释：{_esc(rv)}")
                c_lis.append(f'<li><div>{hyp}</div>' + (f'<small class="muted">{" · ".join(meta_s)}</small>' if meta_s else "") + '</li>')
            blocks.append(f'<div class="fb conj"><h5>审稿反馈推演（基于实测差异 · 非审稿原文）</h5><ul>{"".join(c_lis)}</ul></div>')

    if show_response or ev.get("response"):
        if ev.get("response"):
            blocks.append(f'<div class="fb con"><h5>审稿回应与实验预案</h5><p>{_inline_md_to_html(ev["response"], valid_eids)}</p></div>')

    abs_html = ""
    if ev.get("abstract_en") or ev.get("tldr_en") or ev.get("abstract_zh"):
        parts = []
        if ev.get("abstract_zh"):
            parts.append(f'<p><strong>中文要点：</strong>{_esc(ev["abstract_zh"])}</p>')
        if ev.get("abstract_en"):
            parts.append(f'<p><strong>Original Abstract:</strong> {_esc(ev["abstract_en"])}</p>')
        elif ev.get("tldr_en"):
            parts.append(f'<p><strong>[AI TLDR]:</strong> {_esc(ev["tldr_en"])}</p>')
        abs_html = f'<details class="abs-fold"><summary>英文原文摘要 / 中文要点</summary><div class="abs-body">{"".join(parts)}</div></details>'

    return (
        f'<details class="folio" id="{_esc(eid)}" data-kind="{_esc(ev["kind"])}" data-cat="{_esc(ev["category"])}" '
        f'data-layer="{_esc(ev["scoop_layer"])}" data-phase="{_esc(ev["phase"])}" data-stance="{_esc(ev["stance"])}"'
        f'{data_lens}{extra_attrs}{open_attr}>'
        f'{summary_html}<div class="f-body">{strip_html}{"".join(blocks)}{abs_html}</div></details>'
    )


def _render_folio_section(
    spec: dict[str, Any],
    section_title: str,
    filter_attr: str = "",
    filters: list[tuple[str, str]] | None = None,
    valid_eids: set[str] | None = None,
    show_response: bool = False,
    group_prefix: str = "flt",
    extra_attr_fn: Any = None,
) -> str:
    evidence = spec["evidence"]
    valid = valid_eids or {e["id"] for e in evidence}
    card_open_opt = _clean((spec.get("report_options") or {}).get("card_open")).lower()
    if card_open_opt not in ("all", "first", "none"):
        card_open_opt = "first" if spec["skill"] == "bear-paper-evolve" else "all"

    is_evolve = spec["skill"] == "bear-paper-evolve"
    folios: list[str] = []
    for idx, ev in enumerate(evidence):
        op = card_open_opt == "all" or (card_open_opt == "first" and idx == 0)
        ex_attr = extra_attr_fn(ev) if extra_attr_fn else ""
        folios.append(_render_folio(ev, valid, op, is_evolve=is_evolve, show_response=show_response, extra_attrs=ex_attr))

    flt_html = ""
    if filters and filter_attr:
        btns = ['<button type="button" data-flt-val="all" aria-pressed="true">全部</button>']
        for fval, flbl in filters:
            btns.append(f'<button type="button" data-flt-val="{_esc(fval)}" aria-pressed="false">{_esc(flbl)}</button>')
        flt_html = f'<div class="seg" data-flt-attr="{_esc(filter_attr)}" data-flt-target="{_esc(group_prefix)}">{"".join(btns)}</div>'

    toolbar = (
        '<div class="folio-bar">'
        f'{flt_html}'
        '<div class="folio-ops">'
        f'<span class="muted sm" data-flt-count="{_esc(group_prefix)}">共 {len(evidence)} 篇</span>'
        f'<button type="button" class="btn sm" data-fold-target="{_esc(group_prefix)}" data-fold-act="open">全部展开</button>'
        f'<button type="button" class="btn sm" data-fold-target="{_esc(group_prefix)}" data-fold-act="close">全部折叠</button>'
        '</div></div>'
    )
    return (
        f'<section class="section"><h2 class="sec-h">{_esc(section_title)}</h2>'
        f'{toolbar}<div class="folio-list" id="{_esc(group_prefix)}">{"".join(folios)}</div></section>'
    )


def _render_timeline(
    trace_data: dict[str, Any], ev_map: dict[str, dict[str, Any]], is_onboard: bool = False
) -> str:
    core_q = _clean(trace_data.get("core_question"))
    open_e = _clean(trace_data.get("open_edge"))
    gap_s = _clean(trace_data.get("gap_summary"))
    triad = ""
    if core_q or open_e or gap_s:
        triad = (
            '<div class="triad">'
            + (f'<div class="triad-box"><div class="eyebrow">贯穿核心问题</div><p>{_esc(core_q)}</p></div>' if core_q else "")
            + (f'<div class="triad-box"><div class="eyebrow">当前开放边缘</div><p>{_esc(open_e)}</p></div>' if open_e else "")
            + (f'<div class="triad-box"><div class="eyebrow">主要文献缺口</div><p>{_esc(gap_s)}</p></div>' if gap_s else "")
            + '</div>'
        )

    nodes_html: list[str] = []
    for nd in (trace_data.get("nodes") or []):
        is_gap = bool(nd.get("is_gap"))
        is_cand = bool(nd.get("candidate"))
        is_front = bool(nd.get("frontier"))
        is_hub = is_onboard and bool(nd.get("is_hub"))
        yr = _esc(nd.get("year") or ("空白" if is_gap else "—"))
        if is_gap:
            nodes_html.append(
                '<div class="sp-item sp-gap">'
                f'<div class="sp-yr">{yr}</div>'
                '<div class="sp-track"><i class="sp-dot gap"></i></div>'
                f'<div class="sp-card hatch"><strong>机制/文献空白</strong>'
                f'<p>{_esc(nd.get("note") or nd.get("changed") or "当前检索未见衔接文献")}</p></div></div>'
            )
            continue

        eid = _clean(nd.get("eid"))
        ev = ev_map.get(eid)
        tok_html = _tok(eid, level=ev["level"], tone="obs" if not is_cand else "conj") if (eid and ev) else ""
        cand_tag = '<span class="pill conj sm">候选脉络</span>' if is_cand else ""
        front_tag = '<span class="pill obs sm">当前前沿</span>' if is_front else ""
        hub_tag = '<span class="pill sm">跨域枢纽</span>' if is_hub else ""
        dot_cls = "sp-dot cand" if is_cand else ("sp-dot front" if is_front else "sp-dot")
        item_cls = "sp-item sp-front" if is_front else "sp-item"
        card_cls = "sp-card is-hub" if is_hub else "sp-card"
        edge = _esc(nd.get("edge"))
        edge_html = f'<span class="sp-edge">{edge}</span>' if edge else ""
        turning = _esc(nd.get("turning") or (ev["title"] if ev else "演进节点"))
        changed = _esc(nd.get("changed") or "")
        nodes_html.append(
            f'<div class="{item_cls}">'
            f'<div class="sp-yr">{yr}</div>'
            f'<div class="sp-track"><i class="{dot_cls}"></i></div>'
            f'<div class="{card_cls}">'
            f'<div class="sp-head">{tok_html}<strong>{turning}</strong>{hub_tag}{cand_tag}{front_tag}{edge_html}</div>'
            + (f'<p>{changed}</p>' if changed else "")
            + '</div></div>'
        )

    cap = (
        '<div class="cap">'
        '<span><i class="lg-dot" style="background:var(--ink)"></i>已实证脉络节点</span>'
        '<span><i class="lg-dot" style="border:1.5px dashed var(--conj);background:var(--paper)"></i>虚线点 候选/过渡节点</span>'
        '<span><i class="lg-dot hatch"></i>斜纹 检索空白段</span>'
        '</div>'
    )
    return f'<div class="plate">{triad}<div class="spine">{"".join(nodes_html)}</div>{cap}</div>'


def _render_support_ladder(evidence: list[dict[str, Any]], unsupported: list[dict[str, Any]], valid_eids: set[str]) -> str:
    rungs_cfg = [("direct", "直接支撑"), ("partial", "部分支撑"), ("indirect", "间接相关")]
    unclassified = [e for e in evidence if e["kind"] not in ("direct", "partial", "indirect")]
    if unclassified:
        rungs_cfg.append(("unclassified", "未分类证据"))

    rows: list[str] = []
    for k_val, k_lbl in rungs_cfg:
        matched = [e for e in evidence if (e["kind"] == k_val if k_val != "unclassified" else e["kind"] not in ("direct", "partial", "indirect"))]
        if matched:
            toks = "".join(_tok(e["id"], level=e["level"], tone="obs", title=e["authors_year"]) for e in matched)
            body = f'<div class="rung-toks">{toks}</div>'
        else:
            body = _void("此层级未检出文献")
        rows.append(
            f'<div class="rung"><div class="rung-k">{_esc(k_lbl)} <small class="muted">({len(matched)})</small></div>{body}</div>'
        )

    claims_html = ""
    if unsupported:
        c_items = []
        for u in unsupported:
            cid = _esc(u.get("claim_id") or "")
            txt = _inline_md_to_html(u.get("text") or "", valid_eids)
            adv = _inline_md_to_html(u.get("advice") or "", valid_eids)
            c_items.append(
                f'<div class="claim"><strong>{cid}</strong> <span>{txt}</span>'
                + (f'<div class="claim-adv">{adv}</div>' if adv else "")
                + '</div>'
            )
        claims_html = f'<div class="claims-box"><div class="eyebrow">未获直接支持的主张</div>{"".join(c_items)}</div>'

    return (
        f'<div class="plate"><div class="ladder">{"".join(rows)}</div>{claims_html}'
        '<div class="cap"><span>离散小柱表示证据强度（1/2/3 格），空白带表示对应层级暂未检出。</span></div></div>'
    )


def _render_counter_matrix(evidence: list[dict[str, Any]]) -> str:
    threat_lbls = {3: "高威胁", 2: "中威胁", 1: "低威胁"}
    rows: list[str] = []
    for c_key, c_lbl in COUNTER_AXES:
        row_evs = [e for e in evidence if e["category"] == c_key]
        cells: list[str] = []
        for lv in (3, 2, 1):
            matched = [e for e in row_evs if e["level"] == lv]
            tlbl = threat_lbls[lv]
            if matched:
                toks = "".join(_tok(e["id"], level=lv, tone="con", title=e["authors_year"]) for e in matched)
                cells.append(f'<div class="mx-cell" data-threat="{tlbl}">{toks}</div>')
            else:
                cells.append(f'<div class="mx-cell" data-threat="{tlbl}"><div class="cv hatch" aria-label="未检出"></div></div>')
        status = f'<span class="mx-st">{len(row_evs)} 篇</span>' if row_evs else '<span class="mx-st void-sm hatch">未检出</span>'
        rows.append(f'<div class="mx-row"><div class="mx-ax">{_esc(c_lbl)}</div>{"".join(cells)}{status}</div>')

    return (
        '<div class="plate"><div class="mx">'
        '<div class="mx-row mx-head"><div>挑战维度</div><div>高威胁</div><div>中威胁</div><div>低威胁</div><div>状态</div></div>'
        f'{"".join(rows)}</div>'
        '<div class="cap"><span><i class="lg-dot" style="background:var(--con)"></i>威胁条目</span>'
        '<span><i class="lg-dot hatch"></i>斜纹 对应维度/强度未检出</span></div></div>'
    )


def _render_review_bilateral(spec: dict[str, Any], valid_eids: set[str]) -> str:
    evidence = spec["evidence"]
    sup = [e for e in evidence if e["stance"] == "support"]
    con = [e for e in evidence if e["stance"] == "counter"]
    # Legacy fallback if stance wasn't tagged on any item
    if not sup and not con and evidence:
        sup = [e for e in evidence if e["kind"] in ("direct", "partial", "indirect", "support")]
        con = [e for e in evidence if e not in sup]

    # Strongest toward the center spine (descending level on right, or displayed nearest center)
    sup_sorted = sorted(sup, key=lambda x: x["level"], reverse=True)
    con_sorted = sorted(con, key=lambda x: x["level"], reverse=True)

    sup_toks = "".join(_tok(e["id"], level=e["level"], tone="obs", title=e["relation"]) for e in sup_sorted) or _void("支持侧暂未检出")
    con_toks = "".join(_tok(e["id"], level=e["level"], tone="con", title=e["relation"]) for e in con_sorted) or _void("反对侧暂未检出")

    ca = spec.get("cross_analysis") or {}
    sup_only = [_inline_md_to_html(x, valid_eids) for x in (ca.get("support_only") or []) if _clean(x)]
    con_only = [_inline_md_to_html(x, valid_eids) for x in (ca.get("counter_only") or []) if _clean(x)]
    cross_html = ""
    if sup_only or con_only:
        s_lis = "".join(f"<li>{x}</li>" for x in sup_only) or '<li class="muted">暂无</li>'
        c_lis = "".join(f"<li>{x}</li>" for x in con_only) or '<li class="muted">暂无</li>'
        cross_html = (
            '<div class="cross">'
            f'<div class="cross-col obs"><h5>有支持 · 未见反对</h5><ul>{s_lis}</ul></div>'
            f'<div class="cross-col con"><h5>有反对 · 缺乏支持（最脆弱处）</h5><ul>{c_lis}</ul></div>'
            '</div>'
        )

    return (
        '<div class="plate">'
        '<div class="bil">'
        f'<div class="bil-wing bil-left"><div class="eyebrow">支持方 ({len(sup)})</div><div class="bil-toks">{sup_toks}</div></div>'
        '<div class="bil-axis" aria-hidden="true"></div>'
        f'<div class="bil-wing bil-right"><div class="eyebrow">反对方与限制 ({len(con)})</div><div class="bil-toks">{con_toks}</div></div>'
        '</div>'
        f'{cross_html}'
        '<div class="cap"><span>中轴双侧按强度向心排列：Cobalt 钴蓝为支持方，Crimson 朱红为反对/限制方。</span></div></div>'
    )


def _render_evolve_lens_and_note(models: list[dict[str, Any]]) -> str:
    n_all = len(models)
    n_obs = sum(1 for m in models if m.get("has_obs_delta"))
    n_rev = sum(1 for m in models if m["rtier"] == "verified_review_record")
    n_conj = sum(1 for m in models if m["conjectures"])

    chips = [f'<button type="button" data-lens="all" aria-pressed="true">全部档案 ({n_all})</button>']
    if n_obs:
        chips.append(f'<button type="button" data-lens="obs" aria-pressed="false">含观测差异 ({n_obs})</button>')
    if n_rev:
        chips.append(f'<button type="button" data-lens="rev" aria-pressed="false">含公开审稿 ({n_rev})</button>')
    if n_conj:
        chips.append(f'<button type="button" data-lens="conj" aria-pressed="false">含 Diff 推演 ({n_conj})</button>')

    pub_cnt = sum(1 for m in models if m.get("anchor") == "publication")
    pre_cnt = sum(1 for m in models if m.get("anchor") == "latest_preprint")
    anchor_note = ""
    if pub_cnt and pre_cnt:
        anchor_note = (
            f' · <strong>时间锚点隔离</strong>：{pub_cnt} 篇测至正式发表，{pre_cnt} 篇测至最新预印本（拒绝合并求平均）。'
        )

    lens_html = f'<div class="lensbar"><div class="seg" role="group" aria-label="演化证据层级筛选">{"".join(chips)}</div><span class="muted sm" id="ev-lens-cnt">当前显示 {n_all} / {n_all} 篇</span></div>'
    note_html = (
        '<div class="note-guard">'
        '<span><strong>审计三层边界：</strong>'
        '<span class="pill obs sm">观测差异</span> 直接比对预印本与终版版本实测变动；'
        '<span class="pill tes sm">公开审稿</span> 仅在获取到真实审稿记录（如 OpenReview）时标注；'
        '<span class="pill conj sm">Diff 推演</span> 由实测改动反推审稿关注点，非真实审稿原文'
        f'{anchor_note}</span></div>'
    )
    return lens_html + note_html


def _render_evolve_ops(spec: dict[str, Any]) -> str:
    extra = spec.get("evolve_extra") or {}
    wl = extra.get("watchlist_deltas") or []
    bib_rows = extra.get("bib_upgrade_rows") or []
    paid = spec.get("paid_usage_summary") or {}

    parts: list[str] = []
    if wl:
        w_rows = []
        for row in wl:
            tk = _clean(row.get("track_key") or row.get("paper_id"))
            prev_ts = _clean(row.get("previous_checked_at"))
            ts_txt = f"上次核验 {prev_ts[:10]}" if prev_ts else "无历史快照日期"
            ch_list = row.get("changes") or []
            if ch_list:
                ch_html = " · ".join(f"<code>{_esc(c)}</code>" for c in ch_list)
            else:
                ch_html = _esc(row.get("delta_summary") or row.get("current_stage") or "暂无新变化")
            w_rows.append(
                f'<tr><td><code>{_esc(tk or "—")}</code><br><small class="muted">{_esc(ts_txt)}</small></td>'
                f'<td>{_esc(row.get("title") or "—")}</td>'
                f'<td>{ch_html}</td></tr>'
            )
        parts.append(
            '<section class="section"><h2 class="sec-h">追更观察台状态跃迁</h2>'
            '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>跟踪标识 / 快照</th><th>跟踪论文</th><th>状态跃迁</th></tr></thead>'
            f'<tbody>{"".join(w_rows)}</tbody></table></div></section>'
        )

    if bib_rows:
        b_rows = []
        for br in bib_rows:
            ck = _clean(br.get("citekey"))
            if ck:
                key_col = f'<code>{_esc(ck)}</code>'
                act = _clean(br.get("action")) or "KEPT_AS_IS"
                act_cls = "tes" if act == "UPGRADED" else "lac"
                yr_str = _clean(br.get("new_year"))
                new_v = _clean(br.get("new_venue"))
                v_disp = new_v if (not yr_str or yr_str in new_v) else f"{new_v} ({yr_str})"
                venue_col = f'{_esc(br.get("old_venue") or "—")} → {_esc(v_disp or "—")}'
                doi_s = _clean(br.get("doi") or br.get("preprint_doi"))
                note = f'DOI <code>{_esc(doi_s)}</code>' if doi_s else _clean(br.get("lifecycle_stage") or "无DOI")
            else:
                key_col = f'<code>{_esc(br.get("before_key"))}</code> → <code>{_esc(br.get("after_key"))}</code>'
                act = _clean(br.get("status")) or "retained"
                act_cls = "tes" if act == "upgraded" else "lac"
                venue_col = _esc(br.get("venue") or "—")
                note = "已核验"
            b_rows.append(
                f'<tr><td>{key_col}</td><td>{venue_col}</td>'
                f'<td><span class="pill {act_cls} sm">{_esc(act)}</span></td><td>{note}</td></tr>'
            )
        parts.append(
            f'<section class="section"><h2 class="sec-h">BibTeX 引用升级账本（Keys in = Keys out: {len(bib_rows)} = {len(bib_rows)}）</h2>'
            '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>CiteKey</th><th>出处变迁</th><th>动作</th><th>DOI / 说明</th></tr></thead>'
            f'<tbody>{"".join(b_rows)}</tbody></table></div></section>'
        )

    if paid.get("searches_used") or paid.get("extracts_used") or paid.get("calls"):
        parts.append(
            '<div class="paid-ledger muted sm">'
            f'付费 API 消耗计量：检索 {paid.get("searches_used", 0)} 次 · 正文抽取 {paid.get("extracts_used", 0)} 次'
            '</div>'
        )
    return "".join(parts)


_render_evolve_ops_and_audit = _render_evolve_ops


def _render_synthesis_section(spec: dict[str, Any], valid_eids: set[str]) -> str:
    syn = spec.get("synthesis") or {}
    if not (syn.get("overview") or syn.get("themes")):
        return ""
    ov_html = "".join(f'<p class="prose">{_inline_md_to_html(p, valid_eids)}</p>' for p in (syn.get("overview") or []))
    th_cards = []
    for idx, th in enumerate(syn.get("themes") or [], start=1):
        tag = f'<span class="pill sm">{_esc(th["tag"])}</span>' if th.get("tag") else ""
        eids = "".join(_tok(eid, tone="obs") for eid in (th.get("eids") or []) if eid in valid_eids)
        takes = "".join(f'<li>{_inline_md_to_html(tk, valid_eids)}</li>' for tk in (th.get("takeaways") or []))
        th_cards.append(
            f'<article class="theme-card">'
            f'<div class="theme-h"><span class="theme-n">0{idx}</span><h3>{_esc(th.get("title"))}</h3>{tag}</div>'
            f'<p>{_inline_md_to_html(th.get("analysis") or "", valid_eids)}</p>'
            + (f'<ul class="theme-ul">{takes}</ul>' if takes else "")
            + (f'<div class="theme-refs">{eids}</div>' if eids else "")
            + '</article>'
        )
    grid_html = f'<div class="theme-grid">{"".join(th_cards)}</div>' if th_cards else ""
    return f'<section class="section"><h2 class="sec-h">{_esc(syn.get("title"))}</h2><div class="ov-box">{ov_html}</div>{grid_html}</section>'


def _strip_step_prefix(step: str) -> str:
    return re.sub(r"^(?:\d+[.、)）]\s*|Step\s*\d+[:：]?\s*)", "", _clean(step), flags=re.I)


def _render_actions_section(spec: dict[str, Any], valid_eids: set[str]) -> str:
    actions = spec.get("actions") or []
    if not actions:
        return ""
    cards = []
    for idx, a in enumerate(actions, start=1):
        prio = f'<span class="pill obs sm">{_esc(a["priority"])}</span>' if a.get("priority") else ""
        steps = "".join(f'<li>{_inline_md_to_html(_strip_step_prefix(s), valid_eids)}</li>' for s in (a.get("steps") or []))
        cards.append(
            f'<article class="act-card">'
            f'<div class="act-h">{prio}<span class="muted sm">A{idx} · {_esc(a.get("scene"))}</span></div>'
            f'<h3>{_esc(a.get("action"))}</h3>'
            + (f'<p>{_inline_md_to_html(a.get("detail") or "", valid_eids)}</p>' if a.get("detail") else "")
            + (f'<ol class="act-ol">{steps}</ol>' if steps else "")
            + (f'<div class="act-basis">依据：{_inline_md_to_html(a.get("basis") or "", valid_eids)}</div>' if a.get("basis") else "")
            + '</article>'
        )
    return f'<section class="section"><h2 class="sec-h">可执行研究行动方案</h2><div class="act-grid">{"".join(cards)}</div></section>'


def _render_directions_section(spec: dict[str, Any], valid_eids: set[str]) -> str:
    dirs = spec.get("research_directions") or []
    if not dirs:
        return ""
    cards = []
    for idx, d_item in enumerate(dirs, start=1):
        tp = f'<span class="pill sm">{_esc(d_item["type"])}</span>' if d_item.get("type") else ""
        eids = "".join(_tok(eid, tone="obs") for eid in (d_item.get("eids") or []) if eid in valid_eids)
        cards.append(
            f'<article class="dir-card">'
            f'<div class="act-h"><span class="muted sm">D{idx}</span>{tp}</div>'
            f'<h3>{_esc(d_item.get("title"))}</h3>'
            f'<p><strong>立题依据：</strong>{_inline_md_to_html(d_item.get("rationale") or "", valid_eids)}</p>'
            f'<p><strong>验证路径：</strong>{_inline_md_to_html(d_item.get("approach") or "", valid_eids)}</p>'
            + (f'<p class="pitfall"><strong>避坑提示：</strong>{_inline_md_to_html(d_item.get("pitfall") or "", valid_eids)}</p>' if d_item.get("pitfall") else "")
            + (f'<div class="theme-refs">{eids}</div>' if eids else "")
            + '</article>'
        )
    return f'<section class="section"><h2 class="sec-h">潜在研究方向与开放课题</h2><div class="dir-grid">{"".join(cards)}</div></section>'


def _render_transparency_ledger(spec: dict[str, Any]) -> str:
    queries = spec.get("queries") or []
    rows = []
    for q in queries:
        mode = f' <span class="muted sm">({q["mode"]})</span>' if q.get("mode") else ""
        rows.append(
            f'<tr><td><code>{_esc(q["id"])}</code></td><td>{_esc(q["label"])}</td>'
            f'<td><code>{_esc(q["query"])}</code></td><td>{_esc(q["backend"])}{mode}</td>'
            f'<td class="num">{q["result_count"]}</td><td class="num">{q["useful_count"]}</td>'
            f'<td>{_esc(q["status"])}</td></tr>'
        )
    return (
        '<section class="section"><details class="ledger-fold">'
        f'<summary class="sec-h">检索透明度账本 ({len(queries)} 轮查询 · 原样可审计)</summary>'
        '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>ID</th><th>方向</th><th>检索式</th><th>通道</th><th class="num">返回</th><th class="num">采用</th><th>状态</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        '</details></section>'
    )


def _render_signature_and_body(
    spec: dict[str, Any], synthesis_html: str = "", layout_errors: list[tuple[str, str]] | None = None
) -> str:
    skill = spec["skill"]
    evidence = spec["evidence"]
    ev_map = {e["id"]: e for e in evidence}
    valid_eids = set(ev_map.keys())
    folio_title = SKILL_THEMES[skill]["folio_title"]

    if skill == "bear-support":
        sig = (
            '<section class="section"><h2 class="sec-h">证据阶梯</h2>'
            + _render_support_ladder(evidence, spec.get("unsupported_claims") or [], valid_eids)
            + "</section>"
        )
        flt = [("direct", "直接支撑"), ("partial", "部分支撑"), ("indirect", "间接相关")]
        if any(e["kind"] not in ("direct", "partial", "indirect") for e in evidence):
            flt.append(("unclassified", "未分类"))
        cards = _render_folio_section(spec, folio_title, "data-kind", flt, valid_eids, group_prefix="cards-support")
        return sig + synthesis_html + cards

    if skill == "bear-counter":
        sig = f'<section class="section"><h2 class="sec-h">五维挑战威胁矩阵</h2>{_render_counter_matrix(evidence)}</section>'
        cards = _render_folio_section(spec, folio_title, "data-cat", COUNTER_AXES, valid_eids, show_response=True, group_prefix="cards-counter")
        return sig + synthesis_html + cards

    if skill == "bear-scoop":
        scoop = spec.get("scoop") or {}
        radar = render_svg_radar(scoop, evidence, layout_errors=layout_errors)
        scoop_tones = {"direct": "con", "method_twin": "obs", "problem_twin": "conj"}
        layer_rows = []
        for lkey, llbl in SCOOP_LAYERS:
            matched = [e for e in evidence if e["scoop_layer"] == lkey]
            st = scoop_tones.get(lkey, "obs")
            body = "".join(_tok(e["id"], level=e["level"], tone=st) for e in matched) if matched else _void("未检出")
            layer_rows.append(f'<div class="scoop-l"><span class="scoop-lk">{_esc(llbl)} ({len(matched)})</span>{body}</div>')
        crowd = _esc(scoop.get("crowded_zone") or "未见明显拥挤区")
        quiet = _esc(scoop.get("quiet_zone") or "未见明确安静区")
        sig = (
            '<section class="section"><h2 class="sec-h">撞车极坐标雷达与空间分布</h2>'
            f'<div class="plate radar-grid">{radar}<div class="radar-side">{"".join(layer_rows)}'
            f'<div class="zone-box"><div><strong>拥挤区：</strong>{crowd}</div><div><strong>安静区：</strong>{quiet}</div></div>'
            '</div></div></section>'
        )
        cards = _render_folio_section(spec, folio_title, "data-layer", SCOOP_LAYERS, valid_eids, group_prefix="cards-scoop")
        return sig + synthesis_html + cards

    if skill == "bear-map":
        map_data = spec.get("map") or {}
        svg = render_svg_constellation(map_data, evidence, is_onboard=False, layout_errors=layout_errors)
        nb_cards = []
        for idx, nb in enumerate(map_data.get("neighbors") or [], start=1):
            toks = "".join(_tok(eid, level=ev_map[eid]["level"], tone="obs") for eid in (nb.get("eids") or []) if eid in ev_map)
            nb_cards.append(
                f'<article id="N{idx}" class="cx-card">'
                f'<div class="cx-ch"><span class="eid-chip obs">N{idx}</span><h3>{_esc(nb.get("label"))}</h3><span class="pill sm">{_esc(nb.get("relation"))}</span></div>'
                f'<p><strong>是什么：</strong>{_inline_md_to_html(nb.get("what") or "", valid_eids)}</p>'
                f'<p><strong>与中心连接：</strong>{_inline_md_to_html(nb.get("link") or "", valid_eids)}</p>'
                + (f'<div class="cx-refs">{toks}</div>' if toks else '<div class="cx-refs"><span class="pill conj sm">未锚定直接文献</span></div>')
                + '</article>'
            )
        sig = (
            '<section class="section"><h2 class="sec-h">概念知识星图与邻域解析</h2>'
            f'<div class="plate">{svg}</div><div class="cx-legend">{"".join(nb_cards)}</div></section>'
        )
        cards = _render_folio_section(spec, folio_title, "data-kind", [("direct", "核心定义"), ("partial", "邻居支撑")], valid_eids, group_prefix="cards-map")
        return sig + synthesis_html + cards

    if skill == "bear-trace":
        tr = spec.get("trace") or {}
        sig = f'<section class="section"><h2 class="sec-h">演进脉络时间脊线</h2>{_render_timeline(tr, ev_map, is_onboard=False)}</section>'
        cards = _render_folio_section(spec, folio_title, valid_eids=valid_eids, group_prefix="cards-trace")
        return sig + synthesis_html + cards

    if skill == "bear-review":
        sig = f'<section class="section"><h2 class="sec-h">正反双方证据张力图</h2>{_render_review_bilateral(spec, valid_eids)}</section>'
        cards = _render_folio_section(
            spec,
            folio_title,
            "data-stance",
            [("support", "支持方"), ("counter", "反对方 / 限制")],
            valid_eids,
            show_response=True,
            group_prefix="cards-review",
        )
        return sig + synthesis_html + cards

    if skill == "bear-onboard":
        # Zero hiding tabs: coherent vertical flow Hubs -> Map -> Spine -> Filtered Folios
        hubs = spec.get("hubs") or []
        hub_cards = []
        for idx, hb in enumerate(hubs, start=1):
            toks = "".join(_tok(eid, level=ev_map[eid]["level"], tone="obs") for eid in (hb.get("eids") or []) if eid in ev_map)
            h_name = _clean(hb.get("name") or hb.get("concept"))
            h_what = _clean(hb.get("what"))
            h_why = _clean(hb.get("why_hub") or hb.get("role"))
            hub_cards.append(
                f'<article class="hub-card"><div class="eyebrow">枢纽概念 {idx}</div>'
                f'<h3>{_esc(h_name)}</h3>'
                + (f'<p><strong>是什么：</strong>{_inline_md_to_html(h_what, valid_eids)}</p>' if h_what else "")
                + (f'<p><strong>为何是枢纽：</strong>{_inline_md_to_html(h_why, valid_eids)}</p>' if h_why else "")
                + (f'<div class="cx-refs">{toks}</div>' if toks else "")
                + '</article>'
            )
        hubs_sec = f'<section class="section"><h2 class="sec-h">共享枢纽概念</h2><div class="hub-grid">{"".join(hub_cards)}</div></section>' if hub_cards else ""

        map_data = spec.get("map") or {}
        svg = render_svg_constellation(map_data, evidence, is_onboard=True, layout_errors=layout_errors)
        nb_cards = []
        for idx, nb in enumerate(map_data.get("neighbors") or [], start=1):
            toks = "".join(_tok(eid, level=ev_map[eid]["level"], tone="obs") for eid in (nb.get("eids") or []) if eid in ev_map)
            nb_cards.append(
                f'<article id="N{idx}" class="cx-card">'
                f'<div class="cx-ch"><span class="eid-chip obs">N{idx}</span><h3>{_esc(nb.get("label"))}</h3><span class="pill sm">{_esc(nb.get("relation"))}</span></div>'
                f'<p>{_inline_md_to_html(nb.get("what") or "", valid_eids)}</p>'
                + (f'<div class="cx-refs">{toks}</div>' if toks else "")
                + '</article>'
            )
        map_sec = f'<section class="section"><h2 class="sec-h">空间邻域星图</h2><div class="plate">{svg}</div><div class="cx-legend">{"".join(nb_cards)}</div></section>'

        tr = spec.get("trace") or {}
        trace_sec = f'<section class="section"><h2 class="sec-h">历史演化脊线</h2>{_render_timeline(tr, ev_map, is_onboard=True)}</section>'

        map_eids = {eid for nb in (map_data.get("neighbors") or []) for eid in (nb.get("eids") or [])}
        trace_eids = {_clean(nd.get("eid")) for nd in (tr.get("nodes") or []) if _clean(nd.get("eid"))}
        hub_eids = {eid for hb in hubs for eid in (hb.get("eids") or [])}

        def _onboard_grp(ev_it: dict[str, Any]) -> str:
            eid = ev_it["id"]
            if eid in hub_eids:
                return ' data-obgrp="hub"'
            if eid in map_eids and eid not in trace_eids:
                return ' data-obgrp="map"'
            if eid in trace_eids:
                return ' data-obgrp="trace"'
            return ' data-obgrp="map"'

        cards = _render_folio_section(
            spec,
            folio_title,
            "data-obgrp",
            [("hub", "枢纽核心"), ("map", "空间邻域"), ("trace", "演进脉络")],
            valid_eids,
            group_prefix="cards-onboard",
            extra_attr_fn=_onboard_grp,
        )
        return hubs_sec + map_sec + trace_sec + synthesis_html + cards

    if skill == "bear-propose":
        # Non-tabbed vertical stress-test report with permanent 3-stage bar
        scoop = spec.get("scoop") or {}
        quiet_indices = [int(x) for x in (scoop.get("quiet_angle_indices") or [])]
        sup_evs = [e for e in evidence if e["phase"] == "support" or (not e["phase"] and e["stance"] == "support")]
        con_evs = [e for e in evidence if e["phase"] == "counter" or (not e["phase"] and e["stance"] == "counter")]
        s1_evs = [e for e in evidence if e["phase"] in ("scoop", "novelty") or (not e["phase"] and e not in sup_evs and e not in con_evs)]

        stages_bar = (
            '<div class="stages">'
            f'<a href="#stage-1" class="stage obs"><span class="st-n">Stage 1</span><strong>查重雷达验证</strong><small>{len(s1_evs)} 篇候选重叠</small></a>'
            f'<a href="#stage-2" class="stage tes"><span class="st-n">Stage 2</span><strong>理论与方法支撑</strong><small>{len(sup_evs)} 篇奠基支撑</small></a>'
            f'<a href="#stage-3" class="stage con"><span class="st-n">Stage 3</span><strong>反证与脆弱性压测</strong><small>{len(con_evs)} 篇潜在挑战</small></a>'
            '</div>'
        )
        radar = render_svg_radar(scoop, s1_evs or evidence, quiet_angles=quiet_indices, layout_errors=layout_errors)
        crowd = _esc(scoop.get("crowded_zone") or "未见明显拥挤区")
        quiet = _esc(scoop.get("quiet_zone") or "未见明确安静区")
        s1_sec = (
            '<section id="stage-1" class="section"><h2 class="sec-h">Stage 1 · 撞车查重与安静区切入点</h2>'
            f'<div class="plate radar-grid">{radar}<div class="radar-side">'
            f'<div class="zone-box"><div><strong>拥挤区：</strong>{crowd}</div><div><strong>建议切入安静区：</strong>{quiet}</div></div>'
            '</div></div></section>'
        )
        s2_sec = (
            '<section id="stage-2" class="section"><h2 class="sec-h">Stage 2 · 前提支撑阶梯</h2>'
            + _render_support_ladder(sup_evs, spec.get("unsupported_claims") or [], valid_eids)
            + "</section>"
        )
        s3_sec = (
            '<section id="stage-3" class="section"><h2 class="sec-h">Stage 3 · 反证五维压测矩阵</h2>'
            + _render_counter_matrix(con_evs)
            + "</section>"
        )

        def _prop_stage(ev_it: dict[str, Any]) -> str:
            ph = ev_it["phase"]
            if ph in ("scoop", "novelty"):
                return ' data-pstage="s1"'
            if ph == "support" or (not ph and ev_it in sup_evs):
                return ' data-pstage="s2"'
            if ph == "counter" or (not ph and ev_it in con_evs):
                return ' data-pstage="s3"'
            return ' data-pstage="s1"'

        cards = _render_folio_section(
            spec,
            folio_title,
            "data-pstage",
            [("s1", "Stage 1 · 查重"), ("s2", "Stage 2 · 支撑"), ("s3", "Stage 3 · 反证")],
            valid_eids,
            show_response=True,
            group_prefix="cards-propose",
            extra_attr_fn=_prop_stage,
        )
        return stages_bar + s1_sec + s2_sec + s3_sec + synthesis_html + cards

    if skill == "bear-paper-evolve":
        models, today = _build_evolve_models(evidence, spec.get("date") or dt.date.today().isoformat())
        lens_and_note = _render_evolve_lens_and_note(models)
        psg_sec = f'<section class="section"><h2 class="sec-h">预印本至终版生命周期泳道</h2>{_render_evolve_passage(models, today)}</section>'
        db_sec = f'<section class="section"><h2 class="sec-h">实测结构与引文指标偏移</h2>{_render_evolve_dumbbell(models)}</section>'
        present_stages = [
            (k, lbl) for k, lbl in EVOLVE_STAGES if any(m["stage"] == k for m in models)
        ] + [
            (k, lbl) for k, lbl in EVOLVE_STAGE_ALIASES.items() if any(m["stage"] == k for m in models)
        ]
        cards = _render_folio_section(
            spec,
            folio_title,
            "data-kind" if present_stages else "",
            present_stages or None,
            valid_eids=valid_eids,
            show_response=False,
            group_prefix="cards-evolve",
        )
        ops_sec = _render_evolve_ops(spec)
        return lens_and_note + psg_sec + db_sec + synthesis_html + cards + ops_sec

    return synthesis_html + _render_folio_section(spec, folio_title, valid_eids=valid_eids, group_prefix="cards-default")


# ---------------------------------------------------------------------------
# 7. Deterministic Stylesheet Generator & Interactive JS
# ---------------------------------------------------------------------------


def _build_css() -> str:
    def _var_lines(pal: dict[str, str]) -> str:
        lines = [f"--{k}:{v};" for k, v in pal.items()]
        lines.extend([
            "--obs-t:color-mix(in srgb,var(--obs) 18%,var(--paper));",
            "--tes-t:color-mix(in srgb,var(--tes) 18%,var(--paper));",
            "--conj-t:color-mix(in srgb,var(--conj) 18%,var(--paper));",
            "--con-t:color-mix(in srgb,var(--con) 18%,var(--paper));",
            "--lac-t:color-mix(in srgb,var(--lac) 16%,var(--paper));",
            "--hatch-ink:color-mix(in srgb,var(--lac) 42%,transparent);",
            "--hatch-bg:color-mix(in srgb,var(--lac) 8%,var(--paper));",
        ])
        return "".join(lines)

    light_vars = _var_lines(TOKENS["light"])
    dark_vars = _var_lines(TOKENS["dark"])
    skill_light = "".join(f'.sheet[data-skill="{sk}"]{{--skill:{m["tint_light"]};}}' for sk, m in SKILL_THEMES.items())
    skill_dark = "".join(f'.sheet[data-skill="{sk}"]{{--skill:{m["tint_dark"]};}}' for sk, m in SKILL_THEMES.items())

    return f"""
:root{{{light_vars}--skill:{TOKENS["light"]["obs"]};}}
{skill_light}
html[data-theme="dark"]{{{dark_vars}}}
html[data-theme="dark"] .sheet{{{skill_dark.replace(".sheet", "")}}}
@media(prefers-color-scheme:dark){{html[data-theme="auto"]{{{dark_vars}}}{skill_dark}}}
*{{box-sizing:border-box;}}
html{{background:var(--canvas);color:var(--ink);scroll-behavior:smooth;}}
.folio[id],section[id],[id]{{scroll-margin-top:72px;}}
body{{margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Noto Sans SC","Helvetica Neue",Arial,sans-serif;font-size:15px;line-height:1.62;-webkit-font-smoothing:antialiased;}}
a{{color:var(--obs);text-decoration:none;}}
a:hover{{text-decoration:underline;}}
code,.mono{{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:.88em;}}
.muted{{color:var(--ink-2);}}
.sm{{font-size:12.5px;}}
.hatch{{background-color:var(--hatch-bg);background-image:repeating-linear-gradient(45deg,transparent 0 4.5px,var(--hatch-ink) 4.5px 5.5px);}}
.topbar{{position:sticky;top:0;z-index:40;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 24px;background:color-mix(in srgb,var(--paper) 92%,transparent);backdrop-filter:blur(8px);border-bottom:1px solid var(--rule);}}
.crumb{{font-size:12px;letter-spacing:.05em;color:var(--ink-2);font-weight:600;}}
.bar-acts{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;}}
.btn{{appearance:none;border:1px solid var(--rule-2);background:var(--paper);color:var(--ink);border-radius:7px;padding:6px 12px;font-size:12.5px;font-weight:500;cursor:pointer;line-height:1.2;}}
.btn:hover{{border-color:var(--ink-2);}}
.btn.pri{{background:var(--ink);color:var(--paper);border-color:var(--ink);}}
.btn.sm{{padding:4px 9px;font-size:12px;}}
.seg{{display:inline-flex;flex-wrap:wrap;border:1px solid var(--rule-2);border-radius:7px;background:var(--surface);padding:2px;gap:2px;}}
.seg button{{appearance:none;border:0;background:transparent;color:var(--ink-2);border-radius:5px;padding:4px 10px;font-size:12px;font-weight:500;cursor:pointer;}}
.seg button[aria-pressed="true"]{{background:var(--paper);color:var(--ink);box-shadow:0 1px 2px rgba(0,0,0,.08);}}
.sheet{{max-width:1040px;margin:24px auto 64px;background:var(--paper);border:1px solid var(--rule);border-top:3px solid var(--skill);border-radius:10px;padding:32px 38px;}}
.mast{{padding-bottom:20px;border-bottom:1px solid var(--rule);margin-bottom:24px;}}
.mast-top{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:10px;}}
.brand-lockup{{display:flex;align-items:center;gap:9px;}}
.sigil{{width:24px;height:24px;fill:none;stroke:var(--skill);stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round;flex:none;}}
.kicker{{font-size:11.5px;letter-spacing:.08em;font-weight:700;color:var(--ink-2);}}
.meta{{font-size:12.5px;color:var(--ink-2);}}
.h1{{margin:0 0 4px;font-size:28px;line-height:1.25;letter-spacing:-.01em;font-weight:700;}}
.subkicker{{margin:0;font-size:13px;color:var(--ink-2);}}
.verdict{{display:grid;grid-template-columns:1fr;gap:20px;background:var(--surface);border:1px solid var(--rule);border-radius:9px;padding:20px 22px;margin-bottom:28px;}}
.verdict.has-metrics{{grid-template-columns:minmax(0,1fr) 290px;align-items:start;}}
.eyebrow-row{{display:flex;align-items:center;gap:10px;margin-bottom:6px;}}
.eyebrow{{font-size:11.5px;font-weight:700;letter-spacing:.06em;color:var(--ink-2);text-transform:uppercase;}}
.vsig{{display:inline-flex;align-items:flex-end;gap:2px;height:12px;}}
.vsig i{{width:4px;background:var(--rule-2);border-radius:1px;}}
.vsig i:nth-child(1){{height:5px;}}.vsig i:nth-child(2){{height:8px;}}.vsig i:nth-child(3){{height:12px;}}
.vsig i.on{{background:var(--obs);}}
.v-title{{font-size:19px;font-weight:700;line-height:1.35;margin-bottom:6px;}}
.v-note{{margin:0;color:var(--ink-2);font-size:14px;}}
.tri-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;}}
.tri-card{{background:var(--paper);border:1px solid var(--rule);border-left:3px solid var(--obs);border-radius:7px;padding:12px 14px;}}
.tri-card.tes{{border-left-color:var(--tes);}}.tri-card.conj{{border-left-color:var(--conj);border-left-style:dashed;}}.tri-card.con{{border-left-color:var(--con);}}
.tri-t{{font-weight:700;font-size:14.5px;margin:4px 0;}}.tri-n{{margin:0;font-size:13px;color:var(--ink-2);}}
.metrics-2x2{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;}}
.metric{{background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:10px 12px;}}
.m-val{{font-size:18px;font-weight:700;line-height:1.2;font-variant-numeric:tabular-nums;}}
.m-val.m-na{{color:var(--ink-3);}}.m-lbl{{font-size:11.5px;color:var(--ink-2);margin-top:2px;}}.m-sub{{font-size:11px;color:var(--ink-3);}}
.section{{margin:30px 0 0;}}
.sec-h{{margin:0 0 12px;font-size:17px;font-weight:700;padding-bottom:8px;border-bottom:1px solid var(--rule);}}
.plate{{background:var(--surface);border:1px solid var(--rule);border-radius:9px;padding:18px 20px;}}
.cap{{display:flex;flex-wrap:wrap;gap:14px;margin-top:12px;padding-top:10px;border-top:1px dashed var(--rule);font-size:12px;color:var(--ink-2);}}
.cap span{{display:inline-flex;align-items:center;gap:6px;}}
.lg-dot{{display:inline-block;width:11px;height:11px;border-radius:3px;}}
.tok{{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--rule-2);background:var(--paper);border-radius:6px;padding:2px 7px;font-size:12px;font-weight:600;color:var(--ink);line-height:1.3;}}
.tok-obs{{border-color:color-mix(in srgb,var(--obs) 45%,var(--rule));color:var(--obs);background:var(--obs-t);}}
.tok-con{{border-color:color-mix(in srgb,var(--con) 45%,var(--rule));color:var(--con);background:var(--con-t);}}
.tok-conj{{border:1px dashed var(--conj);color:var(--conj);background:var(--conj-t);}}
.tbars{{display:inline-flex;align-items:flex-end;gap:1.5px;height:9px;}}
.tbars i{{width:2.5px;height:9px;background:currentColor;border-radius:1px;opacity:.85;}}
.tbars i:nth-child(1){{height:5px;}}.tbars i:nth-child(2){{height:7px;}}.tbars i.u{{height:5px;opacity:.35;border:1px solid currentColor;background:transparent;}}
.void{{border:1px dashed var(--rule-2);border-radius:6px;padding:6px 10px;font-size:12px;color:var(--ink-2);}}
.pill{{display:inline-flex;align-items:center;border:1px solid var(--rule-2);background:var(--paper);border-radius:999px;padding:2px 9px;font-size:12px;font-weight:500;color:var(--ink-2);}}
.pill.sm{{padding:1px 7px;font-size:11px;}}
.pill.obs{{border-color:var(--obs);color:var(--obs);background:var(--obs-t);}}
.pill.tes{{border:1px solid var(--tes);box-shadow:inset 0 0 0 1px var(--tes);color:var(--tes);background:var(--tes-t);}}
.pill.conj{{border:1px dashed var(--conj);color:var(--conj);background:var(--conj-t);}}
.pill.lac{{border-color:var(--lac);color:var(--lac);background:var(--lac-t);}}
.pill.con{{border-color:var(--con);color:var(--con);background:var(--con-t);}}
.eid-chip{{display:inline-block;padding:2px 7px;border-radius:5px;font-size:12px;font-weight:700;background:var(--obs-t);color:var(--obs);border:1px solid color-mix(in srgb,var(--obs) 35%,transparent);}}
.eid-chip.con{{background:var(--con-t);color:var(--con);border-color:color-mix(in srgb,var(--con) 35%,transparent);}}
.eref{{display:inline-block;padding:0 5px;border-radius:4px;font-size:.9em;font-weight:600;background:var(--obs-t);color:var(--obs);}}
.ladder{{display:flex;flex-direction:column;gap:10px;}}
.rung{{display:grid;grid-template-columns:130px 1fr;gap:12px;align-items:center;background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:10px 14px;}}
.rung-k{{font-weight:600;font-size:13.5px;}}.rung-toks{{display:flex;flex-wrap:wrap;gap:6px;}}
.claims-box{{margin-top:14px;padding-top:12px;border-top:1px dashed var(--rule);}}
.claim{{border-left:3px dashed var(--conj);background:var(--paper);padding:8px 12px;border-radius:5px;margin-top:8px;font-size:13.5px;}}
.claim-adv{{font-size:12.5px;color:var(--ink-2);margin-top:2px;}}
.mx{{display:flex;flex-direction:column;gap:6px;}}
.mx-row{{display:grid;grid-template-columns:138px repeat(3,minmax(0,1fr)) 74px;gap:8px;align-items:center;}}
.mx-head{{font-size:12px;font-weight:700;color:var(--ink-2);padding:0 4px;}}
.mx-ax{{font-weight:600;font-size:13.5px;padding:6px 4px;}}
.mx-cell{{background:var(--paper);border:1px solid var(--rule);border-radius:6px;padding:6px 8px;min-height:36px;display:flex;flex-wrap:wrap;gap:5px;align-items:center;}}
.cv{{width:100%;height:20px;border-radius:4px;border:1px solid var(--rule);}}
.mx-st{{font-size:12px;color:var(--ink-2);text-align:center;}}.void-sm{{padding:2px 6px;border-radius:4px;border:1px dashed var(--rule-2);}}
.radar-grid{{display:grid;grid-template-columns:minmax(0,390px) 1fr;gap:18px;align-items:center;}}
.bear-svg{{width:100%;height:auto;display:block;}}.cx-num-only{{display:none;}}
.radar-side{{display:flex;flex-direction:column;gap:10px;}}
.scoop-l{{display:flex;flex-wrap:wrap;align-items:center;gap:6px;background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:8px 12px;}}
.scoop-lk{{font-size:13px;font-weight:600;min-width:110px;}}
.zone-box{{background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:10px 12px;font-size:13px;display:flex;flex-direction:column;gap:6px;}}
.cx-legend{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:14px;}}
.cx-card{{background:var(--surface);border:1px solid var(--rule);border-radius:8px;padding:14px 16px;font-size:13.5px;}}
.cx-ch{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:6px;}}.cx-ch h3{{margin:0;font-size:15px;}}.cx-refs{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;}}
.triad{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:16px;}}
.triad-box{{background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:12px 14px;}}
.triad-box p{{margin:4px 0 0;font-size:13.5px;}}
.spine{{display:flex;flex-direction:column;gap:10px;}}
.sp-item{{display:grid;grid-template-columns:58px 20px 1fr;gap:10px;align-items:stretch;}}
.sp-yr{{font-weight:700;font-size:13px;color:var(--ink-2);text-align:right;padding-top:12px;font-variant-numeric:tabular-nums;}}
.sp-track{{position:relative;display:flex;justify-content:center;}}
.sp-track::before{{content:"";position:absolute;top:0;bottom:-10px;width:2px;background:var(--rule-2);}}
.sp-item:last-child .sp-track::before{{bottom:50%;}}
.sp-dot{{position:relative;z-index:1;margin-top:15px;width:11px;height:11px;border-radius:50%;background:var(--ink);border:2px solid var(--paper);}}
.sp-dot.cand{{background:var(--paper);border:2px dashed var(--conj);}}.sp-dot.gap{{background:var(--lac);border-radius:2px;}}.sp-dot.front{{background:var(--obs);}}
.sp-card{{background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:10px 14px;font-size:13.5px;}}
.sp-card.is-hub{{border:2px solid var(--ink);}}
.sp-head{{display:flex;flex-wrap:wrap;align-items:center;gap:7px;margin-bottom:4px;}}.sp-edge{{margin-left:auto;font-size:12px;color:var(--ink-2);}}
.bil{{display:grid;grid-template-columns:1fr 2px 1fr;gap:16px;align-items:start;}}
.bil-axis{{background:var(--ink);align-self:stretch;border-radius:2px;}}
.bil-left{{text-align:right;}}.bil-left .bil-toks{{justify-content:flex-end;}}
.bil-toks{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;}}
.cross{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:14px;padding-top:14px;border-top:1px dashed var(--rule);}}
.cross-col{{background:var(--paper);border:1px solid var(--rule);border-left:3px solid var(--obs);border-radius:7px;padding:12px 14px;font-size:13.5px;}}
.cross-col.con{{border-left-color:var(--con);}}.cross-col h5{{margin:0 0 6px;font-size:13px;}}.cross-col ul{{margin:0;padding-left:18px;}}
.hub-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;}}
.hub-card{{background:var(--surface);border:1px solid var(--rule);border-top:2.5px solid var(--ink);border-radius:8px;padding:14px 16px;font-size:13.5px;}}
.hub-card h3{{margin:4px 0 6px;font-size:15.5px;}}
.stages{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:20px 0;}}
.stage{{display:block;background:var(--surface);border:1px solid var(--rule);border-left:3px solid var(--obs);border-radius:8px;padding:12px 14px;color:var(--ink);}}
.stage.tes{{border-left-color:var(--tes);}}.stage.con{{border-left-color:var(--con);}}.st-n{{display:block;font-size:11px;font-weight:700;color:var(--ink-2);letter-spacing:.05em;}}.stage small{{display:block;color:var(--ink-2);font-size:12.5px;}}
.lensbar{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;}}
.note-guard{{background:var(--surface);border:1px solid var(--rule);border-left:3px solid var(--obs);border-radius:7px;padding:10px 14px;font-size:13px;color:var(--ink-2);display:flex;flex-wrap:wrap;align-items:center;gap:6px;}}
.psg-head{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:10px;}}
.psg-ruler{{display:grid;grid-template-columns:56px minmax(150px,220px) 1fr 125px;gap:10px;margin-bottom:6px;}}
.psg-axis{{grid-column:3;position:relative;height:18px;font-size:11px;color:var(--ink-3);border-bottom:1px solid var(--rule-2);}}
.psg-axis span{{position:absolute;transform:translateX(-50%);white-space:nowrap;}}.psg-axis[hidden]{{display:none;}}
.psg-list{{display:flex;flex-direction:column;gap:8px;}}
.psg-row{{display:grid;grid-template-columns:56px minmax(150px,220px) 1fr 125px;gap:10px;align-items:center;background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:9px 12px;color:var(--ink);}}
.psg-row:hover{{text-decoration:none;border-color:var(--obs);}}
.psg-title{{font-size:13px;font-weight:600;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}}
.psg-sub{{display:flex;flex-wrap:wrap;gap:4px;margin-top:3px;font-size:11.5px;color:var(--ink-2);}}
.psg-track{{position:relative;height:22px;background:var(--surface);border-radius:4px;overflow:hidden;border:1px solid var(--rule);}}
.psg-seg{{position:absolute;top:9px;height:4px;border-radius:2px;background:var(--obs);}}
.psg-seg.dbl{{top:8px;height:6px;background:transparent;border-top:2px solid var(--tes);border-bottom:2px solid var(--tes);border-radius:0;}}
.psg-undated{{inset:0;height:auto;border-radius:0;}}
.psg-tag{{position:absolute;top:50%;transform:translate(-50%,-50%);background:var(--paper);padding:1px 6px;border-radius:4px;font-size:11px;color:var(--ink-2);white-space:nowrap;}}
.psg-dot{{position:absolute;top:50%;width:10px;height:10px;border-radius:50%;transform:translate(-50%,-50%);background:var(--obs);border:2px solid var(--paper);}}
.psg-dot.tes{{background:var(--tes);width:11px;height:11px;}}.psg-dur{{font-size:12px;color:var(--ink-2);text-align:right;font-variant-numeric:tabular-nums;}}
.db-list{{display:flex;flex-direction:column;gap:10px;}}
.db-row{{background:var(--paper);border:1px solid var(--rule);border-radius:7px;padding:10px 14px;}}
.db-head{{display:flex;align-items:center;gap:8px;margin-bottom:8px;}}.db-name{{font-weight:600;font-size:13.5px;}}
.db-cols{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;}}
.db-cell{{display:grid;grid-template-columns:56px 1fr auto;gap:8px;align-items:center;font-size:12px;}}
.db-line{{position:relative;height:14px;background:var(--surface);border-radius:4px;border:1px solid var(--rule);}}
.db-rng{{position:absolute;top:5.5px;height:3px;background:var(--obs);border-radius:2px;}}
.db-p0,.db-p1{{position:absolute;top:50%;width:9px;height:9px;border-radius:50%;transform:translate(-50%,-50%);}}
.db-p0{{background:var(--paper);border:2px solid var(--obs);}}.db-p1{{background:var(--obs);}}
.db-bar-na{{height:14px;border-radius:4px;border:1px dashed var(--rule-2);}}
.db-void{{grid-column:1 / -1;padding:6px 10px;border-radius:5px;border:1px dashed var(--rule-2);font-size:12px;color:var(--ink-2);}}
.ov-box p{{margin:0 0 12px;}}.theme-grid,.act-grid,.dir-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;}}
.theme-card,.act-card,.dir-card{{background:var(--surface);border:1px solid var(--rule);border-radius:8px;padding:16px 18px;font-size:14px;}}
.theme-h{{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px;margin-bottom:8px;}}
.theme-n{{font-size:12px;font-weight:700;color:var(--obs);}}.theme-card h3,.act-card h3,.dir-card h3{{margin:0 0 6px;font-size:15.5px;}}
.theme-ul,.act-ol{{margin:8px 0 0;padding-left:18px;}}.theme-refs{{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;}}
.act-h{{display:flex;align-items:center;gap:8px;margin-bottom:4px;}}.act-basis{{margin-top:8px;font-size:12.5px;color:var(--ink-2);}}.pitfall{{color:var(--ink-2);}}
.folio-bar{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;}}
.folio-ops{{display:flex;align-items:center;gap:8px;}}.folio-list{{display:flex;flex-direction:column;gap:10px;}}
.folio{{background:var(--paper);border:1px solid var(--rule);border-radius:8px;overflow:hidden;}}
.folio[open]{{border-color:var(--rule-2);box-shadow:0 1px 4px rgba(0,0,0,.04);}}
.f-sum{{list-style:none;display:flex;align-items:flex-start;gap:12px;padding:14px 16px;cursor:pointer;background:var(--surface);}}
.f-sum::-webkit-details-marker{{display:none;}}
.f-main{{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px;}}
.f-title{{font-weight:700;font-size:15px;line-height:1.38;color:var(--ink);}}
.f-meta{{font-size:12.5px;color:var(--ink-2);}}
.chev{{margin-left:auto;color:var(--ink-3);transition:transform .16s ease;}}
.folio[open] .chev{{transform:rotate(180deg);}}
.f-body{{padding:14px 18px 18px;display:flex;flex-direction:column;gap:10px;border-top:1px solid var(--rule);}}
.fb-strip{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding-bottom:8px;border-bottom:1px dashed var(--rule);font-size:13.5px;}}
.fb-acts{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;}}
.link-btn{{font-size:12.5px;font-weight:500;padding:3px 8px;border:1px solid var(--rule);border-radius:5px;background:var(--surface);}}
.fb{{background:var(--surface);border:1px solid var(--rule);border-left:3px solid var(--rule-2);border-radius:6px;padding:10px 14px;font-size:13.5px;}}
.fb.obs{{border-left-color:var(--obs);background:color-mix(in srgb,var(--obs-t) 38%,var(--surface));}}
.fb.tes{{border-left:4px double var(--tes);background:color-mix(in srgb,var(--tes-t) 35%,var(--surface));}}
.fb.conj{{border-left:3px dashed var(--conj);background:color-mix(in srgb,var(--conj-t) 38%,var(--surface));}}
.fb.con{{border-left-color:var(--con);background:color-mix(in srgb,var(--con-t) 38%,var(--surface));}}
.fb h5{{margin:0 0 5px;font-size:12.5px;font-weight:700;color:var(--ink-2);}}
.fb p,.fb ul{{margin:0;}}.fb ul{{padding-left:18px;}}
.ed-trace{{font-size:12.5px;margin-bottom:6px;}}.ed-list{{display:flex;flex-direction:column;gap:4px;}}.ed-row{{display:grid;grid-template-columns:72px 1fr;gap:8px;font-size:13px;}}.ed-k{{color:var(--ink-2);font-weight:600;}}
.td-del{{background:var(--con-t);color:var(--con);text-decoration:line-through;padding:0 2px;border-radius:2px;}}
.td-ins{{background:var(--tes-t);color:var(--tes);text-decoration:none;font-weight:600;padding:0 2px;border-radius:2px;}}
.abs-fold summary{{cursor:pointer;font-size:12.5px;color:var(--ink-2);font-weight:600;}}.abs-body{{margin-top:6px;font-size:12.5px;color:var(--ink-2);}}
.tbl-wrap{{overflow-x:auto;border:1px solid var(--rule);border-radius:8px;background:var(--paper);}}
.tbl{{width:100%;border-collapse:collapse;font-size:13px;}}
.tbl th,.tbl td{{text-align:left;padding:8px 11px;border-bottom:1px solid var(--rule);vertical-align:top;}}
.tbl th{{background:var(--surface);font-weight:600;color:var(--ink-2);}}.tbl td.num,.tbl th.num{{text-align:right;font-variant-numeric:tabular-nums;}}
.ledger-fold summary{{cursor:pointer;}}.paid-ledger{{margin-top:12px;text-align:right;}}
.folio[hidden]{{display:none;}}
@media(max-width:760px){{
  .topbar{{padding:8px 14px;}}.sheet{{margin:0;border:0;border-top:3px solid var(--skill);border-radius:0;padding:20px 16px 40px;}}
  .h1{{font-size:22px;}}.verdict.has-metrics,.radar-grid,.tri-grid,.cx-legend,.triad,.bil,.cross,.stages,.theme-grid,.act-grid,.dir-grid,.db-cols{{grid-template-columns:1fr;}}
  .bil-axis{{height:2px;width:100%;}}.bil-left{{text-align:left;}}.bil-left .bil-toks{{justify-content:flex-start;}}
  .rung,.mx-row,.psg-row{{grid-template-columns:1fr;gap:6px;}}.mx-head,.psg-ruler{{display:none;}}
  .mx-cell{{flex-wrap:nowrap;}}.mx-cell::before{{content:attr(data-threat);font-size:11.5px;font-weight:600;color:var(--ink-2);min-width:44px;flex:none;}}
  .psg-dur{{text-align:left;}}.ed-row{{grid-template-columns:1fr;gap:2px;}}
}}
@media(max-width:560px){{.cx-lbl,.cx-num,.cx-relpill{{display:none;}}.cx-num-only{{display:block;}}}}
@media print{{
  html{{background:#fff;color:#000;}}.topbar,.folio-bar,.lensbar,.btn{{display:none!important;}}
  .sheet{{border:0;margin:0;padding:0;max-width:none;}}
  .folio,.folio .f-body{{display:block!important;}}
}}
"""


INTERACTIVE_JS = r"""
(() => {
  const root = document.documentElement;
  const setTheme = (mode) => {
    root.setAttribute("data-theme", mode);
    document.querySelectorAll("[data-theme-btn]").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.themeBtn === mode));
    });
    try { localStorage.setItem("bear_theme", mode); } catch (_) {}
  };
  try {
    const saved = localStorage.getItem("bear_theme");
    if (saved && ["light", "auto", "dark"].includes(saved)) setTheme(saved);
  } catch (_) {}

  const readJson = (id) => {
    const el = document.getElementById(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent || "{}"); } catch (_) { return null; }
  };
  const bibData = readJson("bear-bib-data") || {};
  const mdData = readJson("bear-md-data");

  const downloadFile = (name, text, mime) => {
    const blob = new Blob([text], { type: mime + ";charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  };

  let activeFilter = { targetId: null, attr: "", val: "all" };
  let activeLens = "all";

  const syncListVisibility = (listId) => {
    const list = document.getElementById(listId);
    if (!list) return;
    let vis = 0, tot = 0;
    list.querySelectorAll(":scope > .folio").forEach((el) => {
      tot++;
      const okFilter =
        activeFilter.targetId !== listId ||
        activeFilter.val === "all" ||
        (el.getAttribute(activeFilter.attr) || "") === activeFilter.val;
      const okLens =
        listId !== "cards-evolve" ||
        activeLens === "all" ||
        el.getAttribute("data-" + activeLens) === "1";
      const hit = okFilter && okLens;
      el.hidden = !hit;
      if (hit) vis++;
    });
    const cnt = document.querySelector(`[data-flt-count="${listId}"]`);
    if (cnt) cnt.textContent = vis === tot ? `共 ${tot} 篇` : `显示 ${vis} / ${tot} 篇`;
    if (listId === "cards-evolve") {
      const lcnt = document.getElementById("ev-lens-cnt");
      if (lcnt) lcnt.textContent = `当前显示 ${vis} / ${tot} 篇`;
    }
  };

  const applyFilter = (targetId, attr, val) => {
    activeFilter = { targetId, attr, val };
    syncListVisibility(targetId);
  };

  const applyLens = (mode) => {
    activeLens = mode;
    syncListVisibility("cards-evolve");
  };

  const revealHash = (id) => {
    const target = document.getElementById(id.replace(/^#/, ""));
    if (!target) return;
    if (target.matches(".folio")) {
      target.hidden = false;
      target.open = true;
    }
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  document.addEventListener("click", async (e) => {
    const thBtn = e.target.closest("[data-theme-btn]");
    if (thBtn) { setTheme(thBtn.dataset.themeBtn); return; }

    const foldBtn = e.target.closest("[data-fold-target]");
    if (foldBtn) {
      const open = foldBtn.dataset.foldAct === "open";
      const list = document.getElementById(foldBtn.dataset.foldTarget);
      if (list) list.querySelectorAll(":scope > .folio").forEach((f) => { f.open = open; });
      return;
    }

    const fltBtn = e.target.closest("[data-flt-val]");
    if (fltBtn) {
      const grp = fltBtn.closest("[data-flt-target]");
      if (!grp) return;
      grp.querySelectorAll("[data-flt-val]").forEach((b) => b.setAttribute("aria-pressed", String(b === fltBtn)));
      applyFilter(grp.dataset.fltTarget, grp.dataset.fltAttr, fltBtn.dataset.fltVal);
      return;
    }

    const lensBtn = e.target.closest("[data-lens]");
    if (lensBtn) {
      const grp = lensBtn.closest(".seg");
      if (grp) grp.querySelectorAll("[data-lens]").forEach((b) => b.setAttribute("aria-pressed", String(b === lensBtn)));
      applyLens(lensBtn.dataset.lens);
      return;
    }

    const psgBtn = e.target.closest("[data-psg-set]");
    if (psgBtn) {
      const mode = psgBtn.dataset.psgSet;
      const psg = psgBtn.closest(".psg");
      if (!psg) return;
      psgBtn.closest(".seg").querySelectorAll("[data-psg-set]").forEach((b) => b.setAttribute("aria-pressed", String(b === psgBtn)));
      const ar = psg.querySelector(".axis-rel"), ac = psg.querySelector(".axis-cal");
      if (ar && ac) { ar.hidden = mode !== "rel"; ac.hidden = mode !== "cal"; }
      psg.querySelectorAll(".psg-span").forEach((s) => {
        s.style.left = (s.getAttribute("data-" + mode + "-l") || "0") + "%";
        s.style.width = (s.getAttribute("data-" + mode + "-w") || "1") + "%";
      });
      psg.querySelectorAll(".psg-pos").forEach((d) => {
        d.style.left = (d.getAttribute("data-" + mode) || "0") + "%";
      });
      return;
    }

    const copyBtn = e.target.closest("[data-copy-bib]");
    if (copyBtn) {
      const text = bibData[copyBtn.dataset.copyBib] || "";
      if (!text) return;
      try { await navigator.clipboard.writeText(text); } catch (_) {
        const ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      const orig = copyBtn.textContent;
      copyBtn.textContent = "已复制";
      setTimeout(() => { copyBtn.textContent = orig; }, 1400);
      return;
    }

    if (e.target.closest("[data-dl-bib]") && bibData.ALL) {
      downloadFile("references.bib", bibData.ALL, "application/x-bibtex");
      return;
    }
    if (e.target.closest("[data-dl-md]") && mdData) {
      downloadFile("report.md", mdData, "text/markdown");
      return;
    }

    const anchor = e.target.closest('a[href^="#E"], a[href^="#N"], a[href^="#stage-"]');
    if (anchor) {
      e.preventDefault();
      revealHash(anchor.getAttribute("href"));
    }
  });

  if (location.hash) revealHash(location.hash);

  let prePrintState = [];
  window.addEventListener("beforeprint", () => {
    prePrintState = [];
    document.querySelectorAll(".folio").forEach((f) => {
      prePrintState.push([f, f.open]);
      f.open = true;
    });
  });
  window.addEventListener("afterprint", () => {
    prePrintState.forEach(([f, wasOpen]) => { f.open = wasOpen; });
    prePrintState = [];
  });
})();
"""


def _render_svg_sprite() -> str:
    symbols = "".join(
        f'<symbol id="sg-{_esc(sk)}" viewBox="0 0 24 24">{m["sigil"]}</symbol>'
        for sk, m in SKILL_THEMES.items()
    )
    return (
        '<svg width="0" height="0" style="position:absolute;width:0;height:0;overflow:hidden" aria-hidden="true">'
        '<defs>'
        '<pattern id="bear-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<line x1="0" y1="0" x2="0" y2="7" stroke="var(--hatch-ink)" stroke-width="1.35"/>'
        '</pattern>'
        f'{symbols}</defs></svg>'
    )


def render_html_report(spec: dict[str, Any], bib_all_text: str, layout_errors: list[tuple[str, str]] | None = None) -> str:
    skill = spec["skill"]
    meta = SKILL_THEMES[skill]
    valid_eids = {e["id"] for e in spec["evidence"]}

    synthesis_html = _render_synthesis_section(spec, valid_eids)
    body_html = _render_signature_and_body(spec, synthesis_html=synthesis_html, layout_errors=layout_errors)
    actions_html = _render_actions_section(spec, valid_eids)
    dirs_html = _render_directions_section(spec, valid_eids)
    ledger_html = _render_transparency_ledger(spec)

    bib_map = {e["id"]: e["bib"] for e in spec["evidence"] if e.get("bib")}
    bib_map["ALL"] = bib_all_text
    bib_json = json.dumps(bib_map, ensure_ascii=False).replace("</", "<\\/")
    md_json = json.dumps(render_markdown_report(spec), ensure_ascii=False).replace("</", "<\\/")

    dl_bib_btn = '<button type="button" class="btn" data-dl-bib>下载 BibTeX</button>' if bib_all_text else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(spec["topic"])} · {_esc(meta["name"])}</title>
<style>{_build_css()}</style>
</head>
<body>
{_render_svg_sprite()}
<nav class="topbar" aria-label="报告工具栏">
  <div class="crumb">BEAR · {_esc(skill.upper())} · {_esc(meta["name"])}</div>
  <div class="bar-acts">
    {dl_bib_btn}
    <button type="button" class="btn pri" data-dl-md>导出 Markdown</button>
    <div class="seg" role="group" aria-label="配色模式">
      <button type="button" data-theme-btn="light" aria-pressed="false">浅色</button>
      <button type="button" data-theme-btn="auto" aria-pressed="true">自动</button>
      <button type="button" data-theme-btn="dark" aria-pressed="false">深色</button>
    </div>
  </div>
</nav>
<main class="sheet" data-skill="{_esc(skill)}">
  {_render_masthead(spec)}
  {_render_verdict(spec, valid_eids)}
  {body_html}
  {actions_html}
  {dirs_html}
  {ledger_html}
</main>
<script type="application/json" id="bear-bib-data">{bib_json}</script>
<script type="application/json" id="bear-md-data">{md_json}</script>
<script>{INTERACTIVE_JS}</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# 8. Deterministic Markdown & TUI Renderers
# ---------------------------------------------------------------------------


def render_markdown_report(spec: dict[str, Any]) -> str:
    evidence = spec["evidence"]
    queries = spec["queries"]
    verdict = spec.get("verdict") or {}
    empty_cnt = sum(1 for q in queries if q["result_count"] == 0)
    backends_str = ", ".join(spec["search_backends"])

    fm_lines = [
        "---",
        f'skill: {spec["skill"]}',
        f'topic: {json.dumps(spec["topic"], ensure_ascii=False)}',
        f'date: {spec["date"]}',
        f'generated_at: {spec["generated_at"]}',
        f'query_count: {len(queries)}',
        f'result_count: {len(evidence)}',
        f'empty_result_count: {empty_cnt}',
        "output_files:",
        '  markdown: "report.md"',
        '  html: "report.html"',
        '  bibtex: "references.bib"',
        "search_backends:",
    ]
    for b in spec["search_backends"]:
        fm_lines.append(f'  - {json.dumps(b, ensure_ascii=False)}')
    fm_lines.append('source_policy: "All papers, authors, and claims come strictly from verified raw search records."')
    fm_lines.append("queries:")
    for q in queries:
        fm_lines.append(f'  - id: {q["id"]}')
        fm_lines.append(f'    label: {json.dumps(q["label"], ensure_ascii=False)}')
        fm_lines.append(f'    query: {json.dumps(q["query"], ensure_ascii=False)}')
        fm_lines.append(f'    backend: {json.dumps(q["backend"], ensure_ascii=False)}')
        fm_lines.append(f'    result_count: {q["result_count"]}')
        fm_lines.append(f'    useful_count: {q["useful_count"]}')
    fm_lines.append("---\n")

    verdict_title = verdict.get("title") or ""
    verdict_note = verdict.get("note") or ""
    if not verdict_title and isinstance(verdict.get("tri"), list) and len(verdict["tri"]) >= 2:
        verdict_title = verdict["tri"][1].get("title") or ""
        verdict_note = verdict["tri"][1].get("note") or ""

    md = [
        "\n".join(fm_lines),
        f'# {spec["topic"]}\n',
        f'> 一句话结论：{verdict_title}',
        f'> 可信边界：所有结果来自本次真实文献检索（{backends_str}）；未检索到的内容没有补写。\n',
        "## 1. 核心结论与关键指标\n",
        "| 指标 | 值 |",
        "|---|---|",
        f"| 有效文献 | {len(evidence)} |",
        f"| 检索方向 | {len(queries)} |",
        f"| 空结果查询 | {empty_cnt} |",
        f"| 检索通道 | {backends_str} |\n",
    ]
    if isinstance(verdict.get("tri"), list) and len(verdict["tri"]) == 3:
        for card in verdict["tri"]:
            md.append(f'- **{card.get("eyebrow")}**：{card.get("title")}（{card.get("note")}）')
        md.append("")
    elif verdict_note:
        md.append(f"{verdict_note}\n")

    syn = spec.get("synthesis") or {}
    md.append(f'## 2. {syn.get("title") or "主题进展深度综述与专题脉络"}\n')
    for p in (syn.get("overview") or []):
        md.append(f"{p}\n")
    for idx_t, th in enumerate(syn.get("themes") or [], start=1):
        tag_s = f' [{th["tag"]}]' if th.get("tag") else ""
        eids_s = f'（支撑文献：{", ".join(th.get("eids") or [])}）' if th.get("eids") else ""
        md.append(f'### 2.{idx_t} {th.get("title")}{tag_s}{eids_s}\n')
        if th.get("analysis"):
            md.append(f'{th["analysis"]}\n')
        for tk in (th.get("takeaways") or []):
            md.append(f"- {tk}")
        if th.get("takeaways"):
            md.append("")

    md.append("## 3. 结构化图谱与核心格局概览\n")
    if spec["skill"] in ("bear-map", "bear-onboard") and spec.get("map"):
        map_data = spec["map"]
        c_lbl = _clean((map_data.get("center") or {}).get("label")).replace('"', "'")
        md.append("```mermaid\nflowchart LR")
        for i, nb in enumerate(map_data.get("neighbors") or [], start=1):
            n_lbl = _clean(nb.get("label")).replace('"', "'")
            r_lbl = _clean(nb.get("relation") or "相关").replace('"', "'")
            md.append(f'  C["{c_lbl}"] -->|"{r_lbl}"| N{i}["{n_lbl}"]')
        md.append("```\n")
        md.append("| 邻居概念 | 关系 | 支撑文献 | 是什么 | 与中心连接 |")
        md.append("|---|---|---|---|---|")
        for nb in map_data.get("neighbors") or []:
            md.append(f'| {nb.get("label")} | {nb.get("relation")} | {", ".join(nb.get("eids") or []) or "▨ 未锚定"} | {nb.get("what")} | {nb.get("link")} |')
        md.append("")
    if spec["skill"] in ("bear-trace", "bear-onboard") and spec.get("trace"):
        tr = spec["trace"]
        md.append(f'- **贯穿问题**：{tr.get("core_question") or "—"}')
        md.append(f'- **开放边缘**：{tr.get("open_edge") or "—"}\n')
        md.append("| 年份 | 文献 ID | 转折点 | 改变了什么 | 关系 |")
        md.append("|---:|---|---|---|---|")
        for nd in (tr.get("nodes") or []):
            if nd.get("is_gap"):
                md.append(f'| {nd.get("year") or "缺口"} | ▨ | 检索缺口 | {nd.get("note") or nd.get("changed")} | — |')
            else:
                md.append(f'| {nd.get("year") or ""} | {nd.get("eid") or ""} | {nd.get("turning") or ""} | {nd.get("changed") or ""} | {nd.get("edge") or ""} |')
        md.append("")
    if spec["skill"] == "bear-review" and spec.get("cross_analysis"):
        ca = spec["cross_analysis"]
        md.append("### 有支持 · 未见反对\n")
        for x in (ca.get("support_only") or []):
            md.append(f"- {x}")
        md.append("\n### 有反对 · 缺乏支持（最脆弱处）\n")
        for x in (ca.get("counter_only") or []):
            md.append(f"- {x}")
        md.append("")
    if spec["skill"] in ("bear-scoop", "bear-propose") and spec.get("scoop"):
        sc = spec["scoop"]
        md.append(f'- **拥挤区**：{sc.get("crowded_zone") or "▨ 未见明显拥挤区"}')
        md.append(f'- **安静区**：{sc.get("quiet_zone") or "▨ 未见明确安静区"}\n')
    if spec["skill"] == "bear-paper-evolve":
        models_md, _ = _build_evolve_models(evidence, spec.get("date") or dt.date.today().isoformat())
        md.append("| 文献 ID | 生命周期状态 | 版本跃迁 | 跨度 (测量锚点) | 对比深度 | 审稿证据等级 | 正式出处 / DOI |")
        md.append("|---|---|---|---|---|---|---|")
        stage_zh_map = dict(EVOLVE_STAGES)
        stage_zh_map.update(EVOLVE_STAGE_ALIASES)
        for m_row in models_md:
            e = m_row["card"]
            evo = m_row["evo"]
            st_lbl = stage_zh_map.get(m_row["stage"], m_row["stage"] or "—")
            ver_s = f'v1→{m_row["latest_v"]}' if m_row["vc"] >= 2 else (m_row["latest_v"] or "—")
            if m_row["undated_cnt"] > 0:
                ver_s += f' (+{m_row["undated_cnt"]} 无日期)'
            dt_lbl = EVOLVE_DIFF_LABELS.get(evo.get("diff_tier"), evo.get("diff_tier") or "—")
            rt_lbl = {"verified_review_record": "公开审稿实录", "inferred_from_diff": "Diff 推演", "none": "单版/无差异"}.get(evo.get("review_evidence_tier"), "—")
            f_doi = evo.get("formal_doi") or (f'arXiv:{e["arxiv_id"]} (无会议DOI)' if e.get("arxiv_id") else "无DOI")
            md.append(f'| {e["id"]} | {st_lbl} | {ver_s} | {m_row["span_label"]} | {dt_lbl} | {rt_lbl} | {e["venue"]} ({f_doi}) |')
        md.append("")
    if spec["skill"] not in ("bear-map", "bear-trace", "bear-onboard", "bear-paper-evolve"):
        md.append("| 文献 ID | 分类 | 强度/等级 | 核心定位说明 |")
        md.append("|---|---|---|---|")
        for e in evidence:
            cat = e.get("scoop_layer") if e.get("scoop_layer") != "unclassified" else (e.get("category") or e.get("kind"))
            md.append(f'| {e["id"]} | {cat} | {e["level_label"]} | {e["relation"]} |')
        md.append("")

    md.append("## 4. 可执行研究行动方案\n")
    if spec.get("actions"):
        for idx_a, a in enumerate(spec["actions"], start=1):
            prio = f'[{a["priority"]}] ' if a.get("priority") else ""
            md.append(f'### A{idx_a}. {prio}{a.get("scene")}：{a.get("action")}\n')
            if a.get("detail"):
                md.append(f'{a["detail"]}\n')
            for st_idx, st in enumerate(a.get("steps") or [], start=1):
                md.append(f"{st_idx}. {_strip_step_prefix(st)}")
            if a.get("steps"):
                md.append("")
            if a.get("basis"):
                md.append(f'- **文献依据**：{a["basis"]}\n')
    else:
        md.append("▨ 未提供结构化研究行动方案。\n")

    md.append("## 5. 潜在研究方向与开放课题\n")
    for idx_d, d_item in enumerate(spec.get("research_directions") or [], start=1):
        t_lbl = f' ({d_item["type"]})' if d_item.get("type") else ""
        md.append(f'### D{idx_d}. {d_item.get("title")}{t_lbl}\n')
        md.append(f'- **立题依据与文献缺口**：{d_item.get("rationale") or ""}')
        md.append(f'- **建议切入与验证路径**：{d_item.get("approach") or ""}')
        if d_item.get("pitfall"):
            md.append(f'- **潜在难点与避坑提示**：{d_item["pitfall"]}')
        if d_item.get("eids"):
            md.append(f'- **参考锚点**：{", ".join(d_item["eids"])}')
        md.append("")

    md.append("## 6. 文献证据总表与单篇深度精读\n")
    md.append("| ID | 分类 | 等级 | 作者年份 | 标题 | DOI | Query |")
    md.append("|---|---|---|---|---|---|---|")
    for e in evidence:
        cat = e.get("scoop_layer") if e.get("scoop_layer") != "unclassified" else (e.get("category") or e.get("kind"))
        md.append(f'| {e["id"]} | {cat} | {e["level_label"]} | {e["authors_year"]} | {e["title"]} | {e["doi"]} | {e["query_id"] or "▨ 未记录"} |')
    md.append("")

    for e in evidence:
        title_md = f'[{e["title"]}]({e["url"]})' if e.get("url") else e["title"]
        cites_s = f' · 被引 {e["citations"]}' if e.get("citations") is not None else ""
        ppr_s = " · [预印本]" if e.get("is_preprint") else ""
        md.append(f'### {e["id"]}. {e["authors_year"]}\n')
        md.append(f'**标题**：{title_md}')
        md.append(f'**出处与分级**：{e["venue"] or e["source"]}{ppr_s}{cites_s} · {e["level_label"]} · BibTeX Key `{e["bib_key"]}` · Query `{e["query_id"] or "未记录"}`')
        md.append(f'**核心定位**：{e["relation"]}')
        if e.get("study_design"):
            md.append(f'**研究设计与对象**：{e["study_design"]}')
        if e.get("key_findings"):
            md.append("**核心发现与证据**：")
            for kf in e["key_findings"]:
                md.append(f"- {kf}")
        if e.get("implication"):
            md.append(f'**对本主题的启示与边界**：{e["implication"]}')
        if e.get("evolve"):
            evo = e["evolve"]
            d = evo.get("diff") or {}
            md.append(f'**版本溯源**：`{evo.get("preprint_id") or "—"}` ({evo.get("preprint_v1_date") or "?"}) → `{evo.get("preprint_latest_version") or "—"}` → **{evo.get("formal_venue") or e["venue"]}** ({evo.get("formal_year") or e["year"]})')
            md.append(f'**实测客观改动 [{EVOLVE_DIFF_LABELS.get(evo.get("diff_tier"), evo.get("diff_tier"))}]**：')
            if d.get("title_changed") and evo.get("preprint_v1_title"):
                md.append(f'- 标题演变："{evo["preprint_v1_title"]}" → "{e["title"]}"')
            for snip in (d.get("abstract_diff_snippets") or [])[:3]:
                md.append(f'- 摘要变动：{snip}')
            if d.get("sections_added"):
                md.append(f'- 新增章节：{"、".join(d["sections_added"][:8])}')
            if d.get("captions_added"):
                md.append(f'- 图表变化：v1 {d.get("captions_v1_count", 0)} → 终版 {d.get("captions_final_count", 0)}（新增：{"；".join(d["captions_added"][:3])}）')
            if d.get("added_references"):
                md.append(f'- 新增引用 ({len(d["added_references"])})：{"；".join(d["added_references"][:5])}')
            if evo.get("observed_summary"):
                md.append(f'- 演化综述：{evo["observed_summary"]}')
            if evo.get("review_evidence_tier") == "verified_review_record" and (evo.get("verified_review_points") or evo.get("verified_review_excerpts")):
                md.append(f'**公开审稿实录 ({evo.get("review_transport") or "OpenReview"})**：')
                for vp in (evo.get("verified_review_points") or evo.get("verified_review_excerpts"))[:4]:
                    md.append(f'- {vp}')
            if evo.get("inferred_reviewer_pushback"):
                md.append('**审稿反馈推演（基于实测改动，非审稿原文）**：')
                for ip in evo["inferred_reviewer_pushback"]:
                    md.append(f'- {ip}')
        if e.get("response"):
            md.append(f'**审稿回应与实验预案**：{e["response"]}')
        if e.get("abstract_en") or e.get("tldr_en") or e.get("abstract_zh"):
            md.append("\n<details>\n<summary>英文原文摘要（Original Abstract）</summary>\n")
            if e.get("abstract_zh"):
                md.append(f'**中文要点补充**：{e["abstract_zh"]}\n')
            if e.get("abstract_en"):
                md.append(f'**Original Abstract**：{e["abstract_en"]}')
            elif e.get("tldr_en"):
                md.append(f'**[AI TLDR]**：{e["tldr_en"]}')
            md.append("\n</details>\n")
        else:
            md.append("")

    md.append("## 7. 检索透明度账本\n")
    md.append("| Query ID | 方向 | 实际检索式 | 通道 | 返回 | 采用 | 状态 |")
    md.append("|---|---|---|---|---:|---:|---|")
    for q in queries:
        md.append(f'| {q["id"]} | {q["label"]} | `{q["query"]}` | {q["backend"]} ({q["mode"]}) | {q["result_count"]} | {q["useful_count"]} | {q["status"]} |')
    md.append("")

    md.append("## 8. 可复用结构化索引\n")
    compact = {
        "skill": spec["skill"],
        "topic": spec["topic"],
        "evidence": [
            {
                "id": e["id"], "bib_key": e["bib_key"], "authors_year": e["authors_year"],
                "title": e["title"], "doi": e["doi"], "query_id": e["query_id"],
                "level": e["level"], "relation": e["relation"],
            }
            for e in evidence
        ],
    }
    md.append("```json\n" + json.dumps(compact, ensure_ascii=False, indent=2) + "\n```\n")
    return "\n".join(md)


def render_tui_summary(spec: dict[str, Any], out_dir: Path) -> str:
    verdict = spec.get("verdict") or {}
    v_title = verdict.get("title") or ""
    if not v_title and isinstance(verdict.get("tri"), list) and len(verdict["tri"]) >= 2:
        v_title = verdict["tri"][1].get("title") or ""
    lines = [
        f'━━━ {spec["skill"]} · {spec["topic"]} ━━━',
        f'核心判断：{v_title}',
        f'有效文献：{len(spec["evidence"])} 篇 · 检索方向：{len(spec["queries"])} 个 · 通道：{" / ".join(spec["search_backends"])}',
        "─────────────────────────────────────",
    ]
    bars = {3: "████████░░", 2: "█████░░░░░", 1: "███░░░░░░░", 0: "░░░░░░░░░░"}
    for e in spec["evidence"][:5]:
        bar = bars.get(e["level"], "░░░░░░░░░░")
        lines.append(f'▸ [{e["id"]}] {e["authors_year"]} — "{e["title"][:68]}"')
        lines.append(f'  等级 {bar} {e["level_label"]} · → {e["relation"]}')
    if len(spec["evidence"]) > 5:
        lines.append(f'… 其余 {len(spec["evidence"]) - 5} 篇详见 {out_dir}/report.html')
    lines.extend([
        "─────────────────────────────────────",
        f'输出文件：{out_dir}/report.md | {out_dir}/report.html | {out_dir}/references.bib',
    ])
    return "\n".join(lines)


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Deterministic HTML/Markdown/BibTeX renderer for bear-research-skills.")
    parser.add_argument("spec_pos", nargs="?", default="", help="Path to report_spec.json.")
    parser.add_argument("--spec", default="", help="Path to report_spec.json (optional if passed positionally).")
    parser.add_argument("--raw-dir", default="", help="Directory containing raw *.json search outputs (defaults to spec parent dir).")
    parser.add_argument("--out-dir", default="", help="Target report output directory (defaults to parent of .raw, or spec parent dir).")
    parser.add_argument("--lint", action="store_true", help="Validate spec against raw files + check token contrast & SVG collisions without writing outputs.")
    parser.add_argument("--allow-minimal", action="store_true", help="Skip richness gates for legacy minimal report specs.")
    args = parser.parse_args()

    spec_raw = args.spec or args.spec_pos
    if not spec_raw:
        parser.error("Path to report_spec.json is required (positional or --spec)")

    spec_path = Path(spec_raw).resolve()
    raw_dir = Path(args.raw_dir).resolve() if args.raw_dir else spec_path.parent
    out_dir = Path(args.out_dir).resolve() if args.out_dir else (spec_path.parent.parent if spec_path.parent.name == ".raw" else spec_path.parent)
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "errors": [{"field": "spec", "error": str(exc), "fix": "Ensure valid UTF-8 JSON"}]}, ensure_ascii=False, indent=2))
        return 4

    hydrated, errors = validate_and_hydrate(spec, raw_dir, allow_minimal=args.allow_minimal)
    errors.extend(_verify_token_contrasts())

    bib_all = "\n\n".join(e["bib"] for e in hydrated["evidence"] if e.get("bib")) + ("\n" if hydrated["evidence"] else "")
    layout_errors: list[tuple[str, str]] = []
    html_text = render_html_report(hydrated, bib_all, layout_errors=layout_errors) if not errors else ""
    for a_tag, b_tag in layout_errors:
        errors.append({
            "field": "svg_layout",
            "error": f"SVG bounding box collision between '{a_tag}' and '{b_tag}'",
            "fix": "Shorten node/angle labels or adjust distribution",
        })

    if errors:
        print(json.dumps({"ok": False, "errors": errors, "warnings": hydrated.get("_warnings") or []}, ensure_ascii=False, indent=2))
        return 4

    if args.lint:
        print(json.dumps({
            "ok": True,
            "skill": hydrated["skill"],
            "evidence_count": len(hydrated["evidence"]),
            "query_count": len(hydrated["queries"]),
            "warnings": hydrated.get("_warnings") or [],
        }, ensure_ascii=False, indent=2))
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "references.bib").write_text(bib_all, encoding="utf-8")
    (out_dir / "report.md").write_text(render_markdown_report(hydrated), encoding="utf-8")
    (out_dir / "report.html").write_text(html_text, encoding="utf-8")

    print(render_tui_summary(hydrated, out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
