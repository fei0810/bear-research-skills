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
import shutil
import sys
from typing import Any
from urllib.parse import urlparse
import uuid

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bear_search as bs  # noqa: E402


BEAR_VERSION = bs.BEAR_VERSION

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

# Unified SKILL_THEMES registry (single-source tint_light/tint_dark/sigil/folio_title).
SKILL_THEMES: dict[str, dict[str, Any]] = {
    "bear-support": {
        "name": "证据阶梯报告",
        "label": "SUPPORT EVIDENCE LADDER",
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


_configure_stdio = bs._configure_stdio


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


_clean = bs._clean_text
_norm_doi = bs._normalize_doi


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

    def _repl_code(m: re.Match[str]) -> str:
        return _stash(f"<code>{_esc(m.group(1))}</code>")

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _repl_link, raw)
    s = re.sub(r"`([^`]+)`", _repl_code, s)
    if valid_eids:
        sorted_eids = sorted((re.escape(e) for e in valid_eids if e), key=len, reverse=True)
        eid_alt = "|".join(sorted_eids)
        s = re.sub(rf"\[({eid_alt})\]|(?<![A-Za-z0-9_-])({eid_alt})(?![A-Za-z0-9_-])", lambda m: _repl_eid_group(m, valid_eids, _stash), s)
    s = _esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    for idx, frag in enumerate(tokens):
        s = s.replace(f"\x00T{idx}T\x00", frag)
    return s


def _repl_eid_group(m: re.Match[str], valid_eids: set[str], stash_fn: Any) -> str:
    eid = m.group(1) or m.group(2) or ""
    if eid in valid_eids:
        return stash_fn(f'<a class="eref" href="#{_esc(eid)}">{_esc(eid)}</a>')
    return m.group(0)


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


_escape_bib = bs._escape_bib
_PREPRINT_DOI_PREFIXES = bs._PREPRINT_DOI_PREFIXES
_is_preprint_doi = bs._is_preprint_doi
_AMBIGUOUS_REF = "__AMBIGUOUS_REF__"


def _raw_paper_signature(item: dict[str, Any]) -> str:
    doi = _norm_doi(item.get("doi"))
    if doi:
        return f"doi:{doi}"
    arx = _clean(item.get("arxiv_id")).lower()
    if arx:
        return f"arxiv:{re.sub(r'v[0-9]+$', '', arx)}"
    pmid = _clean(item.get("pmid"))
    if pmid:
        return f"pmid:{pmid}"
    return f"title:{_norm_title(item.get('title'))}|{_clean(item.get('year'))}"


def _build_bib_entry(raw_item: dict[str, Any], key: str) -> str:
    existing = _clean(raw_item.get("bib") or raw_item.get("bibtex"))
    if existing and existing.startswith("@"):
        return re.sub(r"^(@\w+\{)[^,]+,", rf"\g<1>{key},", existing, count=1)
    return bs._synthesize_bib(raw_item, key)


def _unique_bib_key(raw_item: dict[str, Any], used_keys: set[str], idx: int) -> str:
    # A manuscript upgrade carries its original key through the evidence
    # cards, Markdown and downloadable BibTeX, including digit-leading keys.
    evolution = raw_item.get("evolve")
    if isinstance(evolution, dict):
        original = _clean(evolution.get("bib_key"))
        if original and re.fullmatch(r"[\w:./+-]+", original) and original not in used_keys:
            used_keys.add(original)
            return original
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


def _register_raw_ref(
    by_ref: dict[str, Any],
    ref_key: str,
    item: dict[str, Any],
) -> None:
    if not ref_key:
        return
    sig = _raw_paper_signature(item)
    iid = _clean(item.get("item_id"))
    existing = by_ref.get(ref_key)
    if existing is None:
        by_ref[ref_key] = item
        return
    if isinstance(existing, dict) and existing.get(_AMBIGUOUS_REF):
        if iid and iid not in existing["item_ids"]:
            existing["item_ids"].append(iid)
        return
    if _raw_paper_signature(existing) != sig:
        by_ref[ref_key] = {
            _AMBIGUOUS_REF: True,
            "item_ids": [x for x in (_clean(existing.get("item_id")), iid) if x],
        }


def load_raw_index(raw_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_ref: dict[str, dict[str, Any]] = {}
    queries_meta: dict[str, dict[str, Any]] = {}
    if not raw_dir.exists():
        return by_ref, queries_meta

    exact_ids: set[str] = set()
    deferred_short_aliases: list[tuple[str, dict[str, Any]]] = []

    for path, data in bs.load_raw_records(raw_dir):
        cur_attempt_id = ""
        if isinstance(data, dict) and ("items" in data or "results" in data):
            raw_items = data.get("items") if "items" in data else (data.get("results") or [])
            qid = _clean(data.get("query_id")) or path.stem
            attempt_id = _clean(data.get("attempt_id")) or qid
            if attempt_id in queries_meta:
                attempt_id = f"{attempt_id}@{path.stem}"
            cur_attempt_id = attempt_id
            raw_cnt = data.get("count")
            if raw_cnt is None and _clean(data.get("status")) in ("budget_exceeded", "skipped_max_queries"):
                count_val: int | None = None
            elif raw_cnt is None:
                count_val = len(raw_items or []) if raw_items else None
            else:
                count_val = int(raw_cnt)
            queries_meta[attempt_id] = {
                "attempt_id": attempt_id,
                "query_id": qid,
                "query": _clean(data.get("query")),
                "query_original": _clean(data.get("query_original")),
                "label": _clean(data.get("label")),
                "backend_used": _clean(data.get("backend_used") or data.get("backend")),
                "mode": _clean(data.get("mode")),
                "count": count_val,
                "status": _clean(data.get("status") or "ok"),
                "retrieved_at": _clean(data.get("retrieved_at")),
                "phase": _clean(data.get("phase")),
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
            if cur_attempt_id and not item.get("_attempt_id"):
                item["_attempt_id"] = cur_attempt_id
            exact_ids.add(item_id)
            _register_raw_ref(by_ref, item_id, item)
            if "#" in item_id:
                short_id = re.sub(r"#\d+(?=:)", "", item_id)
                deferred_short_aliases.append((short_id, item))
            doi = _norm_doi(item.get("doi"))
            if doi:
                _register_raw_ref(by_ref, doi, item)
            arx = _clean(item.get("arxiv_id")).lower()
            if arx:
                _register_raw_ref(by_ref, f"arxiv:{arx}", item)
            nt = _norm_title(item.get("title"))
            if nt:
                _register_raw_ref(by_ref, f"title:{nt}", item)

    # Never let a #N short alias overwrite or collide with an exact item_id.
    for short_id, item in deferred_short_aliases:
        if short_id in exact_ids:
            continue
        _register_raw_ref(by_ref, short_id, item)

    # Merge skipped/budget_exceeded ledger query records that have no raw JSON file.
    ledger_path = raw_dir / "run_ledger.json"
    if ledger_path.is_file():
        try:
            ledger_doc = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            ledger_doc = {}
        for batch in (ledger_doc.get("batches") or []):
            if not isinstance(batch, dict):
                continue
            for rec in (batch.get("query_records") or []):
                if not isinstance(rec, dict):
                    continue
                rqid = _clean(rec.get("query_id"))
                aid = _clean(rec.get("attempt_id")) or rqid
                if not aid or aid in queries_meta:
                    continue
                queries_meta[aid] = {
                    "attempt_id": aid,
                    "query_id": rqid or aid,
                    "query": _clean(rec.get("query")),
                    "query_original": _clean(rec.get("query_original")),
                    "label": _clean(rec.get("label")),
                    "backend_used": _clean(rec.get("backend_used") or rec.get("backend")),
                    "mode": _clean(rec.get("mode")),
                    "count": rec.get("count") if isinstance(rec.get("count"), int) and not isinstance(rec.get("count"), bool) else None,
                    "status": _clean(rec.get("status") or "skipped"),
                    "retrieved_at": _clean(rec.get("retrieved_at")),
                    "phase": _clean(rec.get("phase")),
                    "paid_usage": None,
                    "extra_meta": None,
                }
    return by_ref, queries_meta


def _cluster_paper_identities(evidence: list[dict[str, Any]]) -> tuple[list[int], list[dict[str, str]]]:
    """Union-Find clustering across shared strong IDs (DOI, arXiv ID, PMID) with conflict warnings."""
    n = len(evidence)
    parent = list(range(n))
    warnings: list[dict[str, str]] = []

    def _find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(a: int, b: int) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent[rb] = ra

    by_doi: dict[str, int] = {}
    by_arxiv: dict[str, int] = {}
    by_pmid: dict[str, int] = {}
    by_title_yr: dict[str, int] = {}

    for i, ev in enumerate(evidence):
        doi = _norm_doi(ev.get("doi"))
        arx = re.sub(r"v\d+$", "", _clean(ev.get("arxiv_id")).lower())
        pmid = _clean(ev.get("pmid"))
        if doi:
            if doi in by_doi:
                _union(i, by_doi[doi])
            else:
                by_doi[doi] = i
        if arx:
            if arx in by_arxiv:
                _union(i, by_arxiv[arx])
            else:
                by_arxiv[arx] = i
        if pmid:
            if pmid in by_pmid:
                prev_i = by_pmid[pmid]
                prev_doi = _norm_doi(evidence[prev_i].get("doi"))
                if doi and prev_doi and doi != prev_doi and not (_is_preprint_doi(doi) or _is_preprint_doi(prev_doi)):
                    warnings.append({
                        "field": f"evidence[{i + 1}].pmid",
                        "warning": f"PMID '{pmid}' appears on two distinct formal DOIs ({prev_doi} vs {doi})",
                    })
                _union(i, prev_i)
            else:
                by_pmid[pmid] = i
        if not (doi or arx or pmid):
            ty = f"{_norm_title(ev.get('title'))}|{_clean(ev.get('year'))}"
            if ty != "|":
                if ty in by_title_yr:
                    _union(i, by_title_yr[ty])
                else:
                    by_title_yr[ty] = i

    roots = [_find(i) for i in range(n)]
    return roots, warnings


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


ALLOWED_MODIFIED_AXIS_KEYS = {k for k, _ in EVOLVE_REVIEW_AXES}
ALLOWED_MODIFIED_AXIS_VALUES = {"verified", "observed", "inferred"}
ALLOWED_DIFF_TIERS = set(EVOLVE_DIFF_LABELS.keys())
_YEAR_4_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_EID_CITE_RE = re.compile(r"\[((?:E|sc-|sp-|ct-|ev-|sup-|con-)\d+)\]")
_VALID_EXEMPTION_PHASES = ("map", "trace", "hubs", "scoop", "support", "counter")


def _parse_year_int(val: Any) -> int | None:
    m = _YEAR_4_RE.search(_clean(val))
    return int(m.group(1)) if m else None


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def build_dedup_bibtex(evidence: list[dict[str, Any]]) -> str:
    """Build BibTeX text deduplicating entries sharing canonical bib_key."""
    blocks: list[str] = []
    seen_keys: set[str] = set()
    for e in evidence:
        bkey = _clean(e.get("bib_key"))
        bib = _clean(e.get("bib"))
        if not bib:
            continue
        if bkey and bkey in seen_keys:
            continue
        if bkey:
            seen_keys.add(bkey)
        blocks.append(e["bib"].strip())
    return ("\n\n".join(blocks) + "\n") if blocks else ""


def _check_citation_refs(
    text: str,
    seen_eids: set[str],
    field_path: str,
    errors: list[dict[str, str]],
) -> None:
    if not text:
        return
    # Ignore markdown link targets [label](url)
    cleaned = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", str(text))
    for m in _EID_CITE_RE.finditer(cleaned):
        cid = m.group(1)
        if cid not in seen_eids:
            errors.append({
                "field": field_path,
                "error": f"Unknown evidence citation '[{cid}]' not found in evidence[] IDs",
                "fix": "Cite only existing evidence[].id entries or add the missing paper to evidence[]",
            })


# These checks catch specific transcription and inference errors, not entailment.
# Always use the raw abstract for the cited paper, never authored notes or TLDRs.
_SAMPLE_COUNT = re.compile(
    r"(?<![\d.])(\d+)\s*(?:例|名|人(?!年|次|份|工)|(?:patients|participants|subjects)\b)"
    r"|(?<![a-z0-9_])n\s*=\s*(\d+)(?!\d|\.\d)", re.I,
)
_FOLLOWUP = re.compile(r"(?<![\d.])(\d+|[一二两三四五六七八九十])\s*(?:年|[- ]?years?\b)", re.I)
_NI = re.compile(r"非劣效|不劣效|non[- ]?inferior(?:ity)?\b", re.I)
_OUTCOMES = (
    re.compile(r"总生存|overall survival|\bOS\b", re.I),
    re.compile(r"无复发生存|recurrence[- ]free survival|\bRFS\b", re.I),
    re.compile(r"无病生存|disease[- ]free survival|\bDFS\b", re.I),
)


def _years(text: str) -> list[str]:
    digits = dict(zip("一二两三四五六七八九十", "1 2 2 3 4 5 6 7 8 9 10".split()))
    return [digits.get(x, x) for x in _FOLLOWUP.findall(text)]


def _check_evidence_claims(spec: dict[str, Any], errors: list, warnings: list) -> None:
    papers = {e["id"]: e["abstract_en"] for e in spec["evidence"]}
    fields = _collect_prose_fields(spec, spec["evidence"], spec["synthesis"], [], [])
    for i, theme in enumerate(spec["synthesis"]["themes"], 1):
        for j, text in enumerate(theme["takeaways"], 1):
            fields.append((f"synthesis.themes[{i}].takeaways[{j}]", text, 0))
    for i, ev in enumerate(spec["evidence"], 1):
        fields.append((f"evidence[{i}].abstract_zh", ev["abstract_zh"], 0))

    def normalized(text: str) -> str:
        return re.sub(r"(?<=\d)[,，](?=\d{3}(?!\d))", "", text)

    numbers = {eid: set(re.findall(r"(?<![\d.])\d+(?!\d|\.\d)", normalized(abstract)))
               for eid, abstract in papers.items()}
    for field, text, _ in fields:
        card = re.match(r"evidence\[(\d+)\]", field)
        for sentence in re.split(r"(?<=[。！？；;])|(?<=\.)\s+(?=[A-Z])", text):
            refs = ([spec["evidence"][int(card[1]) - 1]["id"]] if card
                    else list(dict.fromkeys(_EID_CITE_RE.findall(sentence))))
            # Do not assign the denominator of a pooled statement to one paper.
            if len(refs) == 1 and refs[0] in numbers:
                counts = {a or b for a, b in _SAMPLE_COUNT.findall(normalized(sentence))}
                for number in sorted(counts - numbers[refs[0]]):
                    errors.append({
                        "field": field, "error": f"{refs[0]} 原始摘要中找不到人数 {number}",
                        "fix": "核对人群、分母和样本量。若原始摘要未提供，请删去人数并注明未披露。",
                    })
            if not _NI.search(sentence):
                continue
            for clause in re.split(r"[，,]|(?:但是|然而|但|而在)", sentence):
                match = _NI.search(clause)
                years = _years(clause)
                if not match or not years:
                    continue
                if re.search(r"未|不支持|不足|不能|不可|尚无|无法|是否|假设|拟检验|有待|未能|并非|"
                             r"\b(?:not|failed|whether|unable|without)\b", clause, re.I):
                    continue
                year = years[-1]
                endpoints = [p for p in _OUTCOMES if p.search(clause)]
                candidates = [
                    part for ref in refs for part in re.split(r"(?<=[.!?;])\s+", papers.get(ref, ""))
                    if year in _years(part) and all(p.search(part) for p in endpoints)
                    and not re.search(r"\b(?:not|failed|unable|didn't)\b.{0,65}non[- ]?inferior", part, re.I)
                ]
                if any(_NI.search(s) and not re.search(
                    r"non[- ]?inferior(?:ity)?.{0,50}\b(?:not|failed|unconfirmed)\b", s, re.I
                ) for s in candidates):
                    continue
                if any("without compromising" in s.lower() for s in candidates):
                    warnings.append({"field": field, "warning": "摘要仅称未损害结局，须查原文确认非劣效界值。"})
                    continue
                errors.append({
                    "field": field,
                    "error": f"缺少对应 {year} 年随访时间及结局的非劣效依据 ({', '.join(refs) or '未标引文'})",
                    "fix": "给出该句对应的文献编号，区分预设检验与随访观察。结果相近不能直接写成非劣效。",
                })


def validate_and_hydrate(
    spec: dict[str, Any], raw_dir: Path, allow_minimal: bool = False, mode: str = "final"
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    if allow_minimal and mode == "final":
        mode = "minimal"
    if mode not in ("final", "partial", "draft", "minimal"):
        mode = "final"
    is_minimal = mode == "minimal"
    is_draft = mode == "draft"
    is_strict = mode in ("final", "partial")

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
    raw_scoop_cfg = spec.get("scoop") if isinstance(spec.get("scoop"), dict) else {}
    scoop_angles = [_clean(a) for a in (raw_scoop_cfg.get("angles") or [])] if isinstance(raw_scoop_cfg.get("angles"), list) else []

    for idx, ev in enumerate(spec.get("evidence") or [], start=1):
        if not isinstance(ev, dict):
            errors.append({"field": f"evidence[{idx}]", "error": "Evidence entry must be an object", "fix": "Use JSON object"})
            continue
        eid = _clean(ev.get("id")) or f"E{idx}"
        if eid in seen_eids:
            errors.append({"field": f"evidence[{idx}].id", "error": f"Duplicate evidence ID '{eid}'", "fix": "Ensure unique E1, E2, ..."})
        seen_eids.add(eid)

        # Pre-hydration type check: accept int or exact/case-insensitive angle label matching scoop.angles
        raw_aidx = ev.get("angle_index", 0)
        has_explicit_aidx = "angle_index" in ev and ev.get("angle_index") is not None
        if isinstance(raw_aidx, str) and not _is_strict_int(raw_aidx):
            a_str = _clean(raw_aidx)
            resolved_idx = next(
                (ai for ai, albl in enumerate(scoop_angles) if albl and (albl == a_str or albl.lower() == a_str.lower())),
                None,
            )
            if resolved_idx is not None:
                angle_idx_val = resolved_idx
            else:
                errors.append({
                    "field": f"evidence[{idx}].angle_index",
                    "error": f"Evidence '{eid}' has invalid angle_index '{raw_aidx}' (must be integer)",
                    "fix": "Set angle_index to 0-based integer matching scoop.angles",
                })
                angle_idx_val = 0
        elif not _is_strict_int(raw_aidx):
            errors.append({
                "field": f"evidence[{idx}].angle_index",
                "error": f"Evidence '{eid}' has invalid angle_index '{raw_aidx}' (must be integer)",
                "fix": "Set angle_index to 0-based integer matching scoop.angles",
            })
            angle_idx_val = 0
        else:
            angle_idx_val = int(raw_aidx)

        ref = _clean(ev.get("ref"))
        raw_item: Any = None
        if ref:
            # Explicit ref never silently falls back to ev.get("doi")
            raw_item = (
                raw_by_ref.get(ref)
                or raw_by_ref.get(_norm_doi(ref))
                or raw_by_ref.get(f"arxiv:{ref.lower().removeprefix('arxiv:')}")
                or raw_by_ref.get(f"title:{_norm_title(ref)}")
            )
        elif ev.get("doi"):
            raw_item = raw_by_ref.get(_norm_doi(ev.get("doi")))

        if isinstance(raw_item, dict) and raw_item.get(_AMBIGUOUS_REF):
            cands = ", ".join(raw_item.get("item_ids") or [])
            errors.append({
                "field": f"evidence[{idx}].ref",
                "error": f"Ambiguous reference '{ref or ev.get('doi')}' matches multiple distinct raw items: [{cands}]",
                "fix": "Use exact item_id (e.g. 'q1#1:1') to disambiguate",
            })
            continue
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
        if isinstance(scoop_axes, dict):
            req_axes = ("problem", "method", "conclusion", "setting")
            missing_ax = [k for k in req_axes if k not in scoop_axes]
            bad_ax = [
                k for k in req_axes
                if k in scoop_axes and (not _is_strict_int(scoop_axes[k]) or not (0 <= scoop_axes[k] <= 2))
            ]
            if skill in ("bear-scoop", "bear-propose") and missing_ax:
                errors.append({
                    "field": f"evidence[{idx}].axes",
                    "error": f"Evidence '{eid}' is missing required scoop axis score(s): {', '.join(missing_ax)}",
                    "fix": "Set all four axes {problem, method, conclusion, setting} to integer 0, 1, or 2",
                })
            if bad_ax:
                errors.append({
                    "field": f"evidence[{idx}].axes",
                    "error": f"Evidence '{eid}' has invalid scoop axis score(s) for {', '.join(bad_ax)} (must be int 0..2)",
                    "fix": "Set each axis in {problem, method, conclusion, setting} to integer 0, 1, or 2",
                })
            if not (skill in ("bear-scoop", "bear-propose") and missing_ax) and not bad_ax and not scoop_layer:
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
        elif isinstance(level_val, bool):
            level_num = 0
            level_explicit = False
            warnings.append({"field": f"evidence[{idx}].level", "warning": f"Evidence '{eid}' has boolean level '{level_val}'; rendered as 未分级"})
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

        if not (is_minimal or is_draft):
            if len(study_design) < 12:
                errors.append({"field": f"evidence[{idx}].study_design", "error": f"Evidence '{eid}' missing substantive study_design (>= 12 chars)", "fix": "Describe cohort size, model system, assay/benchmark or review scope"})
            if len(key_findings) < 2:
                errors.append({"field": f"evidence[{idx}].key_findings", "error": f"Evidence '{eid}' requires >= 2 concrete key_findings bullets", "fix": "Add 2-4 specific findings or mechanisms grounded in the paper abstract"})
            if len(implication) < 45:
                errors.append({"field": f"evidence[{idx}].implication", "error": f"Evidence '{eid}' missing detailed implication (>= 45 chars)", "fix": "Explain relevance to user's topic, boundary conditions, and citation guidance"})

        raw_cites = raw_item.get("citations")
        citations_val = int(raw_cites) if isinstance(raw_cites, (int, float)) and not isinstance(raw_cites, bool) and raw_cites >= 0 else None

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

        raw_axes = agent_evolve.get("modified_axes")
        axes_map: dict[str, str] = {}
        invalid_axes_type = False
        if raw_axes is None:
            axes_map = {}
        elif isinstance(raw_axes, list):
            axes_map = {str(k): "observed" for k in raw_axes}
        elif isinstance(raw_axes, dict):
            axes_map = {str(k): _clean(v) for k, v in raw_axes.items() if _clean(v)}
        else:
            invalid_axes_type = True

        if skill == "bear-paper-evolve":
            if not raw_evolve:
                errors.append({"field": f"evidence[{idx}].ref", "error": f"Evidence '{eid}' missing raw evolve metadata (use bear_evolve.py outputs in --raw-dir)", "fix": "Run bear_evolve.py to populate raw evolve records"})
            else:
                rtier = raw_evolve.get("review_evidence_tier")
                dtier = _clean(raw_evolve.get("diff_tier"))
                if dtier not in ALLOWED_DIFF_TIERS:
                    errors.append({
                        "field": f"evidence[{idx}].ref",
                        "error": f"Evidence '{eid}' has unknown or missing diff_tier '{dtier}'",
                        "fix": f"Ensure raw evolve diff_tier is one of {', '.join(sorted(ALLOWED_DIFF_TIERS))}",
                    })
                if invalid_axes_type:
                    errors.append({
                        "field": f"evidence[{idx}].evolve_analysis.modified_axes",
                        "error": f"Evidence '{eid}' modified_axes must be dict or list",
                        "fix": "Map axis names to 'verified' | 'observed' | 'inferred'",
                    })
                else:
                    bad_keys = [k for k in axes_map if k not in ALLOWED_MODIFIED_AXIS_KEYS]
                    bad_vals = {k: v for k, v in axes_map.items() if v not in ALLOWED_MODIFIED_AXIS_VALUES}
                    if bad_keys or bad_vals:
                        errors.append({
                            "field": f"evidence[{idx}].evolve_analysis.modified_axes",
                            "error": f"Evidence '{eid}' has invalid modified_axes keys={bad_keys} values={bad_vals}",
                            "fix": "Use keys in {claim_calibration, added_baselines, added_ablations, method_rigor, narrative_pivot} and values in {verified, observed, inferred}",
                        })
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
        raw_attempt_id = _clean(raw_item.get("_attempt_id")) or qid_derived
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
            "explicit_stance": _clean(ev.get("stance")).lower(),
            "level": level_num,
            "level_explicit": level_explicit,
            "level_label": level_label,
            "relation": _clean(ev.get("relation")),
            "study_design": study_design,
            "key_findings": key_findings,
            "implication": implication,
            "response": _clean(ev.get("response")),
            "query_id": query_id,
            "attempt_id": raw_attempt_id,
            "claim_ids": [str(c) for c in (ev.get("claim_ids") or [])],
            "primary": bool(ev.get("primary")),
            "phase": _clean(ev.get("phase")),
            "scoop_layer": scoop_layer or "unclassified",
            "angle_index": angle_idx_val,
            "has_explicit_angle_index": has_explicit_aidx,
            "axes": scoop_axes if isinstance(scoop_axes, dict) else None,
            "evolve": merged_evolve,
        })

    # Union-Find identity clustering & BibTeX key canonicalization
    uf_roots, uf_warnings = _cluster_paper_identities(hydrated_evidence)
    warnings.extend(uf_warnings)
    cluster_bib: dict[int, tuple[str, str]] = {}
    for idx_e, ev_h in enumerate(hydrated_evidence):
        root = uf_roots[idx_e]
        if root not in cluster_bib:
            cluster_bib[root] = (ev_h["bib_key"], ev_h["bib"])
        else:
            canon_key, canon_bib = cluster_bib[root]
            ev_h["bib_key"] = canon_key
            ev_h["bib"] = canon_bib
        ev_h["cluster_root"] = root

    ev_by_id = {e["id"]: e for e in hydrated_evidence}

    raw_verdict = spec.get("verdict")
    if raw_verdict is not None and not isinstance(raw_verdict, dict):
        errors.append({
            "field": "verdict",
            "error": "Expected an object for verdict",
            "fix": "Use an object with title/note or tri fields",
        })
        verdict_safe: dict[str, Any] = {}
    else:
        verdict_safe = raw_verdict or {}

    # Hydrate synthesis
    raw_syn = spec.get("synthesis", {})
    if isinstance(raw_syn, list) and all(isinstance(p, str) for p in raw_syn):
        raw_syn = {"overview": raw_syn}
    if not isinstance(raw_syn, dict):
        errors.append({"field": "synthesis", "error": "Expected an object with overview and themes",
                       "fix": "Use synthesis.overview for paragraphs and synthesis.themes for thematic blocks"})
        raw_syn = {}
    for field, item_type in (("overview", str), ("themes", dict)):
        value = raw_syn.get(field, [])
        if not isinstance(value, list) or not all(isinstance(x, item_type) for x in value):
            errors.append({"field": f"synthesis.{field}", "error": f"Expected a list of {item_type.__name__}",
                           "fix": "Use a paragraph list for overview and an object list for themes"})
            raw_syn = {**raw_syn, field: []}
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

    # Richness lint checks when evidence exists (final & partial only); scale down for <=2 distinct papers
    cluster_count = len(set(uf_roots))
    if hydrated_evidence and not (is_minimal or is_draft):
        min_items = 1 if cluster_count <= 2 else 2
        min_chars = 60 if cluster_count <= 2 else 80
        if len(syn_overview) < min_items or any(len(p) < min_chars for p in syn_overview):
            errors.append({"field": "synthesis.overview", "error": f"Requires >= {min_items} narrative overview paragraph(s) (each >= {min_chars} chars)", "fix": "Synthesize cross-paper progression, consensus, and gaps with inline [E*] citations"})
        if len(syn_themes) < min_items or any(len(th["analysis"]) < min_chars or not th["title"] for th in syn_themes):
            errors.append({"field": "synthesis.themes", "error": f"Requires >= {min_items} thematic block(s) (each with title and analysis >= {min_chars} chars)", "fix": "Add skill-tailored thematic breakdowns referencing [E*] evidence"})
        if len(hydrated_actions) < min_items or any(len(a["detail"]) < 45 for a in hydrated_actions):
            errors.append({"field": "actions", "error": f"Requires >= {min_items} detailed action playbook item(s) (each with detail >= 45 chars)", "fix": "Provide actionable next steps with execution details and [E*] basis"})
        if len(hydrated_dirs) < min_items or any(not d_item["rationale"] or not d_item["approach"] for d_item in hydrated_dirs):
            errors.append({"field": "research_directions", "error": f"Requires >= {min_items} future research direction(s) (each with rationale and approach)", "fix": "Propose literature-grounded open research topics, approach paths, and pitfalls"})

    # Validate exemption consistency + 9-skill structural contracts (strict modes: final | partial)
    zero_reason = _clean(spec.get("zero_evidence_reason"))
    raw_phase_reasons = spec.get("empty_phase_reason")
    phase_reasons: dict[str, str] = {}
    if isinstance(raw_phase_reasons, dict):
        phase_reasons = {str(k): _clean(v) for k, v in raw_phase_reasons.items() if _clean(v)}
    elif isinstance(raw_phase_reasons, str) and _clean(raw_phase_reasons):
        errors.append({"field": "empty_phase_reason", "error": "empty_phase_reason must be an object mapping phase name -> reason", "fix": "Use e.g. {\"counter\": \"原因说明\"}"})

    raw_stance_reasons = spec.get("empty_stance_reason")
    stance_reasons: dict[str, str] = {}
    if isinstance(raw_stance_reasons, dict):
        stance_reasons = {str(k): _clean(v) for k, v in raw_stance_reasons.items() if _clean(v)}
    elif isinstance(raw_stance_reasons, str) and _clean(raw_stance_reasons):
        errors.append({"field": "empty_stance_reason", "error": "empty_stance_reason must be an object mapping stance name -> reason", "fix": "Use e.g. {\"counter\": \"原因说明\"}"})

    if zero_reason and hydrated_evidence:
        warnings.append({
            "field": "zero_evidence_reason",
            "warning": "zero_evidence_reason is set even though evidence[] is non-empty; ignored",
        })
        zero_reason = ""

    hydrated_trace: dict[str, Any] | None = None
    if isinstance(spec.get("trace"), dict):
        hydrated_trace = dict(spec["trace"])
        if isinstance(spec["trace"].get("nodes"), list):
            hydrated_trace["nodes"] = [dict(nd) if isinstance(nd, dict) else nd for nd in spec["trace"]["nodes"]]

    def _check_map_contract(map_obj: Any, allow_empty: bool = False) -> None:
        if not isinstance(map_obj, dict):
            if not allow_empty:
                errors.append({"field": "map", "error": "Skill requires structured map object with center and neighbors", "fix": "Add map: {center: {label}, neighbors: [...]}"})
            return
        neighbors = map_obj.get("neighbors") or []
        if not isinstance(neighbors, list):
            errors.append({"field": "map.neighbors", "error": "map.neighbors must be a list", "fix": "Use JSON array"})
            return
        if len(neighbors) > 8:
            errors.append({"field": "map.neighbors", "error": f"map.neighbors has {len(neighbors)} entries (hard cap is 8)", "fix": "Merge or prune peripheral neighbors to <= 8"})
        if not neighbors and not allow_empty:
            errors.append({"field": "map.neighbors", "error": "map.neighbors cannot be empty", "fix": "Add 2-8 neighbor concepts or declare zero_evidence_reason if no literature"})
        for ni, nb in enumerate(neighbors, start=1):
            if not isinstance(nb, dict):
                errors.append({"field": f"map.neighbors[{ni}]", "error": "Neighbor item must be object", "fix": "Provide label/relation/what/link"})
                continue
            nb_eids = [_clean(x) for x in (nb.get("eids") or []) if _clean(x)]
            for eid_r in nb_eids:
                if eid_r not in seen_eids:
                    errors.append({"field": f"map.neighbors[{ni}].eids", "error": f"Neighbor references unknown evidence ID '{eid_r}'", "fix": "Reference valid evidence[].id"})
            if nb.get("unanchored_hypothesis"):
                rationale = _clean(nb.get("hypothesis_rationale") or nb.get("what") or nb.get("link"))
                if len(rationale) < 8:
                    errors.append({
                        "field": f"map.neighbors[{ni}]",
                        "error": "Unanchored hypothesis neighbor requires non-empty hypothesis_rationale/what/link (>=8 chars)",
                        "fix": "Explain why this conceptual neighbor is hypothesized without direct paper anchor",
                    })
            elif not nb_eids:
                errors.append({
                    "field": f"map.neighbors[{ni}].eids",
                    "error": f"Neighbor '{_clean(nb.get('label'))}' has no evidence eids (mark unanchored_hypothesis: true if intentional hypothesis)",
                    "fix": "Bind eids from evidence[] or explicitly set unanchored_hypothesis: true with rationale",
                })

    def _check_trace_contract(tr_obj: Any, allow_empty: bool = False) -> None:
        if not isinstance(tr_obj, dict):
            if not allow_empty:
                errors.append({"field": "trace", "error": "Skill requires structured trace object with nodes", "fix": "Add trace: {core_question, open_edge, nodes: [...]}"})
            return
        nodes = tr_obj.get("nodes") or []
        if not isinstance(nodes, list):
            errors.append({"field": "trace.nodes", "error": "trace.nodes must be a list", "fix": "Use JSON array"})
            return
        has_gap = any(isinstance(nd, dict) and nd.get("is_gap") for nd in nodes)
        distinct_clusters: set[int] = set()
        resolved_years: list[tuple[int, int, dict[str, Any]]] = []
        all_real_have_years = True
        for ti, nd in enumerate(nodes, start=1):
            if not isinstance(nd, dict) or nd.get("is_gap"):
                continue
            teid = _clean(nd.get("eid"))
            if not teid or teid not in ev_by_id:
                errors.append({
                    "field": f"trace.nodes[{ti}].eid",
                    "error": f"Trace milestone references unknown or missing evidence ID '{teid}'",
                    "fix": "Bind each non-gap milestone to a valid evidence[].id",
                })
                all_real_have_years = False
                continue
            ev_row = ev_by_id[teid]
            distinct_clusters.add(ev_row["cluster_root"])
            raw_yr = nd.get("year")
            nyr = _parse_year_int(raw_yr)
            hyr = _parse_year_int(ev_row.get("year"))
            if raw_yr in (None, "") and hyr is not None:
                nd["year"] = str(hyr)
                nyr = hyr
                warnings.append({
                    "field": f"trace.nodes[{ti}].year",
                    "warning": f"Trace milestone '{teid}' omitted year; auto-filled from hydrated paper year {hyr}",
                })
            elif nyr is None:
                errors.append({"field": f"trace.nodes[{ti}].year", "error": f"Trace milestone '{teid}' missing numeric 4-digit year", "fix": "Provide numeric year matching the raw paper"})
                all_real_have_years = False
                continue
            elif hyr is not None and nyr != hyr:
                errors.append({
                    "field": f"trace.nodes[{ti}].year",
                    "error": f"Trace milestone '{teid}' year {nyr} does not match hydrated paper year {hyr}",
                    "fix": f"Set year to {hyr} matching verified paper metadata",
                })
            resolved_years.append((nyr, ti - 1, nd))

        if len(resolved_years) >= 2:
            is_unsorted = any(resolved_years[k][0] < resolved_years[k - 1][0] for k in range(1, len(resolved_years)))
            if is_unsorted:
                if not has_gap and all_real_have_years and len(resolved_years) == len(nodes):
                    sorted_nodes = [item[2] for item in sorted(resolved_years, key=lambda x: (x[0], x[1]))]
                    tr_obj["nodes"] = sorted_nodes
                    warnings.append({
                        "field": "trace.nodes",
                        "warning": "Trace milestones were unsorted chronologically; auto-sorted ascending",
                    })
                else:
                    prev_yr: int | None = None
                    for nyr, orig_i, _ in resolved_years:
                        if prev_yr is not None and nyr < prev_yr:
                            errors.append({
                                "field": f"trace.nodes[{orig_i + 1}].year",
                                "error": f"Trace timeline out of chronological order ({nyr} < {prev_yr})",
                                "fix": "Order trace milestones in ascending chronological order",
                            })
                        prev_yr = nyr
        if not allow_empty and len(distinct_clusters) < 3:
            errors.append({
                "field": "trace.nodes",
                "error": f"Trace covers only {len(distinct_clusters)} distinct paper(s); requires >= 3 distinct papers",
                "fix": "Add chronological milestones from >= 3 distinct verified papers or declare exemption reason",
            })

    if is_strict:
        if not hydrated_evidence and not zero_reason:
            errors.append({
                "field": "evidence",
                "error": f"Skill '{skill}' has 0 evidence items without zero_evidence_reason",
                "fix": "Add verified evidence items or provide explicit zero_evidence_reason explaining zero-hit search",
            })

        if skill == "bear-counter":
            valid_counter_cats = {k for k, _ in COUNTER_AXES}
            for ci, ev_c in enumerate(hydrated_evidence, start=1):
                if ev_c["category"] not in valid_counter_cats:
                    errors.append({
                        "field": f"evidence[{ci}].category",
                        "error": f"bear-counter evidence '{ev_c['id']}' has invalid category '{ev_c['category']}'",
                        "fix": f"Use one of {', '.join(sorted(valid_counter_cats))}",
                    })
                if ev_c["level"] == 3 and len(ev_c["response"]) < 10:
                    errors.append({
                        "field": f"evidence[{ci}].response",
                        "error": f"High-threat counter evidence '{ev_c['id']}' requires actionable response (>= 10 chars)",
                        "fix": "Provide concrete rebuttal / experiment mitigation plan in response",
                    })

        elif skill == "bear-scoop":
            scoop = spec.get("scoop") or {}
            angles = scoop.get("angles") if isinstance(scoop, dict) else None
            if not isinstance(angles, list) or len(angles) < 3 or len(angles) > 6:
                errors.append({"field": "scoop.angles", "error": "bear-scoop requires scoop.angles list with 3..6 dimension labels", "fix": "Provide 3 to 6 angle labels"})
                n_ang = 6
            else:
                n_ang = len(angles)
            qidx = scoop.get("quiet_angle_indices") if isinstance(scoop, dict) else None
            if qidx is not None:
                if not isinstance(qidx, list) or any(not _is_strict_int(x) or not (0 <= x < n_ang) for x in qidx):
                    errors.append({"field": "scoop.quiet_angle_indices", "error": f"quiet_angle_indices must contain integer indices in 0..{n_ang - 1}", "fix": "Use valid 0-based angle indices"})
            for si, ev_s in enumerate(hydrated_evidence, start=1):
                if not ev_s.get("axes"):
                    errors.append({"field": f"evidence[{si}].axes", "error": f"bear-scoop evidence '{ev_s['id']}' requires 4-axis axes dict", "fix": "Provide {problem, method, conclusion, setting} with scores 0..2"})
                if not ev_s["has_explicit_angle_index"] or not (0 <= ev_s["angle_index"] < n_ang):
                    errors.append({"field": f"evidence[{si}].angle_index", "error": f"bear-scoop evidence '{ev_s['id']}' angle_index {ev_s['angle_index']} out of bounds (0..{n_ang - 1})", "fix": "Set angle_index within scoop.angles range"})

        elif skill == "bear-map":
            _check_map_contract(spec.get("map"), allow_empty=bool(zero_reason and not hydrated_evidence))

        elif skill == "bear-trace":
            _check_trace_contract(hydrated_trace if hydrated_trace is not None else spec.get("trace"), allow_empty=bool(zero_reason and not hydrated_evidence))

        elif skill == "bear-review":
            verdict = verdict_safe
            tri = verdict.get("tri")
            if not isinstance(tri, list) or len(tri) != 3 or any(not isinstance(c, dict) or not _clean(c.get("eyebrow")) or not _clean(c.get("title")) for c in tri):
                errors.append({"field": "verdict.tri", "error": "bear-review requires 3-column verdict.tri (each with eyebrow and title)", "fix": "Provide exactly 3 verdict.tri cards"})
            ca = spec.get("cross_analysis")
            if not isinstance(ca, dict) or (not (ca.get("support_only") or []) and not (ca.get("counter_only") or []) and not zero_reason):
                errors.append({"field": "cross_analysis", "error": "bear-review requires non-empty cross_analysis {support_only, counter_only}", "fix": "Populate cross_analysis summarizing unbalanced points"})
            sup_cnt = 0
            con_cnt = 0
            for ri, ev_r in enumerate(hydrated_evidence, start=1):
                ph_l = ev_r["phase"].lower()
                st_ex = ev_r["explicit_stance"]
                st_norm = ev_r["stance"]
                if ph_l in ("support", "counter") and st_ex:
                    ex_norm = "support" if st_ex in ("support", "pro", "supporting") else ("counter" if st_ex in ("counter", "con", "oppose", "opposing", "against", "threat") else st_ex)
                    if ex_norm in ("support", "counter") and ex_norm != ph_l:
                        errors.append({
                            "field": f"evidence[{ri}]",
                            "error": f"Evidence '{ev_r['id']}' contradicts itself: phase='{ev_r['phase']}' vs stance='{ev_r['explicit_stance']}'",
                            "fix": "Align phase and stance on bilateral review cards",
                        })
                if st_norm == "support":
                    sup_cnt += 1
                elif st_norm == "counter":
                    con_cnt += 1
            if hydrated_evidence:
                if sup_cnt == 0 and not stance_reasons.get("support"):
                    errors.append({"field": "empty_stance_reason.support", "error": "bear-review has 0 supporting items without empty_stance_reason.support", "fix": "Add supporting evidence or document empty_stance_reason.support"})
                elif sup_cnt > 0 and stance_reasons.get("support"):
                    warnings.append({"field": "empty_stance_reason.support", "warning": "empty_stance_reason.support set despite non-zero supporting evidence; ignored"})
                if con_cnt == 0 and not stance_reasons.get("counter"):
                    errors.append({"field": "empty_stance_reason.counter", "error": "bear-review has 0 counter items without empty_stance_reason.counter", "fix": "Add counter evidence or document empty_stance_reason.counter"})
                elif con_cnt > 0 and stance_reasons.get("counter"):
                    warnings.append({"field": "empty_stance_reason.counter", "warning": "empty_stance_reason.counter set despite non-zero counter evidence; ignored"})

        elif skill == "bear-onboard":
            hubs = spec.get("hubs") or []
            if not isinstance(hubs, list):
                errors.append({"field": "hubs", "error": "hubs must be a list", "fix": "Use JSON array"})
                hubs = []
            for hi, hb in enumerate(hubs, start=1):
                if not isinstance(hb, dict) or not _clean(hb.get("name") or hb.get("concept")):
                    errors.append({"field": f"hubs[{hi}]", "error": "Hub entry missing name/concept", "fix": "Provide name, what, why_hub, eids"})
                    continue
                for eid_h in (hb.get("eids") or []):
                    if _clean(eid_h) not in seen_eids:
                        errors.append({"field": f"hubs[{hi}].eids", "error": f"Hub references unknown evidence ID '{eid_h}'", "fix": "Use valid evidence[].id"})
            map_evs = [e for e in hydrated_evidence if e["phase"].lower() == "map"]
            tr_evs = [e for e in hydrated_evidence if e["phase"].lower() == "trace"]
            if hydrated_evidence:
                if len(map_evs) == 0 and not phase_reasons.get("map"):
                    errors.append({"field": "empty_phase_reason.map", "error": "bear-onboard has 0 phase='map' evidence without empty_phase_reason.map", "fix": "Tag spatial evidence with phase='map' or explain exemption"})
                elif len(map_evs) > 0 and phase_reasons.get("map"):
                    warnings.append({"field": "empty_phase_reason.map", "warning": "empty_phase_reason.map set despite existing phase='map' evidence; ignored"})
                if len(tr_evs) == 0 and not phase_reasons.get("trace"):
                    errors.append({"field": "empty_phase_reason.trace", "error": "bear-onboard has 0 phase='trace' evidence without empty_phase_reason.trace", "fix": "Tag historical evidence with phase='trace' or explain exemption"})
                elif len(tr_evs) > 0 and phase_reasons.get("trace"):
                    warnings.append({"field": "empty_phase_reason.trace", "warning": "empty_phase_reason.trace set despite existing phase='trace' evidence; ignored"})
            hub_exempt = bool((zero_reason and not hydrated_evidence) or phase_reasons.get("hubs") or (phase_reasons.get("map") and len(map_evs) == 0) or (phase_reasons.get("trace") and len(tr_evs) == 0))
            if len(hubs) < 2 and not hub_exempt:
                errors.append({"field": "hubs", "error": f"bear-onboard requires >= 2 hub concepts (found {len(hubs)})", "fix": "Synthesize >= 2 cross-axis hubs or provide empty_phase_reason"})
            _check_map_contract(spec.get("map"), allow_empty=bool((zero_reason and not hydrated_evidence) or (phase_reasons.get("map") and len(map_evs) == 0)))
            _check_trace_contract(hydrated_trace if hydrated_trace is not None else spec.get("trace"), allow_empty=bool((zero_reason and not hydrated_evidence) or (phase_reasons.get("trace") and len(tr_evs) == 0)))

        elif skill == "bear-propose":
            verdict = verdict_safe
            tri = verdict.get("tri")
            if not isinstance(tri, list) or len(tri) != 3 or any(not isinstance(c, dict) or not _clean(c.get("eyebrow")) or not _clean(c.get("title")) for c in tri):
                errors.append({"field": "verdict.tri", "error": "bear-propose requires 3-column verdict.tri (each with eyebrow and title)", "fix": "Provide exactly 3 verdict.tri cards"})
            scoop = spec.get("scoop") or {}
            angles = scoop.get("angles") if isinstance(scoop, dict) else None
            if not isinstance(angles, list) or len(angles) < 3 or len(angles) > 6:
                errors.append({"field": "scoop.angles", "error": "bear-propose requires scoop.angles list with 3..6 dimension labels", "fix": "Provide 3 to 6 angle labels"})
                n_ang = 6
            else:
                n_ang = len(angles)
            qidx = scoop.get("quiet_angle_indices") if isinstance(scoop, dict) else None
            if qidx is not None:
                if not isinstance(qidx, list) or any(not _is_strict_int(x) or not (0 <= x < n_ang) for x in qidx):
                    errors.append({"field": "scoop.quiet_angle_indices", "error": f"quiet_angle_indices must contain integer indices in 0..{n_ang - 1}", "fix": "Use valid 0-based angle indices"})
            p_counts = {"scoop": 0, "support": 0, "counter": 0}
            for pi, ev_p in enumerate(hydrated_evidence, start=1):
                ph_l = ev_p["phase"].lower()
                if ph_l in ("scoop", "novelty"):
                    p_counts["scoop"] += 1
                    if not ev_p.get("axes") and ev_p["scoop_layer"] == "unclassified":
                        errors.append({"field": f"evidence[{pi}].axes", "error": f"bear-propose scoop item '{ev_p['id']}' requires 4-axis axes dict or scoop_layer", "fix": "Provide axes {problem, method, conclusion, setting}"})
                    if ev_p["has_explicit_angle_index"] and not (0 <= ev_p["angle_index"] < n_ang):
                        errors.append({"field": f"evidence[{pi}].angle_index", "error": f"bear-propose scoop item '{ev_p['id']}' angle_index {ev_p['angle_index']} out of bounds (0..{n_ang - 1})", "fix": "Set angle_index within scoop.angles"})
                elif ph_l in ("support", "counter"):
                    p_counts[ph_l] += 1
                else:
                    errors.append({"field": f"evidence[{pi}].phase", "error": f"bear-propose evidence '{ev_p['id']}' has invalid phase '{ev_p['phase']}'", "fix": "Use 'scoop', 'support', or 'counter'"})
            if hydrated_evidence:
                for p_name in ("scoop", "support", "counter"):
                    if p_counts[p_name] == 0 and not phase_reasons.get(p_name):
                        errors.append({"field": f"empty_phase_reason.{p_name}", "error": f"bear-propose phase '{p_name}' has 0 items without empty_phase_reason.{p_name}", "fix": f"Add phase='{p_name}' evidence or document empty_phase_reason.{p_name}"})
                    elif p_counts[p_name] > 0 and phase_reasons.get(p_name):
                        warnings.append({"field": f"empty_phase_reason.{p_name}", "warning": f"empty_phase_reason.{p_name} set despite {p_counts[p_name]} existing items; ignored"})

    # Citation integrity checks across themes, directions, and narrative text (all non-minimal/non-draft runs)
    if not (is_minimal or is_draft):
        for ti, th in enumerate(hydrated_syn.get("themes") or [], start=1):
            for cid in (th.get("eids") or []):
                if cid not in seen_eids:
                    errors.append({"field": f"synthesis.themes[{ti}].eids", "error": f"Unknown evidence ID '{cid}'", "fix": "Use existing evidence[].id"})
            _check_citation_refs(th.get("analysis") or "", seen_eids, f"synthesis.themes[{ti}].analysis", errors)
            for ki, tk in enumerate(th.get("takeaways") or [], start=1):
                _check_citation_refs(tk, seen_eids, f"synthesis.themes[{ti}].takeaways[{ki}]", errors)
        for pi, p in enumerate(hydrated_syn.get("overview") or [], start=1):
            _check_citation_refs(p, seen_eids, f"synthesis.overview[{pi}]", errors)
        for di, d_it in enumerate(hydrated_dirs, start=1):
            for cid in (d_it.get("eids") or []):
                if cid not in seen_eids:
                    errors.append({"field": f"research_directions[{di}].eids", "error": f"Unknown evidence ID '{cid}'", "fix": "Use existing evidence[].id"})
            _check_citation_refs(d_it.get("rationale") or "", seen_eids, f"research_directions[{di}].rationale", errors)
            _check_citation_refs(d_it.get("approach") or "", seen_eids, f"research_directions[{di}].approach", errors)
            _check_citation_refs(d_it.get("pitfall") or "", seen_eids, f"research_directions[{di}].pitfall", errors)
        for ai, a_it in enumerate(hydrated_actions, start=1):
            _check_citation_refs(a_it.get("detail") or "", seen_eids, f"actions[{ai}].detail", errors)
            _check_citation_refs(a_it.get("basis") or "", seen_eids, f"actions[{ai}].basis", errors)
            for si, st in enumerate(a_it.get("steps") or [], start=1):
                _check_citation_refs(st, seen_eids, f"actions[{ai}].steps[{si}]", errors)
        verdict_obj = verdict_safe
        _check_citation_refs(verdict_obj.get("title") or "", seen_eids, "verdict.title", errors)
        _check_citation_refs(verdict_obj.get("note") or "", seen_eids, "verdict.note", errors)
        if isinstance(verdict_obj.get("tri"), list):
            for vi, tc in enumerate(verdict_obj["tri"], start=1):
                if isinstance(tc, dict):
                    _check_citation_refs(tc.get("title") or "", seen_eids, f"verdict.tri[{vi}].title", errors)
                    _check_citation_refs(tc.get("note") or "", seen_eids, f"verdict.tri[{vi}].note", errors)
        for ei, ev_h in enumerate(hydrated_evidence, start=1):
            _check_citation_refs(ev_h.get("relation") or "", seen_eids, f"evidence[{ei}].relation", errors)
            _check_citation_refs(ev_h.get("study_design") or "", seen_eids, f"evidence[{ei}].study_design", errors)
            for kfi, kf in enumerate(ev_h.get("key_findings") or [], start=1):
                _check_citation_refs(str(kf), seen_eids, f"evidence[{ei}].key_findings[{kfi}]", errors)
            _check_citation_refs(ev_h.get("implication") or "", seen_eids, f"evidence[{ei}].implication", errors)
            _check_citation_refs(ev_h.get("response") or "", seen_eids, f"evidence[{ei}].response", errors)
            evo_h = ev_h.get("evolve") or {}
            if isinstance(evo_h, dict):
                _check_citation_refs(evo_h.get("observed_summary") or "", seen_eids, f"evidence[{ei}].evolve_analysis.observed_summary", errors)
                for vpi, vp in enumerate(evo_h.get("verified_review_points") or [], start=1):
                    _check_citation_refs(str(vp), seen_eids, f"evidence[{ei}].evolve_analysis.verified_review_points[{vpi}]", errors)
                for ipi, ip in enumerate(evo_h.get("inferred_structured") or [], start=1):
                    if isinstance(ip, dict):
                        _check_citation_refs(ip.get("hypothesis") or "", seen_eids, f"evidence[{ei}].evolve_analysis.inferred_reviewer_pushback[{ipi}].hypothesis", errors)
                        _check_citation_refs(ip.get("rival") or "", seen_eids, f"evidence[{ei}].evolve_analysis.inferred_reviewer_pushback[{ipi}].rival", errors)
        map_chk = spec.get("map")
        if isinstance(map_chk, dict):
            for ni, nb in enumerate(map_chk.get("neighbors") or [], start=1):
                if isinstance(nb, dict):
                    for fld in ("what", "link", "hypothesis_rationale"):
                        _check_citation_refs(nb.get(fld) or "", seen_eids, f"map.neighbors[{ni}].{fld}", errors)
        tr_chk = hydrated_trace if hydrated_trace is not None else spec.get("trace")
        if isinstance(tr_chk, dict):
            for ti, nd in enumerate(tr_chk.get("nodes") or [], start=1):
                if isinstance(nd, dict):
                    for fld in ("turning", "changed", "edge", "note"):
                        _check_citation_refs(nd.get(fld) or "", seen_eids, f"trace.nodes[{ti}].{fld}", errors)
        for hi, hb in enumerate(spec.get("hubs") or [], start=1):
            if isinstance(hb, dict):
                for fld in ("what", "why_hub", "role"):
                    _check_citation_refs(hb.get(fld) or "", seen_eids, f"hubs[{hi}].{fld}", errors)
        sc_chk = spec.get("scoop")
        if isinstance(sc_chk, dict):
            for fld in ("crowded_zone", "quiet_zone"):
                _check_citation_refs(sc_chk.get(fld) or "", seen_eids, f"scoop.{fld}", errors)
        ca_obj = spec.get("cross_analysis") or {}
        if isinstance(ca_obj, dict):
            for ci, sx in enumerate(ca_obj.get("support_only") or [], start=1):
                _check_citation_refs(str(sx), seen_eids, f"cross_analysis.support_only[{ci}]", errors)
            for ci, cx in enumerate(ca_obj.get("counter_only") or [], start=1):
                _check_citation_refs(str(cx), seen_eids, f"cross_analysis.counter_only[{ci}]", errors)

    # Merge query ledger from spec + raw metadata (always union raw_queries!)
    hydrated_queries: list[dict[str, Any]] = []
    spec_queries = spec.get("queries") or []
    raw_by_qid: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for ak, rm in raw_queries.items():
        rqid = _clean(rm.get("query_id")) or ak
        raw_by_qid.setdefault(rqid, []).append((ak, rm))
    consumed_raw_keys: set[str] = set()

    def _safe_opt_int(val: Any, fpath: str) -> int | None:
        if val is None:
            return None
        if isinstance(val, bool):
            errors.append({"field": fpath, "error": f"Expected integer, got bool '{val}'", "fix": "Use integer or null"})
            return None
        try:
            return int(val)
        except (TypeError, ValueError):
            errors.append({"field": fpath, "error": f"Expected integer, got '{val}'", "fix": "Use integer or null"})
            return None

    def _adopted_for(ak: str, rqid: str) -> int:
        cnt = 0
        for e in hydrated_evidence:
            e_aid = e.get("attempt_id") or ""
            if e_aid and e_aid in raw_queries:
                if e_aid == ak:
                    cnt += 1
            elif e["query_id"] in (ak, rqid):
                cnt += 1
        return cnt

    for i, q in enumerate(spec_queries, start=1):
        if not isinstance(q, dict):
            continue
        qid = _clean(q.get("id")) or f"q{i}"
        rm = raw_queries.get(qid)
        matched_ak = qid if rm is not None else ""
        if rm is None and qid in raw_by_qid and raw_by_qid[qid]:
            matched_ak, rm = raw_by_qid[qid][0]
        if matched_ak:
            consumed_raw_keys.add(matched_ak)
        rm = rm or {}
        adopted = _adopted_for(matched_ak or qid, _clean(rm.get("query_id")) or qid)
        spec_rc = q.get("result_count")
        rc_val = _safe_opt_int(spec_rc, f"queries[{i}].result_count") if spec_rc is not None else rm.get("count")
        uc_raw = q.get("useful_count")
        uc_val = _safe_opt_int(uc_raw, f"queries[{i}].useful_count") if uc_raw is not None else adopted
        hydrated_queries.append({
            "id": qid,
            "attempt_id": rm.get("attempt_id") or qid,
            "query_id": rm.get("query_id") or qid,
            "label": _clean(q.get("label")) or _clean(rm.get("label")) or qid,
            "query": _clean(q.get("query")) or rm.get("query") or "",
            "query_original": _clean(q.get("query_original")) or _clean(rm.get("query_original")),
            "backend": _clean(q.get("backend")) or rm.get("backend_used") or "open",
            "mode": _clean(q.get("mode")) or rm.get("mode") or "",
            "status": _clean(q.get("status")) or rm.get("status") or "ok",
            "result_count": rc_val,
            "useful_count": uc_val if uc_val is not None else adopted,
            "note": _clean(q.get("note")),
            "phase": _clean(q.get("phase")) or rm.get("phase") or "",
            "retrieved_at": rm.get("retrieved_at") or "",
            "paid_usage": rm.get("paid_usage") or None,
        })

    for ak, rm in raw_queries.items():
        if ak in consumed_raw_keys:
            continue
        rqid = rm.get("query_id") or ak
        adopted = _adopted_for(ak, rqid)
        hydrated_queries.append({
            "id": ak,
            "attempt_id": rm.get("attempt_id") or ak,
            "query_id": rqid,
            "label": _clean(rm.get("label")) or _clean(rm.get("phase")) or rqid,
            "query": rm.get("query", ""),
            "query_original": _clean(rm.get("query_original")),
            "backend": rm.get("backend_used", "open"),
            "mode": rm.get("mode", ""),
            "status": rm.get("status", "ok"),
            "result_count": rm.get("count"),
            "useful_count": adopted,
            "note": "",
            "phase": rm.get("phase", ""),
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
        raw_lookup_key = qm.get("attempt_id") or qm["id"]
        ex = (raw_queries.get(raw_lookup_key) or raw_queries.get(qm["id"]) or {}).get("extra_meta") or {}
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
    hydrated["verdict"] = verdict_safe
    hydrated["skill"] = skill
    hydrated["topic"] = topic
    hydrated["mode"] = mode
    hydrated["evidence"] = hydrated_evidence
    hydrated["queries"] = hydrated_queries
    hydrated["synthesis"] = hydrated_syn
    hydrated["actions"] = hydrated_actions
    hydrated["research_directions"] = hydrated_dirs
    if hydrated_trace is not None:
        hydrated["trace"] = hydrated_trace
    hydrated["search_backends"] = backends or ["unknown"]
    hydrated["paid_usage_summary"] = {"searches_used": paid_searches, "extracts_used": paid_extracts, "calls": paid_calls}
    hydrated["evolve_extra"] = {"watchlist_deltas": wl_deltas, "bib_upgrade_rows": bib_rows}
    hydrated["generated_at"] = _clean(spec.get("generated_at")) or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hydrated["date"] = _clean(spec.get("date")) or dt.date.today().isoformat()

    if not (is_minimal or is_draft) and hydrated_evidence:
        _check_evidence_claims(hydrated, errors, warnings)
        style_errs, style_warns = _lint_prose_style(hydrated, hydrated_evidence, hydrated_syn, hydrated_actions, hydrated_dirs, mode=mode)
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
    # Bare 势能 is also a physical quantity and spans word boundaries in 优势能否.
    "品牌势能": "删去空词，写具体趋势数据",
    "增长势能": "删去空词，写具体趋势数据",
    "一站式": "写明包含哪些具体环节",
    "拉通": "写明关联了哪些数据或流程",
    "落盘": "改为「保存到本地文件」",
    "收口": "改为「确定边界 / 完成收敛」",
    "透传": "改为「原样传递」",
    "兜底": "改为「备选方案 / 失败后降级处理」",
    "坐实": "改为「经实测确认 / 证实」",
    "撞墙早退": "改为「报错中止」",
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
    "飞轮": "非机械/储能专业术语场景请写明具体正反馈过程",
    "心智": "非认知科学/心理学语境建议删去营销词",
    "颗粒度": "建议写明细化到哪一级（如按章节/按样本）",
    "词元": "指模型 token 时建议统一写作 Token",
    "鲁棒性": "除非作为控制论/统计学专业术语，否则建议改写为「面对异常输入或跨数据集时的稳定性」",
    "范式转移": "建议直写具体研究方法或实验标准发生了什么变化",
    "解耦": "非硬件/架构耦合场景建议改写为「彼此独立 / 互不干扰」",
}


def _strip_non_prose(text: str) -> str:
    s = _clean(text)
    s = re.sub(r"`[^`]+`", " ", s)
    s = re.sub(r"https?://[^\s)\]>\"']+", " ", s)
    s = _EID_CITE_RE.sub(" ", s)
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
    raw_verdict = spec.get("verdict")
    verdict = raw_verdict if isinstance(raw_verdict, dict) else {}
    if isinstance(verdict.get("tri"), list) and len(verdict["tri"]) == 3:
        for i, tc in enumerate(verdict["tri"]):
            if not isinstance(tc, dict):
                continue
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
        for j, st in enumerate(a.get("steps") or [], start=1):
            if _clean(st):
                out.append((f"actions[{i}].steps[{j}]", _clean(st), 4))

    for i, d_item in enumerate(hydrated_dirs, start=1):
        if d_item.get("title"):
            out.append((f"research_directions[{i}].title", d_item["title"], 2))
        if d_item.get("rationale"):
            out.append((f"research_directions[{i}].rationale", d_item["rationale"], 10))
        if d_item.get("approach"):
            out.append((f"research_directions[{i}].approach", d_item["approach"], 8))

    map_obj = spec.get("map")
    if isinstance(map_obj, dict):
        for i, nb in enumerate(map_obj.get("neighbors") or [], start=1):
            if isinstance(nb, dict):
                if _clean(nb.get("what")):
                    out.append((f"map.neighbors[{i}].what", _clean(nb["what"]), 6))
                if _clean(nb.get("link")):
                    out.append((f"map.neighbors[{i}].link", _clean(nb["link"]), 4))

    tr_obj = spec.get("trace")
    if isinstance(tr_obj, dict):
        for i, nd in enumerate(tr_obj.get("nodes") or [], start=1):
            if isinstance(nd, dict):
                if _clean(nd.get("turning")):
                    out.append((f"trace.nodes[{i}].turning", _clean(nd["turning"]), 2))
                if _clean(nd.get("changed")):
                    out.append((f"trace.nodes[{i}].changed", _clean(nd["changed"]), 6))
                if _clean(nd.get("note")):
                    out.append((f"trace.nodes[{i}].note", _clean(nd["note"]), 4))

    for i, hb in enumerate(spec.get("hubs") or [], start=1):
        if isinstance(hb, dict):
            if _clean(hb.get("what")):
                out.append((f"hubs[{i}].what", _clean(hb["what"]), 6))
            h_why = _clean(hb.get("why_hub") or hb.get("role"))
            if h_why:
                out.append((f"hubs[{i}].why_hub", h_why, 6))

    ca_obj = spec.get("cross_analysis")
    if isinstance(ca_obj, dict):
        for i, sx in enumerate(ca_obj.get("support_only") or [], start=1):
            if _clean(sx):
                out.append((f"cross_analysis.support_only[{i}]", _clean(sx), 4))
        for i, cx in enumerate(ca_obj.get("counter_only") or [], start=1):
            if _clean(cx):
                out.append((f"cross_analysis.counter_only[{i}]", _clean(cx), 4))
    return out


def _lint_prose_style(
    spec: dict[str, Any],
    hydrated_evidence: list[dict[str, Any]],
    hydrated_syn: dict[str, Any],
    hydrated_actions: list[dict[str, Any]],
    hydrated_dirs: list[dict[str, Any]],
    mode: str = "final",
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Enforce Chinese default + plain-Chinese STE prose rules unless lang=='en' is explicitly requested."""
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    lang = _clean(spec.get("lang")).lower() or "zh"
    if lang == "en":
        return errors, warnings

    fields = _collect_prose_fields(spec, hydrated_evidence, hydrated_syn, hydrated_actions, hydrated_dirs)
    non_zh_fields: list[str] = []
    total_cjk = 0
    total_alpha = 0
    for fpath, txt, min_cjk in fields:
        clean_p = _strip_non_prose(txt)
        total_cjk += _count_cjk(clean_p)
        total_alpha += len(re.findall(r"[A-Za-z]", clean_p))
        if _count_cjk(txt) < min_cjk:
            non_zh_fields.append(fpath)

        for typo, fix in _PROSE_TYPOS.items():
            if typo in clean_p:
                warnings.append({"field": fpath, "warning": f"中文常见错词「{typo}」，建议改为「{fix}」（可运行 --fix 自动修正）"})

        for word, hint in _PROSE_BANNED_JARGON.items():
            if word in clean_p:
                errors.append({"field": fpath, "error": f"禁用汇报黑话/内部俚语「{word}」", "fix": f"请说人话：{hint}"})

        for cliche in _PROSE_CLICHES:
            if cliche in clean_p:
                warnings.append({"field": fpath, "warning": f"建议删去零信息过渡套话「{cliche}」，直写事实或结论"})

        for clause in re.split(r"[。！？；\n]+", clean_p):
            c_len = _count_cjk(clause)
            if c_len > 95:
                warnings.append({
                    "field": fpath,
                    "warning": f"单句较长（含 {c_len} 汉字，超过 95 字建议拆分）",
                })
            elif c_len > 70:
                warnings.append({"field": fpath, "warning": f"单句较长（{c_len} 汉字），建议核查是否可拆短以提高可读性"})

        if "——" in clean_p:
            if mode == "final":
                errors.append({
                    "field": fpath,
                    "error": "正文含中文破折号「——」（终稿禁用）",
                    "fix": "改用冒号、括号或两个清晰短句（或运行 --fix 自动修正）",
                })
            else:
                warnings.append({"field": fpath, "warning": "正文含中文破折号「——」，建议改用冒号、括号或两个短句"})

        for soft_w, soft_h in _PROSE_SOFT_WARNINGS.items():
            if soft_w in clean_p:
                warnings.append({"field": fpath, "warning": f"谨慎用词「{soft_w}」：{soft_h}"})

    if non_zh_fields:
        doc_cjk_ratio = total_cjk / max(total_cjk + total_alpha, 1)
        sample = ", ".join(non_zh_fields[:4]) + (f" 等 {len(non_zh_fields)} 处" if len(non_zh_fields) > 4 else "")
        if total_cjk >= 120 and doc_cjk_ratio >= 0.25:
            warnings.append({
                "field": "lang",
                "warning": f"少量字段含较少汉字（如 {sample}）；整篇中文占比达标，若为统计指标条目可保留",
            })
        else:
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
        self, cx: float, cy: float, w: float, h: float, tag: str, rings: int = 20
    ) -> tuple[float, float]:
        hw, hh = w / 2.0, h / 2.0
        for ring in range(rings):
            step = ring * 10.0
            if ring == 0:
                candidates = [(0.0, 0.0)]
            elif ring < 4:
                candidates = [
                    (step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step),
                    (step * 0.72, -step * 0.72), (-step * 0.72, -step * 0.72),
                    (step * 0.72, step * 0.72), (-step * 0.72, step * 0.72),
                ]
            else:
                candidates = [
                    (step * math.cos(2.0 * math.pi * k / 16.0), step * math.sin(2.0 * math.pi * k / 16.0))
                    for k in range(16)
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
        sub = f"N{nd['idx']} " + (", ".join(nd["eids"][:2]) if nd["eids"] else "未锚定文献")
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
            f'fill="var(--paper)" stroke="none"/>'
            f'<text x="{px:.1f}" y="{py + 3.4:.1f}" text-anchor="middle" font-size="10" font-weight="400" fill="var(--ink)">{_esc(ev["id"])}</text></a>'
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
            span_label = f"{span_days}d，v1→出版"
        elif anchor == "latest_preprint" and raw_p_days is not None:
            span_days = int(raw_p_days)
            span_label = f"{span_days}d，v1→{latest_v or '最新'}"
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
                '<span class="psg-tag" style="left:50%">日期未记录，仅元数据 Π</span>'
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
            msg = "单版本快照（无早期对照，Π）" if tier_eff == "single" else "双端仅元数据（无开放全文可比对，Π）"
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
                    bound_note = f"，≥+{b['add_lb']}变"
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
    """A stable anchor, numbered together with prose references at output time."""
    return f'<a class="eref" href="#{_esc(href.removeprefix("#") or eid)}">{_esc(eid)}</a>'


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
        f'<span class="kicker">BEAR RESEARCH / {_esc(skill.upper())} / {_esc(spec["date"])}</span>'
        '</div>'
        f'<div class="meta">{n_ev} 篇证据，{n_q} 条查询，{_esc(backends)}</div>'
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
    cites_txt = f'，被引 {ev["citations"]}' if ev.get("citations") is not None else ""
    ppr_txt = "，预印本" if ev.get("is_preprint") else ""
    venue_txt = ev["venue"] or ev["source"] or "出处未详"
    q_txt = f'，{ev["query_id"]}' if ev.get("query_id") else ""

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
        f'<span class="eid-chip">{_esc(eid)}</span>'
        f'<span class="f-main">'
        f'<span class="f-title">{_esc(ev["title"])}{evo_tags}</span>'
        f'<span class="f-meta">{_esc(ev["authors_year"])}，{_esc(venue_txt)}{ppr_txt}{cites_txt}，{_esc(lvl_txt)}{_esc(q_txt)}</span>'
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
            f'<div class="fb obs"><h5>版本演变与实测差异：{_esc(EVOLVE_DIFF_LABELS.get(dtier, dtier))}</h5>'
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
                c_lis.append(f'<li><div>{hyp}</div>' + (f'<small class="muted">{"，".join(meta_s)}</small>' if meta_s else "") + '</li>')
            blocks.append(f'<div class="fb conj"><h5>审稿反馈推演（基于实测差异，非审稿原文）</h5><ul>{"".join(c_lis)}</ul></div>')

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
        label = "英文原文摘要 / 中文要点" if ev.get("abstract_en") else ("AI TLDR（无原文摘要）" if ev.get("tldr_en") else "中文要点（无原文摘要）")
        abs_html = f'<details class="abs-fold"><summary>{label}</summary><div class="abs-body">{"".join(parts)}</div></details>'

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
    valid_eids = set(ev_map)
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
                f'<p>{_inline_md_to_html(nd.get("note") or nd.get("changed") or "当前检索未见衔接文献", valid_eids)}</p></div></div>'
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
        changed = _inline_md_to_html(nd.get("changed") or "", valid_eids)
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
        '<div class="cap"><span>点击文献编号查看出处和证据强度。</span></div></div>'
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
            f'<div class="cross-col obs"><h5>有支持，未见反对</h5><ul>{s_lis}</ul></div>'
            f'<div class="cross-col con"><h5>有反对，缺乏支持（最脆弱处）</h5><ul>{c_lis}</ul></div>'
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
            f'；<strong>时间锚点隔离</strong>：{pub_cnt} 篇测至正式发表，{pre_cnt} 篇测至最新预印本（拒绝合并求平均）。'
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
                ch_html = " ".join(f"<code>{_esc(c)}</code>" for c in ch_list)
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
            f'付费 API 消耗计量：检索 {paid.get("searches_used", 0)} 次，正文抽取 {paid.get("extracts_used", 0)} 次'
            '</div>'
        )
    return "".join(parts)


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
            f'<div class="act-h">{prio}<span class="muted sm">A{idx} {_esc(a.get("scene"))}</span></div>'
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
        rc = q.get("result_count")
        rc_html = "—（未执行/超时）" if rc is None else str(rc)
        rows.append(
            f'<tr><td><code>{_esc(q["id"])}</code></td><td>{_esc(q["label"])}</td>'
            f'<td><code>{_esc(q["query"])}</code></td><td>{_esc(q["backend"])}{mode}</td>'
            f'<td class="num">{rc_html}</td><td class="num">{q["useful_count"]}</td>'
            f'<td>{_esc(q["status"])}</td></tr>'
        )
    return (
        '<section class="section"><details class="ledger-fold">'
        f'<summary class="sec-h">检索透明度账本 ({len(queries)} 条查询，原样可审计)</summary>'
        '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>ID</th><th>方向</th><th>检索式</th><th>通道</th><th class="num">返回</th><th class="num">采用</th><th>状态</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        '</details></section>'
    )


def _render_scope_notices_html(spec: dict[str, Any]) -> str:
    blocks: list[str] = []
    if spec.get("mode") == "partial":
        blocks.append(
            '<div class="notice-banner conj" role="status">'
            '<strong>部分结果模式（--partial）：</strong>'
            '受时间预算或上游检索阶段中断影响，本报告仅包含已落盘的阶段文献与结论；未完成的查询与空阶段均已按真实状态标注。'
            '</div>'
        )
    zr = _clean(spec.get("zero_evidence_reason"))
    if zr:
        blocks.append(
            '<div class="notice-banner" role="note">'
            f'<strong>零命中说明：</strong>{_esc(zr)}'
            '</div>'
        )
    pr = spec.get("empty_phase_reason") if isinstance(spec.get("empty_phase_reason"), dict) else {}
    sr = spec.get("empty_stance_reason") if isinstance(spec.get("empty_stance_reason"), dict) else {}
    items = []
    for k, v in pr.items():
        if _clean(v):
            items.append(f'<li><code>phase={_esc(k)}</code>：{_esc(v)}</li>')
    for k, v in sr.items():
        if _clean(v):
            items.append(f'<li><code>stance={_esc(k)}</code>：{_esc(v)}</li>')
    if items:
        blocks.append(
            '<div class="notice-banner" role="note">'
            f'<strong>阶段/立场空缺说明：</strong><ul>{"".join(items)}</ul>'
            '</div>'
        )
    return "".join(blocks)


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
        crowd = _inline_md_to_html(scoop.get("crowded_zone") or "未见明显拥挤区", valid_eids)
        quiet = _inline_md_to_html(scoop.get("quiet_zone") or "未见明确安静区", valid_eids)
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
                f'<div class="cx-ch"><span class="ref-number">N{idx}</span><h3>{_esc(nb.get("label"))}</h3><span class="pill sm">{_esc(nb.get("relation"))}</span></div>'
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
                f'<div class="cx-ch"><span class="ref-number">N{idx}</span><h3>{_esc(nb.get("label"))}</h3><span class="pill sm">{_esc(nb.get("relation"))}</span></div>'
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
            # One paper can be both a hub and a node in either or both views.
            eid = ev_it["id"]
            groups = [name for name, ids in (("hub", hub_eids), ("map", map_eids), ("trace", trace_eids))
                      if eid in ids]
            if not groups:
                groups.append("trace" if ev_it.get("phase") == "trace" else "map")
            return f' data-obgrp="{" ".join(groups)}"'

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
        radar = render_svg_radar(scoop, s1_evs, quiet_angles=quiet_indices, layout_errors=layout_errors)
        crowd = _inline_md_to_html(scoop.get("crowded_zone") or "未见明显拥挤区", valid_eids)
        quiet = _inline_md_to_html(scoop.get("quiet_zone") or "未见明确安静区", valid_eids)
        s1_sec = (
            '<section id="stage-1" class="section"><h2 class="sec-h">Stage 1：撞车查重与安静区切入点</h2>'
            f'<div class="plate radar-grid">{radar}<div class="radar-side">'
            f'<div class="zone-box"><div><strong>拥挤区：</strong>{crowd}</div><div><strong>建议切入安静区：</strong>{quiet}</div></div>'
            '</div></div></section>'
        )
        s2_sec = (
            '<section id="stage-2" class="section"><h2 class="sec-h">Stage 2：前提支撑阶梯</h2>'
            + _render_support_ladder(sup_evs, spec.get("unsupported_claims") or [], valid_eids)
            + "</section>"
        )
        s3_sec = (
            '<section id="stage-3" class="section"><h2 class="sec-h">Stage 3：反证五维压测矩阵</h2>'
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
            [("s1", "Stage 1：查重"), ("s2", "Stage 2：支撑"), ("s3", "Stage 3：反证")],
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


.void{{border:1px dashed var(--rule-2);border-radius:6px;padding:6px 10px;font-size:12px;color:var(--ink-2);}}
.pill{{display:inline-flex;align-items:center;border:1px solid var(--rule-2);background:var(--paper);border-radius:999px;padding:2px 9px;font-size:12px;font-weight:500;color:var(--ink-2);}}
.pill.sm{{padding:1px 7px;font-size:11px;}}
.pill.obs{{border-color:var(--obs);color:var(--obs);background:var(--obs-t);}}
.pill.tes{{border:1px solid var(--tes);box-shadow:inset 0 0 0 1px var(--tes);color:var(--tes);background:var(--tes-t);}}
.pill.conj{{border:1px dashed var(--conj);color:var(--conj);background:var(--conj-t);}}
.pill.lac{{border-color:var(--lac);color:var(--lac);background:var(--lac-t);}}
.pill.con{{border-color:var(--con);color:var(--con);background:var(--con-t);}}


.citation,.ref-number{{font:inherit;color:inherit;background:none;border:0;padding:0;border-radius:0;font-variant-numeric:tabular-nums}}
.citation{{font-size:.91em}}
.citation:not(:has(a:nth-of-type(6))){{white-space:nowrap}}
.citation a.eref{{display:inline;font:inherit;color:inherit;text-decoration:none;background:none;border:0;padding:0;border-radius:0}}
.citation a.eref:hover,.citation a.eref:focus-visible{{text-decoration:underline;text-underline-offset:.16em}}
.citation a.eref:focus-visible{{outline:2px solid var(--obs);outline-offset:2px}}
.ref-number{{white-space:nowrap}}
.other-refs{{font-size:.92em;color:var(--ink-2);margin:.55em 0 0}}
.sheet .pill{{display:inline;color:var(--ink-2);background:none;border:0;border-radius:0;box-shadow:none;padding:0;font-weight:400}}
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
.notice-banner{{margin:14px 0 18px;padding:12px 15px;border:1px solid var(--rule-2);border-left:3px solid var(--obs);border-radius:8px;background:var(--surface);font-size:13.5px;color:var(--ink);}}
.notice-banner.conj{{border-left-color:var(--conj);background:color-mix(in srgb,var(--conj-t) 35%,var(--surface));}}
.notice-banner ul{{margin:6px 0 0;padding-left:18px;}}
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
        (activeFilter.attr === "data-obgrp"
          ? (el.dataset.obgrp || "").split(" ").includes(activeFilter.val)
          : (el.getAttribute(activeFilter.attr) || "") === activeFilter.val);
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

    const anchor = e.target.closest('a.eref[href^="#"], a[href^="#E"], a[href^="#N"], a[href^="#stage-"]');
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


# Keep stable evidence IDs for hashes, exports and links. Numbers belong only
# to the reader-facing bibliography and are shared by HTML and Markdown.
def _citation_html(body: str, numbers: dict[str, int]) -> str:
    def group(ids: list[str]) -> str:
        links = [f'<a class="eref" href="#{_esc(eid)}" aria-label="文献 {numbers[eid]}">{numbers[eid]}</a>'
                 for eid in dict.fromkeys(ids)]
        return '<span class="citation">[' + ', '.join(links) + ']</span>'

    def card(m: re.Match[str]) -> str:
        # Suppress redundant footer IDs without dropping uncited sources.
        text, footer = m.groups()
        seen = set(re.findall(r'href="#([^"]+)"', text))
        cited = [eid for eid in re.findall(r'href="#([^"]+)"', footer) if eid not in seen and eid in numbers]
        extra = '<p class="other-refs">另见 ' + group(cited) + '</p>' if cited else ''
        return text + extra + '</article>'

    body = re.sub(r'(<article class="(?:theme|dir)-card">(?:(?!</article>).)*?)'
                  r'<div class="theme-refs">(.*?)</div></article>', card, body, flags=re.S)
    # Match only our own citation anchors. Leave external URLs, SVG and prose intact.
    anchor = r'<a class="eref" href="#[^"]+">[^<>]+</a>'
    def replace_group(m: re.Match[str]) -> str:
        ids = [html.unescape(eid) for eid in re.findall(r'href="#([^"]+)"', m[0])]
        return group(ids) if all(i in numbers for i in ids) else m[0]
    body = re.sub(anchor + r'(?:[ \t]*' + anchor + ')*', replace_group, body)
    def label(m: re.Match[str]) -> str:
        eid = html.unescape(m[1])
        return f'<span class="ref-number">[{numbers[eid]}]</span>' if eid in numbers else m[0]
    body = re.sub(r'<span class="eid-chip[^"]*">([^<>]+)</span>', label, body)
    # SVG uses text labels and native anchors, never HTML spans.
    def diagram(m: re.Match[str]) -> str:
        label = html.unescape(m[2])
        prefix, sep, rest = label.partition(" ")
        if not sep or not re.fullmatch(r"N\d+", prefix):
            prefix, rest = "", label
        ids = rest.split(", ")
        if not all(i in numbers for i in ids):
            return m[0]
        return m[1] + (prefix + " " if prefix else "") + "[" + ", ".join(str(numbers[i]) for i in ids) + "]</text>"
    return re.sub(r'(<text (?:class="cx-num" |[^>]*?font-size="10" )[^>]*>)([^<]*)</text>', diagram, body)


def _citation_markdown(text: str, numbers: dict[str, int]) -> str:
    """Convert explicit labels, not scientific notation, URLs, math, or code."""
    if not numbers:
        return text
    names = '|'.join(re.escape(i) for i in sorted(numbers, key=len, reverse=True))
    label = rf'\[(?:{names})\]'
    group = rf'{label}(?:[ \t]*{label})*'
    # Bare IDs occur in generated table cells, bibliography headings and source lists.
    bare = rf'(?:{names})(?:, (?:{names}))*'
    def render(m: re.Match[str]) -> str:
        if m.lastgroup != 'refs':
            return m[0]
        labels = re.findall(r'\[([^\]]+)\]', m[0]) or m[0].split(', ')
        return '[' + ', '.join(str(numbers[x]) for x in dict.fromkeys(labels)) + ']'
    def list_after_see(m: re.Match[str]) -> str:
        return "参见 " + "".join(f"[{item}]" for item in m[1].split("、"))
    text = re.sub(rf"参见 ((?:{names})(?:、(?:{names}))+)(?![A-Za-z0-9_-])", list_after_see, text)
    return re.sub(r'(?P<protected>\x60[^\x60\n]*\x60|\[[^\]\n]*\]\([^\n)]*\)|https?://\S+)'
                  rf'|(?P<refs>{group}|(?:(?<=\| )|(?<=### )|(?<=支撑文献：)|(?<=参考锚点\*\*：)|(?<=参见 )){bare}(?= \||\. |）|、|$))',
                  render, text, flags=re.M)


def render_html_report(
    spec: dict[str, Any],
    bib_all_text: str,
    layout_errors: list[tuple[str, str]] | None = None,
    md_text: str | None = None,
) -> str:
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
    md_payload = md_text if md_text is not None else render_markdown_report(spec)
    md_json = json.dumps(md_payload, ensure_ascii=False).replace("</", "<\\/")

    dl_bib_btn = '<button type="button" class="btn" data-dl-bib>下载 BibTeX</button>' if bib_all_text else ""

    numbers = {e["id"]: i for i, e in enumerate(spec["evidence"], 1)}
    report = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(spec["topic"])} - {_esc(meta["name"])}</title>
<style>{_build_css()}</style>
</head>
<body>
{_render_svg_sprite()}
<nav class="topbar" aria-label="报告工具栏">
  <div class="crumb">BEAR / {_esc(skill.upper())} / {_esc(meta["name"])}</div>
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
{_render_scope_notices_html(spec)}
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
    prefix, main = report.split('<main class="sheet"', 1)
    body, suffix = main.split("</main>", 1)
    return prefix + '<main class="sheet"' + _citation_html(body, numbers) + "</main>" + suffix


# ---------------------------------------------------------------------------
# 8. Deterministic Markdown & TUI Renderers
# ---------------------------------------------------------------------------


def render_markdown_report(spec: dict[str, Any]) -> str:
    evidence = spec["evidence"]
    queries = spec["queries"]
    verdict = spec.get("verdict") or {}
    empty_cnt = sum(1 for q in queries if q.get("result_count") is not None and q["result_count"] == 0)
    unrun_cnt = sum(1 for q in queries if q.get("result_count") is None)
    backends_str = ", ".join(spec["search_backends"])

    fm_lines = [
        "---",
        f'skill: {spec["skill"]}',
        f'topic: {json.dumps(spec["topic"], ensure_ascii=False)}',
        f'mode: {spec.get("mode", "final")}',
        f'date: {spec["date"]}',
        f'generated_at: {spec["generated_at"]}',
        f'query_count: {len(queries)}',
        f'result_count: {len(evidence)}',
        f'empty_result_count: {empty_cnt}',
        f'unexecuted_query_count: {unrun_cnt}',
        "output_files:",
        '  markdown: "report.md"',
        '  html: "report.html"',
        '  bibtex: "references.bib"',
        "search_backends:",
    ]
    for b in spec["search_backends"]:
        fm_lines.append(f'  - {json.dumps(b, ensure_ascii=False)}')
    fm_lines.append('source_policy: "Bibliographic metadata comes from search records. Interpretations require source review."')
    fm_lines.append("queries:")
    for q in queries:
        rc_fm = "null" if q.get("result_count") is None else str(q["result_count"])
        fm_lines.append(f'  - id: {q["id"]}')
        fm_lines.append(f'    label: {json.dumps(q["label"], ensure_ascii=False)}')
        fm_lines.append(f'    query: {json.dumps(q["query"], ensure_ascii=False)}')
        fm_lines.append(f'    backend: {json.dumps(q["backend"], ensure_ascii=False)}')
        fm_lines.append(f'    result_count: {rc_fm}')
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
        f'> 可信边界：题录来自本次检索（{backends_str}）。报告解读仍须对照原文核实。\n',
    ]
    if spec.get("mode") == "partial":
        md.append('> **部分结果模式（`--partial`）**：受时间预算或上游检索阶段中断影响，本报告仅汇总已落盘的阶段结果，未完成检索的空阶段均如实标注。\n')
    zr_md = _clean(spec.get("zero_evidence_reason"))
    if zr_md:
        md.append(f'> **零命中说明**：{zr_md}\n')
    pr_md = spec.get("empty_phase_reason") if isinstance(spec.get("empty_phase_reason"), dict) else {}
    for pk, pv in pr_md.items():
        if _clean(pv):
            md.append(f'> **空阶段说明（phase={pk}）**：{_clean(pv)}\n')
    sr_md = spec.get("empty_stance_reason") if isinstance(spec.get("empty_stance_reason"), dict) else {}
    for sk, sv in sr_md.items():
        if _clean(sv):
            md.append(f'> **空立场说明（stance={sk}）**：{_clean(sv)}\n')

    md.extend([
        "## 1. 核心结论与关键指标\n",
        "| 指标 | 值 |",
        "|---|---|",
        f"| 有效文献 | {len(evidence)} |",
        f"| 检索方向 | {len(queries)} |",
        f"| 空结果查询 | {empty_cnt} |",
        *( [f"| 未执行/超时查询 | {unrun_cnt} |"] if unrun_cnt else [] ),
        f"| 检索通道 | {backends_str} |\n",
    ])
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
        md.append("### 有支持，未见反对\n")
        for x in (ca.get("support_only") or []):
            md.append(f"- {x}")
        md.append("\n### 有反对，缺乏支持（最脆弱处）\n")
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
        doi_disp = e["doi"]
        evo_tbl = e.get("evolve") or {}
        if spec["skill"] == "bear-paper-evolve" and not evo_tbl.get("formal_doi") and str(doi_disp).startswith("10.48550/arxiv."):
            pre_id = _clean(evo_tbl.get("preprint_id")) or str(doi_disp).removeprefix("10.48550/arxiv.")
            doi_disp = f"arXiv:{pre_id}"
        md.append(f'| {e["id"]} | {cat} | {e["level_label"]} | {e["authors_year"]} | {e["title"]} | {doi_disp} | {e["query_id"] or "▨ 未记录"} |')
    md.append("")

    for e in evidence:
        title_md = f'[{e["title"]}]({e["url"]})' if e.get("url") else e["title"]
        cites_s = f'，被引 {e["citations"]}' if e.get("citations") is not None else ""
        ppr_s = "，[预印本]" if e.get("is_preprint") else ""
        md.append(f'### {e["id"]}. {e["authors_year"]}\n')
        md.append(f'**标题**：{title_md}')
        md.append(f'**出处与分级**：{e["venue"] or e["source"]}{ppr_s}{cites_s}，{e["level_label"]}，BibTeX Key `{e["bib_key"]}`，Query `{e["query_id"] or "未记录"}`')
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
            label = "英文原文摘要（Original Abstract）" if e.get("abstract_en") else ("AI TLDR（无原文摘要）" if e.get("tldr_en") else "中文要点（无原文摘要）")
            md.append(f"\n<details>\n<summary>{label}</summary>\n")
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
        rc_md = "—" if q.get("result_count") is None else str(q["result_count"])
        md.append(f'| {q["id"]} | {q["label"]} | `{q["query"]}` | {q["backend"]} ({q["mode"]}) | {rc_md} | {q["useful_count"]} | {q["status"]} |')
    md.append("")

    md.append("## 8. 可复用结构化索引\n")
    numbers = {e["id"]: i for i, e in enumerate(evidence, 1)}
    compact = {
        "skill": spec["skill"],
        "topic": spec["topic"],
        "evidence": [
            {
                "id": e["id"], "citation_number": numbers[e["id"]], "bib_key": e["bib_key"], "authors_year": e["authors_year"],
                "title": e["title"], "doi": e["doi"], "query_id": e["query_id"],
                "level": e["level"], "relation": e["relation"],
            }
            for e in evidence
        ],
    }
    source = "\n".join(md)
    front, separator, content = source.partition("\n---\n")
    return (front + separator + _citation_markdown(content, numbers)
            + "\n```json\n" + json.dumps(compact, ensure_ascii=False, separators=(",", ":")) + "\n```\n")


def render_tui_summary(spec: dict[str, Any], out_dir: Path) -> str:
    verdict = spec.get("verdict") or {}
    v_title = verdict.get("title") or ""
    if not v_title and isinstance(verdict.get("tri"), list) and len(verdict["tri"]) >= 2:
        v_title = verdict["tri"][1].get("title") or ""
    mode_tag = f' [{spec["mode"]}]' if spec.get("mode") in ("partial", "draft") else ""
    lines = [
        f'━━━ {spec["skill"]}{mode_tag}：{spec["topic"]} ━━━',
        f'核心判断：{v_title}',
        f'有效文献：{len(spec["evidence"])} 篇，检索方向：{len(spec["queries"])} 个，通道：{" / ".join(spec["search_backends"])}',
        "─────────────────────────────────────",
    ]
    bars = {3: "████████░░", 2: "█████░░░░░", 1: "███░░░░░░░", 0: "░░░░░░░░░░"}
    for e in spec["evidence"][:5]:
        bar = bars.get(e["level"], "░░░░░░░░░░")
        lines.append(f'▸ [{e["id"]}] {e["authors_year"]}，"{e["title"][:68]}"')
        lines.append(f'  等级 {bar} {e["level_label"]}  → {e["relation"]}')
    if len(spec["evidence"]) > 5:
        lines.append(f'… 其余 {len(spec["evidence"]) - 5} 篇详见 {out_dir}/report.html')
    lines.extend([
        "─────────────────────────────────────",
        f'输出文件：{out_dir}/report.md | {out_dir}/report.html | {out_dir}/references.bib',
    ])
    return "\n".join(lines)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _init_spec_skeleton(skill: str, topic: str) -> dict[str, Any]:
    """Generate a valid structural spec skeleton tailored to the target skill."""
    if skill not in SKILL_THEMES:
        raise ValueError(f"Unknown skill '{skill}'")
    spec: dict[str, Any] = {
        "skill": skill,
        "topic": topic,
        "lang": "zh",
        "verdict": (
            {
                "tri": [
                    {"eyebrow": "阶段一", "title": "待填写", "note": "待补充证据说明"},
                    {"eyebrow": "阶段二", "title": "待填写", "note": "待补充证据说明"},
                    {"eyebrow": "阶段三", "title": "待填写", "note": "待补充证据说明"},
                ]
            }
            if skill in ("bear-review", "bear-propose")
            else {"eyebrow": "核心判据", "signal": 2, "title": "待填写核心结论", "note": "待补充总体判断依据"}
        ),
        "evidence": [],
        "synthesis": {"title": "研究进展综合评述与专题脉络", "overview": [], "themes": []},
        "actions": [],
        "research_directions": [],
    }
    if skill == "bear-support":
        spec["unsupported_claims"] = []
    elif skill == "bear-scoop":
        spec["scoop"] = {
            "angles": ["维度一", "维度二", "维度三", "维度四"],
            "crowded_zone": "",
            "quiet_zone": "",
            "quiet_angle_indices": [],
        }
    elif skill == "bear-propose":
        spec["scoop"] = {
            "angles": ["维度一", "维度二", "维度三", "维度四"],
            "crowded_zone": "",
            "quiet_zone": "",
            "quiet_angle_indices": [],
        }
        spec["unsupported_claims"] = []
    elif skill == "bear-map":
        spec["map"] = {"center": {"label": topic}, "neighbors": []}
    elif skill == "bear-trace":
        spec["trace"] = {"core_question": topic, "open_edge": "", "gap_summary": "", "nodes": []}
    elif skill == "bear-review":
        spec["cross_analysis"] = {"support_only": [], "counter_only": []}
    elif skill == "bear-onboard":
        spec["hubs"] = []
        spec["map"] = {"center": {"label": topic}, "neighbors": []}
        spec["trace"] = {"core_question": topic, "open_edge": "", "gap_summary": "", "nodes": []}
    return spec


def _merge_spec_dicts(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Deep-merge patch into base spec, updating evidence/queries by id and recursively merging dicts."""
    out = dict(base)
    for k, v in patch.items():
        if k in ("evidence", "queries") and isinstance(v, list) and isinstance(out.get(k), list):
            merged_list = list(out[k])
            id_to_idx: dict[str, int] = {}
            for idx, item in enumerate(merged_list):
                if isinstance(item, dict) and _clean(item.get("id")):
                    id_to_idx[_clean(item["id"])] = idx
            for new_item in v:
                if isinstance(new_item, dict) and _clean(new_item.get("id")) in id_to_idx:
                    idx = id_to_idx[_clean(new_item["id"])]
                    merged_list[idx] = _merge_spec_dicts(merged_list[idx], new_item)
                else:
                    merged_list.append(new_item)
            out[k] = merged_list
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge_spec_dicts(out[k], v)
        else:
            out[k] = v
    return out


_RELEASE_FILENAMES = ("references.bib", "report.md", "report.html")
_RELEASE_ID_RE = re.compile(r"^\d{8}T\d{6}Z-[a-f0-9]{8}$")


def _resolve_release_manifest(out_dir: Path, cur: dict[str, Any]) -> tuple[Path | None, str | None]:
    release_id = cur.get("release_id")
    if not isinstance(release_id, str) or not _RELEASE_ID_RE.fullmatch(release_id):
        return None, f"Invalid release_id '{release_id}'"
    expected_rel = f".releases/{release_id}/manifest.json"
    if cur.get("manifest_relpath") != expected_rel:
        return None, f"Invalid manifest_relpath '{cur.get('manifest_relpath')}'"
    rel_root = out_dir / ".releases"
    rel_dir = rel_root / release_id
    manifest_path = rel_dir / "manifest.json"
    if rel_root.is_symlink() or rel_dir.is_symlink() or manifest_path.is_symlink():
        return None, "Symlink detected in release path"
    try:
        out_resolved = out_dir.resolve()
        m_resolved = manifest_path.resolve()
        if not m_resolved.is_relative_to(out_resolved):
            return None, "Release manifest escapes output directory"
    except OSError as exc:
        return None, f"Cannot resolve release path: {exc}"
    return m_resolved, None


def _fix_prose_text(text: str) -> tuple[str, bool]:
    parts = re.split(r"(`[^`]*`|https?://[^\s)\]>\"']+)", text)
    changed = False
    for idx in range(0, len(parts), 2):
        seg = parts[idx]
        if not seg:
            continue
        orig = seg
        for typo, fix in _PROSE_TYPOS.items():
            if typo in seg:
                seg = seg.replace(typo, fix)
        if "\u00b7" in seg:
            seg = seg.replace("\u00b7", "，")
        if "——" in seg:
            seg = re.sub(r"\s*——\s*([^——。！？；\n]{2,40}?)\s*——\s*", r"（\1）", seg)
            out_pieces: list[str] = []
            for sent in re.split(r"([。！？；\n])", seg):
                while "——" in sent:
                    head, tail = sent.split("——", 1)
                    head_r = head.rstrip()
                    tail_l = tail.lstrip()
                    repl = "" if head_r.endswith(("：", "，", ":", ",")) else ("：" if ("：" not in head_r and ":" not in head_r) else "，")
                    sent = head_r + repl + tail_l
                out_pieces.append(sent)
            seg = "".join(out_pieces)
        if seg != orig:
            parts[idx] = seg
            changed = True
    return "".join(parts), changed


def _sanitize_spec_prose(spec: dict[str, Any]) -> int:
    fixed = 0

    def _fix_field(obj: dict[str, Any], key: str) -> None:
        nonlocal fixed
        val = obj.get(key)
        if isinstance(val, str):
            new_val, ch = _fix_prose_text(val)
            if ch:
                obj[key] = new_val
                fixed += 1

    def _fix_list(obj: dict[str, Any], key: str) -> None:
        nonlocal fixed
        arr = obj.get(key)
        if isinstance(arr, list):
            for i, val in enumerate(arr):
                if isinstance(val, str):
                    new_val, ch = _fix_prose_text(val)
                    if ch:
                        arr[i] = new_val
                        fixed += 1

    verdict = spec.get("verdict")
    if isinstance(verdict, dict):
        _fix_field(verdict, "title")
        _fix_field(verdict, "note")
        if isinstance(verdict.get("tri"), list):
            for tc in verdict["tri"]:
                if isinstance(tc, dict):
                    _fix_field(tc, "title")
                    _fix_field(tc, "note")
    syn = spec.get("synthesis")
    if isinstance(syn, dict):
        _fix_field(syn, "title")
        _fix_list(syn, "overview")
        if isinstance(syn.get("themes"), list):
            for th in syn["themes"]:
                if isinstance(th, dict):
                    _fix_field(th, "title")
                    _fix_field(th, "analysis")
                    _fix_list(th, "takeaways")
    for ev in (spec.get("evidence") or []):
        if isinstance(ev, dict):
            for k in ("relation", "study_design", "implication", "response", "abstract_zh"):
                _fix_field(ev, k)
            _fix_list(ev, "key_findings")
            ea = ev.get("evolve_analysis")
            if isinstance(ea, dict):
                _fix_field(ea, "observed_summary")
                _fix_list(ea, "verified_review_points")
                ip_list = ea.get("inferred_reviewer_pushback")
                if isinstance(ip_list, list):
                    for i, ip in enumerate(ip_list):
                        if isinstance(ip, str):
                            new_val, ch = _fix_prose_text(ip)
                            if ch:
                                ip_list[i] = new_val
                                fixed += 1
                        elif isinstance(ip, dict):
                            _fix_field(ip, "hypothesis")
                            _fix_field(ip, "rival")
    for act in (spec.get("actions") or []):
        if isinstance(act, dict):
            for k in ("action", "detail", "basis"):
                _fix_field(act, k)
            _fix_list(act, "steps")
    for d_it in (spec.get("research_directions") or []):
        if isinstance(d_it, dict):
            for k in ("title", "rationale", "approach", "pitfall"):
                _fix_field(d_it, k)
    mp = spec.get("map")
    if isinstance(mp, dict):
        for nb in (mp.get("neighbors") or []):
            if isinstance(nb, dict):
                for k in ("what", "link", "hypothesis_rationale"):
                    _fix_field(nb, k)
    tr = spec.get("trace")
    if isinstance(tr, dict):
        for k in ("open_edge", "gap_summary"):
            _fix_field(tr, k)
        for nd in (tr.get("nodes") or []):
            if isinstance(nd, dict):
                for k in ("turning", "changed", "edge", "note"):
                    _fix_field(nd, k)
    for hb in (spec.get("hubs") or []):
        if isinstance(hb, dict):
            for k in ("what", "why_hub", "role"):
                _fix_field(hb, k)
    sc = spec.get("scoop")
    if isinstance(sc, dict):
        for k in ("crowded_zone", "quiet_zone"):
            _fix_field(sc, k)
    ca = spec.get("cross_analysis")
    if isinstance(ca, dict):
        _fix_list(ca, "support_only")
        _fix_list(ca, "counter_only")
    return fixed


def _publish_release(
    out_dir: Path,
    bib_text: str,
    md_text: str,
    html_text: str,
    hydrated: dict[str, Any],
) -> dict[str, Any]:
    """Two-phase atomic release under advisory file lock."""
    out_dir.mkdir(parents=True, exist_ok=True)
    release_id = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    payloads = {
        "references.bib": bib_text,
        "report.md": md_text,
        "report.html": html_text,
    }
    file_meta = {
        fname: {"sha256": _sha256_text(content), "bytes": len(content.encode("utf-8"))}
        for fname, content in payloads.items()
    }
    manifest = {
        "record_type": "bear_release_manifest",
        "version": BEAR_VERSION,
        "release_id": release_id,
        "skill": hydrated["skill"],
        "topic": hydrated["topic"],
        "mode": hydrated.get("mode", "final"),
        "created_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": file_meta,
    }
    current_ptr = {
        "record_type": "bear_current_release",
        "version": BEAR_VERSION,
        "release_id": release_id,
        "manifest_relpath": f".releases/{release_id}/manifest.json",
        "files": file_meta,
        "updated_at": manifest["created_at"],
    }

    with bs._file_lock(out_dir / ".publish.lock"):
        rel_dir = out_dir / ".releases" / release_id
        rel_dir.mkdir(parents=True, exist_ok=True)
        for fname, content in payloads.items():
            bs._atomic_write_text(rel_dir / fname, content)
        bs._atomic_write_json(rel_dir / "manifest.json", manifest)
        # Refresh top-level outputs before flipping the pointer last
        for fname, content in payloads.items():
            bs._atomic_write_text(out_dir / fname, content)
        bs._atomic_write_json(out_dir / ".current_release.json", current_ptr)
        releases_root = out_dir / ".releases"
        if releases_root.is_dir() and not releases_root.is_symlink():
            for child in releases_root.iterdir():
                if child.name == release_id or child.is_symlink() or not child.is_dir():
                    continue
                if _RELEASE_ID_RE.fullmatch(child.name):
                    shutil.rmtree(child, ignore_errors=True)
    return current_ptr


def _verify_output_release(out_dir: Path) -> tuple[bool, dict[str, Any]]:
    if not out_dir.is_dir():
        return False, {"ok": False, "error": f"Missing output directory {out_dir}", "out_dir": str(out_dir)}
    cur_path = out_dir / ".current_release.json"
    if not cur_path.exists():
        return False, {"ok": False, "error": f"Missing {cur_path}", "out_dir": str(out_dir)}
    with bs._file_lock(out_dir / ".publish.lock"):
        try:
            if cur_path.is_symlink():
                return False, {"ok": False, "error": "Symlink detected at .current_release.json", "out_dir": str(out_dir)}
            cur = json.loads(cur_path.read_text(encoding="utf-8"))
            if not isinstance(cur, dict):
                return False, {"ok": False, "error": "Corrupt .current_release.json payload"}
            manifest_path, rel_err = _resolve_release_manifest(out_dir, cur)
            if rel_err or manifest_path is None:
                return False, {"ok": False, "error": rel_err or "Invalid release manifest path", "out_dir": str(out_dir)}
            if not manifest_path.exists():
                return False, {"ok": False, "error": f"Missing release manifest {manifest_path}"}
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return False, {"ok": False, "error": f"Corrupt release metadata: {exc}"}

        release_id = cur.get("release_id")
        rel_dir = manifest_path.parent
        files_meta = manifest.get("files") or {}
        mismatches: list[dict[str, Any]] = []
        for fname in _RELEASE_FILENAMES:
            exp = (files_meta.get(fname) or {}).get("sha256")
            snap_f = rel_dir / fname
            top_f = out_dir / fname
            if snap_f.is_symlink() or top_f.is_symlink():
                mismatches.append({"file": fname, "reason": "symlink_detected"})
                continue
            if not exp or not snap_f.exists() or not top_f.exists():
                mismatches.append({"file": fname, "reason": "missing_file_or_hash"})
                continue
            snap_sha = _sha256_file(snap_f)
            top_sha = _sha256_file(top_f)
            if snap_sha != exp or top_sha != exp:
                mismatches.append({"file": fname, "expected": exp, "snapshot": snap_sha, "top_level": top_sha})
        ok = len(mismatches) == 0 and release_id == manifest.get("release_id")
        return ok, {
            "ok": ok,
            "release_id": release_id,
            "version": manifest.get("version"),
            "mismatches": mismatches,
            "out_dir": str(out_dir),
        }


def _recover_output_release(out_dir: Path) -> tuple[bool, dict[str, Any]]:
    if not out_dir.is_dir():
        return False, {"ok": False, "error": f"Missing output directory {out_dir}"}
    cur_path = out_dir / ".current_release.json"
    if not cur_path.exists():
        return False, {"ok": False, "error": f"Missing {cur_path}"}
    with bs._file_lock(out_dir / ".publish.lock"):
        try:
            if cur_path.is_symlink():
                return False, {"ok": False, "error": "Symlink detected at .current_release.json"}
            cur = json.loads(cur_path.read_text(encoding="utf-8"))
            if not isinstance(cur, dict):
                return False, {"ok": False, "error": "Corrupt .current_release.json payload"}
            manifest_path, rel_err = _resolve_release_manifest(out_dir, cur)
            if rel_err or manifest_path is None:
                return False, {"ok": False, "error": rel_err or "Invalid release manifest path"}
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return False, {"ok": False, "error": f"Cannot read release metadata: {exc}"}
        rel_dir = manifest_path.parent
        files_meta = manifest.get("files") or {}
        for fname in _RELEASE_FILENAMES:
            snap_f = rel_dir / fname
            top_f = out_dir / fname
            exp = (files_meta.get(fname) or {}).get("sha256")
            if snap_f.is_symlink() or top_f.is_symlink():
                return False, {"ok": False, "error": f"Symlink detected for '{fname}'"}
            if not snap_f.exists() or not exp or _sha256_file(snap_f) != exp:
                return False, {"ok": False, "error": f"Snapshot corrupted or missing for '{fname}' in {rel_dir}"}
        for fname in _RELEASE_FILENAMES:
            bs._atomic_write_text(out_dir / fname, (rel_dir / fname).read_text(encoding="utf-8"))
    return True, {"ok": True, "recovered_release_id": cur.get("release_id"), "out_dir": str(out_dir)}


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Deterministic HTML/Markdown/BibTeX renderer for bear-research-skills.")
    parser.add_argument("spec_pos", nargs="?", default="", help="Path to report_spec.json.")
    parser.add_argument("--version", action="store_true", help="Print version JSON and exit.")
    parser.add_argument("--spec", default="", help="Path to report_spec.json (optional if passed positionally).")
    parser.add_argument("--stdin", action="store_true", help="Read report_spec.json payload from stdin.")
    parser.add_argument("--raw-dir", default="", help="Directory containing raw *.json search outputs (defaults to spec parent dir).")
    parser.add_argument("--out-dir", default="", help="Target report output directory (defaults to parent of .raw, or spec parent dir).")
    parser.add_argument("--lint", action="store_true", help="Validate spec against raw files + check token contrast & SVG collisions without writing outputs.")
    parser.add_argument("--fix", action="store_true", help="Deterministically auto-fix Chinese em-dashes, stray U+00B7 separators, and common typos in narrative spec fields before validating.")
    parser.add_argument("--draft", action="store_true", help="Draft mode: allow unfinished prose/gates while verifying raw references.")
    parser.add_argument("--partial", action="store_true", help="Partial mode: keep 9-skill gates + cite integrity, allow warning for '——' and emit prominent partial-scope notice.")
    parser.add_argument("--allow-minimal", action="store_true", help="Skip richness gates for legacy minimal report specs.")
    parser.add_argument("--init-spec", action="store_true", help="Initialize a clean skeleton report_spec.json for --skill and --topic.")
    parser.add_argument("--skill", default="", help="Skill name for --init-spec.")
    parser.add_argument("--topic", default="", help="Topic string for --init-spec.")
    parser.add_argument("--out-spec", default="", help="Target path for --init-spec (defaults to report_spec.json).")
    parser.add_argument("--force", action="store_true", help="Overwrite existing target file with --init-spec.")
    parser.add_argument("--merge-spec", default="", help="Merge patch JSON file into --spec / positional spec_path.")
    parser.add_argument("--merge-stdin", action="store_true", help="Merge patch JSON from stdin into --spec / positional spec_path.")
    parser.add_argument("--verify-output", default="", help="Verify two-phase release manifest and top-level file sha256 parity in output directory.")
    parser.add_argument("--recover-output", default="", help="Atomically recover top-level output files from .current_release.json snapshot.")
    args = parser.parse_args()

    if args.version:
        print(json.dumps({"ok": True, "version": BEAR_VERSION}))
        return 0

    if args.verify_output:
        ok, payload = _verify_output_release(Path(args.verify_output).resolve())
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if ok else 5

    if args.recover_output:
        ok, payload = _recover_output_release(Path(args.recover_output).resolve())
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if ok else 5

    if args.init_spec:
        if not args.skill or not args.topic:
            parser.error("--init-spec requires --skill and --topic")
        target = Path(args.out_spec or args.spec or args.spec_pos or "report_spec.json").resolve()
        if target.exists() and not args.force:
            print(json.dumps({"ok": False, "error": f"Target {target} already exists (pass --force to overwrite)"}, ensure_ascii=False))
            return 2
        try:
            skel = _init_spec_skeleton(args.skill, args.topic)
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
            return 2
        bs._atomic_write_json(target, skel)
        print(json.dumps({"ok": True, "spec_path": str(target), "skill": args.skill}, ensure_ascii=False))
        return 0

    if args.draft and args.partial:
        parser.error("--draft and --partial are mutually exclusive")

    spec_raw = args.spec or args.spec_pos
    if args.merge_spec or args.merge_stdin:
        if not spec_raw:
            parser.error("--merge-spec / --merge-stdin requires target spec path (--spec or positional)")
        spec_path = Path(spec_raw).resolve()
        try:
            base_obj = json.loads(spec_path.read_text(encoding="utf-8-sig")) if spec_path.exists() else {}
            patch_text = sys.stdin.read() if args.merge_stdin else Path(args.merge_spec).resolve().read_text(encoding="utf-8-sig")
            patch_obj = json.loads(patch_text)
            if not isinstance(base_obj, dict) or not isinstance(patch_obj, dict):
                raise ValueError("Both base spec and patch must be JSON objects")
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "errors": [{"field": "merge_spec", "error": str(exc)}]}, ensure_ascii=False, indent=2))
            return 4
        merged_obj = _merge_spec_dicts(base_obj, patch_obj)
        bs._atomic_write_json(spec_path, merged_obj)
        print(json.dumps({"ok": True, "merged_into": str(spec_path)}, ensure_ascii=False))
        return 0

    spec_path_for_fix: Path | None = None
    if args.stdin:
        try:
            spec = json.loads(sys.stdin.read())
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "errors": [{"field": "spec", "error": str(exc), "fix": "Ensure valid UTF-8 JSON on stdin"}]}, ensure_ascii=False, indent=2))
            return 4
        spec_dir = Path.cwd()
        raw_dir = Path(args.raw_dir).resolve() if args.raw_dir else spec_dir
        out_dir = Path(args.out_dir).resolve() if args.out_dir else (raw_dir.parent if raw_dir.name == ".raw" else spec_dir)
    else:
        if not spec_raw:
            parser.error("Path to report_spec.json is required (positional, --spec, or --stdin)")
        spec_path = Path(spec_raw).resolve()
        spec_path_for_fix = spec_path
        raw_dir = Path(args.raw_dir).resolve() if args.raw_dir else spec_path.parent
        out_dir = Path(args.out_dir).resolve() if args.out_dir else (spec_path.parent.parent if spec_path.parent.name == ".raw" else spec_path.parent)
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "errors": [{"field": "spec", "error": str(exc), "fix": "Ensure valid UTF-8 JSON"}]}, ensure_ascii=False, indent=2))
            return 4

    fixed_fields = 0
    if args.fix and isinstance(spec, dict):
        fixed_fields = _sanitize_spec_prose(spec)
        if fixed_fields and spec_path_for_fix is not None:
            bs._atomic_write_json(spec_path_for_fix, spec)

    mode = "minimal" if args.allow_minimal else ("draft" if args.draft else ("partial" if args.partial else "final"))
    hydrated, errors = validate_and_hydrate(spec, raw_dir, allow_minimal=args.allow_minimal, mode=mode)
    errors.extend(_verify_token_contrasts())

    bib_all = build_dedup_bibtex(hydrated["evidence"])
    layout_errors: list[tuple[str, str]] = []
    md_text = "" if (errors or args.lint) else render_markdown_report(hydrated)
    html_text = render_html_report(hydrated, bib_all, layout_errors=layout_errors, md_text=md_text) if not errors else ""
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
        lint_out = {
            "ok": True,
            "mode": mode,
            "skill": hydrated["skill"],
            "evidence_count": len(hydrated["evidence"]),
            "query_count": len(hydrated["queries"]),
            "warnings": hydrated.get("_warnings") or [],
        }
        if args.fix:
            lint_out["fixed_fields"] = fixed_fields
        print(json.dumps(lint_out, ensure_ascii=False, indent=2))
        return 0

    _publish_release(out_dir, bib_all, md_text, html_text, hydrated)

    print(render_tui_summary(hydrated, out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
