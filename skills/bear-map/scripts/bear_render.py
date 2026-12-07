#!/usr/bin/env python3
"""Deterministic report & SVG/HTML visualization renderer for bear-research-skills.

Reads a structured report_spec.json produced by the agent plus raw search JSON
files from --raw-dir, binds bibliographic metadata strictly to real search
records (preventing transcription drift or hallucinated citations), and writes:
  - report.md
  - report.html (single-file offline, WCAG AA+ light/dark, A4 print-complete)
  - references.bib (globally deduplicated & LaTeX-escaped)
and prints a concise TUI summary to stdout.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


BEAR_VERSION = "1.1.0"

SKILL_THEMES = {
    "bear-support": {"name": "bear-support", "label": "找支持文献", "fill": "#16a34a", "ink_light": "#15803d", "ink_dark": "#4ade80"},
    "bear-counter": {"name": "bear-counter", "label": "找反对文献", "fill": "#dc2626", "ink_light": "#b91c1c", "ink_dark": "#f87171"},
    "bear-scoop": {"name": "bear-scoop", "label": "选题撞车检测", "fill": "#2563eb", "ink_light": "#1d4ed8", "ink_dark": "#60a5fa"},
    "bear-map": {"name": "bear-map", "label": "概念知识地图", "fill": "#0891b2", "ink_light": "#0e7490", "ink_dark": "#22d3ee"},
    "bear-trace": {"name": "bear-trace", "label": "文献溯源", "fill": "#d97706", "ink_light": "#b45309", "ink_dark": "#fbbf24"},
    "bear-review": {"name": "bear-review", "label": "论点攻防评估", "fill": "#7c3aed", "ink_light": "#6d28d9", "ink_dark": "#a78bfa"},
    "bear-onboard": {"name": "bear-onboard", "label": "领域快速入门", "fill": "#0284c7", "ink_light": "#0369a1", "ink_dark": "#38bdf8"},
    "bear-propose": {"name": "bear-propose", "label": "研究立项前评估", "fill": "#0d9488", "ink_light": "#0f766e", "ink_dark": "#2dd4bf"},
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


def _configure_stdio() -> None:
    for name in ("stdout", "stderr"):
        st = getattr(sys, name, None)
        if st is not None and hasattr(st, "reconfigure"):
            try:
                st.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _clean(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val)).strip()


def _norm_doi(val: Any) -> str:
    s = _clean(val)
    if not s:
        return ""
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", s, flags=re.IGNORECASE).strip().lower()


def _norm_title(val: Any) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", _clean(val).lower())


def _safe_url(url: str) -> str:
    u = _clean(url)
    if u.startswith(("https://", "http://")):
        return u
    return ""


def _inline_md_to_html(text: str, valid_eids: set[str]) -> str:
    """Minimal safe Markdown subset (bold, code, [E1] anchor links)."""
    escaped = _esc(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)

    def _eid_link(m: re.Match[str]) -> str:
        eid = m.group(1)
        if eid in valid_eids:
            return f'<a class="eref" href="#{eid}">{eid}</a>'
        return f"[{eid}]"

    escaped = re.sub(r"\[([A-Za-z][A-Za-z0-9_-]{0,16})\]", _eid_link, escaped)
    return escaped


def _short_authors(authors: str) -> str:
    s = _clean(authors)
    if not s:
        return "Unknown"
    parts = [p.strip() for p in re.split(r"\s+and\s+", s) if p.strip()]
    first = parts[0]
    if "," in first:
        surname = first.split(",", 1)[0].strip()
    else:
        toks = first.split()
        surname = toks[-1] if toks else first
    return f"{surname} et al." if len(parts) > 1 else surname


def _escape_bib(text: str) -> str:
    s = _clean(text)
    for src, dst in (
        ("\\", "\\textbackslash{}"), ("{", "\\{"), ("}", "\\}"),
        ("&", "\\&"), ("%", "\\%"), ("$", "\\$"), ("#", "\\#"),
        ("_", "\\_"), ("~", "\\textasciitilde{}"), ("^", "\\textasciicircum{}"),
    ):
        s = s.replace(src, dst)
    return s


def _build_bib_entry(raw_item: dict[str, Any], key: str) -> str:
    existing = _clean(raw_item.get("bib"))
    if existing and existing.startswith("@"):
        return re.sub(r"^(@\w+\{)([^,]+)(,)", rf"\g<1>{key}\3", raw_item["bib"].strip(), count=1)

    title = _escape_bib(raw_item.get("title", ""))
    authors = _escape_bib(raw_item.get("authors", ""))
    year = _clean(raw_item.get("year"))
    venue = _escape_bib(raw_item.get("venue", ""))
    doi = _clean(raw_item.get("doi"))
    url = _clean(raw_item.get("url"))
    arxiv_id = _clean(raw_item.get("arxiv_id"))
    is_preprint = bool(raw_item.get("is_preprint")) or (bool(arxiv_id) and not venue)
    etype = "misc" if (is_preprint or not venue) else "article"
    lines = [f"@{etype}{{{key},"]
    if title:
        lines.append(f"  title = {{{title}}},")
    if authors:
        lines.append(f"  author = {{{authors}}},")
    if year:
        lines.append(f"  year = {{{year}}},")
    if venue and etype == "article":
        lines.append(f"  journal = {{{venue}}},")
    elif venue:
        lines.append(f"  howpublished = {{{venue}}},")
    if doi:
        lines.append(f"  doi = {{{doi}}},")
    if arxiv_id:
        lines.append(f"  eprint = {{{arxiv_id}}},")
        lines.append("  archivePrefix = {arXiv},")
    if url:
        lines.append(f"  url = {{{url}}},")
    if len(lines) > 1 and lines[-1].endswith(","):
        lines[-1] = lines[-1][:-1]
    lines.append("}")
    return "\n".join(lines)


def _unique_bib_key(raw_item: dict[str, Any], used_keys: set[str], idx: int) -> str:
    existing = _clean(raw_item.get("bib"))
    base = ""
    if existing:
        m = re.match(r"@\w+\{([^,]+),", existing)
        if m:
            base = re.sub(r"[^a-zA-Z0-9_:-]+", "", m.group(1).strip())
    if not base:
        authors = _clean(raw_item.get("authors"))
        first = re.split(r"\s+and\s+", authors, maxsplit=1)[0].strip() if authors else ""
        surname = first.split(",", 1)[0].strip() if "," in first else (first.split()[-1] if first.split() else "")
        ascii_s = unicodedata.normalize("NFKD", surname).encode("ascii", "ignore").decode("ascii")
        au_slug = re.sub(r"[^a-z0-9]", "", ascii_s.lower()) or "ref"
        yr = _clean(raw_item.get("year")) or "nd"
        words = [w for w in re.findall(r"[a-z0-9]+", _clean(raw_item.get("title")).lower())
                 if w not in {"a", "an", "the", "of", "in", "on", "for", "and", "to", "with"}]
        kw = words[0] if words else f"p{idx}"
        base = f"{au_slug}{yr}{kw}"
    key = base
    n = 0
    while key in used_keys:
        n += 1
        key = f"{base}{chr(ord('a') + n - 1)}" if n <= 26 else f"{base}_{n}"
    used_keys.add(key)
    return key


def load_raw_index(raw_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load raw search JSON files into item lookup and query metadata lookup."""
    by_ref: dict[str, dict[str, Any]] = {}
    queries_meta: dict[str, dict[str, Any]] = {}
    if not raw_dir.is_dir():
        return by_ref, queries_meta

    for jf in sorted(raw_dir.glob("*.json")):
        try:
            doc = json.loads(jf.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(doc, dict) or "items" not in doc:
            continue
        qid = _clean(doc.get("query_id")) or jf.stem
        queries_meta[qid] = {
            "id": qid,
            "query": _clean(doc.get("query")),
            "backend_used": _clean(doc.get("backend_used")),
            "mode": _clean(doc.get("mode")),
            "status": _clean(doc.get("status")) or "ok",
            "count": int(doc.get("count") or 0),
            "retrieved_at": _clean(doc.get("retrieved_at")),
            "open_meta": doc.get("open_meta") or {},
            "file": jf.name,
        }
        for it in doc.get("items") or []:
            if not isinstance(it, dict):
                continue
            iid = _clean(it.get("item_id"))
            if iid:
                by_ref[iid] = it
            doi = _norm_doi(it.get("doi"))
            if doi and doi not in by_ref:
                by_ref[doi] = it
            nt = _norm_title(it.get("title"))
            if nt and nt not in by_ref:
                by_ref[f"title:{nt}"] = it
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


def validate_and_hydrate(spec: dict[str, Any], raw_dir: Path, allow_minimal: bool = False) -> tuple[dict[str, Any], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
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
            raw_item = raw_by_ref.get(ref) or raw_by_ref.get(_norm_doi(ref)) or raw_by_ref.get(f"title:{_norm_title(ref)}")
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

        level_val = ev.get("level")
        if level_val is None:
            strength_map = {"strong": 3, "high": 3, "direct": 3, "medium": 2, "mid": 2, "partial": 2, "weak": 1, "low": 1, "indirect": 1}
            level_val = strength_map.get(_clean(ev.get("strength")).lower(), 2)
        level_num = max(1, min(3, int(level_val)))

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

        hydrated_evidence.append({
            "id": eid,
            "ref": ref or _clean(raw_item.get("item_id")),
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
            "kind": _clean(ev.get("kind")) or "direct",
            "category": _clean(ev.get("category")),
            "level": level_num,
            "level_label": _clean(ev.get("level_label")) or ({3: "强", 2: "中", 1: "弱"}[level_num]),
            "relation": _clean(ev.get("relation")),
            "study_design": study_design,
            "key_findings": key_findings,
            "implication": implication,
            "response": _clean(ev.get("response")),
            "query_id": _clean(ev.get("query_id")) or (_clean(raw_item.get("item_id")).split(":")[0] if ":" in _clean(raw_item.get("item_id")) else "q1"),
            "claim_ids": [str(c) for c in (ev.get("claim_ids") or [])],
            "primary": bool(ev.get("primary")),
            "phase": _clean(ev.get("phase")),
            "scoop_layer": scoop_layer,
            "angle_index": int(ev.get("angle_index", 0)),
            "axes": scoop_axes if isinstance(scoop_axes, dict) else None,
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

    # Hydrate enriched actions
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
            })

    backends = sorted({q["backend"] for q in hydrated_queries if q.get("backend")})
    hydrated = dict(spec)
    hydrated["skill"] = skill
    hydrated["topic"] = topic
    hydrated["evidence"] = hydrated_evidence
    hydrated["queries"] = hydrated_queries
    hydrated["synthesis"] = hydrated_syn
    hydrated["actions"] = hydrated_actions
    hydrated["research_directions"] = hydrated_dirs
    hydrated["search_backends"] = backends or ["unknown"]
    hydrated["generated_at"] = _clean(spec.get("generated_at")) or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hydrated["date"] = _clean(spec.get("date")) or dt.date.today().isoformat()
    return hydrated, errors


# ---------------------------------------------------------------------------
# SVG Geometric Visualizers (Zero Overlap, Responsive, Dual-Mode Safe)
# ---------------------------------------------------------------------------

def _text_visual_width(text: str, font_px: float = 13.5) -> float:
    w = 0.0
    for ch in text:
        if ord(ch) > 127:
            w += font_px * 1.0
        elif ch.isupper():
            w += font_px * 0.66
        else:
            w += font_px * 0.56
    return w


def _wrap_label_lines(text: str, max_units: float = 10.5) -> list[str]:
    """Wrap CJK/English labels cleanly into at most 2 balanced lines."""
    s = _clean(text)
    if not s:
        return [""]
    units = lambda t: sum(1.0 if ord(c) > 127 else 0.56 for c in t)
    if units(s) <= max_units:
        return [s]
    # Try splitting on space near midpoint
    words = s.split(" ")
    if len(words) > 1:
        best_split = 1
        best_diff = 999.0
        for i in range(1, len(words)):
            l1 = " ".join(words[:i])
            l2 = " ".join(words[i:])
            diff = abs(units(l1) - units(l2))
            if diff < best_diff:
                best_diff = diff
                best_split = i
        line1 = " ".join(words[:best_split])
        line2 = " ".join(words[best_split:])
    else:
        acc = 0.0
        cut = len(s) // 2
        target = units(s) / 2.0
        for idx, ch in enumerate(s, start=1):
            acc += 1.0 if ord(ch) > 127 else 0.56
            if acc >= target:
                cut = idx
                break
        line1, line2 = s[:cut], s[cut:]
    if units(line2) > max_units + 2:
        trimmed = ""
        u = 0.0
        for ch in line2:
            du = 1.0 if ord(ch) > 127 else 0.56
            if u + du > max_units + 0.5:
                break
            trimmed += ch
            u += du
        line2 = trimmed.rstrip() + "…"
    return [line1, line2] if line2 else [line1]


def _ray_rect_edge(cx: float, cy: float, tx: float, ty: float, rw: float, rh: float) -> tuple[float, float]:
    dx = tx - cx
    dy = ty - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return cx, cy
    sx = (rw / 2.0) / abs(dx) if abs(dx) > 1e-6 else 1e9
    sy = (rh / 2.0) / abs(dy) if abs(dy) > 1e-6 else 1e9
    t = min(sx, sy)
    return cx + dx * t, cy + dy * t


def render_svg_constellation(map_data: dict[str, Any], evidence: list[dict[str, Any]], is_onboard: bool = False) -> str:
    center_label = _clean((map_data.get("center") or {}).get("label")) or "中心概念"
    neighbors = list(map_data.get("neighbors") or [])
    if not neighbors:
        return '<div class="empty">检索结果不足以锚定邻近概念节点，故未绘制概念星图。</div>'

    W, H = 940.0, 540.0
    cx, cy = W / 2.0, H / 2.0
    rx, ry = 310.0, 185.0
    n = len(neighbors)

    c_lines = _wrap_label_lines(center_label, 10.0)
    c_w = max(136.0, min(220.0, max(_text_visual_width(l, 15.0) for l in c_lines) + 36.0))
    c_h = 52.0 if len(c_lines) == 1 else 70.0

    nodes: list[dict[str, Any]] = []
    for i, nb in enumerate(neighbors):
        theta = -math.pi / 2.0 + (2.0 * math.pi * i) / n
        lbl = _clean(nb.get("label"))
        lines = _wrap_label_lines(lbl, 10.5)
        nw = max(116.0, min(210.0, max(_text_visual_width(l, 13.5) for l in lines) + 32.0))
        nh = 44.0 if len(lines) == 1 else 62.0
        nx = cx + rx * math.cos(theta)
        ny = cy + ry * math.sin(theta)
        nodes.append({
            "idx": i + 1,
            "raw": nb,
            "lines": lines,
            "full_label": lbl,
            "relation": _clean(nb.get("relation")) or "相关",
            "eids": [str(e) for e in (nb.get("eids") or [])],
            "is_hub": bool(nb.get("is_hub")),
            "x": nx,
            "y": ny,
            "w": nw,
            "h": nh,
            "theta": theta,
        })

    # Iterative bounding-box repulsion & viewport clamping
    for _ in range(28):
        moved = False
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                a, b = nodes[i], nodes[j]
                ox = (a["w"] / 2 + b["w"] / 2 + 18) - abs(a["x"] - b["x"])
                oy = (a["h"] / 2 + b["h"] / 2 + 18) - abs(a["y"] - b["y"])
                if ox > 0 and oy > 0:
                    moved = True
                    dx = b["x"] - a["x"] or 1.0
                    dy = b["y"] - a["y"] or 1.0
                    dist = math.hypot(dx, dy)
                    push = min(ox, oy) * 0.55
                    a["x"] -= (dx / dist) * push
                    a["y"] -= (dy / dist) * push
                    b["x"] += (dx / dist) * push
                    b["y"] += (dy / dist) * push
        for nd in nodes:
            # Keep clear of center pill too
            ox = (c_w / 2 + nd["w"] / 2 + 28) - abs(nd["x"] - cx)
            oy = (c_h / 2 + nd["h"] / 2 + 28) - abs(nd["y"] - cy)
            if ox > 0 and oy > 0:
                moved = True
                nd["x"] += 14.0 * math.cos(nd["theta"])
                nd["y"] += 14.0 * math.sin(nd["theta"])
            nd["x"] = max(nd["w"] / 2 + 16, min(W - nd["w"] / 2 - 16, nd["x"]))
            nd["y"] = max(nd["h"] / 2 + 16, min(H - nd["h"] / 2 - 16, nd["y"]))
        if not moved:
            break

    svg_parts = [
        f'<svg class="constellation-svg" viewBox="0 0 {int(W)} {int(H)}" role="img" aria-labelledby="map-svg-title">',
        f'<title id="map-svg-title">{_esc(center_label)} 概念知识地图（{n} 个真实文献锚定邻近概念）</title>',
        f'<ellipse class="orbit-guide" cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}"/>',
    ]

    # Draw edges first, then edge labels, then nodes on top
    edge_labels_svg: list[str] = []
    for nd in nodes:
        sx, sy = _ray_rect_edge(cx, cy, nd["x"], nd["y"], c_w + 4, c_h + 4)
        ex, ey = _ray_rect_edge(nd["x"], nd["y"], cx, cy, nd["w"] + 4, nd["h"] + 4)
        support_n = len(nd["eids"])
        sw = "1.6" if support_n <= 1 else ("2.2" if support_n == 2 else "3.0")
        cls = "cmap-edge single" if support_n <= 1 else "cmap-edge"
        # Slight curve perpendicular to segment
        mx, my = (sx + ex) / 2, (sy + ey) / 2
        vx, vy = ex - sx, ey - sy
        ctrl_x = mx - vy * 0.06
        ctrl_y = my + vx * 0.06
        svg_parts.append(
            f'<path class="{cls}" stroke-width="{sw}" d="M {sx:.1f} {sy:.1f} Q {ctrl_x:.1f} {ctrl_y:.1f} {ex:.1f} {ey:.1f}"/>'
        )
        t = 0.50 if nd["idx"] % 2 == 0 else 0.60
        lx = (1 - t) ** 2 * sx + 2 * (1 - t) * t * ctrl_x + t ** 2 * ex
        ly = (1 - t) ** 2 * sy + 2 * (1 - t) * t * ctrl_y + t ** 2 * ey
        rel_txt = nd["relation"][:8]
        lw = max(54.0, _text_visual_width(rel_txt, 12.0) + 18.0)
        edge_labels_svg.append(
            f'<g class="cmap-edge-pill" transform="translate({lx:.1f},{ly:.1f})">'
            f'<rect x="{-lw/2:.1f}" y="-11" width="{lw:.1f}" height="22" rx="11"/>'
            f'<text text-anchor="middle" dominant-baseline="central">{_esc(rel_txt)}</text>'
            f"</g>"
        )

    svg_parts.extend(edge_labels_svg)

    # Center capsule
    svg_parts.append(
        f'<g class="cmap-center">'
        f'<rect x="{cx - c_w/2:.1f}" y="{cy - c_h/2:.1f}" width="{c_w:.1f}" height="{c_h:.1f}" rx="16"/>'
    )
    if len(c_lines) == 1:
        svg_parts.append(
            f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(c_lines[0])}</text>'
        )
    else:
        svg_parts.append(
            f'<text x="{cx:.1f}" y="{cy - 9:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(c_lines[0])}</text>'
            f'<text x="{cx:.1f}" y="{cy + 11:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(c_lines[1])}</text>'
        )
    svg_parts.append("</g>")

    # Neighbor capsules with anchor links & hub markers
    for nd in nodes:
        x0, y0 = nd["x"] - nd["w"] / 2, nd["y"] - nd["h"] / 2
        hub_cls = " cmap-hub" if (is_onboard and nd["is_hub"]) else ""
        tip = f'{nd["full_label"]} · {nd["relation"]} · {", ".join(nd["eids"]) or "无文献"}'
        svg_parts.append(f'<a href="#N{nd["idx"]}">')
        svg_parts.append(f'<g class="cmap-node{hub_cls}" tabindex="0" data-tip="{_esc(tip)}">')
        svg_parts.append(f'<title>{_esc(tip)}</title>')
        svg_parts.append(
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{nd["w"]:.1f}" height="{nd["h"]:.1f}" rx="12"/>'
        )
        if len(nd["lines"]) == 1:
            svg_parts.append(
                f'<text class="cmap-node-lbl" x="{nd["x"]:.1f}" y="{nd["y"]:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(nd["lines"][0])}</text>'
            )
        else:
            svg_parts.append(
                f'<text class="cmap-node-lbl" x="{nd["x"]:.1f}" y="{nd["y"] - 9:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(nd["lines"][0])}</text>'
                f'<text class="cmap-node-lbl" x="{nd["x"]:.1f}" y="{nd["y"] + 10:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(nd["lines"][1])}</text>'
            )
        # Index badge on top-left corner
        svg_parts.append(
            f'<circle class="cmap-idx-bg" cx="{x0 + 6:.1f}" cy="{y0 + 6:.1f}" r="9"/>'
            f'<text class="cmap-idx-txt" x="{x0 + 6:.1f}" y="{y0 + 6:.1f}" text-anchor="middle" dominant-baseline="central">{nd["idx"]}</text>'
        )
        if is_onboard and nd["is_hub"]:
            svg_parts.append(
                f'<circle class="cmap-hub-star-bg" cx="{x0 + nd["w"] - 6:.1f}" cy="{y0 + 6:.1f}" r="9"/>'
                f'<text class="cmap-hub-star-txt" x="{x0 + nd["w"] - 6:.1f}" y="{y0 + 6:.1f}" text-anchor="middle" dominant-baseline="central">★</text>'
            )
        svg_parts.append("</g></a>")

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def render_svg_radar(scoop_data: dict[str, Any], evidence: list[dict[str, Any]], quiet_angles: list[int] | None = None) -> str:
    angles = list(scoop_data.get("angles") or ["字面表述", "方法中心", "问题中心", "结论中心", "相邻领域", "抢发标题"])
    n_angles = max(4, len(angles))
    cx, cy = 300.0, 225.0
    bands = {
        "direct": (32.0, 70.0),
        "method_twin": (70.0, 108.0),
        "problem_twin": (108.0, 146.0),
        "neighbor": (146.0, 184.0),
    }

    scoop_items = [e for e in evidence if e.get("scoop_layer") in bands]
    sector_angle = 2.0 * math.pi / n_angles
    cells: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for it in scoop_items:
        ang = int(it.get("angle_index", 0)) % n_angles
        cells[(it["scoop_layer"], ang)].append(it)

    placed_dots: list[dict[str, Any]] = []
    overflow: list[tuple[str, int, int]] = []
    gap = 4.0
    for (layer, k), group in cells.items():
        r0, r1 = bands[layer]
        pad = math.radians(14)
        a0 = -math.pi / 2.0 + k * sector_angle + pad
        span = sector_angle - 2.0 * pad
        has_long_id = any(len(it["id"][1:] if re.fullmatch(r"E\d+", it["id"]) else it["id"]) > 2 for it in group)
        dot_r = 14.0 if has_long_id else 10.5
        rows = [r0 + (r1 - r0) * 0.34, r0 + (r1 - r0) * 0.72]
        caps = [max(1, int((span * r) // (2 * dot_r + gap))) for r in rows]
        group.sort(key=lambda x: int(re.sub(r"\D", "", x["id"]) or 0))
        shown = group[: sum(caps)]
        rest = group[sum(caps):]
        for ri, sub in enumerate((shown[: caps[0]], shown[caps[0]:])):
            for j, it in enumerate(sub):
                theta = a0 + span * (j + 0.5 + (0.35 if ri == 1 else 0.0)) / (len(sub) + (0.35 if ri == 1 else 0.0))
                placed_dots.append({
                    "item": it,
                    "x": cx + rows[ri] * math.cos(theta),
                    "y": cy + rows[ri] * math.sin(theta),
                })
        if rest:
            overflow.append((layer, k, len(rest)))

    svg = [
        '<svg class="radar-svg" viewBox="0 0 600 450" role="img" aria-labelledby="radar-svg-title">',
        f'<title id="radar-svg-title">选题撞车极坐标雷达（共 {len(scoop_items)} 篇候选）</title>',
        # Outer to inner rings
        '<circle class="rband rband-neighbor" cx="300" cy="225" r="184"/>',
        '<circle class="rband rband-problem" cx="300" cy="225" r="146"/>',
        '<circle class="rband rband-method" cx="300" cy="225" r="108"/>',
        '<circle class="rband rband-direct" cx="300" cy="225" r="70"/>',
    ]

    # Quiet zone wedge highlight if provided (for bear-propose)
    for q_idx in (quiet_angles or []):
        if 0 <= q_idx < n_angles:
            a_start = -math.pi / 2.0 + q_idx * sector_angle
            a_end = a_start + sector_angle
            r_in, r_out = 32.0, 184.0
            x1, y1 = cx + r_out * math.cos(a_start), cy + r_out * math.sin(a_start)
            x2, y2 = cx + r_out * math.cos(a_end), cy + r_out * math.sin(a_end)
            x3, y3 = cx + r_in * math.cos(a_end), cy + r_in * math.sin(a_end)
            x4, y4 = cx + r_in * math.cos(a_start), cy + r_in * math.sin(a_start)
            large = 1 if sector_angle > math.pi else 0
            svg.append(
                f'<path class="r-quiet-wedge" d="M {x1:.1f} {y1:.1f} A {r_out} {r_out} 0 {large} 1 {x2:.1f} {y2:.1f} '
                f'L {x3:.1f} {y3:.1f} A {r_in} {r_in} 0 {large} 0 {x4:.1f} {y4:.1f} Z"/>'
            )

    # Sector spokes & perimeter angle labels
    for k, ang_label in enumerate(angles[:n_angles]):
        a_spoke = -math.pi / 2.0 + k * sector_angle
        sx, sy = cx + 184.0 * math.cos(a_spoke), cy + 184.0 * math.sin(a_spoke)
        svg.append(f'<line class="r-spoke" x1="{cx}" y1="{cy}" x2="{sx:.1f}" y2="{sy:.1f}"/>')
        a_mid = a_spoke + sector_angle / 2.0
        lx = cx + 200.0 * math.cos(a_mid)
        ly = cy + 200.0 * math.sin(a_mid)
        anchor = "middle"
        if math.cos(a_mid) > 0.35:
            anchor = "start"
        elif math.cos(a_mid) < -0.35:
            anchor = "end"
        is_quiet = quiet_angles and k in quiet_angles
        lbl_cls = "r-angle-lbl quiet" if is_quiet else "r-angle-lbl"
        txt = f"{ang_label[:8]} (安静)" if is_quiet else ang_label[:10]
        svg.append(f'<text class="{lbl_cls}" x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" dominant-baseline="central">{_esc(txt)}</text>')

    # Center badge (radius 26 < inner ring 70, never overflows!)
    svg.append(
        f'<circle class="r-core" cx="{cx}" cy="{cy}" r="26"/>'
        f'<text class="r-core-txt" x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="central">★ 选题</text>'
    )

    # Ring micro-labels centered on 12-o'clock axis with pill backdrop
    for layer_key, label_txt in (("direct", "直接"), ("method_twin", "方法"), ("problem_twin", "问题"), ("neighbor", "邻居")):
        r_mid = (bands[layer_key][0] + bands[layer_key][1]) / 2.0
        y_tag = cy - r_mid
        svg.append(
            f'<rect class="r-ring-bg" x="{cx - 16:.1f}" y="{y_tag - 8:.1f}" width="32" height="16" rx="8"/>'
            f'<text class="r-ring-tag" x="{cx:.1f}" y="{y_tag:.1f}" text-anchor="middle" dominant-baseline="central">{label_txt}</text>'
        )

    # Capsule pill dots
    for pd in placed_dots:
        it = pd["item"]
        layer = it["scoop_layer"]
        short_id = it["id"][1:] if re.fullmatch(r"E\d+", it["id"]) else it["id"]
        w = max(21.0, 8.0 + 6.8 * len(short_id))
        tip = f'{it["id"]} · {it["authors_year"]} · {dict(SCOOP_LAYERS).get(layer, layer)} · {it["title"][:60]}'
        svg.append(
            f'<a href="#{it["id"]}"><g class="rdot lvl-{layer}" tabindex="0" data-tip="{_esc(tip)}">'
            f'<title>{_esc(tip)}</title>'
            f'<rect x="{pd["x"] - w / 2.0:.1f}" y="{pd["y"] - 10.5:.1f}" width="{w:.1f}" height="21" rx="10.5"/>'
            f'<text x="{pd["x"]:.1f}" y="{pd["y"]:.1f}" text-anchor="middle" dominant-baseline="central">{_esc(short_id)}</text>'
            f"</g></a>"
        )

    svg.append("</svg>")
    return "\n".join(svg)


# ---------------------------------------------------------------------------
# Section Renderers (HTML Components)
# ---------------------------------------------------------------------------

def _render_evidence_card(ev: dict[str, Any], valid_eids: set[str] | None = None, show_response: bool = False) -> str:
    eids_set = valid_eids or set()
    cls = "card card-primary evidence-card" if ev.get("primary") else "card evidence-card"
    kind_attr = ev.get("scoop_layer") or ev.get("category") or ev.get("kind") or "direct"
    title_html = f'<a class="doi-link" href="{_esc(ev["url"])}" target="_blank" rel="noopener" data-doi="{_esc(ev["doi"])}">{_esc(ev["title"])}</a>' if ev.get("url") else _esc(ev["title"])

    meta_parts = [b for b in (ev.get("venue"), ev.get("source")) if b]
    if ev.get("citations") is not None:
        meta_parts.append(f'被引 {ev["citations"]}')
    if ev.get("doi"):
        meta_parts.append(f'DOI: {ev["doi"]}')
    preprint_pill = ' <span class="pill pill-preprint">预印本</span>' if ev.get("is_preprint") else ""
    sub_html = f'<div class="card-sub">{_esc(" · ".join(meta_parts))}{preprint_pill}</div>' if (meta_parts or preprint_pill) else ""

    lv = ev.get("level", 2)
    meter_segs = "".join(f'<i class="{"on" if i <= lv else ""}"></i>' for i in (1, 2, 3))

    # Default-visible deep breakdown for students
    pb_rows = []
    if ev.get("study_design"):
        pb_rows.append(f'<div class="pb-row"><span class="pb-label">研究设计与对象</span><div class="pb-val">{_inline_md_to_html(ev["study_design"], eids_set)}</div></div>')
    if ev.get("key_findings"):
        lis = "".join(f'<li>{_inline_md_to_html(kf, eids_set)}</li>' for kf in ev["key_findings"])
        pb_rows.append(f'<div class="pb-row"><span class="pb-label">核心发现与证据</span><div class="pb-val"><ul class="pb-list">{lis}</ul></div></div>')
    elif ev.get("abstract_zh"):
        pb_rows.append(f'<div class="pb-row"><span class="pb-label">内容要点</span><div class="pb-val">{_inline_md_to_html(ev["abstract_zh"], eids_set)}</div></div>')
    if ev.get("implication"):
        pb_rows.append(f'<div class="pb-row"><span class="pb-label">对本主题启示与边界</span><div class="pb-val">{_inline_md_to_html(ev["implication"], eids_set)}</div></div>')
    breakdown_html = f'<div class="paper-breakdown">{"".join(pb_rows)}</div>' if pb_rows else ""

    resp_html = f'<div class="response-box"><strong>审稿回应与实验预案：</strong>{_inline_md_to_html(ev["response"], eids_set)}</div>' if (show_response or ev.get("response")) and ev.get("response") else ""

    abs_parts = []
    if ev.get("key_findings") and ev.get("abstract_zh"):
        abs_parts.append(f'<div class="abs-zh"><strong>中文背景补充：</strong>{_esc(ev["abstract_zh"])}</div>')
    if ev.get("abstract_en"):
        abs_parts.append(f'<div class="abs-en"><strong>Original Abstract：</strong>{_esc(ev["abstract_en"])}</div>')
    elif ev.get("tldr_en"):
        abs_parts.append(f'<div class="abs-en"><strong>[AI TLDR]：</strong>{_esc(ev["tldr_en"])}</div>')

    details_html = ""
    if abs_parts:
        details_html = (
            '<details class="abstract">'
            '<summary>展开英文原文摘要（Original Abstract）</summary>'
            f'<div class="abstract-text">{"".join(abs_parts)}</div>'
            '</details>'
        )

    claim_pills = "".join(f'<span class="pill">{_esc(cid)}</span>' for cid in ev.get("claim_ids") or [])
    cat_label = ev.get("category") or ev.get("scoop_layer") or ev.get("kind")
    cat_zh = {
        "direct": "直接支撑", "partial": "部分支撑", "indirect": "间接相关",
        "contradiction": "直接矛盾", "boundary": "边界条件", "alternative": "替代解释",
        "method": "方法批评", "replication": "复制失败",
        "method_twin": "方法孪生", "problem_twin": "问题孪生", "neighbor": "邻居",
    }.get(cat_label, cat_label)

    bib_id = f'bib-{ev["id"]}'
    return (
        f'<article id="{_esc(ev["id"])}" class="{cls}" data-kind="{_esc(kind_attr)}">\n'
        f'  <div class="card-top">\n'
        f'    <div class="card-title"><span class="eid-badge">{_esc(ev["id"])}</span> {_esc(ev["authors_year"])} · {title_html}</div>\n'
        f'    <button type="button" class="tool-button copy-one" data-copy="{bib_id}">复制 BibTeX</button>\n'
        f'  </div>\n'
        f'  {sub_html}\n'
        f'  <div class="meter-row">\n'
        f'    <span class="meter-label">等级</span>\n'
        f'    <span class="meter" data-level="{lv}">{meter_segs}</span>\n'
        f'    <span class="meter-text">{_esc(ev["level_label"])}</span>\n'
        f'  </div>\n'
        f'  <div class="insight">{_inline_md_to_html(ev["relation"], eids_set)}</div>\n'
        f'  {breakdown_html}\n'
        f'  {resp_html}\n'
        f'  <div class="pill-row">\n'
        f'    <span class="pill pill-accent">{_esc(cat_zh)}</span>\n'
        f'    {claim_pills}\n'
        f'    <span class="query">{_esc(ev["query_id"])}</span>\n'
        f'  </div>\n'
        f'  {details_html}\n'
        f'  <textarea hidden readonly id="{bib_id}">{_esc(ev["bib"])}</textarea>\n'
        f'</article>'
    )


def _render_cards_with_filter(
    cards: list[dict[str, Any]],
    scope_id: str,
    filter_options: list[tuple[str, str]],
    valid_eids: set[str] | None = None,
    show_response: bool = False,
) -> str:
    if not cards:
        return '<div class="empty">该组未检索到符合条件的文献。</div>'
    btns = ['<button type="button" class="filter-btn" data-filter="all" aria-pressed="true">全部 ({n})</button>'.format(n=len(cards))]
    for val, lbl in filter_options:
        cnt = sum(1 for c in cards if (c.get("scoop_layer") or c.get("category") or c.get("kind")) == val)
        btns.append(f'<button type="button" class="filter-btn" data-filter="{_esc(val)}" aria-pressed="false">{_esc(lbl)} ({cnt})</button>')

    cards_html = "\n".join(_render_evidence_card(c, valid_eids=valid_eids, show_response=show_response) for c in cards)
    return (
        f'<div class="toolbar">\n'
        f'  <div class="filter-bar" data-filter-group="{scope_id}">{"".join(btns)}</div>\n'
        f'  <div class="toolbar-actions">\n'
        f'    <input type="search" class="search-input" data-search="{scope_id}" placeholder="筛选标题 / 作者 / 编号…" aria-label="筛选文献">\n'
        f'    <button type="button" class="tool-button" data-expand="{scope_id}">展开全部原文摘要</button>\n'
        f'  </div>\n'
        f'</div>\n'
        f'<div id="{scope_id}" class="cards-list">\n{cards_html}\n</div>'
    )


def _render_synthesis_section(spec: dict[str, Any], valid_eids: set[str]) -> str:
    syn = spec.get("synthesis") or {}
    overview = syn.get("overview") or []
    themes = syn.get("themes") or []
    if not overview and not themes:
        return ""
    ov_html = "".join(f'<p>{_inline_md_to_html(p, valid_eids)}</p>' for p in overview)
    theme_cards = []
    for i, th in enumerate(themes, start=1):
        tag_html = f'<span class="pill pill-accent">{_esc(th["tag"])}</span>' if th.get("tag") else ""
        t_lis = "".join(f'<li>{_inline_md_to_html(t, valid_eids)}</li>' for t in (th.get("takeaways") or []))
        take_html = f'<ul class="theme-takeaways">{t_lis}</ul>' if t_lis else ""
        eids_html = " ".join(f'<a class="eref" href="#{_esc(eid)}">{_esc(eid)}</a>' for eid in (th.get("eids") or []) if eid in valid_eids)
        theme_cards.append(
            f'<article class="theme-card">'
            f'<div class="theme-head"><span class="eid-badge">T{i}</span><h3>{_esc(th.get("title"))}</h3>{tag_html}</div>'
            f'<p class="theme-analysis">{_inline_md_to_html(th.get("analysis") or "", valid_eids)}</p>'
            f'{take_html}'
            f'<div class="pill-row">{eids_html}</div>'
            f'</article>'
        )
    themes_grid = f'<div class="themes-grid">{"".join(theme_cards)}</div>' if theme_cards else ""
    ov_box = f'<div class="synthesis-overview">{ov_html}</div>' if ov_html else ""
    return (
        f'<section class="section"><h2 class="section-title">{_esc(syn.get("title") or "深度综述与专题脉络分析")}</h2>'
        f'<div class="panel">{ov_box}{themes_grid}</div></section>'
    )


def _strip_step_prefix(step: str) -> str:
    """Strip leading 'Step N:' / '步骤 N:' / '1.' prefixes inside ordered lists."""
    return re.sub(r"^(?:(?:Step|步骤)\s*\d+\s*[:：.)、]?\s*|\d+[.)、]\s*)", "", step.strip(), flags=re.IGNORECASE)


def _render_actions_section(spec: dict[str, Any], valid_eids: set[str]) -> str:
    actions = spec.get("actions") or []
    if not actions:
        return ""
    has_rich = any(a.get("detail") or a.get("steps") for a in actions)
    if not has_rich:
        rows = "".join(
            f'<tr><td><strong>{_esc(a.get("scene"))}</strong></td>'
            f'<td>{_inline_md_to_html(a.get("action") or "", valid_eids)}</td>'
            f'<td class="muted">{_inline_md_to_html(a.get("basis") or "", valid_eids)}</td></tr>'
            for a in actions
        )
        return (
            '<section class="section"><h2 class="section-title">研究动作建议</h2>'
            f'<div class="panel table-wrap"><table class="data-table"><thead><tr><th>场景</th><th>建议动作</th><th>依据</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></section>'
        )
    cards = []
    for i, a in enumerate(actions, start=1):
        prio = f'<span class="pill priority-pill">{_esc(a["priority"])}</span>' if a.get("priority") else ""
        scene = f'<span class="pill pill-accent">{_esc(a["scene"])}</span>' if a.get("scene") else ""
        detail_html = f'<p class="playbook-detail">{_inline_md_to_html(a["detail"], valid_eids)}</p>' if a.get("detail") else ""
        steps_html = ""
        if a.get("steps"):
            lis = "".join(f'<li>{_inline_md_to_html(_strip_step_prefix(s), valid_eids)}</li>' for s in a["steps"])
            steps_html = f'<ol class="steps-list">{lis}</ol>'
        basis_html = f'<div class="playbook-basis"><strong>文献依据：</strong>{_inline_md_to_html(a["basis"], valid_eids)}</div>' if a.get("basis") else ""
        cards.append(
            f'<article class="playbook-card">'
            f'<div class="pb-step-head"><span class="eid-badge">A{i}</span>{prio}{scene}</div>'
            f'<h3 class="playbook-title">{_inline_md_to_html(a.get("action") or "", valid_eids)}</h3>'
            f'{detail_html}{steps_html}{basis_html}'
            f'</article>'
        )
    return f'<section class="section"><h2 class="section-title">可执行研究行动方案</h2><div class="playbook-grid">{"".join(cards)}</div></section>'


def _render_directions_section(spec: dict[str, Any], valid_eids: set[str]) -> str:
    dirs = spec.get("research_directions") or []
    if not dirs:
        return ""
    cards = []
    for i, d_item in enumerate(dirs, start=1):
        t_pill = f'<span class="pill pill-accent">{_esc(d_item["type"])}</span>' if d_item.get("type") else ""
        eids_html = " ".join(f'<a class="eref" href="#{_esc(eid)}">{_esc(eid)}</a>' for eid in (d_item.get("eids") or []) if eid in valid_eids)
        pitfall_html = f'<div class="dir-row"><strong>潜在难点与避坑：</strong>{_inline_md_to_html(d_item["pitfall"], valid_eids)}</div>' if d_item.get("pitfall") else ""
        cards.append(
            f'<article class="direction-card">'
            f'<div class="pb-step-head"><span class="eid-badge">D{i}</span>{t_pill}</div>'
            f'<h3 class="direction-title">{_esc(d_item.get("title"))}</h3>'
            f'<div class="dir-row"><strong>立题依据与缺口：</strong>{_inline_md_to_html(d_item.get("rationale") or "", valid_eids)}</div>'
            f'<div class="dir-row"><strong>建议切入与验证：</strong>{_inline_md_to_html(d_item.get("approach") or "", valid_eids)}</div>'
            f'{pitfall_html}'
            f'<div class="pill-row">{eids_html}</div>'
            f'</article>'
        )
    return f'<section class="section"><h2 class="section-title">潜在研究方向与开放课题</h2><div class="directions-grid">{"".join(cards)}</div></section>'


def _render_timeline(trace_data: dict[str, Any], ev_map: dict[str, dict[str, Any]], is_onboard: bool = False) -> str:
    nodes = list(trace_data.get("nodes") or [])
    if not nodes:
        return '<div class="empty">未检索到可锚定的演化传承节点。</div>'
    rows: list[str] = ['<div class="trace-timeline">']
    for idx, nd in enumerate(nodes):
        if nd.get("is_gap"):
            rows.append(
                f'<div class="tl-item tl-gap">'
                f'<div class="tl-year">{_esc(nd.get("year") or "缺口")}</div>'
                f'<div class="tl-dot"></div>'
                f'<div class="tl-card"><strong>检索缺口：</strong>{_esc(nd.get("note") or nd.get("changed"))}</div>'
                f'</div>'
            )
            continue
        eid = _clean(nd.get("eid"))
        ev = ev_map.get(eid, {})
        year = _clean(nd.get("year")) or ev.get("year") or "未知"
        is_frontier = bool(nd.get("frontier")) or (idx == len(nodes) - 1)
        is_hub = is_onboard and bool(nd.get("is_hub"))
        cls = "tl-item frontier" if is_frontier else "tl-item"
        badge_html = ""
        if is_frontier:
            badge_html += '<span class="pill pill-accent">当前前沿</span> '
        if is_hub:
            badge_html += '<span class="pill pill-hub">★ 枢纽节点</span> '
        if nd.get("candidate"):
            badge_html += '<span class="pill">候选前驱</span> '
        title_str = ev.get("title") or _clean(nd.get("title"))
        au_str = ev.get("authors_year") or _clean(nd.get("authors_year"))
        link_el = f'<a class="eref" href="#{_esc(eid)}">{_esc(eid)}</a>' if eid in ev_map else ""
        rows.append(
            f'<div class="{cls}">'
            f'<div class="tl-year">{_esc(year)}</div>'
            f'<div class="tl-dot"></div>'
            f'<div class="tl-card">'
            f'<div class="turning-point">{badge_html}{_esc(nd.get("turning") or "演进节点")}</div>'
            f'<div class="tl-title">{link_el} <strong>{_esc(au_str)}</strong> · {_esc(title_str)}</div>'
            f'<div class="tl-changed">{_esc(nd.get("changed"))}</div>'
            f'</div>'
            f'</div>'
        )
        edge_lbl = _clean(nd.get("edge"))
        if edge_lbl and idx < len(nodes) - 1:
            edge_cls = "tl-edge candidate" if nd.get("candidate") else "tl-edge"
            rows.append(f'<div class="{edge_cls}"><span class="rel">↓ {_esc(edge_lbl)}</span></div>')
    rows.append("</div>")

    # Summary cards
    cards_meta = [
        ("贯穿问题", trace_data.get("core_question")),
        ("开放边缘", trace_data.get("open_edge")),
        ("检索缺口", trace_data.get("gap_summary") or "无已知缺口"),
    ]
    sum_html = "".join(
        f'<div class="summary-card"><div class="eyebrow">{_esc(k)}</div><p>{_esc(v or "未见明确记录")}</p></div>'
        for k, v in cards_meta
    )
    return "\n".join(rows) + f'\n<div class="grid-3 summary-cards">{sum_html}</div>'


def _render_signature_and_body(spec: dict[str, Any], synthesis_html: str = "") -> str:
    skill = spec["skill"]
    evidence = spec["evidence"]
    ev_map = {e["id"]: e for e in evidence}
    valid_eids = set(ev_map.keys())

    if skill == "bear-support":
        rungs = []
        for kind_val, kind_lbl in (("direct", "直接支撑"), ("partial", "部分支撑"), ("indirect", "间接相关")):
            matched = [e for e in evidence if e["kind"] == kind_val]
            chips = " ".join(f'<a class="eref" href="#{e["id"]}">{e["id"]}</a>' for e in matched) or '<span class="muted">此层级未检出文献</span>'
            rungs.append(f'<div class="ladder-row"><div class="ladder-label">{kind_lbl} ({len(matched)})</div><div class="ladder-items">{chips}</div></div>')
        unsup = spec.get("unsupported_claims") or []
        unsup_html = ""
        if unsup:
            items = "".join(f'<li><strong>{_esc(u.get("claim_id") or "")}</strong> {_esc(u.get("text"))} — {_esc(u.get("advice"))}</li>' for u in unsup)
            unsup_html = f'<div class="callout-warn"><strong>未获直接支持的主张：</strong><ul>{items}</ul></div>'
        sec = (
            f'<section class="section"><h2 class="section-title">证据阶梯</h2>'
            f'<div class="panel"><div class="evidence-ladder">{"".join(rungs)}</div>{unsup_html}</div></section>'
        )
        cards_sec = (
            f'<section class="section"><h2 class="section-title">支持文献深度精读</h2>'
            + _render_cards_with_filter(evidence, "cards-support", [("direct", "直接支撑"), ("partial", "部分支撑"), ("indirect", "间接相关")], valid_eids=valid_eids)
            + "</section>"
        )
        return sec + synthesis_html + cards_sec

    if skill == "bear-counter":
        matrix_rows = []
        for cat_key, cat_lbl in COUNTER_AXES:
            row_evs = [e for e in evidence if e["category"] == cat_key]
            cells = []
            for lv in (3, 2, 1):
                matched = [e for e in row_evs if e["level"] == lv]
                chips = " ".join(f'<a class="eref" href="#{e["id"]}">{e["id"]}</a>' for e in matched) or '<span class="muted">—</span>'
                cells.append(f"<td>{chips}</td>")
            status_txt = f"{len(row_evs)} 篇" if row_evs else '<span class="muted">未检索到反对文献</span>'
            matrix_rows.append(f"<tr><th>{cat_lbl}</th>{''.join(cells)}<td>{status_txt}</td></tr>")
        sec = (
            f'<section class="section"><h2 class="section-title">五维挑战威胁矩阵</h2>'
            f'<div class="panel table-wrap"><table class="data-table"><thead><tr><th>挑战方向</th><th>高威胁</th><th>中威胁</th><th>低威胁</th><th>检索状态</th></tr></thead>'
            f'<tbody>{"".join(matrix_rows)}</tbody></table></div></section>'
        )
        cards_sec = (
            f'<section class="section"><h2 class="section-title">反对文献深度精读</h2>'
            + _render_cards_with_filter(evidence, "cards-counter", COUNTER_AXES, valid_eids=valid_eids, show_response=True)
            + "</section>"
        )
        return sec + synthesis_html + cards_sec

    if skill == "bear-scoop":
        scoop = spec.get("scoop") or {}
        radar_svg = render_svg_radar(scoop, evidence)
        layer_rows = []
        for lkey, llbl in SCOOP_LAYERS:
            matched = [e for e in evidence if e["scoop_layer"] == lkey]
            chips = " ".join(f'<a class="eref" href="#{e["id"]}">{e["id"]}</a>' for e in matched) or '<span class="muted">此层未检索到</span>'
            layer_rows.append(f'<div class="scoop-layer-row"><span class="layer-name">{llbl} ({len(matched)})</span><div>{chips}</div></div>')
        crowd = _esc(scoop.get("crowded_zone") or "未见明显拥挤区")
        quiet = _esc(scoop.get("quiet_zone") or "未见明确安静区")
        sec = (
            f'<section class="section"><h2 class="section-title">撞车极坐标雷达与空间分布</h2>'
            f'<div class="panel radar-grid"><div class="radar-box">{radar_svg}</div>'
            f'<div class="radar-side">{"".join(layer_rows)}'
            f'<div class="zone-box"><div><strong>拥挤区：</strong>{crowd}</div><div><strong>安静区：</strong>{quiet}</div></div>'
            f'</div></div></section>'
        )
        cards_sec = (
            f'<section class="section"><h2 class="section-title">分层撞车候选深度精读</h2>'
            + _render_cards_with_filter(evidence, "cards-scoop", SCOOP_LAYERS, valid_eids=valid_eids)
            + "</section>"
        )
        return sec + synthesis_html + cards_sec

    if skill == "bear-map":
        map_data = spec.get("map") or {}
        svg = render_svg_constellation(map_data, evidence, is_onboard=False)
        nb_cards = []
        for i, nb in enumerate(map_data.get("neighbors") or [], start=1):
            eids = " ".join(f'<a class="eref" href="#{_esc(eid)}">{_esc(eid)}</a>' for eid in (nb.get("eids") or []) if eid in valid_eids)
            nb_cards.append(
                f'<article id="N{i}" class="card">'
                f'<div class="card-title"><span class="eid-badge">{i}</span> {_esc(nb.get("label"))} <span class="pill pill-accent">{_esc(nb.get("relation"))}</span></div>'
                f'<p><strong>是什么：</strong>{_inline_md_to_html(nb.get("what") or "", valid_eids)}</p>'
                f'<p><strong>与中心连接：</strong>{_inline_md_to_html(nb.get("link") or "", valid_eids)}</p>'
                f'<div class="pill-row">{eids}</div></article>'
            )
        sec = (
            f'<section class="section"><h2 class="section-title">概念知识星图</h2>'
            f'<div class="panel svg-wrap">{svg}</div>'
            f'<div class="grid-2" style="margin-top:14px">{"".join(nb_cards)}</div></section>'
        )
        cards_sec = (
            f'<section class="section"><h2 class="section-title">邻域支撑文献深度精读</h2>'
            + _render_cards_with_filter(evidence, "cards-map", [("direct", "核心定义"), ("partial", "邻居支撑")], valid_eids=valid_eids)
            + "</section>"
        )
        return sec + synthesis_html + cards_sec

    if skill == "bear-trace":
        trace_data = spec.get("trace") or {}
        tl_html = _render_timeline(trace_data, ev_map, is_onboard=False)
        sec = f'<section class="section"><h2 class="section-title">研究演进传承时间轴</h2><div class="panel">{tl_html}</div></section>'
        cards_sec = (
            f'<section class="section"><h2 class="section-title">节点文献深度精读</h2>'
            + _render_cards_with_filter(evidence, "cards-trace", [("direct", "里程碑/前沿"), ("partial", "候选前驱")], valid_eids=valid_eids)
            + "</section>"
        )
        return sec + synthesis_html + cards_sec

    if skill == "bear-review":
        sup_evs = [e for e in evidence if e.get("phase") == "support" or e.get("kind") in ("direct", "partial", "indirect") and not e.get("category")]
        ctr_evs = [e for e in evidence if e.get("phase") == "counter" or e.get("category") in dict(COUNTER_AXES)]
        s_cnt = [sum(1 for e in sup_evs if e["kind"] == k) for k in ("direct", "partial", "indirect")]
        c_cnt = [sum(1 for e in ctr_evs if e["level"] == lv) for lv in (3, 2, 1)]
        tot = max(1, sum(s_cnt) + sum(c_cnt))
        tension_html = (
            f'<div class="tension-wrap">'
            f'<div class="tension-labels"><span>支持侧 {sum(s_cnt)} 篇（直接 {s_cnt[0]}）</span><span>反对侧 {sum(c_cnt)} 篇（高威胁 {c_cnt[0]}）</span></div>'
            f'<div class="tension" role="img" aria-label="支持 {sum(s_cnt)} 篇对反对 {sum(c_cnt)} 篇">'
            f'<div class="t-side t-support">'
            f'<i class="s3" style="width:{s_cnt[0]*100/tot:.1f}%"></i>'
            f'<i class="s2" style="width:{s_cnt[1]*100/tot:.1f}%"></i>'
            f'<i class="s1" style="width:{s_cnt[2]*100/tot:.1f}%"></i>'
            f'</div><div class="t-axis"></div><div class="t-side t-threat">'
            f'<i class="h3" style="width:{c_cnt[0]*100/tot:.1f}%"></i>'
            f'<i class="h2" style="width:{c_cnt[1]*100/tot:.1f}%"></i>'
            f'<i class="h1" style="width:{c_cnt[2]*100/tot:.1f}%"></i>'
            f'</div></div><div class="muted" style="font-size:13px;margin-top:6px">注：条长编码本次检索收录篇数，不代表统计效应量或正确概率。</div></div>'
        )
        cross = spec.get("cross_analysis") or {}
        sup_only = "".join(f'<li>{_inline_md_to_html(x, valid_eids)}</li>' for x in (cross.get("support_only") or ["未见仅支持无反对角度"]))
        ctr_only = "".join(f'<li>{_inline_md_to_html(x, valid_eids)}</li>' for x in (cross.get("counter_only") or ["未见仅有反对无支持角度"]))
        cross_html = (
            f'<section class="section"><h2 class="section-title">正反证据张力与交叉分析</h2>'
            f'<div class="panel">{tension_html}<div class="grid-2" style="margin-top:16px">'
            f'<div class="cross-box cross-sup"><h3>有支持 · 未见反对</h3><p class="muted">未见反对不等于无争议</p><ul>{sup_only}</ul></div>'
            f'<div class="cross-box cross-ctr"><h3>有反对 · 缺乏支持（最脆弱处）</h3><ul>{ctr_only}</ul></div>'
            f'</div></div></section>'
        )
        tabs_html = (
            f'<section class="section" data-tabs>'
            f'<h2 class="section-title">双侧文献深度精读</h2>'
            f'<div class="tab-controls" role="tablist">'
            f'<button type="button" role="tab" aria-selected="true" aria-controls="tab-rev-sup">支持侧 ({len(sup_evs)})</button>'
            f'<button type="button" role="tab" aria-selected="false" aria-controls="tab-rev-ctr">反对侧 ({len(ctr_evs)})</button>'
            f'</div>'
            f'<div id="tab-rev-sup" class="tab-panel" role="tabpanel" data-phase="support"><h3 class="panel-heading">支持侧证据</h3>'
            + _render_cards_with_filter(sup_evs, "cards-rev-sup", [("direct", "直接支撑"), ("partial", "部分支撑"), ("indirect", "间接相关")], valid_eids=valid_eids)
            + f'</div><div id="tab-rev-ctr" class="tab-panel" role="tabpanel" data-phase="counter"><h3 class="panel-heading">反对侧证据</h3>'
            + _render_cards_with_filter(ctr_evs, "cards-rev-ctr", COUNTER_AXES, valid_eids=valid_eids, show_response=True)
            + '</div></section>'
        )
        return cross_html + synthesis_html + tabs_html

    if skill == "bear-onboard":
        hubs = spec.get("hubs") or []
        hub_cards = "".join(
            f'<article class="card card-primary"><div class="card-title"><span class="pill pill-hub">★ 枢纽</span> {_esc(h.get("name"))}</div>'
            f'<p><strong>是什么：</strong>{_inline_md_to_html(h.get("what") or "", valid_eids)}</p>'
            f'<p><strong>为什么是枢纽：</strong>{_inline_md_to_html(h.get("why_hub") or "", valid_eids)}</p>'
            f'<div class="pill-row">{" ".join(f"<a class=eref href=#{_esc(eid)}>{_esc(eid)}</a>" for eid in (h.get("eids") or []) if eid in valid_eids)}</div></article>'
            for h in hubs
        ) or '<div class="empty">本次检索未发现同时贯穿版图与脉络的明确枢纽节点，请分别从下两页签核心节点入门。</div>'
        hub_sec = f'<section class="section"><h2 class="section-title">核心枢纽节点</h2><div class="grid-2">{hub_cards}</div></section>'

        map_data = spec.get("map") or {}
        trace_data = spec.get("trace") or {}
        map_svg = render_svg_constellation(map_data, evidence, is_onboard=True)
        tl_html = _render_timeline(trace_data, ev_map, is_onboard=True)
        map_evs = [e for e in evidence if e.get("phase") != "trace"]
        trace_evs = [e for e in evidence if e.get("phase") == "trace"] or evidence

        tabs_html = (
            f'<section class="section" data-tabs>'
            f'<h2 class="section-title">双维图谱与精读文献</h2>'
            f'<div class="tab-controls" role="tablist">'
            f'<button type="button" role="tab" aria-selected="true" aria-controls="tab-ob-map">概念版图</button>'
            f'<button type="button" role="tab" aria-controls="tab-ob-trace">演化脉络</button>'
            f'</div>'
            f'<div id="tab-ob-map" class="tab-panel" role="tabpanel"><h3 class="panel-heading">概念版图</h3>'
            f'<div class="panel svg-wrap">{map_svg}</div>'
            + _render_cards_with_filter(map_evs, "cards-ob-map", [("direct", "核心"), ("partial", "邻居")], valid_eids=valid_eids)
            + f'</div><div id="tab-ob-trace" class="tab-panel" role="tabpanel"><h3 class="panel-heading">演化脉络</h3>'
            f'<div class="panel">{tl_html}</div>'
            + _render_cards_with_filter(trace_evs, "cards-ob-trace", [("direct", "里程碑"), ("partial", "前驱")], valid_eids=valid_eids)
            + '</div></section>'
        )
        return hub_sec + synthesis_html + tabs_html

    if skill == "bear-propose":
        scoop = spec.get("scoop") or {}
        quiet_angles = [int(x) for x in (scoop.get("quiet_angle_indices") or [])]
        scoop_evs = [e for e in evidence if e.get("phase") == "scoop" or e.get("scoop_layer")]
        sup_evs = [e for e in evidence if e.get("phase") == "support"]
        ctr_evs = [e for e in evidence if e.get("phase") == "counter"]
        radar_svg = render_svg_radar(scoop, scoop_evs, quiet_angles=quiet_angles)

        stepper = (
            f'<section class="section"><h2 class="section-title">立项评估三阶段联动路径</h2>'
            f'<div class="panel stepper-3">'
            f'<div class="step-box" data-phase="scoop"><div class="eyebrow">Step 1 · 撞车扫描</div><strong>{len(scoop_evs)} 篇候选</strong><p>{_esc(scoop.get("crowded_zone") or "多角度扫描")}</p></div>'
            f'<div class="step-box" data-phase="support"><div class="eyebrow">Step 2 · 聚焦安静区支撑</div><strong>{len(sup_evs)} 篇支撑</strong><p>{_esc(scoop.get("quiet_zone") or "安静区文献基础")}</p></div>'
            f'<div class="step-box" data-phase="counter"><div class="eyebrow">Step 3 · 安静区潜在挑战</div><strong>{len(ctr_evs)} 篇挑战</strong><p>聚焦直接矛盾、边界与方法批评</p></div>'
            f'</div></section>'
        )
        tabs_html = (
            f'<section class="section" data-tabs>'
            f'<h2 class="section-title">三阶文献证据深度精读</h2>'
            f'<div class="tab-controls" role="tablist">'
            f'<button type="button" role="tab" aria-selected="true" aria-controls="tab-pr-scoop">撞车检测 ({len(scoop_evs)})</button>'
            f'<button type="button" role="tab" aria-selected="false" aria-controls="tab-pr-sup">安静区支撑 ({len(sup_evs)})</button>'
            f'<button type="button" role="tab" aria-selected="false" aria-controls="tab-pr-ctr">潜在挑战 ({len(ctr_evs)})</button>'
            f'</div>'
            f'<div id="tab-pr-scoop" class="tab-panel" role="tabpanel" data-phase="scoop"><h3 class="panel-heading">第一阶段：撞车检测</h3>'
            f'<div class="panel svg-wrap">{radar_svg}</div>'
            + _render_cards_with_filter(scoop_evs, "cards-pr-scoop", SCOOP_LAYERS, valid_eids=valid_eids)
            + f'</div><div id="tab-pr-sup" class="tab-panel" role="tabpanel" data-phase="support"><h3 class="panel-heading">第二阶段：安静区支撑</h3>'
            + _render_cards_with_filter(sup_evs, "cards-pr-sup", [("direct", "直接支撑"), ("partial", "部分支撑"), ("indirect", "间接相关")], valid_eids=valid_eids)
            + f'</div><div id="tab-pr-ctr" class="tab-panel" role="tabpanel" data-phase="counter"><h3 class="panel-heading">第三阶段：潜在挑战</h3>'
            + _render_cards_with_filter(ctr_evs, "cards-pr-ctr", COUNTER_AXES, valid_eids=valid_eids, show_response=True)
            + '</div></section>'
        )
        return stepper + synthesis_html + tabs_html

    return synthesis_html


# ---------------------------------------------------------------------------
# Full HTML Document Builder (Offline, Print-Complete, Dual-Mode)
# ---------------------------------------------------------------------------

BASE_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
:root {
  --font-sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  --font-mono: ui-monospace, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
  --bg: #f8fafc; --paper: #ffffff; --surface: #f1f5f9;
  --border: #cbd5e1; --text: #0f172a; --muted: #475569;
  --support: #16a34a; --support-ink: #15803d;
  --threat: #dc2626; --threat-ink: #b91c1c; --danger: #dc2626;
  --radius: 10px; --shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}
html[data-theme="dark"] {
  --bg: #0f172a; --paper: #1e293b; --surface: #283548;
  --border: #334155; --text: #f8fafc; --muted: #cbd5e1;
  --accent-ink: var(--accent-ink-dark);
  --support-ink: #4ade80; --threat-ink: #f87171;
  --shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
}
@media (prefers-color-scheme: dark) {
  html[data-theme="auto"] {
    --bg: #0f172a; --paper: #1e293b; --surface: #283548;
    --border: #334155; --text: #f8fafc; --muted: #cbd5e1;
    --accent-ink: var(--accent-ink-dark);
    --support-ink: #4ade80; --threat-ink: #f87171;
    --shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
  }
}
[data-phase="support"] { --accent: #16a34a; --accent-ink: #15803d; --accent-ink-dark: #4ade80; }
[data-phase="counter"] { --accent: #dc2626; --accent-ink: #b91c1c; --accent-ink-dark: #f87171; }
[data-phase="scoop"]   { --accent: #2563eb; --accent-ink: #1d4ed8; --accent-ink-dark: #60a5fa; }
[hidden] { display: none !important; }
html { background: var(--bg); }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font: 400 16px/1.7 var(--font-sans); padding: 28px 18px 56px;
  font-variant-numeric: tabular-nums; overflow-x: hidden;
}
.container { max-width: 1040px; margin: 0 auto; min-width: 0; }
.verdict > *, .radar-grid > *, .grid-2 > *, .grid-3 > *, .stepper-3 > * { min-width: 0; }
.report-header {
  background: var(--paper); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 24px 28px; box-shadow: var(--shadow);
}
.header-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.tagline { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.skill-tag {
  display: inline-flex; align-items: center; padding: 3px 12px; border-radius: 999px;
  background: var(--accent-ink); color: #fff; font-size: 13px; font-weight: 700;
}
html[data-theme="dark"] .skill-tag { background: var(--accent); color: #fff; }
.meta { color: var(--muted); font-size: 14px; }
.theme-switch { display: inline-flex; border: 1px solid var(--border); border-radius: 999px; overflow: hidden; background: var(--surface); }
.theme-switch button {
  border: 0; background: transparent; color: var(--muted); padding: 4px 10px;
  font: 600 12px var(--font-sans); cursor: pointer;
}
.theme-switch button[aria-pressed="true"] { background: var(--paper); color: var(--accent-ink); }
h1 { margin: 0; font-size: clamp(24px, 3vw, 34px); line-height: 1.24; font-weight: 700; overflow-wrap: anywhere; }
.boundary { margin: 12px 0 0; color: var(--muted); font-size: 14px; max-width: 78ch; overflow-wrap: anywhere; }
.verdict { margin-top: 20px; display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(240px, 0.85fr); gap: 16px; align-items: stretch; }
.verdict--tri { margin-top: 20px; display: grid; gap: 16px; }
.tri-cards { display: grid; grid-template-columns: 1fr 1.25fr 1fr; gap: 14px; }
.verdict-main, .metric-strip, .panel, .card, .summary-card, .step-box {
  background: var(--paper); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow);
}
.verdict-main { padding: 20px 24px; border-left: 4px solid var(--accent); }
.eyebrow { color: var(--accent-ink); font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; }
.verdict-title { margin-top: 6px; font-size: 20px; line-height: 1.38; font-weight: 700; overflow-wrap: anywhere; }
.verdict-note { margin-top: 8px; color: var(--muted); font-size: 15px; overflow-wrap: anywhere; }
.metric-strip {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
  gap: 1px; background: var(--border); overflow: hidden; padding: 0;
}
.metric { background: var(--paper); padding: 16px; display: flex; flex-direction: column; justify-content: center; }
.metric-value { font-size: 24px; font-weight: 700; color: var(--accent-ink); line-height: 1.15; }
.metric-label { margin-top: 4px; color: var(--muted); font-size: 13px; }
.section { margin-top: 26px; }
.section-title { margin: 0 0 12px; font-size: 18px; font-weight: 700; color: var(--text); border-left: 3px solid var(--accent); padding-left: 10px; }
.panel { padding: 20px 24px; }
.card { padding: 18px 20px; margin-bottom: 12px; }
.card-primary { border: 2px solid var(--accent); background: #f0fdf4; background: color-mix(in srgb, var(--accent) 4%, var(--paper)); }
.card-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.card-title { font-weight: 600; font-size: 17px; line-height: 1.42; overflow-wrap: anywhere; }
.eid-badge {
  display: inline-block; padding: 1px 7px; border-radius: 6px;
  background: var(--surface); border: 1px solid var(--border);
  font: 700 12px var(--font-mono); color: var(--accent-ink); margin-right: 4px;
}
.card-sub { color: var(--muted); font-size: 14px; margin-top: 4px; }
.doi-link { color: var(--accent-ink); text-decoration: none; font-weight: 600; }
.doi-link:hover { text-decoration: underline; }
.meter-row { display: flex; align-items: center; gap: 8px; margin-top: 10px; font-size: 13px; }
.meter-label { color: var(--muted); }
.meter { display: inline-flex; gap: 4px; }
.meter i { display: inline-block; width: 22px; height: 7px; border-radius: 999px; background: var(--surface); border: 1px solid var(--border); }
.meter i.on { background: var(--accent); border-color: var(--accent); }
.meter-text { font-weight: 700; color: var(--accent-ink); }
.insight { margin-top: 10px; padding-left: 12px; border-left: 3px solid var(--accent); font-size: 15px; overflow-wrap: anywhere; }
.response-box { margin-top: 8px; padding: 8px 12px; border-radius: 6px; background: var(--surface); font-size: 14px; }
.pill-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.pill, .query, .eref {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
  font-size: 12px; font-weight: 600; border: 1px solid var(--border); background: var(--surface); color: var(--muted); text-decoration: none; white-space: nowrap;
}
.pill-accent { color: var(--accent-ink); border-color: var(--accent); }
.pill-hub { color: #b45309; border-color: #d97706; background: #fef3c7; }
.pill-preprint { color: #7c3aed; border-color: #c4b5fd; background: #f5f3ff; margin-left: 6px; }
html[data-theme="dark"] .pill-preprint { background: #2e1065; color: #ddd6fe; border-color: #7c3aed; }
.paper-breakdown {
  margin-top: 12px; padding: 12px 14px; border-radius: 8px;
  background: var(--surface); border: 1px solid var(--border); display: grid; gap: 10px;
}
.pb-row { display: grid; grid-template-columns: 126px minmax(0, 1fr); gap: 10px; align-items: start; font-size: 14px; }
.pb-label { font-weight: 700; color: var(--muted); font-size: 13px; padding-top: 1px; }
.pb-val { color: var(--text); overflow-wrap: anywhere; }
.pb-list { margin: 0; padding-left: 18px; display: grid; gap: 4px; }
.synthesis-overview { display: grid; gap: 12px; font-size: 15.5px; line-height: 1.78; margin-bottom: 18px; }
.synthesis-overview p { margin: 0; overflow-wrap: anywhere; }
.themes-grid, .playbook-grid, .directions-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.themes-grid > *:last-child:nth-child(odd),
.playbook-grid > *:last-child:nth-child(odd),
.directions-grid > *:last-child:nth-child(odd) { grid-column: 1 / -1; }
.theme-card, .playbook-card, .direction-card {
  background: var(--paper); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 16px 18px; box-shadow: var(--shadow); display: flex; flex-direction: column; gap: 8px;
}
.theme-card { background: var(--surface); box-shadow: none; }
.theme-head, .pb-step-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.theme-head h3, .playbook-title, .direction-title { margin: 0; font-size: 16px; line-height: 1.4; font-weight: 700; overflow-wrap: anywhere; }
.theme-analysis, .playbook-detail { margin: 0; font-size: 14.5px; line-height: 1.68; color: var(--text); overflow-wrap: anywhere; }
.theme-takeaways, .steps-list { margin: 0; padding-left: 18px; font-size: 14px; color: var(--muted); display: grid; gap: 4px; }
.priority-pill { color: #b45309; border-color: #f59e0b; background: #fffbeb; }
html[data-theme="dark"] .priority-pill { background: #292011; color: #fde68a; }
.playbook-basis, .dir-row { font-size: 14px; line-height: 1.6; color: var(--muted); overflow-wrap: anywhere; }
.dir-row strong, .playbook-basis strong { color: var(--text); }
.eref { font-family: var(--font-mono); color: var(--accent-ink); }
.eref:hover { border-color: var(--accent); background: var(--paper); }
.query { font-family: var(--font-mono); }
details.abstract, details.query-log { margin-top: 12px; border-top: 1px dashed var(--border); padding-top: 10px; font-size: 14px; color: var(--muted); }
details summary { cursor: pointer; color: var(--accent-ink); font-weight: 600; }
.abs-zh { margin-top: 8px; color: var(--text); overflow-wrap: anywhere; }
.abs-en { margin-top: 6px; color: var(--muted); font-size: 13.5px; overflow-wrap: anywhere; }
.toolbar { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
.filter-bar, .tab-controls, .toolbar-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.filter-btn, .tab-controls button, .tool-button {
  border: 1px solid var(--border); border-radius: 999px; padding: 5px 12px;
  background: var(--paper); color: var(--text); font: 600 13px var(--font-sans); cursor: pointer; white-space: nowrap;
}
.filter-btn[aria-pressed="true"], .tab-controls button[aria-selected="true"], .tool-button:hover {
  border-color: var(--accent); color: var(--accent-ink); background: var(--surface);
}
.search-input {
  border: 1px solid var(--border); border-radius: 999px; padding: 5px 12px;
  background: var(--paper); color: var(--text); font: 13px var(--font-sans); min-width: 190px;
}
.evidence-ladder { display: grid; gap: 10px; }
.ladder-row { display: grid; grid-template-columns: 150px 1fr; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
.ladder-label { display: flex; align-items: center; justify-content: center; background: var(--surface); color: var(--accent-ink); font-weight: 700; font-size: 13px; padding: 10px; }
.ladder-items { padding: 10px 14px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.callout-warn { margin-top: 12px; padding: 12px 14px; border-radius: 8px; border: 1px solid #f59e0b; background: #fffbeb; color: #92400e; font-size: 14px; }
html[data-theme="dark"] .callout-warn { background: #292011; color: #fde68a; }
.table-wrap { overflow-x: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.data-table th, .data-table td { border-bottom: 1px solid var(--border); padding: 10px 12px; text-align: left; vertical-align: top; overflow-wrap: anywhere; }
.data-table th { color: var(--muted); font-weight: 700; background: var(--surface); }
.radar-grid { display: grid; grid-template-columns: minmax(300px, 1.1fr) minmax(240px, 0.9fr); gap: 20px; align-items: center; }
.radar-svg, .constellation-svg { width: 100%; height: auto; display: block; }
.rband { stroke: var(--border); stroke-width: 1; }
.rband-direct { fill: rgba(220, 38, 38, 0.14); }
.rband-method { fill: rgba(37, 99, 235, 0.10); }
.rband-problem { fill: rgba(37, 99, 235, 0.05); }
.rband-neighbor { fill: rgba(148, 163, 184, 0.05); }
.r-quiet-wedge { fill: rgba(22, 163, 74, 0.12); stroke: #16a34a; stroke-width: 1; stroke-dasharray: 4 3; }
.r-spoke { stroke: var(--border); stroke-dasharray: 3 4; stroke-width: 1; }
.r-angle-lbl { font: 600 12px var(--font-sans); fill: var(--muted); }
.r-angle-lbl.quiet { fill: #15803d; font-weight: 700; }
.r-ring-bg { fill: var(--paper); fill-opacity: 0.88; }
.r-ring-tag { font: 600 11px var(--font-sans); fill: var(--muted); }
.r-core { fill: var(--accent); }
.r-core-txt { fill: #fff; font: 700 12px var(--font-sans); }
.rdot { cursor: pointer; }
.rdot circle, .rdot rect { fill: var(--accent); stroke: var(--paper); stroke-width: 2; }
.rdot.lvl-direct circle, .rdot.lvl-direct rect { fill: #dc2626; }
.rdot.lvl-method_twin circle, .rdot.lvl-method_twin rect { fill: #2563eb; }
.rdot.lvl-problem_twin circle, .rdot.lvl-problem_twin rect { fill: #0891b2; }
.rdot.lvl-neighbor circle, .rdot.lvl-neighbor rect { fill: #64748b; }
.rdot text { fill: #fff; font: 700 10px var(--font-mono); pointer-events: none; }
.scoop-layer-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px dashed var(--border); }
.layer-name { font-weight: 700; font-size: 14px; white-space: nowrap; }
.zone-box { margin-top: 12px; padding: 12px; border-radius: 8px; background: var(--surface); font-size: 14px; display: grid; gap: 6px; }
.orbit-guide { fill: none; stroke: var(--border); stroke-dasharray: 4 4; }
.cmap-edge { fill: none; stroke: #64748b; stroke-opacity: 0.55; }
.cmap-edge.single { stroke-dasharray: 5 4; }
.cmap-edge-pill rect { fill: var(--paper); stroke: var(--border); stroke-width: 1; }
.cmap-edge-pill text { font: 600 11px var(--font-sans); fill: var(--muted); }
.cmap-center rect { fill: var(--accent); }
.cmap-center text { fill: #fff; font: 700 15px var(--font-sans); }
.cmap-node { cursor: pointer; }
.cmap-node rect { fill: var(--paper); stroke: var(--accent); stroke-width: 1.8; }
.cmap-node.cmap-hub rect { fill: #ecfeff; stroke-width: 2.2; stroke-dasharray: 5 3; }
html[data-theme="dark"] .cmap-node.cmap-hub rect { fill: #164e63; }
.cmap-node-lbl { fill: var(--text); font: 600 13px var(--font-sans); }
.cmap-idx-bg { fill: var(--accent-ink); }
.cmap-idx-txt { fill: #fff; font: 700 10px var(--font-mono); }
.cmap-hub-star-bg { fill: #f59e0b; }
.cmap-hub-star-txt { fill: #fff; font: 700 10px var(--font-sans); }
.trace-timeline { position: relative; display: grid; gap: 10px; }
.trace-timeline::before {
  content: ""; position: absolute; top: 18px; bottom: 18px; left: 91px; width: 2px;
  background: var(--border);
}
.tl-item { display: grid; grid-template-columns: 72px 40px 1fr; align-items: start; }
.tl-year { font: 700 17px/1.2 var(--font-sans); text-align: right; color: var(--accent-ink); padding-top: 12px; }
.tl-dot {
  justify-self: center; margin-top: 16px; width: 14px; height: 14px; border-radius: 50%;
  background: var(--accent); box-shadow: 0 0 0 4px var(--paper); position: relative; z-index: 1;
}
.tl-item.frontier .tl-dot { width: 18px; height: 18px; margin-top: 14px; }
.tl-item.tl-gap .tl-dot { background: var(--paper); border: 2px dashed #d97706; }
.tl-card { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px; }
.tl-item.tl-gap .tl-card { border-style: dashed; color: var(--muted); }
.turning-point { font-size: 12px; font-weight: 700; color: var(--accent-ink); margin-bottom: 4px; }
.tl-title { font-size: 15px; }
.tl-changed { font-size: 14px; color: var(--muted); margin-top: 4px; }
.tl-edge { margin-left: 112px; }
.tl-edge .rel { display: inline-block; padding: 2px 10px; border: 1px solid var(--border); border-radius: 999px; background: var(--paper); font-size: 12px; color: var(--muted); }
.tl-edge.candidate .rel { border-style: dashed; }
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 16px; }
.summary-card, .step-box { padding: 14px 16px; }
.summary-card p, .step-box p { margin: 6px 0 0; font-size: 14px; color: var(--muted); }
.stepper-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.step-box { border-top: 3px solid var(--accent); }
.tension-labels { display: flex; justify-content: space-between; font-size: 13px; font-weight: 700; margin-bottom: 6px; }
.tension { display: grid; grid-template-columns: 1fr 2px 1fr; align-items: center; height: 22px; background: var(--surface); border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }
.t-side { display: flex; height: 100%; }
.t-support { justify-content: flex-end; }
.t-axis { height: 100%; background: var(--text); }
.s3 { background: #16a34a; } .s2 { background: #4ade80; } .s1 { background: #bbf7d0; }
.h3 { background: #dc2626; } .h2 { background: #f87171; } .h1 { background: #fecaca; }
.cross-box { padding: 14px 16px; border-radius: 8px; border: 1px solid var(--border); background: var(--surface); }
.cross-box h3 { margin: 0 0 6px; font-size: 15px; }
.cross-box ul { margin: 6px 0 0; padding-left: 18px; font-size: 14px; }
.cross-sup { border-left: 4px solid #16a34a; }
.cross-ctr { border-left: 4px solid #dc2626; }
.js .tab-panel > .panel-heading { display: none; }
.tooltip {
  position: fixed; z-index: 60; max-width: 340px; padding: 8px 10px; border-radius: 6px;
  background: #0f172a; color: #f8fafc; font-size: 13px; line-height: 1.45; pointer-events: none;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
}
:target { outline: 2px solid var(--accent); outline-offset: 3px; scroll-margin-top: 16px; }
.muted { color: var(--muted); }
.empty { color: var(--muted); background: var(--surface); border: 1px dashed var(--border); border-radius: 8px; padding: 14px 16px; font-size: 14px; }
.footer { margin-top: 32px; padding-top: 14px; border-top: 1px solid var(--border); color: var(--muted); font-size: 13px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
@media (max-width: 820px) {
  .verdict, .tri-cards, .radar-grid, .grid-2, .grid-3, .stepper-3, .ladder-row,
  .themes-grid, .playbook-grid, .directions-grid, .pb-row { grid-template-columns: minmax(0, 1fr); }
  .trace-timeline::before { left: 19px; }
  .tl-item { grid-template-columns: 40px 1fr; }
  .tl-year { grid-column: 2; text-align: left; padding-top: 0; }
  .tl-edge { margin-left: 40px; }
}
@media (max-width: 600px) {
  body { padding: 14px 10px 36px; }
  .report-header, .verdict-main, .panel, .card { padding: 16px; }
  .metric-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media print {
  :root, html[data-theme="dark"], html[data-theme="auto"] {
    --bg: #ffffff; --paper: #ffffff; --surface: #f8fafc; --border: #cbd5e1; --text: #0f172a; --muted: #475569;
  }
  @page { size: A4; margin: 14mm; }
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  body { padding: 0; }
  .tab-panel[hidden], .evidence-card[hidden] { display: block !important; }
  .js .tab-panel > .panel-heading { display: block !important; margin: 18px 0 10px; }
  .tab-controls, .toolbar, .theme-switch, .tool-button, .tooltip { display: none !important; }
  .card, .tl-item { break-inside: avoid; }
  a.doi-link[data-doi]:not([data-doi=""])::after { content: " (DOI:" attr(data-doi) ")"; font: 11px var(--font-mono); color: #475569; }
}
"""

INTERACTIVE_JS = r"""
(() => {
  const d = document;
  d.documentElement.classList.add('js');

  // Theme selector (light default for crisp PPT screenshots)
  const themeBtns = [...d.querySelectorAll('[data-set-theme]')];
  const setTheme = (mode) => {
    d.documentElement.setAttribute('data-theme', mode);
    themeBtns.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.setTheme === mode)));
  };
  themeBtns.forEach(b => b.addEventListener('click', () => setTheme(b.dataset.setTheme)));

  // Progressive-enhancement Tabs
  d.querySelectorAll('[data-tabs]').forEach(box => {
    const tabs = [...box.querySelectorAll('[role="tab"]')];
    const show = (tab) => tabs.forEach(t => {
      const on = t === tab;
      t.setAttribute('aria-selected', String(on));
      const panel = d.getElementById(t.getAttribute('aria-controls'));
      if (panel) panel.hidden = !on;
    });
    tabs.forEach(t => t.addEventListener('click', () => show(t)));
    show(tabs.find(t => t.getAttribute('aria-selected') === 'true') || tabs[0]);
  });

  // Category filter + text search per scope
  const applyFilters = (scopeId) => {
    const scope = d.getElementById(scopeId);
    if (!scope) return;
    const bar = d.querySelector(`[data-filter-group="${scopeId}"]`);
    const activeBtn = bar ? bar.querySelector('[aria-pressed="true"]') : null;
    const kind = activeBtn ? activeBtn.dataset.filter : 'all';
    const inp = d.querySelector(`[data-search="${scopeId}"]`);
    const q = inp ? inp.value.trim().toLowerCase() : '';
    scope.querySelectorAll('.evidence-card').forEach(card => {
      const kindOk = (kind === 'all' || card.dataset.kind === kind);
      const qOk = (!q || card.textContent.toLowerCase().includes(q));
      card.hidden = !(kindOk && qOk);
    });
  };
  d.querySelectorAll('[data-filter-group]').forEach(bar => {
    bar.addEventListener('click', e => {
      const btn = e.target.closest('[data-filter]');
      if (!btn) return;
      bar.querySelectorAll('[data-filter]').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      applyFilters(bar.dataset.filterGroup);
    });
  });
  d.querySelectorAll('[data-search]').forEach(inp => {
    inp.addEventListener('input', () => applyFilters(inp.dataset.search));
  });

  // Expand / collapse all abstracts in scope
  d.querySelectorAll('[data-expand]').forEach(btn => {
    btn.addEventListener('click', () => {
      const scope = d.getElementById(btn.dataset.expand);
      if (!scope) return;
      const ds = [...scope.querySelectorAll('details.abstract')];
      const open = ds.some(x => !x.open);
      ds.forEach(x => { x.open = open; });
      btn.textContent = open ? '收起全部原文摘要' : '展开全部原文摘要';
    });
  });

  // Clipboard copy with file:// fallback
  const copyText = async (txt) => {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(txt);
        return true;
      }
    } catch (_) {}
    try {
      const ta = d.createElement('textarea');
      ta.value = txt;
      ta.style.cssText = 'position:fixed;opacity:0;left:-9999px';
      d.body.appendChild(ta);
      ta.select();
      const ok = d.execCommand('copy');
      ta.remove();
      return ok;
    } catch (_) {
      return false;
    }
  };
  d.addEventListener('click', async e => {
    const btn = e.target.closest('[data-copy]');
    if (!btn) return;
    const src = d.getElementById(btn.dataset.copy);
    if (!src) return;
    const orig = btn.textContent;
    const ok = await copyText(src.value || src.textContent || '');
    btn.textContent = ok ? '已复制' : '请手动全选复制';
    setTimeout(() => { btn.textContent = orig; }, 1600);
  });

  // Accessible SVG / element tooltip
  const tip = d.getElementById('tip');
  const placeTip = (el, x, y) => {
    if (!tip) return;
    tip.textContent = el.dataset.tip || '';
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(x + 12, window.innerWidth - r.width - 8)) + 'px';
    tip.style.top = Math.max(8, y - r.height - 12) + 'px';
  };
  d.querySelectorAll('[data-tip]').forEach(el => {
    el.addEventListener('pointermove', e => placeTip(el, e.clientX, e.clientY));
    el.addEventListener('pointerdown', e => placeTip(el, e.clientX, e.clientY));
    el.addEventListener('pointerleave', () => { if (tip) tip.hidden = true; });
    el.addEventListener('blur', () => { if (tip) tip.hidden = true; });
    el.addEventListener('focus', () => {
      const r = el.getBoundingClientRect();
      placeTip(el, r.right, r.top);
    });
  });

  // Cross-tab anchor reveal for #E1 links
  const revealHash = () => {
    const rawHash = location.hash ? location.hash.slice(1) : '';
    if (!rawHash) return;
    const target = d.getElementById(decodeURIComponent(rawHash));
    if (!target) return;
    const panel = target.closest('[role="tabpanel"]');
    if (panel) {
      const tab = d.querySelector(`[aria-controls="${panel.id}"]`);
      if (tab) tab.click();
    }
    target.hidden = false;
    const det = target.querySelector('details.abstract');
    if (det) det.open = true;
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };
  window.addEventListener('hashchange', revealHash);
  revealHash();

  // Print completeness
  window.addEventListener('beforeprint', () => {
    d.querySelectorAll('details.abstract, details.query-log').forEach(x => {
      x.dataset.wasOpen = String(x.open);
      x.open = true;
    });
  });
  window.addEventListener('afterprint', () => {
    d.querySelectorAll('details.abstract, details.query-log').forEach(x => {
      x.open = x.dataset.wasOpen === 'true';
    });
  });
})();
"""


def render_html_report(spec: dict[str, Any], bib_all_text: str) -> str:
    theme = SKILL_THEMES[spec["skill"]]
    evidence = spec["evidence"]
    queries = spec["queries"]
    valid_eids = {e["id"] for e in evidence}
    backends_str = " / ".join(spec["search_backends"])

    # Metrics strip
    metrics = spec.get("metrics")
    if not metrics:
        empty_q = sum(1 for q in queries if q["result_count"] == 0)
        metrics = [
            {"value": len(evidence), "label": "采纳文献"},
            {"value": len(queries), "label": "检索方向"},
            {"value": _clean((spec.get("verdict") or {}).get("signal")) or "结构化评估", "label": "总体信号"},
            {"value": empty_q, "label": "空结果查询"},
        ]
    metric_cells = "".join(
        f'<div class="metric"><div class="metric-value">{_esc(m.get("value"))}</div><div class="metric-label">{_esc(m.get("label"))}</div></div>'
        for m in metrics
    )

    verdict = spec.get("verdict") or {}
    if spec["skill"] in ("bear-review", "bear-propose") and isinstance(verdict.get("tri"), list) and len(verdict["tri"]) == 3:
        tri_html = "".join(
            f'<div class="verdict-main" data-phase="{_esc(card.get("phase") or "")}">'
            f'<div class="eyebrow">{_esc(card.get("eyebrow"))}</div>'
            f'<div class="verdict-title">{_inline_md_to_html(card.get("title") or "", valid_eids)}</div>'
            f'<div class="verdict-note">{_inline_md_to_html(card.get("note") or "", valid_eids)}</div>'
            f'</div>'
            for card in verdict["tri"]
        )
        verdict_html = (
            f'<section class="verdict--tri">'
            f'<div class="tri-cards">{tri_html}</div>'
            f'<div class="metric-strip">{metric_cells}</div>'
            f'</section>'
        )
    else:
        verdict_html = (
            f'<section class="verdict">'
            f'<div class="verdict-main">'
            f'<div class="eyebrow">{_esc(verdict.get("eyebrow") or theme["label"])}</div>'
            f'<div class="verdict-title">{_inline_md_to_html(verdict.get("title") or "", valid_eids)}</div>'
            f'<div class="verdict-note">{_inline_md_to_html(verdict.get("note") or "", valid_eids)}</div>'
            f'</div>'
            f'<div class="metric-strip">{metric_cells}</div>'
            f'</section>'
        )

    synthesis_html = _render_synthesis_section(spec, valid_eids)
    body_html = _render_signature_and_body(spec, synthesis_html=synthesis_html)
    actions_html = _render_actions_section(spec, valid_eids)
    directions_html = _render_directions_section(spec, valid_eids)

    # Search transparency & coverage
    q_rows = "".join(
        f'<tr><td><span class="eid-badge">{_esc(q["id"])}</span></td>'
        f'<td>{_esc(q["label"])}</td>'
        f'<td><code>{_esc(q["query"])}</code>'
        + (f'<div class="muted" style="font-size:12px">原输入：{_esc(q["query_original"])}</div>' if q.get("query_original") else "")
        + f'</td><td>{_esc(q["backend"])} ({_esc(q["mode"])})</td>'
        f'<td>{q["result_count"]} / {q["useful_count"]}</td>'
        f'<td>{_esc(q["status"])}{(" · " + _esc(q["note"])) if q.get("note") else ""}</td></tr>'
        for q in queries
    )
    transparency_html = (
        f'<section class="section"><h2 class="section-title">检索透明度与覆盖面</h2>'
        f'<div class="panel">'
        f'<div class="header-bar" style="margin-bottom:10px">'
        f'<span class="muted" style="font-size:14px">本次实际检索 {len(queries)} 个方向，底层通道：<strong>{_esc(backends_str)}</strong></span>'
        f'<button type="button" class="tool-button" data-copy="bib-all">复制全部 BibTeX ({len(evidence)})</button>'
        f'</div>'
        f'<details class="query-log" open><summary>查看检索查询账本与空结果记录</summary>'
        f'<div class="table-wrap" style="margin-top:10px"><table class="data-table">'
        f'<thead><tr><th>ID</th><th>方向</th><th>实际检索式</th><th>通道与模式</th><th>返回/采用</th><th>状态</th></tr></thead>'
        f'<tbody>{q_rows}</tbody></table></div></details>'
        f'<textarea hidden readonly id="bib-all">{_esc(bib_all_text)}</textarea>'
        f'</div></section>'
    )

    css_vars = (
        f":root {{ --accent: {theme['fill']}; --accent-ink: {theme['ink_light']}; --accent-ink-dark: {theme['ink_dark']}; }}\n"
        + BASE_CSS
    )
    return (
        f'<!DOCTYPE html>\n'
        f'<html lang="zh-CN" data-theme="light">\n'
        f'<head>\n'
        f'<meta charset="UTF-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta name="color-scheme" content="light dark">\n'
        f'<title>{_esc(spec["skill"])} · {_esc(spec["topic"])}</title>\n'
        f'<style>{css_vars}</style>\n'
        f'</head>\n'
        f'<body>\n'
        f'<div class="container">\n'
        f'  <header class="report-header">\n'
        f'    <div class="header-bar">\n'
        f'      <div class="tagline">\n'
        f'        <span class="skill-tag">{_esc(spec["skill"])} · {_esc(theme["label"])}</span>\n'
        f'        <span class="meta">{_esc(spec["date"])} · {len(queries)} 次真实检索</span>\n'
        f'      </div>\n'
        f'      <div class="theme-switch" role="group" aria-label="配色模式">\n'
        f'        <button type="button" data-set-theme="light" aria-pressed="true">浅色</button>\n'
        f'        <button type="button" data-set-theme="auto" aria-pressed="false">系统</button>\n'
        f'        <button type="button" data-set-theme="dark" aria-pressed="false">深色</button>\n'
        f'      </div>\n'
        f'    </div>\n'
        f'    <h1>{_esc(spec["topic"])}</h1>\n'
        f'    <p class="boundary">可信边界：所有论文、作者、年份、DOI 与结论均严格绑定本次真实文献检索（{_esc(backends_str)}）；未检索到的内容绝不补写。</p>\n'
        f'  </header>\n'
        f'  {verdict_html}\n'
        f'  {body_html}\n'
        f'  {actions_html}\n'
        f'  {directions_html}\n'
        f'  {transparency_html}\n'
        f'  <footer class="footer"><span>由 {_esc(spec["skill"])} (bear-research-skills v{BEAR_VERSION}) 生成</span><span>底层检索：{_esc(backends_str)}</span></footer>\n'
        f'</div>\n'
        f'<div id="tip" class="tooltip" role="tooltip" hidden></div>\n'
        f'<script>{INTERACTIVE_JS}</script>\n'
        f'</body>\n'
        f'</html>\n'
    )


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
            md.append(f'| {nb.get("label")} | {nb.get("relation")} | {", ".join(nb.get("eids") or [])} | {nb.get("what")} | {nb.get("link")} |')
        md.append("")
    if spec["skill"] in ("bear-trace", "bear-onboard") and spec.get("trace"):
        tr = spec["trace"]
        md.append(f'- **贯穿问题**：{tr.get("core_question") or "—"}')
        md.append(f'- **开放边缘**：{tr.get("open_edge") or "—"}\n')
        md.append("| 年份 | 文献 ID | 转折点 | 改变了什么 | 关系 |")
        md.append("|---:|---|---|---|---|")
        for nd in (tr.get("nodes") or []):
            if nd.get("is_gap"):
                md.append(f'| {nd.get("year") or "缺口"} | — | 检索缺口 | {nd.get("note") or nd.get("changed")} | — |')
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
        md.append(f'- **拥挤区**：{sc.get("crowded_zone") or "—"}')
        md.append(f'- **安静区**：{sc.get("quiet_zone") or "—"}\n')
    if spec["skill"] not in ("bear-map", "bear-trace", "bear-onboard"):
        md.append("| 文献 ID | 分类 | 强度/等级 | 核心定位说明 |")
        md.append("|---|---|---|---|")
        for e in evidence:
            cat = e.get("scoop_layer") or e.get("category") or e.get("kind")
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
        md.append("- 优先精读排序靠前且带有直接支撑/高威胁标记的文献。\n")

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
        cat = e.get("scoop_layer") or e.get("category") or e.get("kind")
        md.append(f'| {e["id"]} | {cat} | {e["level_label"]} | {e["authors_year"]} | {e["title"]} | {e["doi"]} | {e["query_id"]} |')
    md.append("")

    for e in evidence:
        title_md = f'[{e["title"]}]({e["url"]})' if e.get("url") else e["title"]
        cites_s = f' · 被引 {e["citations"]}' if e.get("citations") is not None else ""
        ppr_s = " · [预印本]" if e.get("is_preprint") else ""
        md.append(f'### {e["id"]}. {e["authors_year"]}\n')
        md.append(f'**标题**：{title_md}')
        md.append(f'**出处与分级**：{e["venue"] or e["source"]}{ppr_s}{cites_s} · {e["level_label"]} · BibTeX Key `{e["bib_key"]}` · Query `{e["query_id"]}`')
        md.append(f'**核心定位**：{e["relation"]}')
        if e.get("study_design"):
            md.append(f'**研究设计与对象**：{e["study_design"]}')
        if e.get("key_findings"):
            md.append("**核心发现与证据**：")
            for kf in e["key_findings"]:
                md.append(f"- {kf}")
        if e.get("implication"):
            md.append(f'**对本主题的启示与边界**：{e["implication"]}')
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
    for e in spec["evidence"][:5]:
        bar = {3: "████████░░", 2: "█████░░░░░", 1: "███░░░░░░░"}[e["level"]]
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
    parser.add_argument("--lint", action="store_true", help="Validate spec against raw files only without writing outputs.")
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
    if errors:
        print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2))
        return 4

    if args.lint:
        print(json.dumps({"ok": True, "skill": hydrated["skill"], "evidence_count": len(hydrated["evidence"]), "query_count": len(hydrated["queries"])}, ensure_ascii=False, indent=2))
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    bib_all = "\n\n".join(e["bib"] for e in hydrated["evidence"] if e.get("bib")) + ("\n" if hydrated["evidence"] else "")

    (out_dir / "references.bib").write_text(bib_all, encoding="utf-8")
    (out_dir / "report.md").write_text(render_markdown_report(hydrated), encoding="utf-8")
    (out_dir / "report.html").write_text(render_html_report(hydrated, bib_all), encoding="utf-8")

    print(render_tui_summary(hydrated, out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
