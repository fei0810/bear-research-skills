#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Bidirectional Preprint<->Published Lineage, Revision Diff & Peer-Review Forensics Engine.

Supports:
  1. Forward tracking (Preprint -> Conference/Journal/Version updates)
  2. Reverse lineage (Conference/Journal including NeurIPS/ICLR/CVPR -> Preprint v1..vN)
  3. Structural full-text diff (arXiv HTML/e-print LaTeX, bioRxiv JATS <-> PMC XML, paid OA extract)
  4. Public peer-review extraction (OpenReview forum & transparent peer-review via Parallel/Exa)
  5. Key-preserving .bib upgrade (--bib) and incremental watchlist snapshots (--watchlist)
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import gzip
import html
import io
import json
import os
import re
import ssl
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bear_search as bs  # noqa: E402

BEAR_VERSION = bs.BEAR_VERSION
MAX_EPRINT_BYTES = 12 * 1024 * 1024
PARALLEL_BETA_HEADER = "search-extract-2025-10-10"

_CONF_VENUES = (
    ("neurips", "NeurIPS", "Advances in Neural Information Processing Systems (NeurIPS)"),
    ("neural information processing systems", "NeurIPS", "Advances in Neural Information Processing Systems (NeurIPS)"),
    ("iclr", "ICLR", "International Conference on Learning Representations (ICLR)"),
    ("international conference on learning representations", "ICLR", "International Conference on Learning Representations (ICLR)"),
    ("icml", "ICML", "International Conference on Machine Learning (ICML)"),
    ("international conference on machine learning", "ICML", "International Conference on Machine Learning (ICML)"),
    ("cvpr", "CVPR", "IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)"),
    ("iccv", "ICCV", "IEEE/CVF International Conference on Computer Vision (ICCV)"),
    ("eccv", "ECCV", "European Conference on Computer Vision (ECCV)"),
    ("acl", "ACL", "Annual Meeting of the Association for Computational Linguistics (ACL)"),
    ("emnlp", "EMNLP", "Conference on Empirical Methods in Natural Language Processing (EMNLP)"),
    ("naacl", "NAACL", "North American Chapter of the Association for Computational Linguistics (NAACL)"),
    ("aaai", "AAAI", "AAAI Conference on Artificial Intelligence (AAAI)"),
    ("ijcai", "IJCAI", "International Joint Conference on Artificial Intelligence (IJCAI)"),
    ("kdd", "KDD", "ACM SIGKDD Conference on Knowledge Discovery and Data Mining (KDD)"),
    ("sigir", "SIGIR", "ACM SIGIR Conference on Research and Development in Information Retrieval (SIGIR)"),
    ("colm", "COLM", "Conference on Language Modeling (COLM)"),
    ("aistats", "AISTATS", "International Conference on Artificial Intelligence and Statistics (AISTATS)"),
    ("uai", "UAI", "Conference on Uncertainty in Artificial Intelligence (UAI)"),
    ("corl", "CoRL", "Conference on Robot Learning (CoRL)"),
    ("tmlr", "TMLR", "Transactions on Machine Learning Research (TMLR)"),
)

_AUTHORITATIVE_DOMAINS = [
    "neurips.cc",
    "icml.cc",
    "iclr.cc",
    "openreview.net",
    "openaccess.thecvf.com",
    "cvpr.thecvf.com",
    "aclanthology.org",
    "proceedings.mlr.press",
    "dl.acm.org",
    "ieeexplore.ieee.org",
    "nature.com",
    "science.org",
    "github.com",
]

_REVIEW_MARKERS = (
    "official review",
    "reviewer #",
    "weaknesses",
    "soundness",
    "questions:",
    "author rebuttal",
    "official comment",
    "meta review",
    "paper decision",
)


class PaidBudgetTracker:
    """Thread-safe / single-process paid API budget & key-pool failover state."""

    def __init__(self, *, allow_paid: bool, max_searches: int, max_extracts: int) -> None:
        self.allow_paid = allow_paid
        self.max_searches = max(0, max_searches)
        self.max_extracts = max(0, max_extracts)
        self.searches_used = 0
        self.extracts_used = 0
        self.exa_keys, _ = bs.get_exa_keys()
        self.parallel_keys, _ = bs.get_parallel_keys()
        self.firecrawl_keys, _ = bs.get_firecrawl_keys()
        self.disabled_keys: set[str] = set()
        self.calls: list[dict[str, Any]] = []

    def has_paid_search(self) -> bool:
        if not self.allow_paid or self.searches_used >= self.max_searches:
            return False
        return any(k not in self.disabled_keys for k in (self.parallel_keys + self.exa_keys))

    def has_paid_extract(self) -> bool:
        if not self.allow_paid or self.extracts_used >= self.max_extracts:
            return False
        return any(k not in self.disabled_keys for k in (self.parallel_keys + self.exa_keys + self.firecrawl_keys))

    def record(self, tool: str, status: str, detail: str = "") -> None:
        self.calls.append({"tool": tool, "status": status, "detail": detail[:120]})

    def summary(self) -> dict[str, Any]:
        return {
            "paid_enabled": self.allow_paid,
            "searches_used": self.searches_used,
            "max_searches": self.max_searches,
            "extracts_used": self.extracts_used,
            "max_extracts": self.max_extracts,
            "exa_key_configured": bool(self.exa_keys),
            "parallel_key_configured": bool(self.parallel_keys),
            "firecrawl_key_configured": bool(self.firecrawl_keys),
            "calls": self.calls,
        }


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: int = 20,
    min_interval: float = 0.2,
) -> tuple[int, dict[str, Any] | None, str]:
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower()
    bs._pace_host(host, min_interval)
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"bear-research-skills/{BEAR_VERSION}",
    }
    if headers:
        req_headers.update(headers)
    body = json.dumps(payload).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw), ""
            except json.JSONDecodeError:
                return resp.status, None, "invalid_json"
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        return exc.code, None, bs._redact_secrets(err_body or f"HTTP {exc.code}")
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(exc.reason):
            return _curl_post_json(url, body, req_headers, timeout)
        return 0, None, bs._redact_secrets(str(exc.reason))
    except Exception as exc:  # noqa: BLE001
        return 0, None, bs._redact_secrets(str(exc))


def _curl_post_json(url: str, body: bytes, headers: dict[str, str], timeout: int) -> tuple[int, dict[str, Any] | None, str]:
    import shutil
    curl_bin = shutil.which("curl")
    if not curl_bin:
        return 0, None, "ssl_and_no_curl"

    def _esc(val: str) -> str:
        return val.replace("\\", "\\\\").replace('"', '\\"')

    cfg_lines = [f'url = "{_esc(url)}"']
    for k, v in headers.items():
        cfg_lines.append(f'header = "{_esc(k)}: {_esc(v)}"')
    cfg_text = "\n".join(cfg_lines) + "\n"
    cmd = [curl_bin, "-sS", "--max-time", str(timeout), "-X", "POST", "-w", "\n%{http_code}", "--config", "-", "--data-binary", "@-"]
    # Pass config via fd? Simpler: write config to temp bytes and data via stdin? Cannot pass two stdins.
    # Instead pass headers safely only if no secrets? No — never put API keys on argv. Use temp file with 0600!
    import tempfile
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=True) as tf:
        os.chmod(tf.name, 0o600)
        tf.write(cfg_text)
        tf.flush()
        proc = subprocess.run(
            [curl_bin, "-sS", "--max-time", str(timeout), "-X", "POST", "-w", "\n%{http_code}", "--config", tf.name, "--data-binary", "@-"],
            input=body,
            capture_output=True,
            check=False,
        )
    out = proc.stdout.decode("utf-8", errors="replace")
    if "\n" in out:
        body_txt, code_txt = out.rsplit("\n", 1)
        code = int(code_txt) if code_txt.strip().isdigit() else 0
    else:
        body_txt, code = out, 0
    if 200 <= code < 300:
        try:
            return code, json.loads(body_txt), ""
        except json.JSONDecodeError:
            return code, None, "invalid_json"
    return code, None, bs._redact_secrets(body_txt[:300] or proc.stderr.decode("utf-8", errors="replace")[:200])


def _get_json(url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None,
              timeout: int = 15, min_interval: float = 0.1, max_retries: int = 1) -> Any:
    raw = bs._http_get(url, params=params, headers=headers, timeout=timeout, min_interval=min_interval, max_retries=max_retries)
    return json.loads(raw.decode("utf-8", errors="replace"))


def _clean_arxiv_id(val: str) -> tuple[str, str]:
    """Return (base_arxiv_id, explicit_version_like_v1_or_empty)."""
    s = bs._clean_text(val)
    if not s:
        return "", ""
    s = re.sub(r"^https?://(?:arxiv\.org/(?:abs|pdf|html)/|ar5iv(?:\.labs\.arxiv)?\.org/html/)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(?:arXiv\s*:?\s*|10\.48550/arXiv\.)", "", s, flags=re.IGNORECASE)
    s = s.split("?")[0].split("#")[0].rstrip("/")
    s = re.sub(r"\.pdf$", "", s, flags=re.IGNORECASE)
    m = re.match(r"^(\d{4}\.\d{4,5}|[a-z][a-z.-]+/\d{7})(v\d+)?$", s, re.IGNORECASE)
    if not m:
        return "", ""
    return m.group(1).lower(), (m.group(2) or "").lower()


def _parse_identifier(raw_input: str, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    s = bs._clean_text(raw_input)
    meta = dict(meta or {})
    arxiv_id, arxiv_ver = _clean_arxiv_id(s)
    doi = ""
    pmid = ""
    pmcid = ""
    openreview_id = ""
    title = bs._clean_text(meta.get("title"))

    if not arxiv_id:
        am = re.search(r"(?:arxiv\.org/(?:abs|pdf|html)/|10\.48550/arXiv\.|arXiv\s*:\s*)(\d{4}\.\d{4,5}|[a-z][a-z.-]+/\d{7})(v\d+)?", s, re.IGNORECASE)
        if am:
            arxiv_id = am.group(1).lower()
            arxiv_ver = (am.group(2) or "").lower()

    or_m = re.search(r"openreview\.net/forum\?id=([A-Za-z0-9_-]+)", s, re.IGNORECASE)
    if or_m:
        openreview_id = or_m.group(1)

    doi_m = re.search(r"\b(10\.\d{4,9}/[^\s\"'<>\]}]+)", s, re.IGNORECASE)
    if doi_m:
        doi = bs._normalize_doi(doi_m.group(1).rstrip(".,;"))
        if doi.startswith("10.48550/arxiv.") and not arxiv_id:
            arxiv_id = doi[len("10.48550/arxiv."):]

    if re.fullmatch(r"PMID\s*:\s*(\d+)", s, re.IGNORECASE):
        pmid = re.sub(r"\D+", "", s)
    elif re.fullmatch(r"PMC\d+", s, re.IGNORECASE):
        pmcid = s.upper()
    elif not (arxiv_id or doi or openreview_id) and not title:
        title = s

    # Backfill from structured metadata if provided (e.g. from .bib or --from-raw)
    if not arxiv_id and meta.get("arxiv_id"):
        arxiv_id, mv = _clean_arxiv_id(str(meta["arxiv_id"]))
        arxiv_ver = arxiv_ver or mv
    if not doi and meta.get("doi"):
        doi = bs._normalize_doi(meta["doi"])
        if doi.startswith("10.48550/arxiv.") and not arxiv_id:
            arxiv_id = doi[len("10.48550/arxiv."):]
    if not pmid and meta.get("pmid"):
        pmid = bs._clean_text(meta["pmid"])
    if not pmcid and meta.get("pmcid"):
        pmcid = bs._clean_text(meta["pmcid"]).upper()

    is_preprint_input = bool(
        arxiv_id
        or doi.startswith(("10.1101/", "10.64898/", "10.48550/arxiv.", "10.21203/", "10.26434/"))
        or meta.get("is_preprint")
    )
    direction = "forward" if is_preprint_input else "reverse"
    return {
        "raw_input": s or title or arxiv_id or doi,
        "arxiv_id": arxiv_id,
        "input_version": arxiv_ver,
        "doi": doi,
        "pmid": pmid,
        "pmcid": pmcid,
        "openreview_id": openreview_id,
        "title": title,
        "authors": bs._clean_text(meta.get("authors")),
        "year": bs._extract_year(meta.get("year")),
        "venue": bs._clean_text(meta.get("venue")),
        "bib_key": bs._clean_text(meta.get("bib_key")),
        "direction": direction,
    }


def _title_tokens(title: str) -> set[str]:
    return {
        t for t in re.findall(r"[a-z0-9]+", bs._clean_text(title).lower())
        if len(t) >= 3 and t not in bs.STOPWORDS_EN
    }


def _title_similarity(a: str, b: str) -> float:
    na, nb = bs._normalize_title(a), bs._normalize_title(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ta, tb = _title_tokens(a), _title_tokens(b)
    if not ta or not tb:
        return 0.0
    jacc = len(ta & tb) / len(ta | tb)
    # Also handle subtitle match (e.g. X: Y vs Z: Y)
    if ":" in a and ":" in b:
        sa = bs._normalize_title(a.split(":", 1)[1])
        sb = bs._normalize_title(b.split(":", 1)[1])
        if len(sa) >= 18 and sa == sb:
            return max(jacc, 0.85)
    return jacc


def _author_surnames(authors: Any) -> set[str]:
    surnames: set[str] = set()
    if isinstance(authors, list):
        items = []
        for x in authors:
            if isinstance(x, dict):
                items.append(bs._clean_text(x.get("fullname") or x.get("name")))
            else:
                items.append(bs._clean_text(x))
    else:
        raw = bs._clean_text(authors)
        items = re.split(r"\s+and\s+|,\s*(?=[A-Z])|;\s*", raw) if " and " in raw or ";" in raw else raw.split(",")
    for name in items:
        n = bs._clean_text(name)
        if not n:
            continue
        if "," in n:
            sn = n.split(",", 1)[0].strip()
        else:
            toks = [t for t in n.split() if t]
            sn = toks[-1] if toks else ""
        sn = re.sub(r"[^a-z]", "", sn.lower())
        if len(sn) >= 2:
            surnames.add(sn)
    return surnames


def _author_overlap(a: Any, b: Any) -> float:
    sa, sb = _author_surnames(a), _author_surnames(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def _canonical_venue(raw_venue: str) -> tuple[str, str]:
    """Normalize conference/journal name and extract any embedded presentation tier."""
    v = bs._clean_text(raw_venue)
    if not v:
        return "", ""
    low = v.lower()
    tier = ""
    for t in ("oral", "spotlight", "poster", "notable", "award", "withdrawn"):
        if re.search(rf"\b{t}\b", low):
            tier = t.capitalize()
            break
    for key, short, _full in _CONF_VENUES:
        if key in low:
            ym = re.search(r"\b(20\d{2})\b", v)
            label = f"{short} {ym.group(1)}" if ym else short
            if tier and tier != "Withdrawn" and tier.lower() not in label.lower():
                label = f"{label} ({tier})"
            return label, tier
    return v, tier


def _extract_year_from_venue(venue: str) -> str:
    m = re.search(r"\b(19\d{2}|20\d{2})\b", venue or "")
    return m.group(1) if m else ""


def _parse_arxiv_comment_acceptance(comment: str) -> dict[str, str]:
    c = bs._clean_text(comment)
    if not c:
        return {}
    if re.search(r"\b(?:accepted|to appear|published|camera[- ]ready|oral|spotlight|poster)\b", c, re.IGNORECASE):
        v_short, tier = _canonical_venue(c)
        yr = _extract_year_from_venue(c)
        if v_short != c or yr:
            return {"venue": v_short, "tier": tier, "year": yr, "comment": c}
        # Capture e.g. "Accepted at SIGMOD 2026"
        m = re.search(r"(?:accepted\s+(?:at|to|by|in)|to\s+appear\s+(?:at|in))\s+([A-Za-z0-9/&\s-]{3,50}\b20\d{2})", c, re.IGNORECASE)
        if m:
            return {"venue": bs._clean_text(m.group(1)), "tier": tier, "year": _extract_year_from_venue(m.group(1)), "comment": c}
    return {}


# ---------------------------------------------------------------------------
# Batch Metadata Fetchers (Zero DBLP Direct Scraping!)
# ---------------------------------------------------------------------------

def _parse_arxiv_atom(raw_xml: bytes) -> list[dict[str, Any]]:
    root = ET.fromstring(raw_xml)
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
    out: list[dict[str, Any]] = []
    for entry in root.findall("a:entry", ns):
        eid_url = bs._clean_text(entry.findtext("a:id", "", ns))
        title = bs._clean_text(entry.findtext("a:title", "", ns))
        if not title or "/api/errors" in eid_url or title.lower() == "error":
            continue
        m = re.search(r"arxiv\.org/abs/(.+?)(v(\d+))?$", eid_url)
        base_id = m.group(1).lower() if m else ""
        ver_str = (m.group(2) or "v1").lower() if m else "v1"
        ver_num = int(m.group(3)) if (m and m.group(3)) else 1
        authors = " and ".join(
            bs._clean_text(au.findtext("a:name", "", ns))
            for au in entry.findall("a:author", ns)
            if bs._clean_text(au.findtext("a:name", "", ns))
        )
        cat_el = entry.find("x:primary_category", ns)
        out.append({
            "arxiv_id": base_id,
            "version": ver_str,
            "version_num": ver_num,
            "url": eid_url,
            "title": title,
            "authors": authors,
            "published_date": bs._clean_text(entry.findtext("a:published", "", ns))[:10],
            "updated_date": bs._clean_text(entry.findtext("a:updated", "", ns))[:10],
            "abstract": bs._clean_text(entry.findtext("a:summary", "", ns)),
            "comment": bs._clean_text(entry.findtext("x:comment", "", ns)),
            "journal_ref": bs._clean_text(entry.findtext("x:journal_ref", "", ns)),
            "doi": bs._normalize_doi(entry.findtext("x:doi", "", ns)),
            "primary_class": cat_el.get("term", "") if cat_el is not None else "",
        })
    return out


def fetch_arxiv_batch(arxiv_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Fetch latest version AND v1 (when vN > 1) for a list of arXiv IDs."""
    clean_ids = sorted({i for i in arxiv_ids if i})
    results: dict[str, dict[str, Any]] = {}
    if not clean_ids:
        return results

    for i in range(0, len(clean_ids), 25):
        chunk = clean_ids[i:i + 25]
        try:
            raw = bs._http_get(
                "https://export.arxiv.org/api/query",
                {"id_list": ",".join(chunk), "max_results": len(chunk)},
                min_interval=3.0,
                timeout=20,
            )
            for rec in _parse_arxiv_atom(raw):
                aid = rec["arxiv_id"]
                if aid:
                    results[aid] = {"latest": rec, "v1": rec if rec["version_num"] == 1 else None}
        except Exception:  # noqa: BLE001
            pass

    need_v1 = [f"{aid}v1" for aid, d in results.items() if d.get("v1") is None]
    for i in range(0, len(need_v1), 25):
        chunk = need_v1[i:i + 25]
        try:
            raw = bs._http_get(
                "https://export.arxiv.org/api/query",
                {"id_list": ",".join(chunk), "max_results": len(chunk)},
                min_interval=3.0,
                timeout=20,
            )
            for rec in _parse_arxiv_atom(raw):
                aid = rec["arxiv_id"]
                if aid in results:
                    results[aid]["v1"] = rec
        except Exception:  # noqa: BLE001
            pass
    return results


def search_arxiv_reverse(title: str, authors: str = "") -> dict[str, Any] | None:
    """2-stage arXiv reverse lookup: exact ti:\"title\" then au:surname + core phrase."""
    clean_t = bs._clean_text(title).replace('"', " ")
    if not clean_t:
        return None
    queries = [f'ti:"{clean_t}"']
    surnames = sorted(_author_surnames(authors))
    toks = [w for w in re.findall(r"[A-Za-z0-9-]+", clean_t) if len(w) >= 3 and w.lower() not in bs.STOPWORDS_EN]
    if len(toks) >= 4:
        phrase = " ".join(toks[-5:] if ":" in clean_t else toks[:5])
        if surnames:
            queries.append(f'au:{surnames[0]} AND all:"{phrase}"')
        else:
            queries.append(f'all:"{phrase}"')

    for idx, q in enumerate(queries):
        try:
            raw = bs._http_get(
                "https://export.arxiv.org/api/query",
                {"search_query": q, "max_results": 5, "sortBy": "relevance"},
                min_interval=3.0,
                timeout=15,
            )
            recs = _parse_arxiv_atom(raw)
        except Exception:  # noqa: BLE001
            recs = []
        for rec in recs:
            sim = _title_similarity(title, rec["title"])
            au_ov = _author_overlap(authors, rec["authors"]) if authors else 0.0
            if sim >= 0.72 or (idx == 1 and sim >= 0.40 and au_ov >= 0.50) or (au_ov >= 0.75 and sim >= 0.30):
                return rec
    return None


def fetch_biorxiv_lineage(doi: str, is_preprint_doi: bool = True) -> dict[str, Any] | None:
    """Query CSHL bioRxiv/medRxiv details (forward) or pubs (reverse)."""
    norm_doi = bs._normalize_doi(doi)
    if not norm_doi:
        return None
    endpoint_kind = "details" if is_preprint_doi else "pubs"
    servers = ("biorxiv", "medrxiv")
    if norm_doi.startswith("10.64898/"):
        servers = ("medrxiv", "biorxiv")
    for srv in servers:
        try:
            data = _get_json(
                f"https://api.biorxiv.org/{endpoint_kind}/{srv}/{urllib.parse.quote(norm_doi, safe='/')}/na/json",
                min_interval=0.25,
                timeout=12,
                max_retries=0,
            )
            coll = data.get("collection") or []
            if not coll:
                continue
            if endpoint_kind == "pubs":
                row = coll[-1]
                pre_doi = bs._normalize_doi(row.get("biorxiv_doi") or row.get("medrxiv_doi") or row.get("preprint_doi"))
                out: dict[str, Any] = {
                    "server": srv,
                    "preprint_doi": pre_doi,
                    "published_doi": bs._normalize_doi(row.get("published_doi") or norm_doi),
                    "published_journal": bs._clean_text(row.get("published_journal")),
                    "preprint_date": bs._clean_text(row.get("preprint_date"))[:10],
                    "published_date": bs._clean_text(row.get("published_date"))[:10],
                    "preprint_title": bs._strip_markup(row.get("preprint_title") or ""),
                    "versions": [],
                }
                if pre_doi:
                    det = fetch_biorxiv_lineage(pre_doi, is_preprint_doi=True)
                    if det:
                        out["versions"] = det.get("versions") or []
                return out
            versions = []
            for row in coll:
                versions.append({
                    "version": f"v{row.get('version') or (len(versions) + 1)}",
                    "date": bs._clean_text(row.get("date"))[:10],
                    "title": bs._strip_markup(row.get("title") or ""),
                    "authors": " and ".join(bs._clean_text(a) for a in str(row.get("authors") or "").split(";") if bs._clean_text(a)),
                    "abstract": bs._strip_markup(row.get("abstract") or ""),
                    "jatsxml": bs._clean_text(row.get("jatsxml")),
                    "published_doi": bs._normalize_doi(row.get("published")) if str(row.get("published") or "").lower() not in ("", "na", "none") else "",
                    "category": bs._clean_text(row.get("category")),
                })
            pub_doi = next((v["published_doi"] for v in reversed(versions) if v["published_doi"]), "")
            return {
                "server": srv,
                "preprint_doi": norm_doi,
                "published_doi": pub_doi,
                "preprint_date": versions[0]["date"] if versions else "",
                "versions": versions,
            }
        except Exception:  # noqa: BLE001
            continue
    return None


def fetch_openalex_batch(dois: list[str]) -> dict[str, dict[str, Any]]:
    """Batch query OpenAlex works by DOI (including DataCite 10.48550/arXiv.* DOIs)."""
    clean_dois = sorted({bs._normalize_doi(d) for d in dois if bs._normalize_doi(d)})
    out: dict[str, dict[str, Any]] = {}
    if not clean_dois:
        return out
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    mailto, _ = bs._get_mailto()
    select_fields = "id,doi,ids,title,publication_year,publication_date,authorships,primary_location,locations,biblio,type,is_retracted,cited_by_count,referenced_works_count"
    for i in range(0, len(clean_dois), 35):
        chunk = clean_dois[i:i + 35]
        filter_val = "doi:" + "|".join(f"https://doi.org/{d}" for d in chunk)
        params: dict[str, Any] = {"filter": filter_val, "per-page": len(chunk), "select": select_fields}
        if api_key:
            params["api_key"] = api_key
        elif mailto:
            params["mailto"] = mailto
        try:
            data = _get_json("https://api.openalex.org/works", params=params, min_interval=0.08 if api_key else 0.15, timeout=15)
            for row in (data.get("results") or []):
                parsed = _parse_openalex_work(row)
                for key_doi in parsed["all_dois"]:
                    out[key_doi] = parsed
                if parsed["arxiv_id"]:
                    out[f"arxiv:{parsed['arxiv_id']}"] = parsed
        except Exception:  # noqa: BLE001
            pass
    return out


def _parse_openalex_work(row: dict[str, Any]) -> dict[str, Any]:
    doi = bs._normalize_doi(row.get("doi") or (row.get("ids") or {}).get("doi"))
    pmid_raw = bs._clean_text((row.get("ids") or {}).get("pmid"))
    pmid = re.search(r"(\d+)$", pmid_raw).group(1) if re.search(r"(\d+)$", pmid_raw) else ""
    pmcid_raw = bs._clean_text((row.get("ids") or {}).get("pmcid"))
    pmcid = re.search(r"(PMC\d+)", pmcid_raw, re.IGNORECASE).group(1).upper() if re.search(r"(PMC\d+)", pmcid_raw, re.IGNORECASE) else ""

    all_dois: set[str] = {doi} if doi else set()
    arxiv_id = ""
    if doi and doi.startswith("10.48550/arxiv."):
        arxiv_id = doi[len("10.48550/arxiv."):]

    submitted_locs: list[dict[str, str]] = []
    published_locs: list[dict[str, str]] = []
    for loc in (row.get("locations") or []):
        if not isinstance(loc, dict):
            continue
        ver = bs._clean_text(loc.get("version")).lower()
        src_name = bs._clean_text(((loc.get("source") or {}).get("display_name")))
        lurl = bs._clean_text(loc.get("landing_page_url"))
        pdf_url = bs._clean_text(loc.get("pdf_url"))
        ldoi = ""
        if lurl.startswith("https://doi.org/") or lurl.startswith("http://doi.org/"):
            ldoi = bs._normalize_doi(lurl)
            all_dois.add(ldoi)
        am = re.search(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5}|[a-z-]+/\d{7})", lurl, re.IGNORECASE)
        if am and not arxiv_id:
            arxiv_id = am.group(1).lower()
            all_dois.add(f"10.48550/arxiv.{arxiv_id}")
        entry = {"venue": src_name, "version": ver, "url": lurl, "pdf_url": pdf_url, "doi": ldoi}
        if ver == "publishedversion" and not any(p in src_name.lower() for p in ("arxiv", "biorxiv", "medrxiv", "chemrxiv", "ssrn", "osf")):
            published_locs.append(entry)
        elif ver == "submittedversion" or any(p in (src_name + lurl).lower() for p in ("arxiv", "biorxiv", "medrxiv", "chemrxiv")):
            submitted_locs.append(entry)

    authors = " and ".join(
        bs._clean_text((a.get("author") or {}).get("display_name"))
        for a in (row.get("authorships") or [])
        if isinstance(a, dict) and bs._clean_text((a.get("author") or {}).get("display_name"))
    )
    biblio = row.get("biblio") or {}
    return {
        "openalex_id": bs._clean_text(row.get("id")),
        "title": bs._strip_markup(row.get("title") or ""),
        "authors": authors,
        "type": bs._clean_text(row.get("type")).lower(),
        "year": bs._extract_year(row.get("publication_year")),
        "publication_date": bs._clean_text(row.get("publication_date"))[:10],
        "doi": doi,
        "all_dois": sorted(all_dois),
        "pmid": pmid,
        "pmcid": pmcid,
        "arxiv_id": arxiv_id,
        "is_retracted": bool(row.get("is_retracted")),
        "citations": row.get("cited_by_count"),
        "volume": bs._clean_text(biblio.get("volume")),
        "issue": bs._clean_text(biblio.get("issue")),
        "first_page": bs._clean_text(biblio.get("first_page")),
        "last_page": bs._clean_text(biblio.get("last_page")),
        "published_locs": published_locs,
        "submitted_locs": submitted_locs,
        "primary_venue": bs._clean_text((((row.get("primary_location") or {}).get("source")) or {}).get("display_name")),
        "primary_url": bs._clean_text((row.get("primary_location") or {}).get("landing_page_url")),
    }


def search_openalex_by_title(title: str, authors: str = "") -> dict[str, Any] | None:
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    mailto, _ = bs._get_mailto()
    select_fields = "id,doi,ids,title,publication_year,publication_date,authorships,primary_location,locations,biblio,type,is_retracted,cited_by_count"
    params: dict[str, Any] = {"search": title, "per-page": 5, "select": select_fields}
    if api_key:
        params["api_key"] = api_key
    elif mailto:
        params["mailto"] = mailto
    try:
        data = _get_json("https://api.openalex.org/works", params=params, min_interval=0.1, timeout=15)
        for row in (data.get("results") or []):
            parsed = _parse_openalex_work(row)
            sim = _title_similarity(title, parsed["title"])
            au_ov = _author_overlap(authors, parsed["authors"]) if authors else 1.0
            if sim >= 0.78 and au_ov >= 0.4:
                return parsed
    except Exception:  # noqa: BLE001
        pass
    return None


def fetch_s2_batch(paper_ids: list[str]) -> dict[str, dict[str, Any]]:
    """POST /paper/batch for up to 100 S2 paper IDs (ARXIV:<id>, DOI:<doi>, PMID:<id>)."""
    clean = [p for p in dict.fromkeys(paper_ids) if p]
    out: dict[str, dict[str, Any]] = {}
    if not clean:
        return out
    s2_key, _ = bs._get_s2_key()
    headers = {"x-api-key": s2_key} if s2_key else {}
    fields = "title,year,authors,venue,publicationVenue,publicationTypes,publicationDate,externalIds,openAccessPdf,citationCount,url"
    for i in range(0, len(clean), 100):
        chunk = clean[i:i + 100]
        code, data, _ = _http_post_json(
            f"https://api.semanticscholar.org/graph/v1/paper/batch?fields={fields}",
            {"ids": chunk},
            headers=headers,
            timeout=15,
            min_interval=1.05,
        )
        if code != 200 or not isinstance(data, list):
            continue
        for req_id, row in zip(chunk, data):
            if not isinstance(row, dict):
                continue
            ext = row.get("externalIds") or {}
            pub_v = row.get("publicationVenue") or {}
            out[req_id] = {
                "paperId": row.get("paperId"),
                "title": bs._strip_markup(row.get("title") or ""),
                "authors": " and ".join(bs._clean_text(a.get("name")) for a in (row.get("authors") or []) if isinstance(a, dict) and bs._clean_text(a.get("name"))),
                "year": bs._extract_year(row.get("year")),
                "publication_date": bs._clean_text(row.get("publicationDate"))[:10],
                "venue": bs._clean_text(pub_v.get("name") or row.get("venue")),
                "venue_type": bs._clean_text(pub_v.get("type")).lower(),
                "publication_types": row.get("publicationTypes") or [],
                "doi": bs._normalize_doi(ext.get("DOI")),
                "arxiv_id": bs._clean_text(ext.get("ArXiv")).lower(),
                "pmid": bs._clean_text(ext.get("PubMed")),
                "pmcid": bs._clean_text(ext.get("PubMedCentral")).upper(),
                "oa_pdf_url": bs._clean_text((row.get("openAccessPdf") or {}).get("url")),
                "citations": row.get("citationCount"),
                "url": bs._clean_text(row.get("url")),
            }
    return out


def fetch_crossref_work(doi: str) -> dict[str, Any] | None:
    norm = bs._normalize_doi(doi)
    if not norm or norm.startswith("10.48550/arxiv."):
        return None
    mailto, _ = bs._get_mailto()
    params = {"mailto": mailto} if mailto else {}
    try:
        data = _get_json(
            f"https://api.crossref.org/works/{urllib.parse.quote(norm, safe='/')}",
            params=params,
            include_mailto_ua=True,
            min_interval=0.08 if mailto else 0.25,
            timeout=12,
            max_retries=1,
        )
        msg = data.get("message") or {}
        if not isinstance(msg, dict) or not msg:
            return None
        titles = msg.get("title") or []
        title = bs._strip_markup(titles[0] if isinstance(titles, list) and titles else titles or "")
        containers = msg.get("container-title") or []
        venue = bs._strip_markup(containers[0] if isinstance(containers, list) and containers else containers or "")
        year = ""
        pub_date = ""
        for dk in ("published", "published-print", "published-online", "issued"):
            parts = ((msg.get(dk) or {}).get("date-parts") or [])
            if parts and isinstance(parts[0], list) and parts[0]:
                nums = [str(x).zfill(2) for x in parts[0][:3]]
                year = bs._extract_year(nums[0])
                pub_date = "-".join(nums)
                if year:
                    break
        refs = []
        for r in (msg.get("reference") or []):
            if not isinstance(r, dict):
                continue
            rt = bs._clean_text(r.get("article-title") or r.get("unstructured"))
            rdoi = bs._normalize_doi(r.get("DOI"))
            if rt or rdoi:
                refs.append({"title": rt[:160], "doi": rdoi})
        authors = []
        for au in (msg.get("author") or []):
            if not isinstance(au, dict):
                continue
            fam, giv = bs._clean_text(au.get("family")), bs._clean_text(au.get("given"))
            if fam and giv:
                authors.append(f"{fam}, {giv}")
            elif fam or giv:
                authors.append(fam or giv)
        return {
            "doi": norm,
            "title": title,
            "authors": " and ".join(authors),
            "venue": venue,
            "type": bs._clean_text(msg.get("type")).lower(),
            "year": year,
            "publication_date": pub_date[:10],
            "volume": bs._clean_text(msg.get("volume")),
            "issue": bs._clean_text(msg.get("issue")),
            "page": bs._clean_text(msg.get("page")),
            "url": bs._clean_text(msg.get("URL")) or f"https://doi.org/{norm}",
            "references": refs,
        }
    except Exception:  # noqa: BLE001
        return None


def search_openreview_forum(title: str, authors: str = "") -> dict[str, Any] | None:
    """Query public OpenReview API v2 /notes/search?source=forum (no auth required)."""
    clean_t = bs._clean_text(title)
    if not clean_t:
        return None
    try:
        data = _get_json(
            "https://api2.openreview.net/notes/search",
            params={"term": clean_t[:220], "source": "forum", "limit": 5},
            min_interval=0.25,
            timeout=12,
            max_retries=1,
        )
        notes = data.get("notes") or []
    except Exception:  # noqa: BLE001
        return None

    def _val(c: dict[str, Any], key: str) -> Any:
        v = c.get(key)
        return v.get("value") if isinstance(v, dict) else v

    best: dict[str, Any] | None = None
    best_score = 0.0
    for n in notes:
        if not isinstance(n, dict):
            continue
        c = n.get("content") or {}
        nt = bs._clean_text(_val(c, "title"))
        if not nt:
            continue
        sim = _title_similarity(clean_t, nt)
        nau = _val(c, "authors") or []
        au_ov = _author_overlap(authors, nau) if (authors and nau) else 1.0
        if sim < 0.72 and not (sim >= 0.50 and au_ov >= 0.60):
            continue
        venue = bs._clean_text(_val(c, "venue"))
        venueid = bs._clean_text(_val(c, "venueid"))
        # Prefer peer-reviewed conference forums over CoRR mirrors
        bonus = 0.2 if (venue and "corr" not in venue.lower() and "dblp.org/journals/corr" not in venueid.lower()) else 0.0
        score = sim + bonus
        if score > best_score:
            best_score = score
            v_norm, tier = _canonical_venue(venue)
            is_corr = "corr" in venue.lower() or "dblp.org/journals/corr" in venueid.lower()
            is_withdrawn = "withdrawn" in venue.lower() or "withdrawn" in venueid.lower()
            is_rejected = "rejected" in venue.lower() or "rejected" in venueid.lower()
            best = {
                "forum_id": bs._clean_text(n.get("forum") or n.get("id")),
                "forum_url": f"https://openreview.net/forum?id={bs._clean_text(n.get('forum') or n.get('id'))}",
                "title": nt,
                "authors": nau,
                "venue": venue,
                "venue_normalized": v_norm,
                "venueid": venueid,
                "tier": tier,
                "year": _extract_year_from_venue(venue) or _extract_year_from_venue(venueid),
                "is_corr_mirror": is_corr,
                "is_withdrawn": is_withdrawn,
                "is_rejected": is_rejected,
                "bibtex": bs._clean_text(_val(c, "_bibtex")),
            }
    return best


# ---------------------------------------------------------------------------
# Paid API Boosters (Parallel REST, Exa REST, Optional Firecrawl Rescue)
# ---------------------------------------------------------------------------

def _paid_parallel_search(query: str, objective: str, budget: PaidBudgetTracker, max_results: int = 6) -> list[dict[str, Any]]:
    if not budget.allow_paid or budget.searches_used >= budget.max_searches:
        return []
    for key in budget.parallel_keys:
        if key in budget.disabled_keys:
            continue
        budget.searches_used += 1
        code, data, err = _http_post_json(
            "https://api.parallel.ai/v1/search",
            {
                "objective": objective[:600],
                "search_queries": [query[:180]],
                "mode": "fast",
                "max_chars_total": 4500,
                "advanced_settings": {"max_results": max_results},
            },
            headers={"x-api-key": key},
            timeout=12,
            min_interval=0.15,
        )
        if code in (401, 402, 403):
            budget.disabled_keys.add(key)
            budget.record("parallel_search", f"http_{code}", err)
            continue
        if code == 200 and isinstance(data, dict):
            rows = data.get("results") or []
            budget.record("parallel_search", "ok", f"{len(rows)} hits")
            return rows
        budget.record("parallel_search", f"http_{code}", err)
        break
    return []


def _paid_exa_search(query: str, budget: PaidBudgetTracker, include_domains: list[str] | None = None, num_results: int = 6) -> list[dict[str, Any]]:
    if not budget.allow_paid or budget.searches_used >= budget.max_searches:
        return []
    for key in budget.exa_keys:
        if key in budget.disabled_keys:
            continue
        budget.searches_used += 1
        body: dict[str, Any] = {
            "query": query[:600],
            "type": "auto",
            "numResults": num_results,
            "contents": {"highlights": {"numSentences": 3, "highlightsPerUrl": 2}},
        }
        if include_domains:
            body["includeDomains"] = include_domains[:8]
        code, data, err = _http_post_json(
            "https://api.exa.ai/search",
            body,
            headers={"x-api-key": key},
            timeout=12,
            min_interval=0.15,
        )
        if code in (401, 402, 403):
            budget.disabled_keys.add(key)
            budget.record("exa_search", f"http_{code}", err)
            continue
        if code == 200 and isinstance(data, dict):
            rows = data.get("results") or []
            budget.record("exa_search", "ok", f"{len(rows)} hits")
            return rows
        budget.record("exa_search", f"http_{code}", err)
        break
    return []


def _paid_extract_pages(urls: list[str], objective: str, budget: PaidBudgetTracker) -> list[dict[str, Any]]:
    """Extract clean markdown/full content using Parallel /extract -> Exa /contents -> Firecrawl."""
    clean_urls = [u for u in dict.fromkeys(urls) if u.startswith(("http://", "https://"))][:3]
    if not clean_urls or not budget.allow_paid or budget.extracts_used >= budget.max_extracts:
        return []

    for key in budget.parallel_keys:
        if key in budget.disabled_keys:
            continue
        budget.extracts_used += 1
        code, data, err = _http_post_json(
            "https://api.parallel.ai/v1beta/extract",
            {
                "urls": clean_urls,
                "excerpts": True,
                "full_content": True,
                "objective": objective[:200],
            },
            headers={"x-api-key": key, "parallel-beta": PARALLEL_BETA_HEADER},
            timeout=15,
            min_interval=0.15,
        )
        if code in (401, 402, 403):
            budget.disabled_keys.add(key)
            budget.record("parallel_extract", f"http_{code}", err)
            continue
        if code == 200 and isinstance(data, dict):
            rows = data.get("results") or []
            out = []
            for r in rows:
                txt = bs._clean_text(r.get("full_content")) if False else (r.get("full_content") or "\n".join(r.get("excerpts") or [])).strip()
                if len(txt) >= 400:
                    out.append({"url": r.get("url", ""), "title": r.get("title", ""), "text": txt, "transport": "parallel_extract"})
            if out:
                budget.record("parallel_extract", "ok", f"{len(out)} pages")
                return out
            budget.record("parallel_extract", "empty_extract", f"{len(rows)} raw rows <400c")
            break
        budget.record("parallel_extract", f"http_{code}", err)
        break

    if budget.extracts_used < budget.max_extracts:
        for key in budget.exa_keys:
            if key in budget.disabled_keys:
                continue
            budget.extracts_used += 1
            code, data, err = _http_post_json(
                "https://api.exa.ai/contents",
                {"urls": clean_urls, "text": {"maxCharacters": 28000}, "livecrawl": "fallback"},
                headers={"x-api-key": key},
                timeout=15,
                min_interval=0.15,
            )
            if code in (401, 402, 403):
                budget.disabled_keys.add(key)
                budget.record("exa_contents", f"http_{code}", err)
                continue
            if code == 200 and isinstance(data, dict):
                rows = data.get("results") or []
                out = []
                for r in rows:
                    txt = (r.get("text") or "").strip()
                    if len(txt) >= 400:
                        out.append({"url": r.get("url", ""), "title": r.get("title", ""), "text": txt, "transport": "exa_contents"})
                if out:
                    budget.record("exa_contents", "ok", f"{len(out)} pages")
                    return out
                budget.record("exa_contents", "empty_extract", f"{len(rows)} raw rows <400c")
                break
            budget.record("exa_contents", f"http_{code}", err)
            break

    return []


def _discover_conference_via_paid(title: str, arxiv_id: str, authors: str, budget: PaidBudgetTracker) -> dict[str, Any] | None:
    """Detect non-OpenReview / newly posted conference acceptance via Parallel or Exa."""
    if not budget.has_paid_search():
        return None
    q_parts = [f'"{title[:100]}"']
    if arxiv_id:
        q_parts.append(arxiv_id)
    q_str = " ".join(q_parts)
    objective = (
        f"Check if the paper '{title[:120]}' (arXiv:{arxiv_id}) was accepted or published at a peer-reviewed "
        "conference or journal (NeurIPS, ICML, ICLR, CVPR, ACL, EMNLP, AAAI, KDD) or has an official project/GitHub acceptance banner."
    )
    hits = _paid_parallel_search(q_str, objective, budget, max_results=6)
    if not hits:
        hits = _paid_exa_search(q_str, budget, include_domains=_AUTHORITATIVE_DOMAINS, num_results=6)

    conf_patterns = [
        (r"neurips\.cc/virtual/(\d{4})/[^/]+/(oral|spotlight|poster)/", "NeurIPS"),
        (r"iclr\.cc/virtual/(\d{4})/[^/]+/(oral|spotlight|poster)/", "ICLR"),
        (r"icml\.cc/virtual/(\d{4})/[^/]+/(oral|spotlight|poster)/", "ICML"),
        (r"openaccess\.thecvf\.com/content/([A-Z]+)(\d{4})/", None),
        (r"aclanthology\.org/(\d{4})\.([a-z0-9-]+)\.", "ACL Anthology"),
        (r"proceedings\.mlr\.press/v(\d+)/", "PMLR"),
    ]
    for h in hits:
        url = bs._clean_text(h.get("url"))
        htitle = bs._clean_text(h.get("title"))
        snippets = " ".join(h.get("excerpts") or h.get("highlights") or [])
        combined = f"{htitle} {snippets}"
        if arxiv_id not in combined and _title_similarity(title, htitle) < 0.65 and bs._normalize_title(title)[:24] not in bs._normalize_title(combined):
            continue
        for pat, cname in conf_patterns:
            m = re.search(pat, url, re.IGNORECASE)
            if m:
                if cname is None:
                    v_str = f"{m.group(1).upper()} {m.group(2)}"
                    yr = m.group(2)
                    tier = ""
                elif cname in ("NeurIPS", "ICLR", "ICML"):
                    yr = m.group(1)
                    tier = m.group(2).capitalize()
                    v_str = f"{cname} {yr} ({tier})"
                elif cname == "ACL Anthology":
                    yr = m.group(1)
                    track = m.group(2).split("-")[0].upper()
                    tier = ""
                    v_str = f"{track} {yr}"
                else:
                    yr = _extract_year_from_venue(combined)
                    tier = ""
                    v_str = f"{cname} v{m.group(1)}"
                return {"venue": v_str, "year": yr, "tier": tier, "evidence_url": url, "source": "paid_web_conference_page"}
        # Check GitHub / project pages for explicit acceptance text
        if "github.com" in url.lower() or "github.io" in url.lower():
            acc = _parse_arxiv_comment_acceptance(snippets)
            if acc and (arxiv_id in combined or _author_overlap(authors, combined) >= 0.3):
                return {"venue": acc["venue"], "year": acc.get("year", ""), "tier": acc.get("tier", ""), "evidence_url": url, "source": "paid_web_repo_banner"}
    return None


def _discover_preprint_via_paid(title: str, authors: str, budget: PaidBudgetTracker) -> dict[str, str]:
    """Reverse paid rescue to find an arXiv/bioRxiv/medRxiv/OpenReview precursor."""
    if not budget.has_paid_search():
        return {}
    q_str = f'"{title[:110]}" (site:arxiv.org OR site:biorxiv.org OR site:medrxiv.org OR site:openreview.net)'
    hits = _paid_parallel_search(
        q_str,
        f"Find arXiv, bioRxiv, medRxiv preprint or OpenReview submission matching '{title[:120]}'.",
        budget,
        max_results=5,
    )
    if not hits:
        hits = _paid_exa_search(q_str, budget, include_domains=["arxiv.org", "biorxiv.org", "medrxiv.org", "openreview.net"], num_results=5)
    for h in hits:
        url = bs._clean_text(h.get("url"))
        htitle = bs._clean_text(h.get("title"))
        snippets = " ".join(h.get("excerpts") or h.get("highlights") or [])
        if _title_similarity(title, htitle) < 0.65 and bs._normalize_title(title)[:24] not in bs._normalize_title(snippets):
            continue
        aid, _ = _clean_arxiv_id(url)
        if aid:
            return {"arxiv_id": aid, "evidence_url": url}
        dm = re.search(r"(10\.(?:1101|64898)/[0-9.]+)", url + " " + snippets)
        if dm:
            return {"preprint_doi": bs._normalize_doi(dm.group(1)), "evidence_url": url}
        om = re.search(r"openreview\.net/forum\?id=([A-Za-z0-9_-]+)", url)
        if om:
            return {"openreview_id": om.group(1), "evidence_url": url}
    return {}


# ---------------------------------------------------------------------------
# Full-Text Structural Parsers & Diff Engine (Zero-Dep HTML / TeX / XML / MD)
# ---------------------------------------------------------------------------

class _ArxivHtmlStructParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[str] = []
        self.captions: list[str] = []
        self.bibitems: list[str] = []
        self.abstract: str = ""
        self.conclusion_text: str = ""
        self._in_heading = False
        self._heading_buf: list[str] = []
        self._in_caption = False
        self._cap_buf: list[str] = []
        self._in_bib = False
        self._bib_buf: list[str] = []
        self._in_abs = False
        self._abs_buf: list[str] = []
        self._capture_conclusion = False
        self._conc_buf: list[str] = []
        self._annotation_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = (attr_map.get("class") or "").lower()
        if tag == "annotation":
            self._annotation_depth += 1
            return
        if tag in ("h2", "h3", "h4"):
            self._in_heading = True
            self._heading_buf = []
        elif tag == "figcaption":
            self._in_caption = True
            self._cap_buf = []
        elif tag == "li" and "ltx_bibitem" in cls:
            self._in_bib = True
            self._bib_buf = []
        elif "ltx_abstract" in cls and tag in ("div", "section"):
            self._in_abs = True
            self._abs_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "annotation":
            self._annotation_depth = max(0, self._annotation_depth - 1)
            return
        if tag in ("h2", "h3", "h4") and self._in_heading:
            self._in_heading = False
            h = bs._clean_text("".join(self._heading_buf))
            h = re.sub(r"^(?:\d+(?:\.\d+)*|[A-Z](?:\.\d+)*)\s+", "", h).strip()
            if h and h.lower() not in ("abstract", "references", "bibliography", "contents") and len(h) <= 120:
                self.sections.append(h)
                low = h.lower()
                self._capture_conclusion = any(k in low for k in ("conclusion", "limitation", "discussion", "broader impact"))
        elif tag == "figcaption" and self._in_caption:
            self._in_caption = False
            c = bs._clean_text("".join(self._cap_buf))
            if c:
                self.captions.append(c[:220])
        elif tag == "li" and self._in_bib:
            self._in_bib = False
            b = bs._clean_text("".join(self._bib_buf))
            b = re.sub(r"\s*(?:External Links:|Cited by:).*$", "", b).strip()
            if b:
                self.bibitems.append(b[:220])
        elif self._in_abs and tag in ("div", "section"):
            self._in_abs = False
            txt = bs._clean_text("".join(self._abs_buf))
            txt = re.sub(r"^Abstract\s*", "", txt, flags=re.IGNORECASE)
            if len(txt) > len(self.abstract):
                self.abstract = txt

    def handle_data(self, data: str) -> None:
        if self._annotation_depth > 0:
            return
        if self._in_heading:
            self._heading_buf.append(data)
        if self._in_caption:
            self._cap_buf.append(data)
        if self._in_bib:
            self._bib_buf.append(data)
        if self._in_abs:
            self._abs_buf.append(data)
        if self._capture_conclusion and not self._in_heading and len("".join(self._conc_buf)) < 4000:
            self._conc_buf.append(data)

    def finalize(self) -> dict[str, Any]:
        self.conclusion_text = bs._clean_text("".join(self._conc_buf))[:2500]
        return {
            "source_kind": "arxiv_html",
            "sections": self.sections,
            "captions": self.captions,
            "bibitems": self.bibitems,
            "abstract": self.abstract,
            "conclusion_text": self.conclusion_text,
        }


def _strip_tex_braces(text: str) -> str:
    s = re.sub(r"\\(?:textbf|textit|emph|texttt|textrm|mathrm|underline)\{([^{}]*)\}", r"\1", text)
    s = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"[{}~]", " ", s)
    return bs._clean_text(s)


def _parse_tex_bundle(raw_bytes: bytes) -> dict[str, Any]:
    """Parse arXiv tar.gz or single gzipped .tex/.bbl source without external libs."""
    texts: list[tuple[str, str]] = []
    if len(raw_bytes) > MAX_EPRINT_BYTES:
        return {}
    try:
        with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile() or member.size > 3 * 1024 * 1024:
                    continue
                if member.name.lower().endswith((".tex", ".bbl")):
                    fobj = tf.extractfile(member)
                    if fobj:
                        texts.append((member.name.lower(), fobj.read().decode("utf-8", errors="replace")))
    except tarfile.TarError:
        try:
            plain = gzip.decompress(raw_bytes).decode("utf-8", errors="replace")
            texts.append(("main.tex", plain))
        except Exception:  # noqa: BLE001
            plain = raw_bytes.decode("utf-8", errors="replace")
            if "\\begin{document}" in plain or "\\section" in plain:
                texts.append(("main.tex", plain))
    if not texts:
        return {}

    tex_all = "\n".join(re.sub(r"(?m)(?<!\\)%.*$", "", txt) for name, txt in texts if name.endswith(".tex"))
    bbl_all = "\n".join(txt for name, txt in texts if name.endswith(".bbl"))

    sections = [_strip_tex_braces(m.group(1)) for m in re.finditer(r"\\(?:sub)?section\*?\{([^{}]{2,120})\}", tex_all)]
    captions = [_strip_tex_braces(m.group(1))[:220] for m in re.finditer(r"\\caption(?:\[[^\]]*\])?\{([^{}]{4,400})\}", tex_all)]
    abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex_all, re.DOTALL)
    abstract = _strip_tex_braces(abs_m.group(1)) if abs_m else ""

    bibitems: list[str] = []
    if bbl_all:
        for bm in re.finditer(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}(.*?)(?=\\bibitem|\\end\{thebibliography\})", bbl_all, re.DOTALL):
            item_txt = _strip_tex_braces(bm.group(2))
            if item_txt:
                bibitems.append(f"[{bm.group(1)}] {item_txt[:180]}")
    if not bibitems:
        cites = []
        for cm in re.finditer(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}", tex_all):
            for key in cm.group(1).split(","):
                k = key.strip()
                if k and k not in cites:
                    cites.append(k)
        bibitems = cites

    return {
        "source_kind": "arxiv_tex",
        "sections": [s for s in sections if s],
        "captions": [c for c in captions if c],
        "bibitems": bibitems,
        "abstract": abstract,
        "conclusion_text": "",
    }


def _fetch_arxiv_version_struct(arxiv_id: str, version_str: str) -> dict[str, Any]:
    ver = version_str or "v1"
    # Try fast HTML5 first
    try:
        raw_html = bs._http_get(f"https://arxiv.org/html/{arxiv_id}{ver}", min_interval=0.6, timeout=12, max_retries=0)
        if len(raw_html) <= 6 * 1024 * 1024:
            parser = _ArxivHtmlStructParser()
            parser.feed(raw_html.decode("utf-8", errors="replace"))
            res = parser.finalize()
            if res["sections"] or res["captions"] or res["bibitems"]:
                return res
    except Exception:  # noqa: BLE001
        pass
    # Fallback to e-print LaTeX source
    try:
        raw_src = bs._http_get(f"https://arxiv.org/e-print/{arxiv_id}{ver}", min_interval=1.0, timeout=18, max_retries=0)
        return _parse_tex_bundle(raw_src)
    except Exception:  # noqa: BLE001
        return {}


def _parse_jats_xml_struct(raw_xml: bytes, source_kind: str) -> dict[str, Any]:
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError:
        return {}
    sections = []
    for sec in root.findall(".//body//sec/title"):
        t = bs._clean_text("".join(sec.itertext()))
        if t and len(t) <= 120:
            sections.append(t)
    captions = []
    for cap in root.findall(".//table-wrap/caption") + root.findall(".//fig/caption"):
        t = bs._clean_text("".join(cap.itertext()))
        if t:
            captions.append(t[:220])
    bibitems = []
    for ref in root.findall(".//ref-list/ref"):
        t = bs._clean_text("".join(ref.itertext()))
        if t:
            bibitems.append(t[:220])
    abs_el = root.find(".//abstract")
    abstract = bs._clean_text("".join(abs_el.itertext())) if abs_el is not None else ""
    return {
        "source_kind": source_kind,
        "sections": sections,
        "captions": captions,
        "bibitems": bibitems,
        "abstract": abstract,
        "conclusion_text": "",
    }


def _parse_markdown_struct(md_text: str, source_kind: str) -> dict[str, Any]:
    sections = []
    for m in re.finditer(r"(?m)^#{1,3}\s+(.{2,110})$", md_text):
        h = bs._clean_text(re.sub(r"[#*_`]+", "", m.group(1)))
        if h and h.lower() not in ("references", "bibliography", "abstract"):
            sections.append(h)
    captions = []
    for m in re.finditer(r"(?im)^(?:Table|Figure|Fig\.)\s+\d+[:.\s].{8,200}$", md_text):
        captions.append(bs._clean_text(m.group(0))[:220])
    bibitems = []
    ref_m = re.search(r"(?im)^#{1,3}\s*References\b(.*)$", md_text, re.DOTALL)
    if ref_m:
        for line in ref_m.group(1).splitlines()[:150]:
            s = bs._clean_text(line)
            if len(s) >= 25:
                bibitems.append(s[:220])
    return {
        "source_kind": source_kind,
        "sections": sections[:40],
        "captions": captions[:30],
        "bibitems": bibitems[:120],
        "abstract": "",
        "conclusion_text": "",
    }


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _compute_structural_diff(
    v1_struct: dict[str, Any],
    vf_struct: dict[str, Any],
    v1_title: str,
    vf_title: str,
    v1_abs: str,
    vf_abs: str,
    v1_refs_fallback: list[str] | None = None,
    vf_refs_fallback: list[str] | None = None,
) -> dict[str, Any]:
    title_changed = bool(v1_title and vf_title and bs._normalize_title(v1_title) != bs._normalize_title(vf_title))

    # Word-level abstract delta summary
    abs_changes: list[str] = []
    if v1_abs and vf_abs and bs._clean_text(v1_abs) != bs._clean_text(vf_abs):
        w1 = v1_abs.split()
        wf = vf_abs.split()
        sm = difflib.SequenceMatcher(None, w1, wf)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "replace" and (i2 - i1 >= 2 or j2 - j1 >= 2):
                old_seg = " ".join(w1[i1:min(i2, i1 + 14)])
                new_seg = " ".join(wf[j1:min(j2, j1 + 14)])
                abs_changes.append(f'"{old_seg}…" -> "{new_seg}…"')
            elif tag == "insert" and j2 - j1 >= 4:
                abs_changes.append(f'+新增: "{" ".join(wf[j1:min(j2, j1 + 16)])}…"')
            elif tag == "delete" and i2 - i1 >= 4:
                abs_changes.append(f'-删去: "{" ".join(w1[i1:min(i2, i1 + 16)])}…"')
            if len(abs_changes) >= 4:
                break

    sec1 = v1_struct.get("sections") or []
    secf = vf_struct.get("sections") or []
    sec1_keys = {_norm_key(s) for s in sec1 if _norm_key(s)}
    secf_keys = {_norm_key(s) for s in secf if _norm_key(s)}
    sections_added_all = [s for s in secf if _norm_key(s) and _norm_key(s) not in sec1_keys]
    sections_removed_all = [s for s in sec1 if _norm_key(s) and _norm_key(s) not in secf_keys]
    sections_added = sections_added_all[:12]
    sections_removed = sections_removed_all[:8]

    cap1 = v1_struct.get("captions") or []
    capf = vf_struct.get("captions") or []
    cap1_keys = {_norm_key(c)[:45] for c in cap1 if _norm_key(c)}
    capf_keys = {_norm_key(c)[:45] for c in capf if _norm_key(c)}
    captions_added_all = [c for c in capf if _norm_key(c)[:45] not in cap1_keys]
    captions_removed_all = [c for c in cap1 if _norm_key(c)[:45] not in capf_keys]
    captions_added = captions_added_all[:10]

    bib1 = v1_struct.get("bibitems") or (v1_refs_fallback or [])
    bibf = vf_struct.get("bibitems") or (vf_refs_fallback or [])
    bib1_keys = {_norm_key(b)[:50] for b in bib1 if _norm_key(b)}
    bibf_keys = {_norm_key(b)[:50] for b in bibf if _norm_key(b)}
    added_refs_all = [b for b in bibf if _norm_key(b)[:50] not in bib1_keys]
    removed_refs_all = [b for b in bib1 if _norm_key(b)[:50] not in bibf_keys]
    added_refs = added_refs_all[:15]

    has_fulltext_both = bool((sec1 or cap1) and (secf or capf))
    has_observable_delta = bool(
        title_changed
        or abs_changes
        or has_fulltext_both
        or added_refs_all
        or removed_refs_all
    )
    return {
        "has_fulltext_diff": has_fulltext_both,
        "has_observable_delta": has_observable_delta,
        "v1_source_kind": v1_struct.get("source_kind") or "metadata_only",
        "final_source_kind": vf_struct.get("source_kind") or "metadata_only",
        "title_changed": title_changed,
        "abstract_changed": bool(abs_changes),
        "abstract_diff_snippets": abs_changes,
        "sections_v1_count": len(sec1),
        "sections_final_count": len(secf),
        "sections_added_total": len(sections_added_all),
        "sections_removed_total": len(sections_removed_all),
        "sections_added": sections_added,
        "sections_removed": sections_removed,
        "captions_v1_count": len(cap1),
        "captions_final_count": len(capf),
        "captions_added_total": len(captions_added_all),
        "captions_removed_total": len(captions_removed_all),
        "captions_added": captions_added,
        "refs_v1_count": len(bib1),
        "refs_final_count": len(bibf),
        "refs_added_total": len(added_refs_all),
        "refs_removed_total": len(removed_refs_all),
        "added_references": added_refs,
    }


def _extract_verified_reviews(forum_url: str, budget: PaidBudgetTracker) -> tuple[str, list[str], str]:
    """Attempt to extract real public peer-review excerpts via Parallel/Exa."""
    if not forum_url or not budget.has_paid_extract():
        return "inferred_from_diff", [], ""
    pages = _paid_extract_pages(
        [forum_url],
        "Extract official reviewer weaknesses, questions, soundness ratings, author rebuttals, and acceptance decision.",
        budget,
    )
    if not pages:
        return "inferred_from_diff", [], ""
    text = pages[0]["text"]
    low = text.lower()
    marker_hits = sum(1 for m in _REVIEW_MARKERS if m in low)
    if len(text) < 600 or marker_hits < 2:
        return "inferred_from_diff", [], ""

    excerpts: list[str] = []
    # Extract sections near Weaknesses / Questions / Official Comment / Decision
    for pat in (
        r"(?:Weaknesses|Strengths And Weaknesses)[:\s*]+(.{60,850})",
        r"(?:Questions|Questions For Authors)[:\s*]+(.{60,750})",
        r"(?:Author Rebuttal|Response to Reviewer|Meta Review|Decision)[:\s*]+(.{60,750})",
    ):
        for m in re.finditer(pat, text, re.IGNORECASE | re.DOTALL):
            seg = bs._clean_text(re.sub(r"\*{1,2}", "", m.group(0)))[:880]
            if seg and seg not in excerpts:
                excerpts.append(seg)
            if len(excerpts) >= 4:
                break
        if len(excerpts) >= 4:
            break
    if not excerpts:
        # Fallback: take chunks around reviewer mentions
        for m in re.finditer(r"Official Review.{0,800}", text, re.IGNORECASE | re.DOTALL):
            excerpts.append(bs._clean_text(re.sub(r"\*{1,2}", "", m.group(0)))[:880])
            if len(excerpts) >= 3:
                break
    if not excerpts:
        return "inferred_from_diff", [], ""
    return "verified_review_record", excerpts[:4], pages[0]["transport"]


# ---------------------------------------------------------------------------
# Unified Lineage Resolver (Batch Metadata + Deep Diff + Review Forensics)
# ---------------------------------------------------------------------------

def _days_between(d1: str, d2: str) -> int | None:
    try:
        dt1 = dt.date.fromisoformat(d1[:10])
        dt2 = dt.date.fromisoformat(d2[:10])
        return max(0, (dt2 - dt1).days)
    except Exception:  # noqa: BLE001
        return None


def resolve_papers(
    parsed_inputs: list[dict[str, Any]],
    *,
    budget: PaidBudgetTracker,
    deep_diff: bool = True,
    max_deep_pairs: int = 6,
) -> list[dict[str, Any]]:
    # Phase 1: Reverse lookup for non-preprint inputs that lack arXiv/preprint DOI
    biorxiv_cache: dict[str, dict[str, Any]] = {}
    oa_title_cache: dict[int, dict[str, Any]] = {}
    or_cache: dict[int, dict[str, Any]] = {}

    # Query OpenAlex & S2 in batch for known DOIs / arXiv IDs first
    seed_dois = []
    seed_s2_ids = []
    for p in parsed_inputs:
        if p["doi"]:
            seed_dois.append(p["doi"])
            seed_s2_ids.append(f"DOI:{p['doi']}")
        if p["arxiv_id"]:
            seed_dois.append(f"10.48550/arxiv.{p['arxiv_id']}")
            seed_s2_ids.append(f"ARXIV:{p['arxiv_id']}")
        if p["pmid"]:
            seed_s2_ids.append(f"PMID:{p['pmid']}")

    oa_map = fetch_openalex_batch(seed_dois)
    s2_map = fetch_s2_batch(seed_s2_ids)

    # Phase 1b: For reverse items or title-only inputs, bridge via OpenAlex title / bioRxiv pubs / OpenReview / arXiv reverse
    for idx, p in enumerate(parsed_inputs):
        oa_hit = oa_map.get(p["doi"]) or oa_map.get(f"arxiv:{p['arxiv_id']}")
        s2_hit = s2_map.get(f"ARXIV:{p['arxiv_id']}") or s2_map.get(f"DOI:{p['doi']}") or s2_map.get(f"PMID:{p['pmid']}")

        if not oa_hit and p["title"]:
            oa_hit = search_openalex_by_title(p["title"], p["authors"])
            if oa_hit:
                oa_title_cache[idx] = oa_hit
                if oa_hit["doi"]:
                    p["doi"] = p["doi"] or oa_hit["doi"]
                if oa_hit["arxiv_id"]:
                    p["arxiv_id"] = p["arxiv_id"] or oa_hit["arxiv_id"]

        if s2_hit and s2_hit.get("arxiv_id") and not p["arxiv_id"]:
            p["arxiv_id"] = s2_hit["arxiv_id"]
        if oa_hit and oa_hit.get("arxiv_id") and not p["arxiv_id"]:
            p["arxiv_id"] = oa_hit["arxiv_id"]
        if not p["title"]:
            p["title"] = (oa_hit or {}).get("title") or (s2_hit or {}).get("title") or ""
        if not p["authors"]:
            p["authors"] = (oa_hit or {}).get("authors") or (s2_hit or {}).get("authors") or ""

        # Check bioRxiv / medRxiv forward or reverse
        if p["doi"].startswith(("10.1101/", "10.64898/")):
            binfo = fetch_biorxiv_lineage(p["doi"], is_preprint_doi=True)
            if binfo:
                biorxiv_cache[p["doi"]] = binfo
        elif p["doi"] and not p["arxiv_id"] and not p["doi"].startswith("10.48550/"):
            binfo = fetch_biorxiv_lineage(p["doi"], is_preprint_doi=False)
            if binfo and binfo.get("preprint_doi"):
                biorxiv_cache[p["doi"]] = binfo

        # If reverse CS / general paper still has no arXiv ID, run 2-stage arXiv reverse lookup & OpenReview lookup
        if p["title"]:
            or_hit = search_openreview_forum(p["title"], p["authors"])
            if or_hit:
                or_cache[idx] = or_hit
        if not p["arxiv_id"] and p["title"] and p["doi"] not in biorxiv_cache:
            arx_rev = search_arxiv_reverse(p["title"], p["authors"])
            if arx_rev and arx_rev.get("arxiv_id"):
                p["arxiv_id"] = arx_rev["arxiv_id"]

    # Phase 2: Batch-fetch all discovered arXiv IDs (latest + v1!) and re-enrich OpenAlex/S2 for newly discovered IDs
    all_arxiv_ids = [p["arxiv_id"] for p in parsed_inputs if p["arxiv_id"]]
    arxiv_map = fetch_arxiv_batch(all_arxiv_ids)

    extra_dois = []
    extra_s2 = []
    for p in parsed_inputs:
        aid = p["arxiv_id"]
        if aid and f"arxiv:{aid}" not in oa_map:
            extra_dois.append(f"10.48550/arxiv.{aid}")
        if aid and f"ARXIV:{aid}" not in s2_map:
            extra_s2.append(f"ARXIV:{aid}")
        binfo = biorxiv_cache.get(p["doi"])
        if binfo and binfo.get("published_doi"):
            extra_dois.append(binfo["published_doi"])
            extra_s2.append(f"DOI:{binfo['published_doi']}")
    if extra_dois:
        oa_map.update(fetch_openalex_batch(extra_dois))
    if extra_s2:
        s2_map.update(fetch_s2_batch(extra_s2))

    # Phase 3: Assemble lineage & trigger Crossref + Paid Boost only where needed
    resolved_records: list[dict[str, Any]] = []
    deep_used = 0

    for idx, p in enumerate(parsed_inputs):
        aid = p["arxiv_id"]
        arx_bundle = arxiv_map.get(aid) or {}
        arx_latest = arx_bundle.get("latest")
        arx_v1 = arx_bundle.get("v1") or arx_latest

        oa_hit = oa_map.get(p["doi"]) or oa_map.get(f"arxiv:{aid}") or oa_title_cache.get(idx)
        s2_hit = s2_map.get(f"ARXIV:{aid}") or s2_map.get(f"DOI:{p['doi']}") or s2_map.get(f"PMID:{p['pmid']}")
        binfo = biorxiv_cache.get(p["doi"])
        or_hit = or_cache.get(idx)

        # Ensure OpenReview check if arXiv gave us the title when input was only an arXiv ID
        title_for_or = (arx_latest or {}).get("title") or (oa_hit or {}).get("title") or (s2_hit or {}).get("title") or p["title"]
        authors_for_or = (arx_latest or {}).get("authors") or (oa_hit or {}).get("authors") or (s2_hit or {}).get("authors") or p["authors"]
        if not or_hit and title_for_or:
            or_hit = search_openreview_forum(title_for_or, authors_for_or)

        # Reverse paid rescue if paper had no preprint discovered yet
        if not aid and not binfo and title_for_or and p["direction"] == "reverse":
            paid_pre = _discover_preprint_via_paid(title_for_or, authors_for_or, budget)
            if paid_pre.get("arxiv_id"):
                aid = paid_pre["arxiv_id"]
                p["arxiv_id"] = aid
                arx_map_one = fetch_arxiv_batch([aid])
                arx_bundle = arx_map_one.get(aid) or {}
                arx_latest = arx_bundle.get("latest")
                arx_v1 = arx_bundle.get("v1") or arx_latest
            elif paid_pre.get("preprint_doi"):
                b_rev = fetch_biorxiv_lineage(paid_pre["preprint_doi"], is_preprint_doi=True)
                if b_rev:
                    binfo = b_rev

        # Determine formal publication & venue signals (prioritizing strong IDs -> Crossref -> OpenAlex -> S2 -> OpenReview -> arXiv comment -> Paid)
        formal_doi = ""
        formal_venue = ""
        formal_year = ""
        formal_date = ""
        formal_url = ""
        formal_tier = ""
        is_retracted = bool((oa_hit or {}).get("is_retracted"))

        if binfo and binfo.get("published_doi"):
            formal_doi = binfo["published_doi"]
            formal_venue = binfo.get("published_journal") or ""
            formal_date = binfo.get("published_date") or ""
            formal_year = bs._extract_year(formal_date)
        if oa_hit and oa_hit.get("published_locs"):
            ploc = oa_hit["published_locs"][0]
            if not formal_doi:
                formal_doi = ploc.get("doi") or (oa_hit["doi"] if oa_hit["doi"] and not oa_hit["doi"].startswith("10.48550/") else "")
            if not formal_venue:
                formal_venue = ploc.get("venue") or oa_hit.get("primary_venue") or ""
            if not formal_url:
                formal_url = ploc.get("url") or (f"https://doi.org/{formal_doi}" if formal_doi else "")
            formal_year = formal_year or oa_hit.get("year") or ""
            formal_date = formal_date or oa_hit.get("publication_date") or ""
        elif oa_hit and oa_hit.get("doi") and not oa_hit["doi"].startswith(("10.48550/", "10.1101/", "10.64898/")) and oa_hit.get("type") in ("article", "conference-paper", "proceedings-article", "book-chapter"):
            formal_doi = formal_doi or oa_hit["doi"]
            formal_venue = formal_venue or oa_hit.get("primary_venue") or ""
            formal_year = formal_year or oa_hit.get("year") or ""
            formal_date = formal_date or oa_hit.get("publication_date") or ""
            formal_url = formal_url or oa_hit.get("primary_url") or f"https://doi.org/{formal_doi}"

        if arx_latest and arx_latest.get("doi") and not arx_latest["doi"].startswith("10.48550/"):
            formal_doi = formal_doi or arx_latest["doi"]
        if arx_latest and arx_latest.get("journal_ref") and not formal_venue:
            formal_venue = arx_latest["journal_ref"]

        # Crossref authoritative verification for non-arXiv DOI (calibrates year, volume, pages)
        cr_hit = fetch_crossref_work(formal_doi or (p["doi"] if not p["doi"].startswith(("10.48550/", "10.1101/", "10.64898/")) else ""))
        if cr_hit:
            if not formal_doi:
                formal_doi = cr_hit["doi"]
            if cr_hit.get("venue"):
                formal_venue = cr_hit["venue"]
            if cr_hit.get("year"):
                formal_year = cr_hit["year"]
            if cr_hit.get("publication_date"):
                formal_date = cr_hit["publication_date"]
            if cr_hit.get("url"):
                formal_url = formal_url or cr_hit["url"]

        # Semantic Scholar formal venue (with mandatory year calibration!)
        if s2_hit and s2_hit.get("venue") and not any(x in s2_hit["venue"].lower() for x in ("arxiv", "biorxiv", "medrxiv")):
            s2_v = s2_hit["venue"]
            if not formal_venue:
                formal_venue = s2_v
            if not formal_doi and s2_hit.get("doi") and not s2_hit["doi"].startswith(("10.48550/", "10.1101/", "10.64898/")):
                formal_doi = s2_hit["doi"]
            # Calibrate year: NEVER trust S2 year if it equals arXiv v1 year while OpenAlex/OpenReview gives newer year
            s2_yr = s2_hit.get("year") or ""
            v1_yr = bs._extract_year((arx_v1 or {}).get("published_date"))
            if not formal_year and s2_yr and s2_yr != v1_yr:
                formal_year = s2_yr

        # OpenReview signal (crucial for latest NeurIPS 2026 / ICLR 2026 before Crossref/OA index proceedings)
        or_accepted = bool(or_hit and not or_hit["is_corr_mirror"] and not or_hit["is_withdrawn"] and not or_hit["is_rejected"])
        if or_hit and or_hit.get("is_withdrawn"):
            is_retracted = True
        if or_accepted and or_hit:
            or_v_norm = or_hit["venue_normalized"] or or_hit["venue"]
            cur_norm, _ = _canonical_venue(formal_venue)
            cur_has_yr = bool(_extract_year_from_venue(formal_venue))
            same_conf = bool(cur_norm and or_v_norm and cur_norm.split()[0].lower() == or_v_norm.split()[0].lower())
            if (
                not formal_venue
                or "arxiv" in formal_venue.lower()
                or (same_conf and (not cur_has_yr or (or_hit.get("tier") and or_hit["tier"].lower() not in formal_venue.lower())))
            ):
                formal_venue = or_v_norm
            if or_hit.get("year"):
                formal_year = or_hit["year"]
            formal_tier = or_hit.get("tier") or formal_tier
            if not formal_url:
                formal_url = or_hit["forum_url"]

        # arXiv comment self-report signal
        comment_acc = _parse_arxiv_comment_acceptance((arx_latest or {}).get("comment", ""))
        if comment_acc:
            if not formal_venue:
                formal_venue = comment_acc["venue"]
            if not formal_year and comment_acc.get("year"):
                formal_year = comment_acc["year"]
            formal_tier = formal_tier or comment_acc.get("tier", "")

        # Paid Web Conference / GitHub Discovery if preprint still lacks formal venue/acceptance
        paid_conf = None
        if not formal_venue and not is_retracted and title_for_or:
            paid_conf = _discover_conference_via_paid(title_for_or, aid, authors_for_or, budget)
            if paid_conf:
                formal_venue = paid_conf["venue"]
                formal_year = paid_conf.get("year") or formal_year
                formal_tier = paid_conf.get("tier") or formal_tier
                formal_url = formal_url or paid_conf["evidence_url"]

        # Preprint metadata assembly
        preprint_v1_title = (arx_v1 or {}).get("title") or ((binfo or {}).get("versions") or [{}])[0].get("title") or (binfo or {}).get("preprint_title") or ""
        preprint_v1_date = (arx_v1 or {}).get("published_date") or (binfo or {}).get("preprint_date") or ""
        preprint_v1_abs = (arx_v1 or {}).get("abstract") or ((binfo or {}).get("versions") or [{}])[0].get("abstract") or ""
        preprint_latest_ver = (arx_latest or {}).get("version") or (f"v{len((binfo or {}).get('versions') or [])}" if binfo and binfo.get("versions") else ("v1" if aid else ""))
        preprint_latest_date = (arx_latest or {}).get("updated_date") or (((binfo or {}).get("versions") or [{}])[-1].get("date") if binfo and binfo.get("versions") else "")
        preprint_latest_title = (arx_latest or {}).get("title") or (((binfo or {}).get("versions") or [{}])[-1].get("title") if binfo and binfo.get("versions") else "") or title_for_or
        preprint_latest_abs = (arx_latest or {}).get("abstract") or (((binfo or {}).get("versions") or [{}])[-1].get("abstract") if binfo and binfo.get("versions") else "") or ""

        ver_num = (arx_latest or {}).get("version_num") or (len((binfo or {}).get("versions") or []) if binfo else (1 if aid else 0))

        # Final canonical venue formatting & year calibration
        if formal_venue:
            norm_v, tier2 = _canonical_venue(formal_venue)
            formal_venue = norm_v
            formal_tier = formal_tier or tier2
            if not formal_year:
                formal_year = _extract_year_from_venue(formal_venue)

        final_title = (cr_hit or {}).get("title") or (oa_hit or {}).get("title") or preprint_latest_title or title_for_or
        final_authors = (cr_hit or {}).get("authors") or (oa_hit or {}).get("authors") or (arx_latest or {}).get("authors") or authors_for_or
        final_year = formal_year or (cr_hit or {}).get("year") or (oa_hit or {}).get("year") or bs._extract_year(preprint_latest_date or preprint_v1_date) or p["year"]

        # Lifecycle stage classification
        if is_retracted:
            lifecycle_stage = "withdrawn_or_retracted"
        elif formal_doi or (oa_hit and oa_hit.get("published_locs")) or (cr_hit and cr_hit.get("venue")):
            lifecycle_stage = "published_confirmed"
        elif or_accepted or comment_acc or paid_conf:
            lifecycle_stage = "accepted_signal"
        elif ver_num >= 2 and not formal_venue:
            lifecycle_stage = "preprint_updated"
        elif aid and ver_num == 1 and comment_acc:
            lifecycle_stage = "post_acceptance_preprint"
        else:
            lifecycle_stage = "preprint_only"

        # If NeurIPS/ICLR accepted AND only v1 posted after acceptance (like 2610.13635v1)
        if aid and ver_num == 1 and comment_acc and not formal_doi:
            lifecycle_stage = "accepted_signal"

        # Full-text structural diff & peer review extraction
        has_two_versions = bool(
            (aid and ver_num >= 2)
            or (binfo and len(binfo.get("versions") or []) >= 2)
            or (bool(aid or binfo) and (formal_doi or bool((oa_hit or {}).get("pmcid"))))
        )
        title_changed_init = bool(preprint_v1_title and final_title and bs._normalize_title(preprint_v1_title) != bs._normalize_title(final_title))
        diff_data: dict[str, Any] = {
            "has_fulltext_diff": False,
            "has_observable_delta": title_changed_init,
            "v1_source_kind": "metadata_only",
            "final_source_kind": "metadata_only",
            "title_changed": title_changed_init,
            "abstract_changed": False,
            "abstract_diff_snippets": [],
            "sections_v1_count": 0,
            "sections_final_count": 0,
            "sections_added_total": 0,
            "sections_removed_total": 0,
            "sections_added": [],
            "sections_removed": [],
            "captions_v1_count": 0,
            "captions_final_count": 0,
            "captions_added_total": 0,
            "captions_removed_total": 0,
            "captions_added": [],
            "refs_v1_count": 0,
            "refs_final_count": 0,
            "refs_added_total": 0,
            "refs_removed_total": 0,
            "added_references": [],
        }
        diff_tier = "single_snapshot"

        if deep_diff and deep_used < max_deep_pairs and has_two_versions:
            deep_used += 1
            v1_struct: dict[str, Any] = {}
            vf_struct: dict[str, Any] = {}
            if aid and ver_num >= 2:
                v1_struct = _fetch_arxiv_version_struct(aid, "v1")
                vf_struct = _fetch_arxiv_version_struct(aid, preprint_latest_ver)
            elif binfo and binfo.get("versions"):
                v1_xml_url = binfo["versions"][0].get("jatsxml")
                if v1_xml_url:
                    try:
                        v1_struct = _parse_jats_xml_struct(bs._http_get(v1_xml_url, min_interval=0.25, timeout=12), "biorxiv_jats")
                    except Exception:  # noqa: BLE001
                        pass
                pmcid = (oa_hit or {}).get("pmcid") or (s2_hit or {}).get("pmcid") or ""
                if pmcid:
                    try:
                        pmc_raw = bs._http_get(
                            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                            {"db": "pmc", "id": pmcid, "retmode": "xml", "tool": "bear-research-skills"},
                            min_interval=0.35,
                            timeout=15,
                        )
                        vf_struct = _parse_jats_xml_struct(pmc_raw, "pmc_xml")
                    except Exception:  # noqa: BLE001
                        pass
                elif len(binfo["versions"]) >= 2 and binfo["versions"][-1].get("jatsxml"):
                    try:
                        vf_struct = _parse_jats_xml_struct(bs._http_get(binfo["versions"][-1]["jatsxml"], min_interval=0.25, timeout=12), "biorxiv_jats")
                    except Exception:  # noqa: BLE001
                        pass

            # Paid OA full-text fallback when one side has published URL but no XML/arXiv vN
            if v1_struct and not vf_struct and formal_url and budget.has_paid_extract():
                pages = _paid_extract_pages([formal_url], "Extract full paper headings, tables, figures, and references.", budget)
                if pages:
                    vf_struct = _parse_markdown_struct(pages[0]["text"], pages[0]["transport"])

            diff_data = _compute_structural_diff(
                v1_struct,
                vf_struct,
                preprint_v1_title,
                final_title,
                preprint_v1_abs or v1_struct.get("abstract", ""),
                preprint_latest_abs or vf_struct.get("abstract", ""),
                vf_refs_fallback=[r["title"] for r in ((cr_hit or {}).get("references") or []) if r.get("title")],
            )
            if diff_data["has_fulltext_diff"]:
                diff_tier = "fulltext_diff"
            elif diff_data["has_observable_delta"]:
                diff_tier = "abstract_and_refs_diff"
            elif has_two_versions:
                diff_tier = "metadata_only"
            else:
                diff_tier = "single_snapshot"
        elif has_two_versions:
            diff_data = _compute_structural_diff(
                {}, {}, preprint_v1_title, final_title, preprint_v1_abs, preprint_latest_abs
            )
            diff_tier = "abstract_and_refs_diff" if diff_data["has_observable_delta"] else "metadata_only"

        # Review extraction (verified OpenReview forum when available via Parallel/Exa)
        review_tier = "inferred_from_diff" if diff_data["has_observable_delta"] else "none"
        verified_reviews: list[str] = []
        review_transport = ""
        if deep_diff and or_hit and or_hit.get("forum_url") and not or_hit.get("is_corr_mirror") and budget.has_paid_extract():
            extracted_tier, verified_reviews, review_transport = _extract_verified_reviews(or_hit["forum_url"], budget)
            if extracted_tier == "verified_review_record":
                review_tier = "verified_review_record"

        # Unmixed timeline anchors & dated-version accounting
        dated_versions: list[dict[str, str]] = []
        if binfo and binfo.get("versions"):
            dated_versions = [
                {"version": str(v.get("version") or f"v{i + 1}"), "date": v["date"]}
                for i, v in enumerate(binfo["versions"])
                if v.get("date")
            ]
        elif aid and preprint_v1_date:
            dated_versions.append({"version": "v1", "date": preprint_v1_date})
            if ver_num >= 2 and preprint_latest_date:
                dated_versions.append({"version": preprint_latest_ver, "date": preprint_latest_date})

        undated_intermediate_count = max(0, ver_num - len(dated_versions)) if ver_num >= 2 else 0
        preprint_revision_days = (
            _days_between(preprint_v1_date, preprint_latest_date)
            if (ver_num >= 2 and preprint_v1_date and preprint_latest_date)
            else None
        )
        publication_lag_days = (
            _days_between(preprint_v1_date, formal_date)
            if (preprint_v1_date and formal_date)
            else None
        )
        formal_date_missing = bool(formal_venue and not formal_date)
        iteration_anchor = (
            "publication" if publication_lag_days is not None
            else ("latest_preprint" if preprint_revision_days is not None else "single_snapshot")
        )
        iter_days = publication_lag_days if publication_lag_days is not None else preprint_revision_days
        preprint_doi = f"10.48550/arxiv.{aid}" if aid else ((binfo or {}).get("preprint_doi") or "")
        effective_url = formal_url or (f"https://doi.org/{formal_doi}" if formal_doi else (f"https://arxiv.org/abs/{aid}" if aid else p["raw_input"]))
        effective_doi = formal_doi or preprint_doi or p["doi"]
        effective_venue = formal_venue or (f"arXiv ({preprint_latest_ver})" if aid else ((binfo or {}).get("server") or "Preprint"))
        is_preprint_final = lifecycle_stage in ("preprint_only", "preprint_updated", "post_acceptance_preprint")

        evolve_payload = {
            "direction": p["direction"],
            "lifecycle_stage": lifecycle_stage,
            "diff_tier": diff_tier,
            "review_evidence_tier": review_tier,
            "review_transport": review_transport,
            "verified_review_excerpts": verified_reviews,
            "preprint_id": (f"arXiv:{aid}" if aid else (binfo.get("preprint_doi") if binfo else "")),
            "preprint_doi": preprint_doi,
            "preprint_v1_title": preprint_v1_title,
            "preprint_v1_date": preprint_v1_date,
            "preprint_latest_version": preprint_latest_ver,
            "preprint_latest_date": preprint_latest_date,
            "version_count": ver_num,
            "dated_versions": dated_versions,
            "undated_intermediate_count": undated_intermediate_count,
            "preprint_revision_days": preprint_revision_days,
            "publication_lag_days": publication_lag_days,
            "iteration_anchor": iteration_anchor,
            "iteration_days": iter_days,
            "arxiv_comment": (arx_latest or {}).get("comment", ""),
            "formal_venue": formal_venue,
            "formal_year": final_year if formal_venue else "",
            "formal_date": formal_date,
            "formal_date_missing": formal_date_missing,
            "formal_doi": formal_doi,
            "formal_url": formal_url,
            "presentation_tier": formal_tier,
            "openreview_forum": (or_hit or {}).get("forum_url", ""),
            "paid_conference_evidence": (paid_conf or {}).get("evidence_url", ""),
            "volume": (cr_hit or {}).get("volume") or (oa_hit or {}).get("volume") or "",
            "issue": (cr_hit or {}).get("issue") or (oa_hit or {}).get("issue") or "",
            "pages": (cr_hit or {}).get("page") or (
                f"{oa_hit['first_page']}-{oa_hit['last_page']}"
                if (oa_hit and oa_hit.get("first_page") and oa_hit.get("last_page")) else ""
            ),
            "bib_key": p["bib_key"],
            "diff": diff_data,
        }

        item = {
            "item_id": f"ev:{idx + 1}",
            "title": final_title or p["raw_input"],
            "authors": final_authors,
            "year": final_year,
            "venue": effective_venue,
            "doi": effective_doi,
            "pmid": (oa_hit or {}).get("pmid") or (s2_hit or {}).get("pmid") or p["pmid"],
            "pmcid": (oa_hit or {}).get("pmcid") or (s2_hit or {}).get("pmcid") or p["pmcid"],
            "arxiv_id": aid,
            "arxiv_version": preprint_latest_ver if aid else "",
            "primary_class": (arx_latest or {}).get("primary_class", ""),
            "is_preprint": is_preprint_final,
            "url": effective_url,
            "abstract": preprint_latest_abs or preprint_v1_abs,
            "abstract_truncated": False,
            "tldr": "",
            "citations": (oa_hit or {}).get("citations") or (s2_hit or {}).get("citations"),
            "source": "+".join(s for s in (
                "arxiv" if aid else "",
                binfo["server"] if binfo else "",
                "openalex" if oa_hit else "",
                "s2" if s2_hit else "",
                "crossref" if cr_hit else "",
                "openreview" if or_hit else "",
                "paid" if (paid_conf or review_transport) else "",
            ) if s) or "evolve",
            "bib": "",
            "evolve": evolve_payload,
        }
        bib_key = p["bib_key"] or bs._make_bib_key(item["authors"], item["year"], item["title"], item["doi"], idx + 1)
        item["bib"] = _build_evolve_bib(item, bib_key)
        resolved_records.append(item)

    return resolved_records


def _build_evolve_bib(item: dict[str, Any], key: str, promote_accepted: bool = False) -> str:
    ev = item.get("evolve") or {}
    stage = ev.get("lifecycle_stage")
    raw_venue = bs._clean_text(ev.get("formal_venue") or item.get("venue"))
    venue_clean = re.sub(r"\s*\((?:Oral|Spotlight|Poster|Notable|Award)\)\s*$", "", raw_venue, flags=re.IGNORECASE).strip()
    tier = bs._clean_text(ev.get("presentation_tier"))
    is_conf = any(
        k in venue_clean.lower()
        for k in ("neurips", "iclr", "icml", "cvpr", "iccv", "eccv", "acl", "emnlp", "aaai", "ijcai", "kdd", "sigir", "colm", "proceedings", "conference", "workshop")
    )
    can_promote = bool(venue_clean) and (stage == "published_confirmed" or (stage == "accepted_signal" and promote_accepted))
    if can_promote:
        etype = "inproceedings" if is_conf else "article"
    else:
        etype = "misc"

    formal_doi = bs._clean_text(ev.get("formal_doi"))
    preprint_doi = bs._clean_text(ev.get("preprint_doi"))
    doi_for_entry = formal_doi if etype != "misc" else (formal_doi or (item.get("doi") if not item.get("arxiv_id") else ""))
    if doi_for_entry.lower().startswith("10.48550/arxiv.") and etype != "misc":
        doi_for_entry = ""

    lines = [f"@{etype}{{{key},"]
    if item.get("title"):
        lines.append(f"  title = {{{bs._escape_bib(item['title'])}}},")
    if item.get("authors"):
        lines.append(f"  author = {{{bs._escape_bib(item['authors'])}}},")
    if item.get("year"):
        lines.append(f"  year = {{{bs._clean_text(item['year'])}}},")
    if etype == "inproceedings":
        lines.append(f"  booktitle = {{{bs._escape_bib(venue_clean)}}},")
    elif etype == "article":
        lines.append(f"  journal = {{{bs._escape_bib(venue_clean)}}},")
        if ev.get("volume"):
            lines.append(f"  volume = {{{bs._escape_bib(ev['volume'])}}},")
        if ev.get("issue"):
            lines.append(f"  number = {{{bs._escape_bib(ev['issue'])}}},")
    if ev.get("pages") and etype != "misc":
        lines.append(f"  pages = {{{bs._escape_bib(ev['pages'])}}},")
    if doi_for_entry:
        lines.append(f"  doi = {{{doi_for_entry}}},")
    if item.get("arxiv_id"):
        lines.append(f"  eprint = {{{item['arxiv_id']}}},")
        lines.append("  archivePrefix = {arXiv},")
    elif preprint_doi and etype == "misc" and not doi_for_entry:
        lines.append(f"  doi = {{{preprint_doi}}},")
    if etype == "misc" and stage == "accepted_signal" and venue_clean:
        note_val = f"Accepted at {venue_clean}" + (f" ({tier})" if tier else "")
        lines.append(f"  note = {{{bs._escape_bib(note_val)}}},")
    elif etype != "misc" and tier:
        lines.append(f"  note = {{{bs._escape_bib(tier)}}},")
    if item.get("url"):
        lines.append(f"  url = {{{item['url']}}},")
    if lines[-1].endswith(","):
        lines[-1] = lines[-1][:-1]
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Key-Preserving .bib Parser & Safe Upgrader
# ---------------------------------------------------------------------------

def _parse_bib_entries(bib_text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    i = 0
    n = len(bib_text)
    while i < n:
        at_idx = bib_text.find("@", i)
        if at_idx == -1:
            break
        m = re.match(r"@([a-zA-Z]+)\s*([{(])", bib_text[at_idx:])
        if not m:
            i = at_idx + 1
            continue
        etype = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        start_body = at_idx + m.end()
        depth = 1
        pos = start_body
        while pos < n and depth > 0:
            ch = bib_text[pos]
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
            pos += 1
        raw_entry = bib_text[at_idx:pos]
        body = bib_text[start_body:pos - 1].strip()
        i = pos
        if etype in ("comment", "preamble", "string") or "," not in body:
            entries.append({"raw": raw_entry, "start": at_idx, "end": pos, "is_entry": False})
            continue
        citekey, fields_str = body.split(",", 1)
        citekey = citekey.strip()
        fields: dict[str, str] = {}
        fpos = 0
        flen = len(fields_str)
        while fpos < flen:
            fm = re.search(r"([a-zA-Z0-9_-]+)\s*=\s*", fields_str[fpos:])
            if not fm:
                break
            fkey = fm.group(1).lower()
            vstart = fpos + fm.end()
            while vstart < flen and fields_str[vstart].isspace():
                vstart += 1
            if vstart >= flen:
                break
            if fields_str[vstart] == "{":
                d = 1
                vend = vstart + 1
                while vend < flen and d > 0:
                    if fields_str[vend] == "{":
                        d += 1
                    elif fields_str[vend] == "}":
                        d -= 1
                    vend += 1
                val = fields_str[vstart + 1:vend - 1]
            elif fields_str[vstart] == '"':
                vend = vstart + 1
                while vend < flen and not (fields_str[vend] == '"' and fields_str[vend - 1] != "\\"):
                    vend += 1
                val = fields_str[vstart + 1:vend]
                vend += 1
            else:
                vend = vstart
                while vend < flen and fields_str[vend] not in ",\n\r":
                    vend += 1
                val = fields_str[vstart:vend]
            fields[fkey] = bs._clean_text(re.sub(r"[{}]", "", val))
            fpos = vend
        entries.append({
            "raw": raw_entry,
            "start": at_idx,
            "end": pos,
            "is_entry": True,
            "type": etype,
            "citekey": citekey,
            "fields": fields,
        })
    return entries


def run_bib_upgrade(
    bib_path: Path,
    bib_out: Path | None,
    out_dir: Path,
    budget: PaidBudgetTracker,
    include_accepted: bool = False,
) -> dict[str, Any]:
    raw_bib = bib_path.read_text(encoding="utf-8-sig")
    parsed_entries = _parse_bib_entries(raw_bib)
    targets: list[dict[str, Any]] = []
    entry_map: list[dict[str, Any]] = []

    for ent in parsed_entries:
        if not ent["is_entry"]:
            continue
        f = ent["fields"]
        blob = " ".join(f.get(k, "") for k in ("journal", "booktitle", "howpublished", "archiveprefix", "eprint", "doi", "url", "note")).lower()
        looks_preprint = (
            ent["type"] in ("misc", "unpublished", "article")
            and any(k in blob for k in ("arxiv", "biorxiv", "medrxiv", "chemrxiv", "10.1101/", "10.48550/"))
        ) or bool(f.get("eprint"))
        if not looks_preprint:
            continue
        id_hint = f.get("eprint") or f.get("doi") or f.get("url") or f.get("title") or ""
        p = _parse_identifier(id_hint, {
            "title": f.get("title", ""),
            "authors": f.get("author", ""),
            "year": f.get("year", ""),
            "doi": f.get("doi", ""),
            "arxiv_id": f.get("eprint", "") if "arxiv" in blob or re.match(r"^\d{4}\.\d{4,5}", f.get("eprint", "")) else "",
            "bib_key": ent["citekey"],
            "is_preprint": True,
        })
        targets.append(p)
        entry_map.append(ent)

    items = resolve_papers(targets, budget=budget, deep_diff=False) if targets else []

    allowed_stages = {"published_confirmed"}
    if include_accepted:
        allowed_stages.add("accepted_signal")

    upgraded_chunks: list[str] = []
    cursor = 0
    report_rows: list[dict[str, Any]] = []
    upgraded_count = 0
    for ent, item in zip(entry_map, items):
        ev = item["evolve"]
        stage = ev["lifecycle_stage"]
        upgraded_chunks.append(raw_bib[cursor:ent["start"]])
        if stage in allowed_stages:
            # Strict preservation of original citekey!
            new_bib = _build_evolve_bib(item, ent["citekey"], promote_accepted=include_accepted)
            upgraded_chunks.append(new_bib)
            upgraded_count += 1
            action = "UPGRADED"
        else:
            upgraded_chunks.append(ent["raw"])
            action = "KEPT_AS_IS"
        cursor = ent["end"]
        report_rows.append({
            "citekey": ent["citekey"],
            "action": action,
            "lifecycle_stage": stage,
            "old_venue": ent["fields"].get("journal") or ent["fields"].get("howpublished") or "Preprint",
            "new_venue": item["venue"],
            "new_year": item["year"],
            "doi": ev.get("formal_doi") or "",
            "preprint_doi": ev.get("preprint_doi") or "",
            "formal_url": ev.get("formal_url") or item.get("url") or "",
        })
    upgraded_chunks.append(raw_bib[cursor:])

    target_bib = bib_out or (out_dir.parent / "references_upgraded.bib" if out_dir.name == ".raw" else out_dir / "references_upgraded.bib")
    target_bib.parent.mkdir(parents=True, exist_ok=True)
    target_bib.write_text("".join(upgraded_chunks), encoding="utf-8")

    md_lines = [
        f"# BibTeX 预印本转正核查账本（{bib_path.name}）",
        "",
        f"- 扫描预印本条目：**{len(entry_map)}** ｜ 自动安全升级：**{upgraded_count}** ｜ 保留原样：**{len(entry_map) - upgraded_count}**",
        f"- 原 Citation Key 保留率：**100%**",
        "",
        "| CiteKey | 动作 | 状态 | 原出处 | 核查后出处 | 年份 | 正式 DOI / 链接 |",
        "|---|---|---|---|---|---:|---|",
    ]
    for r in report_rows:
        doi_disp = r["doi"] or (f"(无正式DOI · {r['preprint_doi']})" if r["preprint_doi"] else "—")
        md_lines.append(f"| `{r['citekey']}` | {r['action']} | `{r['lifecycle_stage']}` | {r['old_venue']} | {r['new_venue']} | {r['new_year']} | {doi_disp} |")
    report_md_path = target_bib.parent / "bib_upgrade_report.md"
    report_md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "mode": "bib_upgrade",
        "source_bib": str(bib_path),
        "upgraded_bib": str(target_bib),
        "upgrade_report_md": str(report_md_path),
        "preprints_scanned": len(entry_map),
        "upgraded_count": upgraded_count,
        "rows": report_rows,
        "items": items,
        "paid_usage": budget.summary(),
    }


# ---------------------------------------------------------------------------
# Incremental Watchlist Manager
# ---------------------------------------------------------------------------

def run_watchlist(
    watchlist_path: Path,
    new_inputs: list[dict[str, Any]],
    *,
    refresh: bool,
    force: bool,
    budget: PaidBudgetTracker,
    deep_diff: bool,
) -> dict[str, Any]:
    watchlist_path.parent.mkdir(parents=True, exist_ok=True)
    if watchlist_path.is_file():
        doc = json.loads(watchlist_path.read_text(encoding="utf-8-sig"))
    else:
        doc = {"version": BEAR_VERSION, "updated_at": "", "entries": []}

    entries: list[dict[str, Any]] = doc.get("entries") or []
    by_key = {e["track_key"]: e for e in entries if isinstance(e, dict) and e.get("track_key")}

    for p in new_inputs:
        tk = p["arxiv_id"] or p["doi"] or bs._normalize_title(p["title"])[:64]
        if not tk or tk in by_key:
            continue
        by_key[tk] = {
            "track_key": tk,
            "parsed_input": p,
            "lifecycle_stage": "unknown",
            "version_count": 0,
            "latest_version": "",
            "formal_venue": "",
            "formal_doi": "",
            "title": p.get("title") or p.get("raw_input"),
            "last_checked_at": "",
        }

    to_check: list[tuple[str, dict[str, Any]]] = []
    for tk, rec in by_key.items():
        if refresh or not rec.get("last_checked_at"):
            if rec.get("lifecycle_stage") == "published_confirmed" and not force:
                continue
            to_check.append((tk, rec["parsed_input"]))

    items: list[dict[str, Any]] = []
    deltas: list[dict[str, Any]] = []
    if to_check:
        items = resolve_papers([x[1] for x in to_check], budget=budget, deep_diff=deep_diff, max_deep_pairs=4)
        now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for (tk, _), item in zip(to_check, items):
            prev = by_key[tk]
            ev = item["evolve"]
            changes: list[str] = []
            if prev.get("lifecycle_stage") not in ("unknown", ev["lifecycle_stage"]):
                changes.append(f"stage: {prev['lifecycle_stage']} -> {ev['lifecycle_stage']}")
            if prev.get("version_count") and ev["version_count"] > int(prev["version_count"]):
                changes.append(f"version: {prev.get('latest_version')} -> {ev['preprint_latest_version']}")
            if not prev.get("formal_venue") and ev.get("formal_venue"):
                changes.append(f"venue: {ev['formal_venue']}")
            if not prev.get("formal_doi") and ev.get("formal_doi"):
                changes.append(f"doi: {ev['formal_doi']}")
            if prev.get("title") and item.get("title") and bs._normalize_title(prev["title"]) != bs._normalize_title(item["title"]):
                changes.append("title_updated")
            if changes:
                deltas.append({
                    "track_key": tk,
                    "title": item["title"],
                    "previous_checked_at": prev.get("last_checked_at", ""),
                    "checked_at": now_iso,
                    "changes": changes,
                    "lifecycle_stage": ev["lifecycle_stage"],
                    "venue": item["venue"],
                    "doi": ev.get("formal_doi") or item["doi"],
                })
            prev.update({
                "lifecycle_stage": ev["lifecycle_stage"],
                "version_count": ev["version_count"],
                "latest_version": ev["preprint_latest_version"],
                "formal_venue": ev["formal_venue"],
                "formal_doi": ev["formal_doi"],
                "title": item["title"],
                "last_checked_at": now_iso,
                "snapshot": item,
            })

    updated_entries = list(by_key.values())
    out_doc = {
        "version": BEAR_VERSION,
        "updated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(updated_entries),
        "entries": updated_entries,
    }
    watchlist_path.write_text(json.dumps(out_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    all_items = [e["snapshot"] for e in updated_entries if isinstance(e.get("snapshot"), dict)]
    for idx, it in enumerate(all_items, start=1):
        it["item_id"] = f"ev:{idx}"
    return {
        "ok": True,
        "mode": "watchlist",
        "watchlist_file": str(watchlist_path),
        "total_tracked": len(updated_entries),
        "refreshed_count": len(to_check),
        "delta_count": len(deltas),
        "deltas": deltas,
        "items": all_items,
        "paid_usage": budget.summary(),
    }


def _select_from_raw(raw_dir: Path, limit: int) -> list[dict[str, Any]]:
    candidates: list[tuple[int, dict[str, Any]]] = []
    seen_norm: set[str] = set()
    for jf in sorted(raw_dir.glob("*.json")):
        try:
            doc = json.loads(jf.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(doc, dict) or "items" not in doc:
            continue
        for it in (doc.get("items") or []):
            if not isinstance(it, dict):
                continue
            nt = bs._normalize_title(it.get("title") or "")
            if not nt or nt in seen_norm:
                continue
            seen_norm.add(nt)
            score = 0
            if it.get("has_preprint_pair"):
                score += 5
            if it.get("arxiv_id"):
                score += 4
            if it.get("is_preprint"):
                score += 3
            if it.get("doi"):
                score += 2
            score += min(3, int((it.get("citations") or 0) // 25))
            candidates.append((score, it))
    candidates.sort(key=lambda x: x[0], reverse=True)
    selected = []
    for _, it in candidates[:limit]:
        raw_ref = it.get("arxiv_id") or it.get("doi") or it.get("title") or ""
        selected.append(_parse_identifier(raw_ref, it))
    return selected


def _write_evolve_outputs(
    items: list[dict[str, Any]],
    out_dir: Path,
    prefix: str,
    query_label: str,
    budget: PaidBudgetTracker,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_ms = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]
    safe_prefix = re.sub(r"[^a-zA-Z0-9_-]+", "_", prefix or "evolve").strip("_") or "evolve"
    json_path = out_dir / f"{safe_prefix}-{ts_ms}.json"
    bib_path = out_dir / f"{safe_prefix}-{ts_ms}.bib"
    retrieved_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    doc = {
        "ok": True,
        "status": "ok",
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": safe_prefix,
        "query": query_label,
        "backend_used": "evolve(arxiv+openalex+s2+crossref+openreview" + ("+paid" if budget.searches_used or budget.extracts_used else "") + ")",
        "mode": "evolve",
        "count": len(items),
        "paid_usage": budget.summary(),
        "extra_meta": extra_meta or {},
        "items": items,
    }
    json_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    bib_entries = [it["bib"].strip() for it in items if it.get("bib")]
    bib_path.write_text("\n\n".join(bib_entries) + ("\n" if bib_entries else ""), encoding="utf-8")

    digest = []
    for it in items:
        ev = it.get("evolve") or {}
        d = ev.get("diff") or {}
        digest.append({
            "item_id": it["item_id"],
            "title": it["title"],
            "year": it["year"],
            "venue": it["venue"],
            "doi": it["doi"],
            "arxiv_id": it["arxiv_id"],
            "lifecycle_stage": ev.get("lifecycle_stage"),
            "diff_tier": ev.get("diff_tier"),
            "review_evidence_tier": ev.get("review_evidence_tier"),
            "versions": f"v1->{ev.get('preprint_latest_version')}" if ev.get("preprint_latest_version") else "",
            "title_changed": bool(d.get("title_changed")),
            "sections_added": d.get("sections_added", [])[:6],
            "captions_added_count": len(d.get("captions_added") or []),
            "added_refs_count": len(d.get("added_references") or []),
            "verified_review_excerpts_count": len(ev.get("verified_review_excerpts") or []),
        })
    return {
        "ok": True,
        "status": "ok",
        "version": BEAR_VERSION,
        "count": len(items),
        "json_file": str(json_path),
        "bib_file": str(bib_path),
        "paid_usage": budget.summary(),
        "digest": digest,
    }


def main() -> int:
    bs._configure_stdio()
    parser = argparse.ArgumentParser(description="Bidirectional preprint<->published lineage, diff & review forensics.")
    parser.add_argument("targets", nargs="*", default=[], help="arXiv IDs, DOIs, OpenReview URLs, or English titles.")
    parser.add_argument("--papers-file", default="", help="JSON array or newline-delimited targets file.")
    parser.add_argument("--from-raw", default="", help="Existing bear_search.py .raw dir for Topic Mode lineage sampling.")
    parser.add_argument("--limit", type=int, default=8, help="Max candidates when sampling --from-raw (default: 8).")
    parser.add_argument("--bib", default="", help="Path to user .bib file for key-preserving preprint upgrade.")
    parser.add_argument("--bib-out", default="", help="Optional output path for upgraded .bib.")
    parser.add_argument("--include-accepted", action="store_true", help="Also upgrade OpenReview/conference accepted_signal entries in .bib mode.")
    parser.add_argument("--watchlist", default="", help="Path to persistent watchlist.json.")
    parser.add_argument("--add", action="store_true", help="Add targets into --watchlist.")
    parser.add_argument("--refresh", action="store_true", help="Refresh active entries in --watchlist and emit delta.")
    parser.add_argument("--force", action="store_true", help="Re-check even published_confirmed entries on --refresh.")
    parser.add_argument("--no-deep-diff", action="store_true", help="Skip full-text HTML/TeX/XML structural diff.")
    parser.add_argument("--max-deep-pairs", type=int, default=6, help="Max paired papers to run full-text diff on (default: 6).")
    parser.add_argument("--no-paid", action="store_true", help="Disable Exa/Parallel paid API calls.")
    parser.add_argument("--max-paid-searches", type=int, default=10, help="Hard cap on paid search API calls (default: 10).")
    parser.add_argument("--max-paid-extracts", type=int, default=6, help="Hard cap on paid extract API calls (default: 6).")
    parser.add_argument("--out", default="./bear-evolve-output/.raw", help="Output .raw directory.")
    parser.add_argument("--prefix", default="evolve", help="Output filename prefix.")
    parser.add_argument("--show", nargs="+", default=None, help="Inspect full resolved record(s) from --out dir.")
    parser.add_argument("--env-file", default=None, help="Optional extra .env file.")
    args = parser.parse_args()

    out_dir = Path(args.out)
    if args.show:
        print(json.dumps(bs._show_items(out_dir, args.show), ensure_ascii=False, indent=2))
        return 0

    bs.load_credentials(args.env_file)
    budget = PaidBudgetTracker(
        allow_paid=not args.no_paid,
        max_searches=args.max_paid_searches,
        max_extracts=args.max_paid_extracts,
    )

    if args.bib:
        bib_res = run_bib_upgrade(
            Path(args.bib).expanduser().resolve(),
            Path(args.bib_out).expanduser().resolve() if args.bib_out else None,
            out_dir,
            budget,
            include_accepted=args.include_accepted,
        )
        written = _write_evolve_outputs(
            bib_res["items"], out_dir, args.prefix, f"bib-upgrade:{Path(args.bib).name}", budget,
            extra_meta={
                "upgraded_bib": bib_res["upgraded_bib"],
                "upgraded_count": bib_res["upgraded_count"],
                "rows": bib_res["rows"],
            },
        )
        bib_res["json_file"] = written["json_file"]
        bib_res.pop("items", None)
        print(json.dumps(bib_res, ensure_ascii=False, indent=2))
        return 0

    parsed_inputs: list[dict[str, Any]] = [_parse_identifier(t) for t in args.targets if bs._clean_text(t)]
    if args.papers_file:
        pf = Path(args.papers_file).expanduser().resolve()
        raw_pf = pf.read_text(encoding="utf-8-sig").strip()
        if raw_pf.startswith("["):
            for obj in json.loads(raw_pf):
                if isinstance(obj, dict):
                    parsed_inputs.append(_parse_identifier(obj.get("input") or obj.get("id") or obj.get("title") or "", obj))
                elif isinstance(obj, str) and obj.strip():
                    parsed_inputs.append(_parse_identifier(obj.strip()))
        else:
            for line in raw_pf.splitlines():
                if line.strip() and not line.strip().startswith("#"):
                    parsed_inputs.append(_parse_identifier(line.strip()))

    if args.from_raw:
        parsed_inputs.extend(_select_from_raw(Path(args.from_raw).expanduser().resolve(), limit=args.limit))

    if args.watchlist:
        wl_res = run_watchlist(
            Path(args.watchlist).expanduser().resolve(),
            parsed_inputs,
            refresh=args.refresh or args.add or bool(parsed_inputs),
            force=args.force,
            budget=budget,
            deep_diff=not args.no_deep_diff,
        )
        written = _write_evolve_outputs(
            wl_res["items"], out_dir, args.prefix, f"watchlist:{Path(args.watchlist).name}", budget,
            extra_meta={"deltas": wl_res["deltas"], "total_tracked": wl_res["total_tracked"]},
        )
        wl_res["json_file"] = written["json_file"]
        wl_res["bib_file"] = written["bib_file"]
        wl_res.pop("items", None)
        print(json.dumps(wl_res, ensure_ascii=False, indent=2))
        return 0

    if not parsed_inputs:
        parser.error("Provide targets, --papers-file, --from-raw, --bib, --watchlist, or --show")

    items = resolve_papers(
        parsed_inputs,
        budget=budget,
        deep_diff=not args.no_deep_diff,
        max_deep_pairs=args.max_deep_pairs,
    )
    summary = _write_evolve_outputs(
        items, out_dir, args.prefix, " | ".join(p["raw_input"][:50] for p in parsed_inputs[:4]), budget
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
