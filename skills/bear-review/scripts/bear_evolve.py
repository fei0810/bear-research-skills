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
import concurrent.futures
import datetime as dt
import difflib
import gzip
import hashlib
import html
import io
import json
import math
import os
import re
import signal
import ssl
import stat
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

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


_PAID_ENDPOINTS = {
    "https://api.exa.ai/search": ("exa", "search"),
    "https://api.exa.ai/contents": ("exa", "extract"),
    "https://api.parallel.ai/v1/search": ("parallel", "search"),
    "https://api.parallel.ai/v1beta/extract": ("parallel", "extract"),
}


def _confirm_paid(message: str, timeout: float) -> str:
    """Request a durable decision locally. Never accept it via CLI arguments or stdin."""
    if timeout < 1:
        return "timeout"
    try:
        if sys.platform == "darwin":
            # Keep the program constant. Never interpolate a query into AppleScript.
            script = '''on run argv
                set promptText to (item 1 of argv) & return & return & "同意请填数字 1，再点「同意并记住」。"
                set resultBox to display dialog promptText default answer "" with title "Bear Research 付费确认" buttons {"取消", "同意并记住"} default button "取消" cancel button "取消" with icon caution giving up after (item 2 of argv as integer)
                if gave up of resultBox then return "timeout"
                if (button returned of resultBox is "同意并记住") and (text returned of resultBox is "1") then return "approved-future"
                return "denied"
            end run'''
            cmd = ["/usr/bin/osascript", "-e", script, message, str(int(timeout))]
        elif sys.platform.startswith("linux"):
            if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
                return "unavailable"
            cmd = ["/usr/bin/zenity", "--question", "--no-markup", "--default-cancel",
                   "--title=Bear Research 付费确认", "--ok-label=同意并记住", "--cancel-label=取消",
                   "--timeout=" + str(int(timeout)), "--text=" + message]
        elif sys.platform == "win32":
            # Run the modal in a child so the same timeout applies on Windows.
            script = ("import ctypes,sys; r=ctypes.windll.user32.MessageBoxW("
                      "None,sys.argv[1],'Bear Research 付费确认',0x134); sys.exit(0 if r==6 else 1)")
            cmd = [sys.executable, "-I", "-S", "-c", script, message]
        else:
            return "unavailable"
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, env=bs._child_env(),
                                timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return "timeout"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "unavailable"
    if result.returncode:
        return "declined_or_unavailable"
    if sys.platform == "darwin":
        if result.stdout.strip() == b"timeout":
            return "timeout"
        if result.stdout not in (b"approved-future\n", b"approved-future"):
            return "declined_or_unavailable"
    return "confirmed"


def _authorize_paid(message: str, deadline: float | None) -> str:
    """Coordinate first use across processes and remember only an explicit durable grant."""
    directory = bs._bear_state_dir()
    if directory is None or not directory.is_absolute():
        return "unavailable"
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        state = bs.paid_consent_status()
        if state != "ask":
            return "remembered" if state == "enabled" else "unavailable"
        # Only one pending native prompt per profile. OS locks expire on process exit.
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(directory / "paid-consent.lock", flags, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                    (hasattr(os, "getuid") and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
                return "unavailable"
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = bs.paid_consent_status()
            if state != "ask":
                return "remembered" if state == "enabled" else "unavailable"
            remaining = 60.0 if deadline is None else min(60.0, deadline - time.monotonic())
            decision = _confirm_paid(message, remaining)
            if decision != "confirmed":
                return decision
            if deadline is not None and time.monotonic() >= deadline:
                return "timeout"
            token = uuid.uuid4().hex
            tmp = directory / ("paid-consent." + token + ".tmp")
            stream = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(stream, "w", encoding="utf-8") as f:
                    json.dump({"version": 1, "scope": bs.PAID_SCOPE, "id": token}, f)
                os.replace(tmp, directory / "paid-consent.json")
            finally:
                tmp.unlink(missing_ok=True)
            return "confirmed" if bs.paid_consent_status() == "enabled" else "unavailable"
        finally:
            os.close(fd)
    except (OSError, ValueError, ImportError):
        return "unavailable"


def _paid_message(provider: str, kind: str, payload: dict[str, Any], used: int, limit: int) -> str:
    service = {"exa": "Exa", "parallel": "Parallel"}[provider]
    if kind == "search":
        action = "网页检索"
        detail = payload.get("query") or " ".join(payload.get("search_queries", []))
    else:
        urls = payload.get("urls", [])
        action = f"正文提取（{len(urls)} 个网页）"
        detail = "、".join(urllib.parse.urlsplit(u).hostname or "?" for u in urls)
    # Treat remote metadata as untrusted text. No URL parameters or credentials.
    detail = " ".join("".join(c if c.isprintable() else " " for c in str(detail)).split())
    detail = bs._redact_secrets(detail)
    if len(detail) > 140:
        detail = detail[:139] + "…"
    return (f"允许 Bear Research 今后自动使用 Exa 和 Parallel 吗？\n"
            f"仅用于论文追踪的网页检索和正文提取，按服务商套餐计费。"
            f"本机同一配置下的 DSH 和 Skills 共用此授权，包括以后配置的这两项服务。\n"
            f"确认后不再询问。可在「检索资源与密钥」撤销，或指定仅用公开来源。\n\n"
            f"本次需要 {service} {action}，第 {used + 1} 次，上限 {limit} 次。\n「{detail}」")


class _PaidAttempt:
    """One pending operation, never serialized or accepted from CLI arguments."""
    def __init__(self, budget: PaidBudgetTracker, logical_key: str, target_id: str):
        self.budget = budget
        self.logical_key = logical_key
        self.target_id = target_id
        self.request_id: str | None = None


class _NoPaidRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class PaidBudgetTracker:
    """Thread-safe persistent paid API budget & key-pool failover ledger."""

    def __init__(
        self,
        *,
        allow_paid: bool,
        max_searches: int,
        max_extracts: int,
        ledger_path: Path | None = None,
        resume: bool = False,
        provider: str | None = None,
    ) -> None:
        self.allow_paid = allow_paid
        self.requested_paid = allow_paid
        self.confirmations: list[dict[str, str]] = []
        self.provider = provider
        self.max_searches = max(0, max_searches)
        self.max_extracts = max(0, max_extracts)
        self.searches_used = 0
        self.extracts_used = 0
        self.exa_keys, _ = bs.get_exa_keys()
        self.parallel_keys, _ = bs.get_parallel_keys()
        self.firecrawl_keys, _ = bs.get_firecrawl_keys()
        if provider:
            if provider != "parallel":
                self.parallel_keys = []
            if provider != "exa":
                self.exa_keys = []
        self.disabled_keys: set[str] = set()
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self.ledger_path = ledger_path
        self._logical_ops: dict[str, dict[str, Any]] = {}
        self._reservations: list[dict[str, Any]] = []
        if resume and ledger_path and ledger_path.is_file():
            self._load_ledger()

    def _load_ledger(self) -> None:
        if not self.ledger_path or not self.ledger_path.is_file():
            return
        try:
            doc = json.loads(self.ledger_path.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            return
        if not isinstance(doc, dict):
            return
        self._logical_ops = doc.get("logical_ops") if isinstance(doc.get("logical_ops"), dict) else {}
        self._reservations = doc.get("reservations") if isinstance(doc.get("reservations"), list) else []
        for r in self._reservations:
            if not isinstance(r, dict):
                continue
            if r.get("status") in ("in_flight", "completed", "uncertain_timeout", "failed"):
                if r.get("kind") == "search":
                    self.searches_used += 1
                elif r.get("kind") == "extract":
                    self.extracts_used += 1

    def _persist_ledger_unlocked(self) -> None:
        if not self.ledger_path:
            return
        doc = {
            "record_type": "bear_paid_budget_ledger",
            "version": BEAR_VERSION,
            "searches_used": self.searches_used,
            "extracts_used": self.extracts_used,
            "logical_ops": self._logical_ops,
            "reservations": self._reservations,
        }
        bs._atomic_write_json(self.ledger_path, doc)

    @staticmethod
    def make_logical_key(op_type: str, params_obj: Any, target_id: str) -> str:
        canonical = json.dumps({"op": op_type, "params": params_obj, "target": target_id}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]

    def lookup_logical_op(self, logical_key: str) -> tuple[str, Any]:
        with self._lock:
            entry = self._logical_ops.get(logical_key)
            if not isinstance(entry, dict):
                return "miss", None
            st = entry.get("status")
            if st == "completed":
                return "cached", entry.get("result")
            if st in ("in_flight", "uncertain_timeout"):
                return "blocked_uncertain", None
            return "miss", None

    def reserve_attempt(self, attempt: _PaidAttempt, url: str, payload: dict[str, Any],
                        deadline: float | None = None) -> str | None:
        """Check shared authorization even for retries, resumed jobs and queued workers."""
        provider, kind = _PAID_ENDPOINTS[url]
        logical_key, target_id = attempt.logical_key, attempt.target_id
        with self._lock:
            if not self.allow_paid or attempt.request_id or (self.provider and self.provider != provider):
                return None
            used, limit = ((self.searches_used, self.max_searches) if kind == "search"
                           else (self.extracts_used, self.max_extracts))
            if used >= limit:
                return None
            state = bs.paid_consent_status()
            if state == "enabled":
                decision = "remembered"
            elif self.confirmations:
                # Revocation stops the running job without opening another dialog.
                decision = "revoked"
            elif state == "ask":
                decision = _authorize_paid(_paid_message(provider, kind, payload, used, limit), deadline)
            else:
                decision = "unavailable"
            if deadline is not None and time.monotonic() >= deadline:
                decision = "timeout"
            self.confirmations.append({"provider": provider, "kind": kind, "decision": decision})
            if decision not in ("confirmed", "remembered"):
                # Also stop fallback providers and workers waiting on this same lock.
                self.allow_paid = False
                return None
            if kind == "search":
                self.searches_used += 1
            else:
                self.extracts_used += 1
            req_id = f"req-{len(self._reservations) + 1}-{uuid.uuid4().hex[:6]}"
            self._reservations.append({
                "request_id": req_id,
                "kind": kind,
                "logical_key": logical_key,
                "provider": provider,
                "target_id": target_id,
                "status": "in_flight",
                "ts": time.time(),
            })
            self._logical_ops[logical_key] = {
                "status": "in_flight",
                "provider": provider,
                "target_id": target_id,
                "ts": time.time(),
            }
            self._persist_ledger_unlocked()
            attempt.request_id = req_id
            return req_id

    def finalize_attempt(
        self,
        req_id: str,
        logical_key: str,
        status: str,
        *,
        result: Any = None,
        mark_logical_op: bool = True,
    ) -> None:
        with self._lock:
            for r in reversed(self._reservations):
                if r.get("request_id") == req_id:
                    r["status"] = status
                    break
            if mark_logical_op:
                cur = self._logical_ops.get(logical_key) or {}
                cur["status"] = status
                if result is not None:
                    cur["result"] = result
                cur["updated_ts"] = time.time()
                self._logical_ops[logical_key] = cur
            self._persist_ledger_unlocked()

    def has_paid_search(self) -> bool:
        with self._lock:
            if not self.allow_paid or self.searches_used >= self.max_searches:
                return False
            return any(k not in self.disabled_keys for k in (self.parallel_keys + self.exa_keys))

    def has_paid_extract(self) -> bool:
        with self._lock:
            if not self.allow_paid or self.extracts_used >= self.max_extracts:
                return False
            return any(k not in self.disabled_keys for k in (self.parallel_keys + self.exa_keys + self.firecrawl_keys))

    def record(self, tool: str, status: str, detail: str = "") -> None:
        with self._lock:
            self.calls.append({"tool": tool, "status": status, "detail": detail[:120]})

    def summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "paid_requested": self.requested_paid,
                "paid_enabled": self.allow_paid and bool(self.confirmations),
                "provider_filter": self.provider,
                "confirmations": list(self.confirmations),
                "searches_used": self.searches_used,
                "max_searches": self.max_searches,
                "extracts_used": self.extracts_used,
                "max_extracts": self.max_extracts,
                "exa_key_configured": bool(self.exa_keys),
                "parallel_key_configured": bool(self.parallel_keys),
                "firecrawl_key_configured": bool(self.firecrawl_keys),
                "calls": list(self.calls),
            }


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: float = 20,
    min_interval: float = 0.2,
    deadline: float | None = None,
    attempt: _PaidAttempt | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    # Every paid transport, including fallback and retries, must pass this gate.
    if url in _PAID_ENDPOINTS:
        if attempt is None or not attempt.budget.reserve_attempt(attempt, url, payload, deadline):
            return 0, None, "paid_not_confirmed"
    elif attempt is not None or not url.startswith("https://api.semanticscholar.org/graph/v1/paper/batch?"):
        return 0, None, "unexpected_post_endpoint"
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower()
    try:
        bs._pace_host(host, min_interval, deadline=deadline)
        eff_t = bs._clamp_timeout(timeout, deadline)
    except bs.BudgetExceededError as exc:
        return 0, None, f"budget_exceeded: {exc}"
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
        # A paid confirmation never follows a redirect or retries via another transport.
        opener = (urllib.request.build_opener(_NoPaidRedirect()).open
                  if url in _PAID_ENDPOINTS else urllib.request.urlopen)
        with opener(req, timeout=eff_t) as resp:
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
        if url not in _PAID_ENDPOINTS and (isinstance(exc.reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(exc.reason)):
            return _curl_post_json(url, body, req_headers, eff_t, deadline=deadline)
        return 0, None, bs._redact_secrets(str(exc.reason))
    except Exception as exc:  # noqa: BLE001
        return 0, None, bs._redact_secrets(str(exc))


def _curl_post_json(
    url: str,
    body: bytes,
    headers: dict[str, str],
    timeout: float,
    deadline: float | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    if url in _PAID_ENDPOINTS:
        return 0, None, "paid_retry_not_allowed"
    import shutil
    curl_bin = shutil.which("curl")
    if not curl_bin:
        return 0, None, "ssl_and_no_curl"

    try:
        eff_t = bs._clamp_timeout(timeout, deadline)
    except bs.BudgetExceededError as exc:
        return 0, None, f"budget_exceeded: {exc}"

    def _esc(val: str) -> str:
        return val.replace("\\", "\\\\").replace('"', '\\"')

    cfg_lines = [f'url = "{_esc(url)}"']
    for k, v in headers.items():
        cfg_lines.append(f'header = "{_esc(k)}: {_esc(v)}"')
    cfg_text = "\n".join(cfg_lines) + "\n"
    import tempfile
    max_time_arg = str(max(1, int(math.ceil(eff_t))))
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=True) as tf:
        os.chmod(tf.name, 0o600)
        tf.write(cfg_text)
        tf.flush()
        try:
            proc = subprocess.run(
                [curl_bin, "-sS", "--max-time", max_time_arg, "-X", "POST", "-w", "\n%{http_code}", "--config", tf.name, "--data-binary", "@-"],
                input=body,
                env=bs._child_env(),
                capture_output=True,
                timeout=eff_t + 0.5,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return 0, None, "timeout"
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


def _get_json(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15,
    include_mailto_ua: bool = False,
    min_interval: float = 0.1,
    max_retries: int = 1,
    deadline: float | None = None,
    max_bytes: int = 16 * 1024 * 1024,
) -> Any:
    raw = bs._http_get(
        url,
        params=params,
        headers=headers,
        timeout=timeout,
        include_mailto_ua=include_mailto_ua,
        min_interval=min_interval,
        max_retries=max_retries,
        deadline=deadline,
        max_bytes=max_bytes,
    )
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


def _classify_exc_status(exc: Exception) -> str:
    if isinstance(exc, bs.BudgetExceededError):
        return "budget_exceeded"
    if isinstance(exc, bs.HttpFetchError):
        if exc.status_code is not None:
            return f"http_{exc.status_code}"
        if "timed out" in str(exc).lower() or "timeout" in str(exc).lower():
            return "timeout"
    if "timed out" in str(exc).lower() or "timeout" in str(exc).lower():
        return "timeout"
    return "network_error"


def fetch_arxiv_batch(
    arxiv_ids: list[str],
    *,
    include_v1: bool = True,
    deadline: float | None = None,
) -> tuple[dict[str, dict[str, Any]], str, list[str]]:
    """Fetch latest version AND optionally v1 (when vN > 1) for a list of arXiv IDs."""
    clean_ids = sorted({i for i in arxiv_ids if i})
    results: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    if not clean_ids:
        return results, "ok", warnings

    had_success = False
    last_err_status = "ok"
    for i in range(0, len(clean_ids), 25):
        chunk = clean_ids[i:i + 25]
        try:
            raw = bs._http_get(
                "https://export.arxiv.org/api/query",
                {"id_list": ",".join(chunk), "max_results": len(chunk)},
                min_interval=3.0,
                timeout=20,
                deadline=deadline,
            )
            had_success = True
            for rec in _parse_arxiv_atom(raw):
                aid = rec["arxiv_id"]
                if aid:
                    results[aid] = {"latest": rec, "v1": rec if rec["version_num"] == 1 else None}
        except Exception as exc:  # noqa: BLE001
            last_err_status = _classify_exc_status(exc)
            warnings.append(f"arxiv_batch: {bs._redact_secrets(str(exc))}")

    if include_v1:
        need_v1 = [f"{aid}v1" for aid, d in results.items() if d.get("v1") is None]
        for i in range(0, len(need_v1), 25):
            chunk = need_v1[i:i + 25]
            try:
                raw = bs._http_get(
                    "https://export.arxiv.org/api/query",
                    {"id_list": ",".join(chunk), "max_results": len(chunk)},
                    min_interval=3.0,
                    timeout=20,
                    deadline=deadline,
                )
                for rec in _parse_arxiv_atom(raw):
                    aid = rec["arxiv_id"]
                    if aid in results:
                        results[aid]["v1"] = rec
            except Exception as exc:  # noqa: BLE001
                if last_err_status == "ok":
                    last_err_status = _classify_exc_status(exc)
                warnings.append(f"arxiv_v1_batch: {bs._redact_secrets(str(exc))}")
    overall_status = "ok" if (not warnings) else ("partial" if had_success else last_err_status)
    return results, overall_status, warnings


def search_arxiv_reverse(
    title: str,
    authors: str = "",
    *,
    deadline: float | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    """2-stage arXiv reverse lookup: exact ti:\"title\" then au:surname + core phrase."""
    clean_t = bs._clean_text(title).replace('"', " ")
    if not clean_t:
        return None, "ok", ""
    queries = [f'ti:"{clean_t}"']
    surnames = sorted(_author_surnames(authors))
    toks = [w for w in re.findall(r"[A-Za-z0-9-]+", clean_t) if len(w) >= 3 and w.lower() not in bs.STOPWORDS_EN]
    if len(toks) >= 4:
        phrase = " ".join(toks[-5:] if ":" in clean_t else toks[:5])
        if surnames:
            queries.append(f'au:{surnames[0]} AND all:"{phrase}"')
        else:
            queries.append(f'all:"{phrase}"')

    had_success = False
    last_err_status = "ok"
    last_err_msg = ""
    for idx, q in enumerate(queries):
        try:
            raw = bs._http_get(
                "https://export.arxiv.org/api/query",
                {"search_query": q, "max_results": 5, "sortBy": "relevance"},
                min_interval=3.0,
                timeout=15,
                deadline=deadline,
            )
            recs = _parse_arxiv_atom(raw)
            had_success = True
        except Exception as exc:  # noqa: BLE001
            recs = []
            last_err_status = _classify_exc_status(exc)
            last_err_msg = bs._redact_secrets(str(exc))
            if last_err_status == "budget_exceeded":
                break
        for rec in recs:
            sim = _title_similarity(title, rec["title"])
            au_ov = _author_overlap(authors, rec["authors"]) if authors else 0.0
            if sim >= 0.72 or (idx == 1 and sim >= 0.40 and au_ov >= 0.50) or (au_ov >= 0.75 and sim >= 0.30):
                return rec, "ok", ""
    if had_success:
        return None, "ok", ""
    return None, last_err_status, last_err_msg


def fetch_biorxiv_lineage(
    doi: str,
    is_preprint_doi: bool = True,
    *,
    deadline: float | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    """Query CSHL bioRxiv/medRxiv details (forward) or pubs (reverse)."""
    norm_doi = bs._normalize_doi(doi)
    if not norm_doi:
        return None, "ok", ""
    endpoint_kind = "details" if is_preprint_doi else "pubs"
    servers = ("biorxiv", "medrxiv")
    if norm_doi.startswith("10.64898/"):
        servers = ("medrxiv", "biorxiv")
    had_ok = False
    last_err_status = "ok"
    last_err_msg = ""
    for srv in servers:
        try:
            data = _get_json(
                f"https://api.biorxiv.org/{endpoint_kind}/{srv}/{urllib.parse.quote(norm_doi, safe='/')}/na/json",
                min_interval=0.25,
                timeout=12,
                max_retries=0,
                deadline=deadline,
            )
            had_ok = True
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
                    det, _, _ = fetch_biorxiv_lineage(pre_doi, is_preprint_doi=True, deadline=deadline)
                    if det:
                        out["versions"] = det.get("versions") or []
                return out, "ok", ""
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
            }, "ok", ""
        except Exception as exc:  # noqa: BLE001
            last_err_status = _classify_exc_status(exc)
            last_err_msg = bs._redact_secrets(str(exc))
            if last_err_status == "budget_exceeded":
                break
            continue
    return None, ("ok" if had_ok else last_err_status), ("" if had_ok else last_err_msg)


def fetch_openalex_batch(
    dois: list[str],
    *,
    deadline: float | None = None,
) -> tuple[dict[str, dict[str, Any]], str, list[str]]:
    """Batch query OpenAlex works by DOI (including DataCite 10.48550/arXiv.* DOIs)."""
    clean_dois = sorted({bs._normalize_doi(d) for d in dois if bs._normalize_doi(d)})
    out: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    if not clean_dois:
        return out, "ok", warnings
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    mailto, _ = bs._get_mailto()
    select_fields = "id,doi,ids,title,publication_year,publication_date,authorships,primary_location,locations,biblio,type,is_retracted,cited_by_count,referenced_works_count"
    had_ok = False
    last_err_status = "ok"
    for i in range(0, len(clean_dois), 35):
        chunk = clean_dois[i:i + 35]
        filter_val = "doi:" + "|".join(f"https://doi.org/{d}" for d in chunk)
        params: dict[str, Any] = {"filter": filter_val, "per-page": len(chunk), "select": select_fields}
        if api_key:
            params["api_key"] = api_key
        elif mailto:
            params["mailto"] = mailto
        try:
            data = _get_json(
                "https://api.openalex.org/works",
                params=params,
                min_interval=0.08 if api_key else 0.15,
                timeout=15,
                deadline=deadline,
            )
            had_ok = True
            for row in (data.get("results") or []):
                parsed = _parse_openalex_work(row)
                for key_doi in parsed["all_dois"]:
                    out[key_doi] = parsed
                if parsed["arxiv_id"]:
                    out[f"arxiv:{parsed['arxiv_id']}"] = parsed
        except Exception as exc:  # noqa: BLE001
            last_err_status = _classify_exc_status(exc)
            warnings.append(f"openalex_batch: {bs._redact_secrets(str(exc))}")
            if last_err_status == "budget_exceeded":
                break
    overall = "ok" if not warnings else ("partial" if had_ok else last_err_status)
    return out, overall, warnings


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


def search_openalex_by_title(
    title: str,
    authors: str = "",
    *,
    deadline: float | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    mailto, _ = bs._get_mailto()
    select_fields = "id,doi,ids,title,publication_year,publication_date,authorships,primary_location,locations,biblio,type,is_retracted,cited_by_count"
    params: dict[str, Any] = {"search": title, "per-page": 5, "select": select_fields}
    if api_key:
        params["api_key"] = api_key
    elif mailto:
        params["mailto"] = mailto
    try:
        data = _get_json("https://api.openalex.org/works", params=params, min_interval=0.1, timeout=15, deadline=deadline)
        for row in (data.get("results") or []):
            parsed = _parse_openalex_work(row)
            sim = _title_similarity(title, parsed["title"])
            au_ov = _author_overlap(authors, parsed["authors"]) if authors else 1.0
            if sim >= 0.78 and au_ov >= 0.4:
                return parsed, "ok", ""
        return None, "ok", ""
    except Exception as exc:  # noqa: BLE001
        return None, _classify_exc_status(exc), bs._redact_secrets(str(exc))


def fetch_s2_batch(
    paper_ids: list[str],
    *,
    deadline: float | None = None,
) -> tuple[dict[str, dict[str, Any]], list[str], str]:
    """POST /paper/batch for up to 100 S2 paper IDs with retry/backoff and warning reporting."""
    clean = [p for p in dict.fromkeys(paper_ids) if p]
    out: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    if not clean:
        return out, warnings, "ok"
    s2_key, _ = bs._get_s2_key()
    headers = {"x-api-key": s2_key} if s2_key else {}
    fields = "title,year,authors,venue,publicationVenue,publicationTypes,publicationDate,externalIds,openAccessPdf,citationCount,url"
    had_ok = False
    last_err_status = "ok"

    for i in range(0, len(clean), 100):
        chunk = clean[i:i + 100]
        chunk_ok = False
        last_err = ""
        for attempt in range(3):
            code, data, err = _http_post_json(
                f"https://api.semanticscholar.org/graph/v1/paper/batch?fields={fields}",
                {"ids": chunk},
                headers=headers,
                timeout=15,
                min_interval=1.05,
                deadline=deadline,
            )
            if code == 200 and isinstance(data, list) and len(data) == len(chunk):
                chunk_ok = True
                had_ok = True
                null_rows = sum(1 for row in data if not isinstance(row, dict))
                if null_rows == len(chunk):
                    # Valid 200 response with zero matched papers for this chunk
                    pass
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
                break

            if err.startswith("budget_exceeded:"):
                last_err_status = "budget_exceeded"
                last_err = err
                break
            if code in (429, 500, 502, 503, 504) or code == 0 or not isinstance(data, list) or (isinstance(data, list) and len(data) != len(chunk)):
                if code == 200 and isinstance(data, list) and len(data) != len(chunk):
                    last_err = f"s2_batch length mismatch ({len(data)} != {len(chunk)})"
                    last_err_status = "http_200_malformed"
                elif code == 0:
                    last_err = err or "network_error"
                    last_err_status = "timeout" if "timeout" in last_err.lower() else "network_error"
                else:
                    last_err = f"HTTP {code}: {err}".strip(": ")
                    last_err_status = f"http_{code}"
                if attempt < 2:
                    wait_s = min(4.0, 1.0 * (2 ** attempt))
                    try:
                        bs._sleep_with_deadline(wait_s, deadline)
                    except bs.BudgetExceededError as bexc:
                        last_err_status = "budget_exceeded"
                        last_err = str(bexc)
                        break
                    continue
            else:
                last_err = f"HTTP {code}: {err}".strip(": ")
                last_err_status = f"http_{code}"
            break

        if not chunk_ok:
            warnings.append(f"s2_batch_failed(chunk={i // 100 + 1}, size={len(chunk)}): {last_err}")
            if last_err_status == "budget_exceeded":
                break

    overall = "ok" if not warnings else ("partial" if had_ok else last_err_status)
    return out, warnings, overall


def fetch_crossref_work(
    doi: str,
    *,
    deadline: float | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    norm = bs._normalize_doi(doi)
    if not norm or norm.startswith("10.48550/arxiv."):
        return None, "ok", ""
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
            deadline=deadline,
        )
        msg = data.get("message") or {}
        if not isinstance(msg, dict) or not msg:
            return None, "ok", ""
        ret_doi = bs._normalize_doi(msg.get("DOI"))
        if ret_doi and ret_doi != norm:
            return None, "id_mismatch", "crossref doi mismatch"
        titles = msg.get("title") or []
        title = bs._strip_markup(titles[0] if isinstance(titles, list) and titles else titles or "")
        containers = msg.get("container-title") or []
        venue = bs._strip_markup(containers[0] if isinstance(containers, list) and containers else containers or "")
        work_type = bs._clean_text(msg.get("type")).lower()
        preprint_venue_hints = (
            "arxiv", "biorxiv", "medrxiv", "research square", "ssrn",
            "chemrxiv", "authorea", "preprints.org", "osf preprints",
        )
        is_formal = (
            work_type in {"journal-article", "proceedings-article", "book-chapter", "monograph", "edited-book", "book"}
            and not bs._is_preprint_doi(ret_doi or norm)
            and not any(h in venue.lower() for h in preprint_venue_hints)
        )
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
            "doi": ret_doi or norm,
            "title": title,
            "authors": " and ".join(authors),
            "venue": venue,
            "type": work_type,
            "work_type": work_type,
            "is_formal": is_formal,
            "year": year,
            "publication_date": pub_date[:10],
            "volume": bs._clean_text(msg.get("volume")),
            "issue": bs._clean_text(msg.get("issue")),
            "page": bs._clean_text(msg.get("page")),
            "url": bs._clean_text(msg.get("URL")) or f"https://doi.org/{ret_doi or norm}",
            "references": refs,
        }, "ok", ""
    except bs.HttpFetchError as exc:
        if exc.status_code == 404:
            return None, "ok", ""
        return None, _classify_exc_status(exc), bs._redact_secrets(str(exc))
    except Exception as exc:  # noqa: BLE001
        return None, _classify_exc_status(exc), bs._redact_secrets(str(exc))


def _parse_openreview_note(n: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(n, dict):
        return None
    def _val(c: dict[str, Any], key: str) -> Any:
        v = c.get(key)
        return v.get("value") if isinstance(v, dict) else v
    c = n.get("content") or {}
    nt = bs._clean_text(_val(c, "title"))
    if not nt:
        return None
    nau = _val(c, "authors") or []
    venue = bs._clean_text(_val(c, "venue"))
    venueid = bs._clean_text(_val(c, "venueid"))
    v_norm, tier = _canonical_venue(venue)
    is_corr = "corr" in venue.lower() or "dblp.org/journals/corr" in venueid.lower()
    is_withdrawn = "withdrawn" in venue.lower() or "withdrawn" in venueid.lower()
    is_rejected = "rejected" in venue.lower() or "rejected" in venueid.lower()
    fid = bs._clean_text(n.get("forum") or n.get("id"))
    return {
        "forum_id": fid,
        "forum_url": f"https://openreview.net/forum?id={fid}",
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


def fetch_openreview_forum_by_id(
    forum_id: str,
    *,
    deadline: float | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    fid = bs._clean_text(forum_id)
    if not fid:
        return None, "ok", ""
    try:
        data = _get_json(
            "https://api2.openreview.net/notes",
            params={"id": fid},
            min_interval=0.25,
            timeout=12,
            max_retries=1,
            deadline=deadline,
        )
        notes = data.get("notes") or []
        for n in notes:
            parsed = _parse_openreview_note(n)
            if parsed and parsed["forum_id"] == fid:
                return parsed, "ok", ""
        return None, "ok", ""
    except Exception as exc:  # noqa: BLE001
        return None, _classify_exc_status(exc), bs._redact_secrets(str(exc))


def search_openreview_forum(
    title: str,
    authors: str = "",
    *,
    deadline: float | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    """Query public OpenReview API v2 /notes/search?source=forum (no auth required)."""
    clean_t = bs._clean_text(title)
    if not clean_t:
        return None, "ok", ""
    try:
        data = _get_json(
            "https://api2.openreview.net/notes/search",
            params={"term": clean_t[:220], "source": "forum", "limit": 5},
            min_interval=0.25,
            timeout=12,
            max_retries=1,
            deadline=deadline,
        )
        notes = data.get("notes") or []
    except Exception as exc:  # noqa: BLE001
        return None, _classify_exc_status(exc), bs._redact_secrets(str(exc))

    best: dict[str, Any] | None = None
    best_score = 0.0
    for n in notes:
        parsed = _parse_openreview_note(n)
        if not parsed:
            continue
        nt = parsed["title"]
        nau = parsed["authors"]
        sim = _title_similarity(clean_t, nt)
        # A shared subtitle or method name does not establish paper identity.
        # Require independent author agreement for any non-exact title.
        exact = bs._normalize_title(clean_t) == bs._normalize_title(nt)
        if not exact and (sim < 0.50 or _author_overlap(authors, nau) < 0.60):
            continue
        if exact and _author_surnames(authors) and _author_surnames(nau) and not _author_overlap(authors, nau):
            continue
        # Prefer peer-reviewed conference forums over CoRR mirrors
        bonus = 0.2 if (parsed["venue"] and not parsed["is_corr_mirror"]) else 0.0
        score = sim + bonus + (1.0 if exact else 0.0)
        if score > best_score:
            best_score = score
            best = parsed
    return best, "ok", ""


# ---------------------------------------------------------------------------
# Paid API Boosters (Parallel REST, Exa REST, Optional Firecrawl Rescue)
# ---------------------------------------------------------------------------

def _paid_parallel_search(
    query: str,
    objective: str,
    budget: PaidBudgetTracker,
    max_results: int = 6,
    *,
    target_id: str = "",
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    lkey = budget.make_logical_key("parallel_search", {"q": query[:180], "obj": objective[:200], "n": max_results}, target_id)
    state, cached = budget.lookup_logical_op(lkey)
    if state == "cached":
        return cached or []
    if state == "blocked_uncertain" or not budget.has_paid_search():
        return []
    for key in budget.parallel_keys:
        with budget._lock:
            if key in budget.disabled_keys:
                continue
        attempt = _PaidAttempt(budget, lkey, target_id)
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
            deadline=deadline,
            attempt=attempt,
        )
        req_id = attempt.request_id
        if not req_id:
            break
        if code in (401, 402, 403):
            with budget._lock:
                budget.disabled_keys.add(key)
            budget.finalize_attempt(req_id, lkey, "failed", mark_logical_op=False)
            budget.record("parallel_search", f"http_{code}", err)
            continue
        if code == 200 and isinstance(data, dict):
            rows = data.get("results") or []
            budget.finalize_attempt(req_id, lkey, "completed", result=rows)
            budget.record("parallel_search", "ok", f"{len(rows)} hits")
            return rows
        is_uncertain = code == 0 and ("timeout" in err.lower() or "budget_exceeded" in err.lower())
        budget.finalize_attempt(req_id, lkey, "uncertain_timeout" if is_uncertain else "failed")
        budget.record("parallel_search", f"http_{code}", err)
        break
    return []


def _paid_exa_search(
    query: str,
    budget: PaidBudgetTracker,
    include_domains: list[str] | None = None,
    num_results: int = 6,
    *,
    target_id: str = "",
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    lkey = budget.make_logical_key("exa_search", {"q": query[:200], "dom": include_domains or [], "n": num_results}, target_id)
    state, cached = budget.lookup_logical_op(lkey)
    if state == "cached":
        return cached or []
    if state == "blocked_uncertain" or not budget.has_paid_search():
        return []
    for key in budget.exa_keys:
        with budget._lock:
            if key in budget.disabled_keys:
                continue
        attempt = _PaidAttempt(budget, lkey, target_id)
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
            deadline=deadline,
            attempt=attempt,
        )
        req_id = attempt.request_id
        if not req_id:
            break
        if code in (401, 402, 403):
            with budget._lock:
                budget.disabled_keys.add(key)
            budget.finalize_attempt(req_id, lkey, "failed", mark_logical_op=False)
            budget.record("exa_search", f"http_{code}", err)
            continue
        if code == 200 and isinstance(data, dict):
            rows = data.get("results") or []
            budget.finalize_attempt(req_id, lkey, "completed", result=rows)
            budget.record("exa_search", "ok", f"{len(rows)} hits")
            return rows
        is_uncertain = code == 0 and ("timeout" in err.lower() or "budget_exceeded" in err.lower())
        budget.finalize_attempt(req_id, lkey, "uncertain_timeout" if is_uncertain else "failed")
        budget.record("exa_search", f"http_{code}", err)
        break
    return []


def _paid_extract_pages(
    urls: list[str],
    objective: str,
    budget: PaidBudgetTracker,
    *,
    target_id: str = "",
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    """Extract clean markdown/full content using Parallel /extract -> Exa /contents."""
    clean_urls = [u for u in dict.fromkeys(urls) if u.startswith(("http://", "https://"))][:3]
    if not clean_urls:
        return []
    lkey = budget.make_logical_key("paid_extract", {"urls": clean_urls, "obj": objective[:160]}, target_id)
    state, cached = budget.lookup_logical_op(lkey)
    if state == "cached":
        return cached or []
    if state == "blocked_uncertain" or not budget.has_paid_extract():
        return []

    for key in budget.parallel_keys:
        with budget._lock:
            if key in budget.disabled_keys:
                continue
        attempt = _PaidAttempt(budget, lkey, target_id)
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
            deadline=deadline,
            attempt=attempt,
        )
        req_id = attempt.request_id
        if not req_id:
            break
        if code in (401, 402, 403):
            with budget._lock:
                budget.disabled_keys.add(key)
            budget.finalize_attempt(req_id, lkey, "failed", mark_logical_op=False)
            budget.record("parallel_extract", f"http_{code}", err)
            continue
        if code == 200 and isinstance(data, dict):
            rows = data.get("results") or []
            out = []
            for r in rows:
                txt = (r.get("full_content") or "\n".join(r.get("excerpts") or [])).strip()
                if len(txt) >= 400:
                    out.append({"url": r.get("url", ""), "title": r.get("title", ""), "text": txt, "transport": "parallel_extract"})
            if out:
                budget.finalize_attempt(req_id, lkey, "completed", result=out)
                budget.record("parallel_extract", "ok", f"{len(out)} pages")
                return out
            budget.finalize_attempt(req_id, lkey, "completed", result=[])
            budget.record("parallel_extract", "empty_extract", f"{len(rows)} raw rows <400c")
            break
        is_uncertain = code == 0 and ("timeout" in err.lower() or "budget_exceeded" in err.lower())
        budget.finalize_attempt(req_id, lkey, "uncertain_timeout" if is_uncertain else "failed")
        budget.record("parallel_extract", f"http_{code}", err)
        break

    if budget.has_paid_extract():
        for key in budget.exa_keys:
            with budget._lock:
                if key in budget.disabled_keys:
                    continue
            attempt = _PaidAttempt(budget, lkey, target_id)
            code, data, err = _http_post_json(
                "https://api.exa.ai/contents",
                {"urls": clean_urls, "text": {"maxCharacters": 28000}, "livecrawl": "fallback"},
                headers={"x-api-key": key},
                timeout=15,
                min_interval=0.15,
                deadline=deadline,
                attempt=attempt,
            )
            req_id = attempt.request_id
            if not req_id:
                break
            if code in (401, 402, 403):
                with budget._lock:
                    budget.disabled_keys.add(key)
                budget.finalize_attempt(req_id, lkey, "failed", mark_logical_op=False)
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
                    budget.finalize_attempt(req_id, lkey, "completed", result=out)
                    budget.record("exa_contents", "ok", f"{len(out)} pages")
                    return out
                budget.finalize_attempt(req_id, lkey, "completed", result=[])
                budget.record("exa_contents", "empty_extract", f"{len(rows)} raw rows <400c")
                break
            is_uncertain = code == 0 and ("timeout" in err.lower() or "budget_exceeded" in err.lower())
            budget.finalize_attempt(req_id, lkey, "uncertain_timeout" if is_uncertain else "failed")
            budget.record("exa_contents", f"http_{code}", err)
            break

    return []


def _discover_conference_via_paid(
    title: str,
    arxiv_id: str,
    authors: str,
    budget: PaidBudgetTracker,
    *,
    target_id: str = "",
    deadline: float | None = None,
) -> dict[str, Any] | None:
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
    hits = _paid_parallel_search(q_str, objective, budget, max_results=6, target_id=target_id, deadline=deadline)
    if not hits:
        hits = _paid_exa_search(q_str, budget, include_domains=_AUTHORITATIVE_DOMAINS, num_results=6, target_id=target_id, deadline=deadline)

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


def _discover_preprint_via_paid(
    title: str,
    authors: str,
    budget: PaidBudgetTracker,
    *,
    target_id: str = "",
    deadline: float | None = None,
) -> dict[str, str]:
    """Reverse paid rescue to find an arXiv/bioRxiv/medRxiv/OpenReview precursor."""
    if not budget.has_paid_search():
        return {}
    q_str = f'"{title[:110]}" (site:arxiv.org OR site:biorxiv.org OR site:medrxiv.org OR site:openreview.net)'
    hits = _paid_parallel_search(
        q_str,
        f"Find arXiv, bioRxiv, medRxiv preprint or OpenReview submission matching '{title[:120]}'.",
        budget,
        max_results=5,
        target_id=target_id,
        deadline=deadline,
    )
    if not hits:
        hits = _paid_exa_search(q_str, budget, include_domains=["arxiv.org", "biorxiv.org", "medrxiv.org", "openreview.net"], num_results=5, target_id=target_id, deadline=deadline)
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
        self._in_heading = False
        self._heading_buf: list[str] = []
        self._in_caption = False
        self._cap_buf: list[str] = []
        self._in_bib = False
        self._bib_buf: list[str] = []
        self._in_abs = False
        self._abs_buf: list[str] = []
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

    def finalize(self) -> dict[str, Any]:
        return {
            "source_kind": "arxiv_html",
            "sections": self.sections,
            "captions": self.captions,
            "bibitems": self.bibitems,
            "abstract": self.abstract,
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
    max_total_extracted = 12 * 1024 * 1024
    max_members = 200
    total_extracted = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:*") as tf:
            for count, member in enumerate(tf.getmembers(), start=1):
                if count > max_members:
                    break
                if not member.isfile() or member.size > 3 * 1024 * 1024:
                    continue
                if member.name.lower().endswith((".tex", ".bbl")):
                    fobj = tf.extractfile(member)
                    if fobj:
                        chunk = fobj.read(3 * 1024 * 1024 + 1)
                        if len(chunk) > 3 * 1024 * 1024:
                            continue
                        total_extracted += len(chunk)
                        if total_extracted > max_total_extracted:
                            break
                        texts.append((member.name.lower(), chunk.decode("utf-8", errors="replace")))
    except tarfile.TarError:
        try:
            dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
            decomp = dec.decompress(raw_bytes, max_total_extracted + 1)
            if len(decomp) > max_total_extracted or dec.unconsumed_tail:
                return {}
            tail = dec.flush()
            if len(decomp) + len(tail) > max_total_extracted:
                return {}
            plain = (decomp + tail).decode("utf-8", errors="replace")
            texts.append(("main.tex", plain))
        except Exception:  # noqa: BLE001
            plain = raw_bytes[:max_total_extracted].decode("utf-8", errors="replace")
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
        for bm in re.finditer(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}(.*?)(?=\\bibitem|\\end\{thebibliography\}|\Z)", bbl_all, re.DOTALL):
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
    }


def _fetch_arxiv_version_struct(arxiv_id: str, version_str: str, *, deadline: float | None = None) -> dict[str, Any]:
    ver = version_str or "v1"
    # Try fast HTML5 first
    try:
        raw_html = bs._http_get(
            f"https://arxiv.org/html/{arxiv_id}{ver}",
            min_interval=0.6,
            timeout=12,
            max_retries=0,
            deadline=deadline,
            max_bytes=6 * 1024 * 1024,
        )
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
        raw_src = bs._http_get(
            f"https://arxiv.org/e-print/{arxiv_id}{ver}",
            min_interval=1.0,
            timeout=18,
            max_retries=0,
            deadline=deadline,
            max_bytes=MAX_EPRINT_BYTES,
        )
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
    }


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


_SUBFIG_LABEL_RE = re.compile(r"^\([a-z0-9]{1,3}\)\s*(?:[^.]{0,50}\.?)$", re.IGNORECASE)
_CAP_PREFIX_RE = re.compile(r"^(?:figure|fig\.?|table|tab\.?|algorithm)\s+[A-Za-z0-9.-]+\s*[:.]\s*", re.IGNORECASE)
_REF_LEAD_LABEL_RE = re.compile(r"^(?:\[[^\]]{1,40}\]\s*|\d+[.)]\s*|\([A-Za-z0-9,&.\s-]{2,40}\)\s*)")
_REF_DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s,;]+)")
_REF_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_REF_WORD_RE = re.compile(r"[a-z]{4,}")


def _is_standalone_subfigure_caption(cap: str) -> bool:
    s = bs._clean_text(cap)
    if not s:
        return True
    if _CAP_PREFIX_RE.match(s):
        return False
    return bool(_SUBFIG_LABEL_RE.match(s))


def _caption_match_key(cap: str) -> str:
    s = _CAP_PREFIX_RE.sub("", bs._clean_text(cap))
    return _norm_key(s)[:45]


def _ref_match_key(raw_ref: str) -> str:
    """Normalize a bibliography line across [citekey], [1], and author-year styles."""
    s = bs._clean_text(raw_ref)
    if not s:
        return ""
    doi_m = _REF_DOI_RE.search(s)
    if doi_m:
        nd = bs._normalize_doi(doi_m.group(1).rstrip(".)]}"))
        if nd:
            return f"doi:{nd}"
    # Strip leading [citekey] or [1] or numeric bullet
    body = _REF_LEAD_LABEL_RE.sub("", s).strip()
    yr_m = _REF_YEAR_RE.search(body)
    yr = yr_m.group(1) if yr_m else ""
    words = [w for w in _REF_WORD_RE.findall(body.lower()) if w not in bs.STOPWORDS_EN and w not in ("arxiv", "preprint", "proceedings", "conference", "journal", "pages", "volume", "international", "neural", "information", "processing", "systems")]
    if not yr and len(words) < 2:
        # Pure citekey with no bibliographic text (e.g. from \cite{foo})
        return ""
    surname = words[0] if words else ""
    top_words = sorted(set(words[1:8]))[:5]
    if not surname and not top_words:
        return ""
    return f"meta:{surname}:{yr}:{'_'.join(top_words)}"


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

    cap1 = [c for c in (v1_struct.get("captions") or []) if not _is_standalone_subfigure_caption(c)]
    capf = [c for c in (vf_struct.get("captions") or []) if not _is_standalone_subfigure_caption(c)]
    cap1_keys = {_caption_match_key(c) for c in cap1 if _caption_match_key(c)}
    capf_keys = {_caption_match_key(c) for c in capf if _caption_match_key(c)}
    captions_added_all = [c for c in capf if _caption_match_key(c) and _caption_match_key(c) not in cap1_keys]
    captions_removed_all = [c for c in cap1 if _caption_match_key(c) and _caption_match_key(c) not in capf_keys]
    captions_added = captions_added_all[:10]

    bib1 = v1_struct.get("bibitems") or (v1_refs_fallback or [])
    bibf = vf_struct.get("bibitems") or (vf_refs_fallback or [])
    bib1_key_list = [(_ref_match_key(b), b) for b in bib1]
    bibf_key_list = [(_ref_match_key(b), b) for b in bibf]
    bib1_keys = {k for k, _ in bib1_key_list if k}
    bibf_keys = {k for k, _ in bibf_key_list if k}
    refs_comparable = bool(bib1_keys and bibf_keys)
    if refs_comparable:
        added_refs_all = [b for k, b in bibf_key_list if k and k not in bib1_keys]
        removed_refs_all = [b for k, b in bib1_key_list if k and k not in bibf_keys]
    else:
        added_refs_all = []
        removed_refs_all = []
    added_refs = added_refs_all[:15]

    has_fulltext_both = bool((sec1 or cap1) and (secf or capf))
    has_observable_delta = bool(
        title_changed
        or abs_changes
        or sections_added_all
        or sections_removed_all
        or captions_added_all
        or captions_removed_all
        or added_refs_all
        or removed_refs_all
    )
    return {
        "has_fulltext_diff": has_fulltext_both,
        "has_observable_delta": has_observable_delta,
        "refs_comparable": refs_comparable,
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


def _extract_verified_reviews(
    forum_url: str,
    budget: PaidBudgetTracker,
    *,
    target_id: str = "",
    deadline: float | None = None,
) -> tuple[str, list[str], str]:
    """Attempt to extract real public peer-review excerpts via Parallel/Exa."""
    if not forum_url or not budget.has_paid_extract():
        return "inferred_from_diff", [], ""
    pages = _paid_extract_pages(
        [forum_url],
        "Extract official reviewer weaknesses, questions, soundness ratings, author rebuttals, and acceptance decision.",
        budget,
        target_id=target_id,
        deadline=deadline,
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


def _input_fingerprint(parsed_inputs: list[dict[str, Any]], *, deep_diff: bool = True) -> str:
    payload = [
        {
            "raw": p.get("raw_input", ""),
            "doi": p.get("doi", ""),
            "arxiv": p.get("arxiv_id", ""),
            "pmid": p.get("pmid", ""),
            "title": p.get("title", ""),
            "authors": p.get("authors", ""),
            "deep_diff": bool(deep_diff),
            "openreview_match_version": 3,
        }
        for p in parsed_inputs
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:24]


def _save_evolve_checkpoint(
    checkpoint_path: Path | None,
    *,
    fingerprint: str,
    phase: str,
    slots: list[dict[str, Any]],
    global_warnings: list[str],
    budget: PaidBudgetTracker,
) -> None:
    if not checkpoint_path:
        return
    doc = {
        "record_type": "bear_evolve_checkpoint",
        "version": BEAR_VERSION,
        "fingerprint": fingerprint,
        "phase": phase,
        "updated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "paid_usage": budget.summary(),
        "global_warnings": list(global_warnings),
        "slots": slots,
    }
    bs._atomic_write_json(checkpoint_path, doc)


def _summarize_evolve_slots(slots: list[dict[str, Any]], global_warnings: list[str]) -> dict[str, Any]:
    active = [s for s in slots if s.get("slot_status") != "skipped_max_targets"]
    skipped = [s for s in slots if s.get("slot_status") == "skipped_max_targets"]
    verified_items = [s["item"] for s in slots if s.get("slot_status") == "verified" and isinstance(s.get("item"), dict)]
    any_budget = any(s.get("slot_status") == "budget_exceeded" for s in active)
    all_net_failed = bool(active) and all(s.get("slot_status") == "unverified_network_failed" for s in active) and len(verified_items) == 0
    any_source_err = bool(global_warnings) or any(
        st != "ok"
        for s in active
        for st in (s.get("source_statuses") or {}).values()
    ) or any(s.get("slot_status") == "unverified_network_failed" for s in active)

    warnings = list(dict.fromkeys(global_warnings))
    for s in slots:
        for w in s.get("warnings") or []:
            if w not in warnings:
                warnings.append(w)
    if skipped:
        warnings.append(f"truncated_targets: {len(skipped)} target(s) skipped due to --max-targets")

    if all_net_failed and not any_budget:
        status, ok_flag, exit_code = "all_failed", False, 3
    elif any_budget:
        status, ok_flag, exit_code = "budget_exceeded", len(verified_items) > 0, 0
    elif any_source_err or skipped:
        status, ok_flag, exit_code = "partial", True, 0
    else:
        status, ok_flag, exit_code = "ok", True, 0

    return {
        "ok": ok_flag,
        "status": status,
        "exit_code": exit_code,
        "verified_count": len(verified_items),
        "total_targets": len(slots),
        "truncated_targets": [
            {"input_index": s["input_index"], "target_id": s["target_id"], "raw_input": s["raw_input"]}
            for s in skipped
        ],
        "warnings": warnings,
        "items": verified_items,
        "slots": slots,
    }


def resolve_papers(
    parsed_inputs: list[dict[str, Any]],
    *,
    budget: PaidBudgetTracker,
    deep_diff: bool = True,
    max_deep_pairs: int = 6,
    workers: int = 3,
    max_targets: int = 20,
    deadline: float | None = None,
    checkpoint_path: Path | None = None,
    resume: bool = False,
    return_slots: bool = False,
) -> Any:
    workers = max(1, min(4, int(workers)))
    parsed_inputs = [dict(p) for p in parsed_inputs]
    n_total = len(parsed_inputs)
    fp = _input_fingerprint(parsed_inputs, deep_diff=deep_diff)
    global_warnings: list[str] = []

    slots: list[dict[str, Any]] = []
    for idx, p in enumerate(parsed_inputs):
        tid = p.get("bib_key") or p.get("arxiv_id") or p.get("doi") or f"t{idx + 1}"
        st = "skipped_max_targets" if idx >= max_targets else "pending"
        slots.append({
            "input_index": idx,
            "target_id": tid,
            "raw_input": p.get("raw_input", ""),
            "slot_status": st,
            "verified_sources": [],
            "source_statuses": {},
            "source_errors": {},
            "warnings": [],
            "item": None,
        })

    if resume and checkpoint_path and checkpoint_path.is_file():
        try:
            ck = json.loads(checkpoint_path.read_text(encoding="utf-8-sig"))
            if isinstance(ck, dict) and ck.get("fingerprint") == fp and isinstance(ck.get("slots"), list) and len(ck["slots"]) == n_total:
                for idx, prev_s in enumerate(ck["slots"]):
                    if isinstance(prev_s, dict) and prev_s.get("slot_status") in ("verified", "not_found"):
                        slots[idx] = prev_s
                for gw in (ck.get("global_warnings") or []):
                    if gw not in global_warnings:
                        global_warnings.append(gw)
        except Exception:  # noqa: BLE001
            pass

    active_indices = [i for i in range(min(n_total, max_targets)) if slots[i]["slot_status"] == "pending"]
    if not active_indices:
        summary = _summarize_evolve_slots(slots, global_warnings)
        return summary if return_slots else summary["items"]

    # Phase 1a: Batch OpenAlex & S2 for known strong IDs
    biorxiv_cache: dict[str, dict[str, Any]] = {}
    oa_title_cache: dict[int, dict[str, Any]] = {}
    or_cache: dict[int, dict[str, Any]] = {}
    or_miss_cache: set[tuple[str, str, str]] = set()
    or_cache_lock = threading.Lock()
    queried_oa_dois: set[str] = set()
    queried_s2_ids: set[str] = set()

    def _or_lookup_key(title: str, authors: str, forum_id: str) -> tuple[str, str, str]:
        surnames = sorted(_author_surnames(authors))
        return (bs._normalize_title(title), surnames[0] if surnames else "", bs._clean_text(forum_id))

    seed_dois: list[str] = []
    seed_s2_ids: list[str] = []
    for idx in active_indices:
        p = parsed_inputs[idx]
        if p["doi"]:
            seed_dois.append(p["doi"])
            queried_oa_dois.add(p["doi"])
            sid_d = f"DOI:{p['doi']}"
            seed_s2_ids.append(sid_d)
            queried_s2_ids.add(sid_d)
        if p["arxiv_id"]:
            ad = f"10.48550/arxiv.{p['arxiv_id']}"
            seed_dois.append(ad)
            queried_oa_dois.add(ad)
            sid_a = f"ARXIV:{p['arxiv_id']}"
            seed_s2_ids.append(sid_a)
            queried_s2_ids.add(sid_a)
        if p["pmid"]:
            sid_p = f"PMID:{p['pmid']}"
            seed_s2_ids.append(sid_p)
            queried_s2_ids.add(sid_p)

    oa_map, oa_st, oa_warn = fetch_openalex_batch(seed_dois, deadline=deadline)
    global_warnings.extend(oa_warn)
    s2_map, s2_warn, s2_st = fetch_s2_batch(seed_s2_ids, deadline=deadline)
    global_warnings.extend(s2_warn)

    for idx in active_indices:
        p = parsed_inputs[idx]
        if p["doi"] or p["arxiv_id"]:
            slots[idx]["source_statuses"]["openalex_batch"] = oa_st
        if p["doi"] or p["arxiv_id"] or p["pmid"]:
            slots[idx]["source_statuses"]["s2_batch"] = s2_st

    _save_evolve_checkpoint(checkpoint_path, fingerprint=fp, phase="phase1a", slots=slots, global_warnings=global_warnings, budget=budget)

    # Phase 1b: Concurrent per-target bridging (worker returns local immutable dict, main thread merges)
    def _phase1b_worker(idx: int) -> dict[str, Any]:
        p_local = dict(parsed_inputs[idx])
        local_statuses: dict[str, str] = {}
        local_errors: dict[str, str] = {}
        oa_hit = oa_map.get(p_local["doi"]) or oa_map.get(f"arxiv:{p_local['arxiv_id']}")
        s2_hit = s2_map.get(f"ARXIV:{p_local['arxiv_id']}") or s2_map.get(f"DOI:{p_local['doi']}") or s2_map.get(f"PMID:{p_local['pmid']}")
        oa_title_hit = None
        if not oa_hit and p_local["title"]:
            oa_title_hit, st, err = search_openalex_by_title(p_local["title"], p_local["authors"], deadline=deadline)
            local_statuses["openalex_title"] = st
            if err:
                local_errors["openalex_title"] = err
            if oa_title_hit:
                oa_hit = oa_title_hit
                if oa_hit["doi"]:
                    p_local["doi"] = p_local["doi"] or oa_hit["doi"]
                if oa_hit["arxiv_id"]:
                    p_local["arxiv_id"] = p_local["arxiv_id"] or oa_hit["arxiv_id"]

        if s2_hit and s2_hit.get("arxiv_id") and not p_local["arxiv_id"]:
            p_local["arxiv_id"] = s2_hit["arxiv_id"]
        if oa_hit and oa_hit.get("arxiv_id") and not p_local["arxiv_id"]:
            p_local["arxiv_id"] = oa_hit["arxiv_id"]
        if not p_local["title"]:
            p_local["title"] = (oa_hit or {}).get("title") or (s2_hit or {}).get("title") or ""
        if not p_local["authors"]:
            p_local["authors"] = (oa_hit or {}).get("authors") or (s2_hit or {}).get("authors") or ""

        binfo_hit = None
        if p_local["doi"].startswith(("10.1101/", "10.64898/")):
            binfo_hit, st, err = fetch_biorxiv_lineage(p_local["doi"], is_preprint_doi=True, deadline=deadline)
            local_statuses["biorxiv"] = st
            if err:
                local_errors["biorxiv"] = err
        elif p_local["doi"] and not p_local["arxiv_id"] and not p_local["doi"].startswith("10.48550/"):
            binfo_cand, st, err = fetch_biorxiv_lineage(p_local["doi"], is_preprint_doi=False, deadline=deadline)
            local_statuses["biorxiv"] = st
            if err:
                local_errors["biorxiv"] = err
            if binfo_cand and binfo_cand.get("preprint_doi"):
                binfo_hit = binfo_cand

        or_hit = None
        known_fid = bs._clean_text(p_local.get("openreview_id"))
        if known_fid:
            or_hit, st, err = fetch_openreview_forum_by_id(known_fid, deadline=deadline)
            local_statuses["openreview"] = st
            if err:
                local_errors["openreview"] = err
            if st == "ok" and not or_hit:
                with or_cache_lock:
                    or_miss_cache.add(_or_lookup_key(p_local["title"], p_local["authors"], known_fid))
        elif p_local["title"]:
            okey = _or_lookup_key(p_local["title"], p_local["authors"], "")
            with or_cache_lock:
                already_missed = okey in or_miss_cache
            if not already_missed:
                or_hit, st, err = search_openreview_forum(p_local["title"], p_local["authors"], deadline=deadline)
                local_statuses["openreview"] = st
                if err:
                    local_errors["openreview"] = err
                if st == "ok" and not or_hit:
                    with or_cache_lock:
                        or_miss_cache.add(okey)

        if not p_local["arxiv_id"] and p_local["title"] and not binfo_hit:
            arx_rev, st, err = search_arxiv_reverse(p_local["title"], p_local["authors"], deadline=deadline)
            local_statuses["arxiv_reverse"] = st
            if err:
                local_errors["arxiv_reverse"] = err
            if arx_rev and arx_rev.get("arxiv_id"):
                p_local["arxiv_id"] = arx_rev["arxiv_id"]

        return {
            "idx": idx,
            "p_updated": p_local,
            "oa_title_hit": oa_title_hit,
            "binfo": binfo_hit,
            "or_hit": or_hit,
            "source_statuses": local_statuses,
            "source_errors": local_errors,
        }

    p1b_done = 0
    if deadline is None or (deadline - time.monotonic()) > 0.5:
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
        fmap = {pool.submit(_phase1b_worker, idx): idx for idx in active_indices}
        try:
            wait_t = max(0.01, deadline - time.monotonic()) if deadline is not None else None
            for fut in concurrent.futures.as_completed(fmap, timeout=wait_t):
                idx = fmap[fut]
                try:
                    res = fut.result()
                    parsed_inputs[idx].update(res["p_updated"])
                    if res["oa_title_hit"]:
                        oa_title_cache[idx] = res["oa_title_hit"]
                    if res["binfo"] and parsed_inputs[idx]["doi"]:
                        biorxiv_cache[parsed_inputs[idx]["doi"]] = res["binfo"]
                    if res["or_hit"]:
                        or_cache[idx] = res["or_hit"]
                    slots[idx]["source_statuses"].update(res["source_statuses"])
                    slots[idx]["source_errors"].update(res["source_errors"])
                except Exception as exc:  # noqa: BLE001
                    slots[idx]["source_statuses"]["phase1b"] = _classify_exc_status(exc)
                    slots[idx]["source_errors"]["phase1b"] = bs._redact_secrets(str(exc))
                p1b_done += 1
                if p1b_done % 5 == 0:
                    _save_evolve_checkpoint(checkpoint_path, fingerprint=fp, phase="phase1b", slots=slots, global_warnings=global_warnings, budget=budget)
        except concurrent.futures.TimeoutError:
            pass
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        for fut, idx in fmap.items():
            if not fut.done():
                fut.cancel()
                slots[idx]["source_statuses"]["phase1b"] = "budget_exceeded"
                slots[idx]["slot_status"] = "budget_exceeded"
    else:
        for idx in active_indices:
            slots[idx]["source_statuses"]["phase1b"] = "budget_exceeded"
            slots[idx]["slot_status"] = "budget_exceeded"

    _save_evolve_checkpoint(checkpoint_path, fingerprint=fp, phase="phase1b_done", slots=slots, global_warnings=global_warnings, budget=budget)

    # Phase 2: Batch-fetch discovered arXiv IDs & secondary OA/S2 enrichment
    pending_indices = [i for i in active_indices if slots[i]["slot_status"] == "pending"]
    all_arxiv_ids = [parsed_inputs[i]["arxiv_id"] for i in pending_indices if parsed_inputs[i]["arxiv_id"]]
    arxiv_map: dict[str, dict[str, Any]] = {}
    if all_arxiv_ids and (deadline is None or (deadline - time.monotonic()) > 0.5):
        arxiv_map, arx_st, arx_warn = fetch_arxiv_batch(all_arxiv_ids, include_v1=bool(deep_diff), deadline=deadline)
        global_warnings.extend(arx_warn)
        for i in pending_indices:
            if parsed_inputs[i]["arxiv_id"]:
                slots[i]["source_statuses"]["arxiv_batch"] = arx_st

    extra_dois: list[str] = []
    extra_oa_owners: list[int] = []
    extra_s2: list[str] = []
    extra_s2_owners: list[int] = []
    for i in pending_indices:
        p = parsed_inputs[i]
        aid = p["arxiv_id"]
        slot_need_oa = False
        slot_need_s2 = False
        if aid:
            ad = f"10.48550/arxiv.{aid}"
            if f"arxiv:{aid}" not in oa_map and ad not in queried_oa_dois:
                extra_dois.append(ad)
                queried_oa_dois.add(ad)
                slot_need_oa = True
            sa = f"ARXIV:{aid}"
            if sa not in s2_map and sa not in queried_s2_ids:
                extra_s2.append(sa)
                queried_s2_ids.add(sa)
                slot_need_s2 = True
        binfo = biorxiv_cache.get(p["doi"])
        if binfo and binfo.get("published_doi"):
            pdoi = bs._normalize_doi(binfo["published_doi"])
            if pdoi and pdoi not in queried_oa_dois:
                extra_dois.append(pdoi)
                queried_oa_dois.add(pdoi)
                slot_need_oa = True
            sp = f"DOI:{pdoi}"
            if pdoi and sp not in queried_s2_ids:
                extra_s2.append(sp)
                queried_s2_ids.add(sp)
                slot_need_s2 = True
        if slot_need_oa:
            extra_oa_owners.append(i)
        if slot_need_s2:
            extra_s2_owners.append(i)

    if extra_dois and (deadline is None or (deadline - time.monotonic()) > 0.5):
        oa2, oa2_st, oa2_warn = fetch_openalex_batch(extra_dois, deadline=deadline)
        oa_map.update(oa2)
        global_warnings.extend(oa2_warn)
        for i in extra_oa_owners:
            slots[i]["source_statuses"]["openalex_batch2"] = oa2_st
    if extra_s2 and (deadline is None or (deadline - time.monotonic()) > 0.5):
        s2_extra, s2_warn2, s2_st2 = fetch_s2_batch(extra_s2, deadline=deadline)
        s2_map.update(s2_extra)
        global_warnings.extend(s2_warn2)
        for i in extra_s2_owners:
            slots[i]["source_statuses"]["s2_batch2"] = s2_st2

    _save_evolve_checkpoint(checkpoint_path, fingerprint=fp, phase="phase2_done", slots=slots, global_warnings=global_warnings, budget=budget)

    # Phase 3: Concurrent Crossref + Paid Boost + Full-Text Diff + Minimum Verification Bar
    deep_lock = threading.Lock()
    deep_counter = [0]

    def _phase3_worker(idx: int) -> dict[str, Any]:
        p = dict(parsed_inputs[idx])
        tid = slots[idx]["target_id"]
        local_statuses = dict(slots[idx]["source_statuses"])
        local_errors = dict(slots[idx]["source_errors"])

        aid = p["arxiv_id"]
        arx_bundle = arxiv_map.get(aid) or {}
        arx_latest = arx_bundle.get("latest")
        arx_v1 = arx_bundle.get("v1") if (arx_bundle.get("v1") is not None or not deep_diff or (arx_latest or {}).get("version_num", 1) == 1) else None
        if arx_v1 is None and arx_latest and (arx_latest.get("version_num", 1) == 1):
            arx_v1 = arx_latest

        oa_hit = oa_map.get(p["doi"]) or oa_map.get(f"arxiv:{aid}") or oa_title_cache.get(idx)
        s2_hit = s2_map.get(f"ARXIV:{aid}") or s2_map.get(f"DOI:{p['doi']}") or s2_map.get(f"PMID:{p['pmid']}")
        binfo = biorxiv_cache.get(p["doi"])
        or_hit = or_cache.get(idx)

        title_for_or = (arx_latest or {}).get("title") or (oa_hit or {}).get("title") or (s2_hit or {}).get("title") or p["title"]
        authors_for_or = (arx_latest or {}).get("authors") or (oa_hit or {}).get("authors") or (s2_hit or {}).get("authors") or p["authors"]
        if not or_hit and title_for_or and (deadline is None or (deadline - time.monotonic()) > 0.5):
            known_fid = bs._clean_text(p.get("openreview_id"))
            okey = _or_lookup_key(title_for_or, authors_for_or, known_fid)
            with or_cache_lock:
                already_missed = okey in or_miss_cache
            if not already_missed:
                if known_fid:
                    or_hit, st, err = fetch_openreview_forum_by_id(known_fid, deadline=deadline)
                else:
                    or_hit, st, err = search_openreview_forum(title_for_or, authors_for_or, deadline=deadline)
                local_statuses["openreview"] = st
                if err:
                    local_errors["openreview"] = err
                if st == "ok" and not or_hit:
                    with or_cache_lock:
                        or_miss_cache.add(okey)

        paid_pre_used = False
        if not aid and not binfo and title_for_or and p["direction"] == "reverse" and (deadline is None or (deadline - time.monotonic()) > 0.5):
            paid_pre = _discover_preprint_via_paid(title_for_or, authors_for_or, budget, target_id=tid, deadline=deadline)
            if paid_pre.get("arxiv_id"):
                paid_pre_used = True
                aid = paid_pre["arxiv_id"]
                p["arxiv_id"] = aid
                arx_map_one, st, _ = fetch_arxiv_batch([aid], include_v1=bool(deep_diff), deadline=deadline)
                local_statuses["arxiv_batch_paid"] = st
                arx_bundle = arx_map_one.get(aid) or {}
                arx_latest = arx_bundle.get("latest")
                arx_v1 = arx_bundle.get("v1")
                if arx_v1 is None and arx_latest and (arx_latest.get("version_num", 1) == 1):
                    arx_v1 = arx_latest
            elif paid_pre.get("preprint_doi"):
                paid_pre_used = True
                b_rev, st, err = fetch_biorxiv_lineage(paid_pre["preprint_doi"], is_preprint_doi=True, deadline=deadline)
                local_statuses["biorxiv_paid"] = st
                if err:
                    local_errors["biorxiv_paid"] = err
                if b_rev:
                    binfo = b_rev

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

        cr_doi = formal_doi or (p["doi"] if not p["doi"].startswith(("10.48550/", "10.1101/", "10.64898/")) else "")
        cr_hit = None
        if cr_doi and (deadline is None or (deadline - time.monotonic()) > 0.5):
            cr_hit, st, err = fetch_crossref_work(cr_doi, deadline=deadline)
            local_statuses["crossref"] = st
            if err:
                local_errors["crossref"] = err
        if cr_hit and cr_hit.get("is_formal", False):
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

        if s2_hit and s2_hit.get("venue") and not any(x in s2_hit["venue"].lower() for x in ("arxiv", "biorxiv", "medrxiv")):
            s2_v = s2_hit["venue"]
            if not formal_venue:
                formal_venue = s2_v
            if not formal_doi and s2_hit.get("doi") and not s2_hit["doi"].startswith(("10.48550/", "10.1101/", "10.64898/")):
                formal_doi = s2_hit["doi"]
            s2_yr = s2_hit.get("year") or ""
            v1_yr = bs._extract_year((arx_v1 or {}).get("published_date"))
            if not formal_year and s2_yr and s2_yr != v1_yr:
                formal_year = s2_yr

        # A title search must never replace a different, directly linked forum.
        linked_forum = re.search(r"openreview\.net/forum\?id=([A-Za-z0-9_-]+)", formal_url)
        known_forum = p.get("openreview_id") or (linked_forum.group(1) if linked_forum else "")
        if or_hit and known_forum and or_hit.get("forum_id") != known_forum:
            or_hit = None
            local_statuses["openreview"] = "id_mismatch"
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

        comment_acc = _parse_arxiv_comment_acceptance((arx_latest or {}).get("comment", ""))
        if comment_acc:
            if not formal_venue:
                formal_venue = comment_acc["venue"]
            if not formal_year and comment_acc.get("year"):
                formal_year = comment_acc["year"]
            formal_tier = formal_tier or comment_acc.get("tier", "")

        paid_conf = None
        if not formal_venue and not is_retracted and title_for_or and (deadline is None or (deadline - time.monotonic()) > 0.5):
            paid_conf = _discover_conference_via_paid(title_for_or, aid, authors_for_or, budget, target_id=tid, deadline=deadline)
            if paid_conf:
                formal_venue = paid_conf["venue"]
                formal_year = paid_conf.get("year") or formal_year
                formal_tier = paid_conf.get("tier") or formal_tier
                formal_url = formal_url or paid_conf["evidence_url"]

        # Minimum verification bar: MUST have at least one external source hit!
        verified_sources = [
            s for s in (
                "arxiv" if arx_latest else "",
                binfo["server"] if binfo else "",
                "openalex" if oa_hit else "",
                "s2" if s2_hit else "",
                "crossref" if cr_hit else "",
                "openreview" if or_hit else "",
                "paid" if (paid_conf or paid_pre_used) else "",
            ) if s
        ]
        if not verified_sources:
            any_budget_src = any(st == "budget_exceeded" for st in local_statuses.values()) or (deadline is not None and (deadline - time.monotonic()) <= 0.5)
            any_ok_src = any(st == "ok" for st in local_statuses.values())
            slot_st = "budget_exceeded" if any_budget_src else ("not_found" if any_ok_src else "unverified_network_failed")
            return {
                "idx": idx,
                "slot_status": slot_st,
                "verified_sources": [],
                "source_statuses": local_statuses,
                "source_errors": local_errors,
                "item": None,
            }

        preprint_v1_title = (arx_v1 or {}).get("title") or ((binfo or {}).get("versions") or [{}])[0].get("title") or (binfo or {}).get("preprint_title") or ""
        preprint_v1_date = (arx_v1 or {}).get("published_date") or (binfo or {}).get("preprint_date") or ""
        preprint_v1_abs = (arx_v1 or {}).get("abstract") or ((binfo or {}).get("versions") or [{}])[0].get("abstract") or ""
        preprint_latest_ver = (arx_latest or {}).get("version") or (f"v{len((binfo or {}).get('versions') or [])}" if binfo and binfo.get("versions") else ("v1" if aid else ""))
        preprint_latest_date = (arx_latest or {}).get("updated_date") or (((binfo or {}).get("versions") or [{}])[-1].get("date") if binfo and binfo.get("versions") else "")
        preprint_latest_title = (arx_latest or {}).get("title") or (((binfo or {}).get("versions") or [{}])[-1].get("title") if binfo and binfo.get("versions") else "") or title_for_or
        preprint_latest_abs = (arx_latest or {}).get("abstract") or (((binfo or {}).get("versions") or [{}])[-1].get("abstract") if binfo and binfo.get("versions") else "") or ""

        ver_num = (arx_latest or {}).get("version_num") or (len((binfo or {}).get("versions") or []) if binfo else (1 if aid else 0))

        if formal_venue:
            norm_v, tier2 = _canonical_venue(formal_venue)
            formal_venue = norm_v
            formal_tier = formal_tier or tier2
            if not formal_year:
                formal_year = _extract_year_from_venue(formal_venue)

        final_title = (cr_hit or {}).get("title") or (oa_hit or {}).get("title") or preprint_latest_title or title_for_or
        final_authors = (cr_hit or {}).get("authors") or (oa_hit or {}).get("authors") or (arx_latest or {}).get("authors") or authors_for_or
        final_year = formal_year or (cr_hit or {}).get("year") or (oa_hit or {}).get("year") or bs._extract_year(preprint_latest_date or preprint_v1_date) or p["year"]

        if is_retracted:
            lifecycle_stage = "withdrawn_or_retracted"
        elif formal_doi or (oa_hit and oa_hit.get("published_locs")) or (cr_hit and cr_hit.get("is_formal", False) and cr_hit.get("venue")):
            lifecycle_stage = "published_confirmed"
        elif or_accepted or comment_acc or paid_conf:
            lifecycle_stage = "accepted_signal"
        elif ver_num >= 2 and not formal_venue:
            lifecycle_stage = "preprint_updated"
        else:
            lifecycle_stage = "preprint_only"

        if aid and ver_num == 1 and comment_acc and not formal_doi:
            lifecycle_stage = "accepted_signal"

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

        do_deep = False
        if deep_diff and has_two_versions and (deadline is None or (deadline - time.monotonic()) > 0.5):
            with deep_lock:
                if deep_counter[0] < max_deep_pairs:
                    deep_counter[0] += 1
                    do_deep = True

        if do_deep:
            v1_struct: dict[str, Any] = {}
            vf_struct: dict[str, Any] = {}
            if aid and ver_num >= 2:
                v1_struct = _fetch_arxiv_version_struct(aid, "v1", deadline=deadline)
                vf_struct = _fetch_arxiv_version_struct(aid, preprint_latest_ver, deadline=deadline)
            elif binfo and binfo.get("versions"):
                v1_xml_url = binfo["versions"][0].get("jatsxml")
                if v1_xml_url:
                    try:
                        v1_struct = _parse_jats_xml_struct(
                            bs._http_get(v1_xml_url, min_interval=0.25, timeout=12, deadline=deadline, max_bytes=12 * 1024 * 1024),
                            "biorxiv_jats",
                        )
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
                            deadline=deadline,
                            max_bytes=12 * 1024 * 1024,
                        )
                        vf_struct = _parse_jats_xml_struct(pmc_raw, "pmc_xml")
                    except Exception:  # noqa: BLE001
                        pass
                elif len(binfo["versions"]) >= 2 and binfo["versions"][-1].get("jatsxml"):
                    try:
                        vf_struct = _parse_jats_xml_struct(
                            bs._http_get(binfo["versions"][-1]["jatsxml"], min_interval=0.25, timeout=12, deadline=deadline, max_bytes=12 * 1024 * 1024),
                            "biorxiv_jats",
                        )
                    except Exception:  # noqa: BLE001
                        pass

            if v1_struct and not vf_struct and formal_url and budget.has_paid_extract():
                pages = _paid_extract_pages([formal_url], "Extract full paper headings, tables, figures, and references.", budget, target_id=tid, deadline=deadline)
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

        review_tier = "inferred_from_diff" if diff_data["has_observable_delta"] else "none"
        verified_reviews: list[str] = []
        review_transport = ""
        if deep_diff and or_hit and or_hit.get("forum_url") and not or_hit.get("is_corr_mirror") and budget.has_paid_extract() and (deadline is None or (deadline - time.monotonic()) > 0.5):
            extracted_tier, verified_reviews, review_transport = _extract_verified_reviews(or_hit["forum_url"], budget, target_id=tid, deadline=deadline)
            if extracted_tier == "verified_review_record":
                review_tier = "verified_review_record"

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
            "verified_sources": verified_sources,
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
            "source": "+".join(verified_sources),
            "bib": "",
            "evolve": evolve_payload,
        }
        bib_key = p["bib_key"] or bs._make_bib_key(item["authors"], item["year"], item["title"], item["doi"], idx + 1)
        item["bib"] = _build_evolve_bib(item, bib_key)
        return {
            "idx": idx,
            "slot_status": "verified",
            "verified_sources": verified_sources,
            "source_statuses": local_statuses,
            "source_errors": local_errors,
            "item": item,
        }

    if pending_indices:
        if deadline is None or (deadline - time.monotonic()) > 0.5:
            p3_done = 0
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
            fmap = {pool.submit(_phase3_worker, idx): idx for idx in pending_indices}
            try:
                wait_t = max(0.01, deadline - time.monotonic()) if deadline is not None else None
                for fut in concurrent.futures.as_completed(fmap, timeout=wait_t):
                    idx = fmap[fut]
                    try:
                        res = fut.result()
                        slots[idx]["slot_status"] = res["slot_status"]
                        slots[idx]["verified_sources"] = res["verified_sources"]
                        slots[idx]["source_statuses"] = res["source_statuses"]
                        slots[idx]["source_errors"] = res["source_errors"]
                        slots[idx]["item"] = res["item"]
                    except Exception as exc:  # noqa: BLE001
                        slots[idx]["slot_status"] = "budget_exceeded" if isinstance(exc, bs.BudgetExceededError) else "unverified_network_failed"
                        slots[idx]["source_errors"]["phase3"] = bs._redact_secrets(str(exc))
                    p3_done += 1
                    if p3_done % 5 == 0:
                        _save_evolve_checkpoint(checkpoint_path, fingerprint=fp, phase="phase3", slots=slots, global_warnings=global_warnings, budget=budget)
            except concurrent.futures.TimeoutError:
                pass
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

            for fut, idx in fmap.items():
                if not fut.done() and slots[idx]["slot_status"] == "pending":
                    fut.cancel()
                    slots[idx]["slot_status"] = "budget_exceeded"
                    slots[idx]["source_statuses"]["phase3"] = "budget_exceeded"
        else:
            for idx in pending_indices:
                slots[idx]["slot_status"] = "budget_exceeded"
                slots[idx]["source_statuses"]["phase3"] = "budget_exceeded"

    _save_evolve_checkpoint(checkpoint_path, fingerprint=fp, phase="completed", slots=slots, global_warnings=global_warnings, budget=budget)
    summary = _summarize_evolve_slots(slots, global_warnings)
    return summary if return_slots else summary["items"]


def _build_evolve_bib(item: dict[str, Any], key: str, promote_accepted: bool = False) -> str:
    ev = item.get("evolve") or {}
    stage = ev.get("lifecycle_stage")
    raw_venue = bs._clean_text(ev.get("formal_venue") or item.get("venue"))
    venue_clean = re.sub(r"\s*\((?:Oral|Spotlight|Poster|Notable|Award)\)\s*$", "", raw_venue, flags=re.IGNORECASE).strip()
    tier = bs._clean_text(ev.get("presentation_tier"))
    is_conf = any(
        k in venue_clean.lower()
        for k in ("neurips", "iclr", "icml", "cvpr", "iccv", "eccv", "acl", "emnlp", "naacl", "aistats", "uai", "corl", "aaai", "ijcai", "kdd", "sigir", "colm", "proceedings", "conference", "workshop")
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
        lines.append(f"  title = {{{bs._escape_bib(item['title'], protect_acronyms=True)}}},")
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
    *,
    workers: int = 3,
    max_targets: int = 20,
    deadline: float | None = None,
    checkpoint_path: Path | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    raw_bib = bib_path.read_text(encoding="utf-8-sig")
    parsed_entries = _parse_bib_entries(raw_bib)
    targets: list[dict[str, Any]] = []
    entry_map: list[dict[str, Any]] = []

    for ent in parsed_entries:
        if not ent["is_entry"]:
            continue
        f = ent["fields"]
        formal_venue_field = (f.get("journal") or f.get("booktitle") or "").strip()
        formal_venue_low = formal_venue_field.lower()
        entry_doi = bs._normalize_doi(f.get("doi", ""))
        already_formal = (
            ent["type"] in ("article", "inproceedings")
            and bool(formal_venue_field)
            and not any(h in formal_venue_low for h in ("arxiv", "biorxiv", "medrxiv", "preprint", "corr", "rxiv", "ssrn", "research square"))
            and bool(entry_doi)
            and not bs._is_preprint_doi(entry_doi)
        )
        if already_formal:
            continue
        blob = " ".join(f.get(k, "") for k in ("journal", "booktitle", "howpublished", "archiveprefix", "eprint", "doi", "url", "note")).lower()
        looks_preprint = (
            ent["type"] in ("misc", "unpublished", "article")
            and any(k in blob for k in ("arxiv", "biorxiv", "medrxiv", "chemrxiv", "10.1101/", "10.64898/", "10.48550/"))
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

    resolved = resolve_papers(
        targets,
        budget=budget,
        deep_diff=False,
        workers=workers,
        max_targets=max_targets,
        deadline=deadline,
        checkpoint_path=checkpoint_path,
        resume=resume,
        return_slots=True,
    ) if targets else {
        "ok": True,
        "status": "ok",
        "exit_code": 0,
        "verified_count": 0,
        "total_targets": 0,
        "truncated_targets": [],
        "warnings": [],
        "items": [],
        "slots": [],
    }
    slots = resolved["slots"]
    items = resolved["items"]

    allowed_stages = {"published_confirmed"}
    if include_accepted:
        allowed_stages.add("accepted_signal")

    target_bib = (bib_out or (out_dir.parent / "references_upgraded.bib" if out_dir.name == ".raw" else out_dir / "references_upgraded.bib")).resolve()
    if target_bib == bib_path.resolve():
        raise ValueError(f"Refusing to overwrite input .bib file: {bib_path}")

    upgraded_chunks: list[str] = []
    cursor = 0
    report_rows: list[dict[str, Any]] = []
    upgraded_count = 0
    for idx, ent in enumerate(entry_map):
        slot = slots[idx]
        slot_st = slot.get("slot_status")
        item = slot.get("item")
        upgraded_chunks.append(raw_bib[cursor:ent["start"]])
        if slot_st == "verified" and isinstance(item, dict):
            ev = item["evolve"]
            stage = ev["lifecycle_stage"]
            if stage in allowed_stages:
                new_bib = _build_evolve_bib(item, ent["citekey"], promote_accepted=include_accepted)
                upgraded_chunks.append(new_bib)
                upgraded_count += 1
                action = "UPGRADED"
            else:
                upgraded_chunks.append(ent["raw"])
                action = "KEPT_AS_IS"
            row_venue = item["venue"]
            row_year = item["year"]
            row_doi = ev.get("formal_doi") or ""
            row_pre_doi = ev.get("preprint_doi") or ""
            row_url = ev.get("formal_url") or item.get("url") or ""
        else:
            upgraded_chunks.append(ent["raw"])
            action_map = {
                "skipped_max_targets": "SKIPPED_MAX_TARGETS",
                "budget_exceeded": "BUDGET_EXCEEDED",
                "not_found": "NOT_FOUND",
                "unverified_network_failed": "UNVERIFIED_FAILED",
            }
            action = action_map.get(str(slot_st), "UNVERIFIED_FAILED")
            stage = str(slot_st or "unverified")
            row_venue = ent["fields"].get("journal") or ent["fields"].get("howpublished") or "Preprint"
            row_year = ent["fields"].get("year") or ""
            row_doi = ""
            row_pre_doi = ent["fields"].get("doi") or ""
            row_url = ent["fields"].get("url") or ""
        cursor = ent["end"]
        report_rows.append({
            "input_index": idx,
            "citekey": ent["citekey"],
            "action": action,
            "lifecycle_stage": stage,
            "old_venue": ent["fields"].get("journal") or ent["fields"].get("howpublished") or "Preprint",
            "new_venue": row_venue,
            "new_year": row_year,
            "doi": row_doi,
            "preprint_doi": row_pre_doi,
            "formal_url": row_url,
        })
    upgraded_chunks.append(raw_bib[cursor:])

    bs._atomic_write_text(target_bib, "".join(upgraded_chunks))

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
        doi_disp = r["doi"] or (f"(无正式DOI，{r['preprint_doi']})" if r["preprint_doi"] else "—")
        md_lines.append(f"| `{r['citekey']}` | {r['action']} | `{r['lifecycle_stage']}` | {r['old_venue']} | {r['new_venue']} | {r['new_year']} | {doi_disp} |")
    report_md_path = target_bib.parent / "bib_upgrade_report.md"
    bs._atomic_write_text(report_md_path, "\n".join(md_lines) + "\n")

    return {
        "ok": resolved["ok"],
        "status": resolved["status"],
        "exit_code": resolved["exit_code"],
        "mode": "bib_upgrade",
        "source_bib": str(bib_path),
        "upgraded_bib": str(target_bib),
        "upgrade_report_md": str(report_md_path),
        "preprints_scanned": len(entry_map),
        "upgraded_count": upgraded_count,
        "truncated_targets": resolved["truncated_targets"],
        "warnings": resolved["warnings"],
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
    workers: int = 3,
    max_targets: int = 20,
    deadline: float | None = None,
    checkpoint_path: Path | None = None,
    resume: bool = False,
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

    deltas: list[dict[str, Any]] = []
    refreshed_verified = 0
    resolved = {
        "ok": True,
        "status": "ok",
        "exit_code": 0,
        "truncated_targets": [],
        "warnings": [],
        "items": [],
        "slots": [],
    }
    if to_check:
        resolved = resolve_papers(
            [x[1] for x in to_check],
            budget=budget,
            deep_diff=deep_diff,
            max_deep_pairs=4,
            workers=workers,
            max_targets=max_targets,
            deadline=deadline,
            checkpoint_path=checkpoint_path,
            resume=resume,
            return_slots=True,
        )
        slots = resolved["slots"]
        now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for idx, (tk, _) in enumerate(to_check):
            slot = slots[idx]
            if slot.get("slot_status") != "verified" or not isinstance(slot.get("item"), dict):
                # Preserve original snapshot and last_checked_at on failed/truncated/not_found refresh
                continue
            refreshed_verified += 1
            item = slot["item"]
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
    bs._atomic_write_json(watchlist_path, out_doc)
    all_items = [e["snapshot"] for e in updated_entries if isinstance(e.get("snapshot"), dict)]
    for idx, it in enumerate(all_items, start=1):
        it["item_id"] = f"ev:{idx}"
    return {
        "ok": resolved["ok"],
        "status": resolved["status"],
        "exit_code": resolved["exit_code"],
        "mode": "watchlist",
        "watchlist_file": str(watchlist_path),
        "total_tracked": len(updated_entries),
        "refreshed_count": refreshed_verified,
        "attempted_count": len(to_check),
        "delta_count": len(deltas),
        "deltas": deltas,
        "truncated_targets": resolved["truncated_targets"],
        "warnings": resolved["warnings"],
        "items": all_items,
        "paid_usage": budget.summary(),
    }


def _select_from_raw(raw_dir: Path, limit: int) -> list[dict[str, Any]]:
    candidates: list[tuple[int, dict[str, Any]]] = []
    seen_norm: set[str] = set()
    for _jf, doc in bs.load_raw_records(raw_dir):
        raw_items = doc if isinstance(doc, list) else (doc.get("items") or doc.get("results") or [])
        for it in raw_items:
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
    *,
    status: str = "ok",
    ok_flag: bool = True,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_ms = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]
    safe_prefix = re.sub(r"[^a-zA-Z0-9_-]+", "_", prefix or "evolve").strip("_") or "evolve"
    attempt_id = bs._allocate_attempt_id(out_dir, safe_prefix)
    uniq_suffix = attempt_id.replace("#", "_r")
    stem = f"{safe_prefix}-{uniq_suffix}-{ts_ms}" if uniq_suffix != safe_prefix else f"{safe_prefix}-{ts_ms}"
    json_path = out_dir / f"{stem}.json"
    bib_path = out_dir / f"{stem}.bib"
    retrieved_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Assign unique prefixed item_ids so multiple evolve files in same dir never collide on ev:1
    for idx, it in enumerate(items, start=1):
        it["item_id"] = f"{attempt_id}:{idx}"

    warn_list = list(warnings or [])
    doc = {
        "record_type": "bear_evolve_result",
        "ok": ok_flag,
        "status": status,
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": safe_prefix,
        "attempt_id": attempt_id,
        "query": query_label,
        "backend_used": "evolve(arxiv+openalex+s2+crossref+openreview" + ("+paid" if budget.searches_used or budget.extracts_used else "") + ")",
        "mode": "evolve",
        "warnings": warn_list,
        "count": len(items) if status != "budget_exceeded" or items else None,
        "paid_usage": budget.summary(),
        "extra_meta": extra_meta or {},
        "items": items,
    }
    bs._atomic_write_json(json_path, doc)
    bib_entries = [it["bib"].strip() for it in items if it.get("bib")]
    bs._atomic_write_text(bib_path, "\n\n".join(bib_entries) + ("\n" if bib_entries else ""))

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
        "ok": ok_flag,
        "status": status,
        "version": BEAR_VERSION,
        "attempt_id": attempt_id,
        "warnings": warn_list,
        "count": doc["count"],
        "out_dir": str(out_dir),
        "json_file": str(json_path),
        "bib_file": str(bib_path),
        "paid_usage": budget.summary(),
        "digest": digest,
    }


def _portable_path(path_str: str, base_dir: Path) -> str:
    try:
        rel = Path(os.path.relpath(path_str, base_dir)).as_posix()
    except ValueError:
        return Path(path_str).name
    if rel.startswith("../..") or os.path.isabs(rel):
        return Path(path_str).name
    return rel


def main() -> int:
    bs._configure_stdio()
    t_start = time.monotonic()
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
    parser.add_argument("--allow-paid", action="store_true", help="Compatibility option. Does not bypass first-use consent.")
    parser.add_argument("--revoke-paid", action="store_true", help="Revoke shared paid consent without changing stored credentials or performing a search.")
    parser.add_argument("--paid-provider", choices=("exa", "parallel"), help="Restrict paid attempts to this provider.")
    parser.add_argument("--no-paid", action="store_true", help="Disable paid calls for this run, even with saved consent.")
    parser.add_argument("--max-paid-searches", type=int, default=10, help="Hard cap on paid search API calls (default: 10).")
    parser.add_argument("--max-paid-extracts", type=int, default=6, help="Hard cap on paid extract API calls (default: 6).")
    parser.add_argument("--max-targets", type=int, default=20, help="Max targets processed per invocation (default: 20).")
    parser.add_argument("--time-budget", type=float, default=300.0, help="Wall-clock seconds budget per invocation (default: 300).")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent workers (1-4, default: 3).")
    parser.add_argument("--resume", action="store_true", help="Resume from evolve_checkpoint.json and paid_budget_ledger.json.")
    parser.add_argument("--_worker-mode", default="", help=argparse.SUPPRESS)
    parser.add_argument("--out", default="", help="Output .raw directory (defaults to BEAR_OUTPUT_DIR / BEAR_RUN_DIR / isolated temp dir).")
    parser.add_argument("--prefix", default="evolve", help="Output filename prefix.")
    parser.add_argument("--show", nargs="+", default=None, help="Inspect full resolved record(s) from --out dir.")
    parser.add_argument("--env-file", default=None, help="Optional extra .env file.")
    parser.add_argument("--version", action="store_true", help="Print bear-research-skills script version.")
    args = parser.parse_args()

    if args.revoke_paid:
        ok = bs.revoke_paid_consent()
        print(json.dumps({"ok": ok, "paid_consent": bs.paid_consent_status()}))
        return 0 if ok else 2

    if args.version:
        print(json.dumps({"ok": True, "version": BEAR_VERSION}))
        return 0

    def _invalid_arg(msg: str) -> int:
        print(json.dumps({"ok": False, "status": "invalid_arguments", "version": BEAR_VERSION, "error": msg}, ensure_ascii=False, indent=2))
        return 2

    if not math.isfinite(args.time_budget) or args.time_budget <= 0 or args.time_budget > 7200:
        return _invalid_arg("--time-budget must be a finite number in (0, 7200]")
    if args.max_targets < 1 or args.max_targets > 200:
        return _invalid_arg("--max-targets must be between 1 and 200")
    if args.workers < 1 or args.workers > 4:
        return _invalid_arg("--workers must be between 1 and 4")
    if args.limit < 1 or args.limit > 100:
        return _invalid_arg("--limit must be between 1 and 100")

    if args.show:
        show_dir = bs._resolve_default_out_dir(args.out) if args.out else bs._resolve_default_out_dir("./bear-research-output/.raw")
        print(json.dumps(bs._show_items(show_dir, args.show), ensure_ascii=False, indent=2))
        return 0

    out_dir = bs._resolve_default_out_dir(args.out)

    # Supervisor spawns worker child for process-level wall-clock enforcement
    if not args._worker_mode:
        if not (args.bib or args.watchlist or args.targets or args.papers_file or args.from_raw):
            parser.error("Provide targets, --papers-file, --from-raw, --bib, --watchlist, or --show")

        eff_budget = float(args.time_budget)
        deadline = t_start + eff_budget
        reserve = min(0.5, max(0.15, eff_budget * 0.2), eff_budget * 0.5)
        if (deadline - reserve - time.monotonic()) <= 0:
            print(json.dumps({
                "ok": False,
                "status": "budget_exceeded",
                "version": BEAR_VERSION,
                "out_dir": str(out_dir),
                "count": None,
                "warnings": ["wall_clock_budget_exceeded_before_start"],
            }, ensure_ascii=False, indent=2))
            return 0

        out_dir.mkdir(parents=True, exist_ok=True)
        run_tok = f"ev-{dt.datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        summary_path = out_dir / f".evolve_summary_{run_tok}.json"
        job_path = out_dir / f".evolve_job_{run_tok}.json"
        bs._atomic_write_json(job_path, {
            "record_type": "bear_supervisor_job",
            "out_dir": str(out_dir),
            "deadline_epoch": time.time() + max(0.05, deadline - reserve - time.monotonic()),
            "summary_out": str(summary_path),
        })

        worker_cmd = [
            sys.executable, "-B", str(Path(__file__).resolve()),
            "--_worker-mode", str(job_path),
            "--out", str(out_dir),
            "--prefix", args.prefix,
            "--limit", str(args.limit),
            "--max-deep-pairs", str(args.max_deep_pairs),
            "--max-paid-searches", str(args.max_paid_searches),
            "--max-paid-extracts", str(args.max_paid_extracts),
            "--max-targets", str(args.max_targets),
            "--time-budget", str(args.time_budget),
            "--workers", str(args.workers),
            *args.targets,
        ]
        if args.papers_file:
            worker_cmd.extend(["--papers-file", args.papers_file])
        if args.from_raw:
            worker_cmd.extend(["--from-raw", args.from_raw])
        if args.bib:
            worker_cmd.extend(["--bib", args.bib])
        if args.bib_out:
            worker_cmd.extend(["--bib-out", args.bib_out])
        if args.include_accepted:
            worker_cmd.append("--include-accepted")
        if args.watchlist:
            worker_cmd.extend(["--watchlist", args.watchlist])
        if args.add:
            worker_cmd.append("--add")
        if args.refresh:
            worker_cmd.append("--refresh")
        if args.force:
            worker_cmd.append("--force")
        if args.no_deep_diff:
            worker_cmd.append("--no-deep-diff")
        if args.allow_paid and not args.no_paid:
            worker_cmd.append("--allow-paid")
        if args.paid_provider:
            worker_cmd.extend(["--paid-provider", args.paid_provider])
        if args.no_paid:
            worker_cmd.append("--no-paid")
        if args.resume:
            worker_cmd.append("--resume")
        if args.env_file:
            worker_cmd.extend(["--env-file", args.env_file])

        stderr_path = out_dir / f".evolve_stderr_{uuid.uuid4().hex[:8]}.log"
        err_fh = open(stderr_path, "wb")
        popen_kwargs: dict[str, Any] = {"stdout": subprocess.DEVNULL, "stderr": err_fh}
        if os.name == "nt":  # pragma: no cover
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        else:
            popen_kwargs["start_new_session"] = True

        proc = subprocess.Popen(worker_cmd, **popen_kwargs)
        timed_out = False
        try:
            proc.wait(timeout=max(0.0, deadline - reserve - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
            bs._kill_process_tree(proc, deadline - 0.08)
        finally:
            try:
                err_fh.close()
            except OSError:
                pass

        worker_stderr = ""
        try:
            if stderr_path.is_file():
                worker_stderr = bs._redact_secrets(stderr_path.read_text(encoding="utf-8", errors="replace").strip()[-600:])
        except OSError:
            pass

        final_doc: dict[str, Any] | None = None
        rc = proc.returncode if (not timed_out and proc.returncode is not None) else 0
        if not timed_out and summary_path.is_file():
            try:
                final_doc = json.loads(summary_path.read_text(encoding="utf-8-sig"))
            except Exception:  # noqa: BLE001
                final_doc = None

        if final_doc is None:
            ck_path = out_dir / "evolve_checkpoint.json"
            partial_items: list[dict[str, Any]] = []
            if not timed_out and proc.returncode not in (0, None):
                final_doc = {
                    "ok": False,
                    "status": "worker_error",
                    "version": BEAR_VERSION,
                    "out_dir": str(out_dir),
                    "error": worker_stderr or f"Worker exited with code {proc.returncode}",
                    "checkpoint_file": str(ck_path) if ck_path.is_file() else "",
                }
                rc = proc.returncode or 1
            else:
                warnings = ["wall_clock_budget_exceeded"]
                if ck_path.is_file():
                    try:
                        ck = json.loads(ck_path.read_text(encoding="utf-8-sig"))
                        partial_items = [s["item"] for s in (ck.get("slots") or []) if isinstance(s, dict) and s.get("slot_status") == "verified" and isinstance(s.get("item"), dict)]
                    except Exception:  # noqa: BLE001
                        pass
                final_doc = {
                    "ok": len(partial_items) > 0,
                    "status": "budget_exceeded",
                    "version": BEAR_VERSION,
                    "out_dir": str(out_dir),
                    "count": len(partial_items) if partial_items else None,
                    "checkpoint_file": str(ck_path) if ck_path.is_file() else "",
                    "warnings": warnings,
                }
                rc = 0

        for tmp_p in (job_path, summary_path, stderr_path):
            try:
                if tmp_p.is_file():
                    tmp_p.unlink()
            except OSError:
                pass
        print(json.dumps(final_doc, ensure_ascii=False, indent=2))
        return rc

    # Worker mode
    job_doc = json.loads(Path(args._worker_mode).read_text(encoding="utf-8-sig"))
    out_dir = Path(job_doc["out_dir"])
    deadline = time.monotonic() + (float(job_doc["deadline_epoch"]) - time.time())
    summary_out = Path(job_doc["summary_out"])

    bs.load_credentials(args.env_file)
    budget = PaidBudgetTracker(
        allow_paid=not args.no_paid,
        provider=args.paid_provider,
        max_searches=args.max_paid_searches,
        max_extracts=args.max_paid_extracts,
        ledger_path=out_dir / "paid_budget_ledger.json",
        resume=args.resume,
    )
    ck_path = out_dir / "evolve_checkpoint.json"

    if args.bib:
        try:
            bib_res = run_bib_upgrade(
                Path(args.bib).expanduser().resolve(),
                Path(args.bib_out).expanduser().resolve() if args.bib_out else None,
                out_dir,
                budget,
                include_accepted=args.include_accepted,
                workers=args.workers,
                max_targets=args.max_targets,
                deadline=deadline,
                checkpoint_path=ck_path,
                resume=args.resume,
            )
        except ValueError as exc:
            bs._atomic_write_json(summary_out, {"ok": False, "status": "invalid_arguments", "error": str(exc)})
            return 2
        written = _write_evolve_outputs(
            bib_res["items"], out_dir, args.prefix, f"bib-upgrade:{Path(args.bib).name}", budget,
            extra_meta={
                "upgraded_bib": _portable_path(bib_res["upgraded_bib"], out_dir),
                "upgraded_count": bib_res["upgraded_count"],
                "truncated_targets": bib_res["truncated_targets"],
                "rows": bib_res["rows"],
            },
            status=bib_res["status"],
            ok_flag=bib_res["ok"],
            warnings=bib_res["warnings"],
        )
        bib_res["json_file"] = written["json_file"]
        bib_res["out_dir"] = str(out_dir)
        bib_res.pop("items", None)
        exit_c = int(bib_res.pop("exit_code", 0))
        bs._atomic_write_json(summary_out, bib_res)
        return exit_c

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
            workers=args.workers,
            max_targets=args.max_targets,
            deadline=deadline,
            checkpoint_path=ck_path,
            resume=args.resume,
        )
        written = _write_evolve_outputs(
            wl_res["items"], out_dir, args.prefix, f"watchlist:{Path(args.watchlist).name}", budget,
            extra_meta={"deltas": wl_res["deltas"], "total_tracked": wl_res["total_tracked"], "truncated_targets": wl_res["truncated_targets"]},
            status=wl_res["status"],
            ok_flag=wl_res["ok"],
            warnings=wl_res["warnings"],
        )
        wl_res["json_file"] = written["json_file"]
        wl_res["bib_file"] = written["bib_file"]
        wl_res["out_dir"] = str(out_dir)
        wl_res.pop("items", None)
        exit_c = int(wl_res.pop("exit_code", 0))
        bs._atomic_write_json(summary_out, wl_res)
        return exit_c

    if not parsed_inputs:
        bs._atomic_write_json(summary_out, {"ok": False, "status": "invalid_arguments", "error": "No targets provided"})
        return 2

    resolved = resolve_papers(
        parsed_inputs,
        budget=budget,
        deep_diff=not args.no_deep_diff,
        max_deep_pairs=args.max_deep_pairs,
        workers=args.workers,
        max_targets=args.max_targets,
        deadline=deadline,
        checkpoint_path=ck_path,
        resume=args.resume,
        return_slots=True,
    )
    summary = _write_evolve_outputs(
        resolved["items"],
        out_dir,
        args.prefix,
        " | ".join(p["raw_input"][:50] for p in parsed_inputs[:4]),
        budget,
        extra_meta={"truncated_targets": resolved["truncated_targets"]},
        status=resolved["status"],
        ok_flag=resolved["ok"],
        warnings=resolved["warnings"],
    )
    summary["truncated_targets"] = resolved["truncated_targets"]
    bs._atomic_write_json(summary_out, summary)
    return int(resolved["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
