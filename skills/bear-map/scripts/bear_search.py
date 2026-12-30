#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Unified academic literature retrieval engine for bear-research-skills.

Tier 1 (Primary): bohr-cli
Tier 2 (Legacy Compatibility): legacy sci CLI (~/.scimaster/config.json)
Tier 3 (Fallback & Preprint Extension): 8 open / free-quota academic engines:
  - PubMed (NCBI E-utilities; optional NCBI_API_KEY + CROSSREF_MAILTO/USER_EMAIL)
  - Europe PMC (free & keyless)
  - OpenAlex (keyless $0.10/day/IP or free OPENALEX_API_KEY $1/day & 30 req/s)
  - Crossref (free & keyless; optional CROSSREF_MAILTO/USER_EMAIL for 50 req/s Polite Pool)
  - arXiv (free & keyless, 1 req / 3s polite pacing)
  - bioRxiv (free & keyless life-sciences preprints: CSHL DOI + Europe PMC PPR + OpenAlex failover)
  - medRxiv (free & keyless clinical/medical preprints: CSHL DOI + Europe PMC PPR + OpenAlex failover)
  - Semantic Scholar / S2 (optional S2_API_KEY for 1 req/s dedicated quota)

Credentials are loaded without overriding exported shell env vars from:
  1. process environment
  2. --env-file <path> (explicit only)
  3. retrieval-keys.json in BEAR_STATE_DIR (default ~/.bear-research)
  4. .env in BEAR_STATE_DIR, then ~/.bear-research/.env
  5. ~/.env

Raw secret values are never emitted to stdout, stderr, or output JSON files.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import contextlib
import datetime as dt
import hashlib
import html
import json
import math
import os
import re
import shutil
import signal
import ssl
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]


BEAR_VERSION = "1.5.2"
ALL_OPEN_SOURCES = ["pubmed", "europepmc", "openalex", "crossref", "arxiv", "biorxiv", "medrxiv", "s2"]
DEFAULT_OPEN_SOURCES = list(ALL_OPEN_SOURCES)
VALID_MODES = ("ultra_low", "low", "mid", "high")
CACHE_TTL_SECONDS = 300
VALID_RAW_RECORD_TYPES = ("bear_search_result", "bear_evolve_result")
MAX_WORKERS_CAP = 4
GLOBAL_OPEN_SOURCE_CONCURRENCY = 6

MANAGED_ENV_KEYS = (
    "BOHR_ACCESS_KEY",
    "OPENALEX_API_KEY",
    "NCBI_API_KEY",
    "S2_API_KEY",
    "SEMANTIC_SCHOLAR_API_KEY",
    "CROSSREF_MAILTO",
    "NCBI_EMAIL",
    "USER_EMAIL",
    "EXA_API_KEY",
    "BEAR_EXA_API_KEYS",
    "PARALLEL_API_KEY",
    "PARALLEL_API_KEYS",
    "BEAR_PARALLEL_API_KEYS",
    "FIRECRAWL_API_KEY",
    "BEAR_FIRECRAWL_API_KEYS",
)
SECRET_ENV_KEYS = (
    "BOHR_ACCESS_KEY",
    "OPENALEX_API_KEY",
    "NCBI_API_KEY",
    "S2_API_KEY",
    "SEMANTIC_SCHOLAR_API_KEY",
    "EXA_API_KEY",
    "BEAR_EXA_API_KEYS",
    "PARALLEL_API_KEY",
    "PARALLEL_API_KEYS",
    "BEAR_PARALLEL_API_KEYS",
    "FIRECRAWL_API_KEY",
    "BEAR_FIRECRAWL_API_KEYS",
)

STOPWORDS_EN = {
    "a", "an", "the", "of", "in", "on", "for", "with", "to", "by", "from",
    "using", "via", "is", "are", "was", "were", "be", "been", "and", "or",
    "not", "into", "over", "under", "between", "among", "during", "through",
    "about", "against", "within", "without", "as", "at", "that", "this",
}

PROTECTED_ACRONYMS = (
    "cfDNA", "ctDNA", "scRNA-seq", "RNA-seq", "CRISPR", "Cas9", "DNA", "RNA",
    "mRNA", "miRNA", "lncRNA", "ChIP-seq", "ATAC-seq", "GWAS", "eQTL", "LLM",
    "LLMs", "NLP", "GNN", "CNN", "RNN", "GAN", "VAE", "RL", "MOF", "MOFs",
    "SEI", "NMR", "MRI", "CT", "AUC", "ROC", "COVID-19", "SARS-CoV-2", "BRCA1",
    "BRCA2", "TP53", "PD-1", "PD-L1", "CAR-T", "AI", "ML",
)

_CREDENTIAL_SOURCES: dict[str, str] = {}
_LOADED_SECRETS: set[str] = set()
_HOST_LOCKS: dict[str, threading.Lock] = {}
_HOST_LAST_CALL: dict[str, float] = {}
_HOST_META_LOCK = threading.Lock()
_GLOBAL_SOURCE_SEM = threading.Semaphore(GLOBAL_OPEN_SOURCE_CONCURRENCY)
_BOHR_QUOTA_LOCK = threading.Lock()
_HTTP_CACHE_ENABLED = True
_CACHEABLE_PUBLIC_HOSTS = frozenset({
    "eutils.ncbi.nlm.nih.gov",
    "www.ebi.ac.uk",
    "api.openalex.org",
    "api.crossref.org",
    "export.arxiv.org",
    "arxiv.org",
    "api.biorxiv.org",
    "api.medrxiv.org",
    "api2.openreview.net",
    "api.semanticscholar.org",
})
_SECRET_QUERY_PARAMS = frozenset({"api_key", "apikey", "key", "mailto", "email", "token", "access_token"})
_HTTP_CACHE_DEFAULT_TTL = 900
_HTTP_CACHE_IMMUTABLE_TTL = 86400
_HTTP_CACHE_MAX_BYTES = 524288


class BudgetExceededError(RuntimeError):
    """Raised when wall-clock time budget is exhausted."""


class HttpFetchError(RuntimeError):
    """Structured HTTP transport error preserving status code & Retry-After."""

    def __init__(self, message: str, status_code: int | None = None, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


def _configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def _normalize_doi(value: Any) -> str:
    s = _clean_text(value)
    if not s:
        return ""
    s = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", s, flags=re.IGNORECASE)
    return s.strip().lower()


def _normalize_title(value: Any) -> str:
    s = _clean_text(value).lower()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", s)


def _extract_year(value: Any) -> str:
    s = _clean_text(value)
    m = re.search(r"\b(1[789]\d{2}|20\d{2})\b", s)
    return m.group(1) if m else ""


def _atomic_write_text(path: Path, text: str) -> None:
    """Atomically write UTF-8 text via same-directory temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _atomic_write_json(path: Path, data: Any) -> None:
    _atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


@contextlib.contextmanager
def _file_lock(lock_path: Path, timeout: float = 15.0):
    """Cross-platform advisory file lock for ledger/spec serialization."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if fcntl is not None:
        with lock_path.open("a+", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
    else:  # pragma: no cover - Windows fallback
        deadline = time.monotonic() + timeout
        fd = None
        while True:
            try:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                break
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for lock {lock_path}")
                time.sleep(0.02)
        try:
            yield
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            try:
                lock_path.unlink()
            except OSError:
                pass


def _resolve_default_out_dir(explicit_out: str | None = None, *, default_subpath: str = ".raw") -> Path:
    """Resolve raw output directory without polluting workspace by default."""
    if explicit_out and str(explicit_out).strip():
        return Path(str(explicit_out).strip()).expanduser().resolve()
    env_out = os.environ.get("BEAR_OUTPUT_DIR", "").strip()
    if env_out:
        return Path(env_out).expanduser().resolve()
    env_run = os.environ.get("BEAR_RUN_DIR", "").strip()
    if env_run:
        return (Path(env_run).expanduser() / default_subpath).resolve()
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path(tempfile.gettempdir()) / "bear-research-runs" / f"run-{stamp}-{os.getpid()}"
    return (run_dir / default_subpath).resolve()


def _is_valid_raw_result_doc(doc: Any) -> bool:
    """Identify legitimate raw literature result payloads via record_type + structural checks."""
    if isinstance(doc, dict):
        if "record_type" in doc:
            return doc.get("record_type") in VALID_RAW_RECORD_TYPES
        # Legacy payloads without record_type: strictly exclude specs, patches, ledgers, checkpoints
        if any(k in doc for k in ("skill", "verdict", "evidence", "checkpoints", "spec_rev", "ledger_type")):
            return False
        if "entries" in doc and "items" not in doc and "results" not in doc:
            return False
        raw_items = doc.get("items") if "items" in doc else doc.get("results")
        if not isinstance(raw_items, list):
            return False
        if len(raw_items) == 0:
            return any(k in doc for k in ("query", "query_id", "backend_used", "status"))
        for row in raw_items:
            if not isinstance(row, dict):
                return False
            if "query" in row and not any(k in row for k in ("title", "doi", "arxiv_id")):
                return False
            if not any(k in row for k in ("title", "doi", "arxiv_id", "item_id")):
                return False
        return True
    if isinstance(doc, list):
        if not doc:
            return False
        for row in doc:
            if not isinstance(row, dict):
                return False
            if "query" in row and not any(k in row for k in ("title", "doi", "arxiv_id")):
                return False
            if not row.get("title"):
                return False
        return True
    return False


def iter_valid_raw_result_files(raw_dir: Path) -> list[Path]:
    """Return candidate JSON files in raw_dir without filename-prefix false exclusions."""
    if not raw_dir.exists() or not raw_dir.is_dir():
        return []
    return [
        p
        for p in sorted(raw_dir.glob("*.json"))
        if p.is_file() and not p.name.startswith(".")
    ]


def load_raw_records(raw_dir: Path) -> list[tuple[Path, Any]]:
    """Load validated search/evolve result documents from raw_dir."""
    records: list[tuple[Path, Any]] = []
    for path in iter_valid_raw_result_files(raw_dir):
        try:
            doc = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if _is_valid_raw_result_doc(doc):
            records.append((path, doc))
    return records


def _strip_markup(raw_text: str) -> str:
    """Clean XML/JATS/MathML/HTML tags and entities cleanly from titles & abstracts."""
    if not raw_text:
        return ""
    text = str(raw_text)
    # Remove duplicate MathML blocks when tex-math or plain sibling exists
    text = re.sub(r"<\s*(?:mml:)?math\b[^>]*>.*?</\s*(?:mml:)?math\s*>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    # Remove leading JATS section label "Abstract" / "Summary"
    text = re.sub(
        r"<\s*(?:jats:)?title\b[^>]*>\s*(?:Abstract|Summary)\s*</\s*(?:jats:)?title\s*>",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    # Add space/colon around subheading tags such as <jats:title>Methods</jats:title>
    text = re.sub(
        r"<\s*(?:jats:)?title\b[^>]*>(.*?)</\s*(?:jats:)?title\s*>",
        r" \1: ",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    # Do not consume comparisons such as P<0.001 through the next closing tag.
    tag = r"</?[a-zA-Z][\w:.-]*(?:\s[^<>]*)?/?>"
    text = re.sub(tag, " ", text)
    text = html.unescape(text)
    # Second pass in case entities encoded HTML tags (e.g. &lt;i&gt;...&lt;/i&gt;)
    if "<" in text and ">" in text:
        text = re.sub(tag, " ", text)
    return _clean_text(text)


def _truncate_text(text: str, max_chars: int) -> tuple[str, bool]:
    if max_chars <= 0 or len(text) <= max_chars:
        return text, False
    cut = text[:max_chars].rsplit(" ", 1)[0].strip()
    if len(cut) < int(max_chars * 0.6):
        cut = text[:max_chars].strip()
    return f"{cut}...", True


def _display_path(path: Path) -> str:
    try:
        rel = path.absolute().relative_to(Path.home())
        return f"~/{rel.as_posix()}"
    except Exception:  # noqa: BLE001
        return str(path)


def _strip_unquoted_comment(val: str) -> str:
    """Parse quoted or unquoted .env value cleanly without leaving stray quotes."""
    val = val.strip()
    if not val:
        return ""
    if val[0] in ('"', "'"):
        quote = val[0]
        escaped = False
        buf: list[str] = []
        for ch in val[1:]:
            if escaped:
                buf.append(ch)
                escaped = False
                continue
            if ch == "\\" and quote == '"':
                escaped = True
                continue
            if ch == quote:
                return "".join(buf).strip()
            buf.append(ch)
        return "".join(buf).strip()
    # Unquoted: strip trailing ` # comment`
    val = re.sub(r"\s+#.*$", "", val)
    return val.strip()


def _parse_dotenv(text: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        val = _strip_unquoted_comment(raw_val)
        if val:
            parsed[key] = val
    return parsed


def _redact_secrets(text: str) -> str:
    if not text:
        return ""
    masked = text
    for secret in sorted(_LOADED_SECRETS, key=len, reverse=True):
        if len(secret) >= 4:
            masked = masked.replace(secret, "***REDACTED***")
    # Also redact any api_key=... query strings
    masked = re.sub(r"(api_key=)[^&\s\"']+", r"\1***REDACTED***", masked, flags=re.IGNORECASE)
    return masked


def _optional_home() -> Path | None:
    try:
        return Path.home()
    except (OSError, RuntimeError):
        return None


def _bear_state_dir() -> Path | None:
    override = os.environ.get("BEAR_STATE_DIR", "").strip()
    if override:
        try:
            return Path(override).expanduser()
        except (OSError, RuntimeError):
            return None
    home = _optional_home()
    return home / ".bear-research" if home else None


def _read_optional(path: Path | None) -> tuple[str, str]:
    """A denied optional file is not evidence of an absent credential."""
    if path is None:
        return "unavailable", ""
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return "unavailable", ""
        return "readable", path.read_text(encoding="utf-8-sig", errors="replace")
    except FileNotFoundError:
        return "missing", ""
    except (OSError, ValueError):
        return "unavailable", ""


def _read_optional_json(path: Path | None) -> dict[str, Any]:
    _, text = _read_optional(path)
    try:
        doc = json.loads(text) if text else {}
        return doc if isinstance(doc, dict) else {}
    except ValueError:
        return {}


def _register_secret(val: str) -> None:
    if not val:
        return
    _LOADED_SECRETS.add(val)
    for part in val.split(","):
        tok = part.strip()
        if len(tok) >= 4:
            _LOADED_SECRETS.add(tok)


_RETRIEVAL_FIELDS = frozenset((
    "BOHR_ACCESS_KEY", "NCBI_API_KEY", "OPENALEX_API_KEY", "S2_API_KEY",
    "CROSSREF_MAILTO", "EXA_API_KEY", "PARALLEL_API_KEY",
))
# Select one layer per provider. Within that layer existing pools still work.
_ALIASES = {
    key: family[0]
    for family in (
        ("S2_API_KEY", "SEMANTIC_SCHOLAR_API_KEY"),
        ("CROSSREF_MAILTO", "NCBI_EMAIL", "USER_EMAIL"),
        ("EXA_API_KEY", "BEAR_EXA_API_KEYS"),
        ("PARALLEL_API_KEY", "PARALLEL_API_KEYS", "BEAR_PARALLEL_API_KEYS"),
        ("FIRECRAWL_API_KEY", "BEAR_FIRECRAWL_API_KEYS"),
    ) for key in family
}


def _read_private_json(path: Path | None) -> tuple[str, dict[str, Any]]:
    """Read the plugin's private settings without following links or editing them."""
    if path is None or not path.is_absolute():
        return "unavailable", {}
    try:
        parent = path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or (hasattr(os, "getuid") and
                (parent.st_uid != os.getuid() or parent.st_mode & 0o022)):
            return "unavailable", {}
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 16384:
            return "unavailable", {}
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            opened = os.fstat(stream.fileno())
            if (not os.path.samestat(info, opened) or opened.st_nlink != 1 or
                    (hasattr(os, "getuid") and (opened.st_uid != os.getuid() or opened.st_mode & 0o077))):
                return "unavailable", {}
            raw = stream.read(16385)
        if len(raw) > 16384:
            return "unavailable", {}
        data = json.loads(raw.decode("utf-8"))
        return ("readable", data) if isinstance(data, dict) else ("unavailable", {})
    except FileNotFoundError:
        return "missing", {}
    except (OSError, ValueError, RecursionError):
        return "unavailable", {}


# A single decision covers the two named services in this user's state directory.
# The record deliberately contains no key, query, paper identifier or account name.
PAID_SCOPE = "bear-paper-evolve:exa+parallel"


def paid_consent_status() -> str:
    directory = _bear_state_dir()
    if directory is None or not directory.is_absolute():
        return "unavailable"
    status, data = _read_private_json(directory / "paid-consent.json")
    if status == "missing":
        return "ask"
    if (status != "readable" or set(data) != {"version", "scope", "id"}
            or type(data["version"]) is not int or data["version"] != 1 or data["scope"] != PAID_SCOPE
            or not isinstance(data["id"], str) or not re.fullmatch("[0-9a-f]{32}", data["id"])):
        return "unavailable"
    return "enabled"


def revoke_paid_consent() -> bool:
    status = paid_consent_status()
    if status == "ask":
        return True
    if status != "enabled":
        return False
    try:
        (_bear_state_dir() / "paid-consent.json").unlink()
        return True
    except OSError:
        return False


def _read_retrieval_keys(path: Path | None) -> tuple[str, dict[str, str]]:
    status, data = _read_private_json(path)
    if status != "readable":
        return status, {}
    if (not isinstance(data, dict) or set(data) != {"version", "revision", "keys"} or
            type(data["version"]) is not int or data["version"] != 1 or
            not isinstance(data["revision"], str) or not re.fullmatch(r"[a-f0-9-]{36}", data["revision"]) or
            not isinstance(data["keys"], dict) or not _RETRIEVAL_FIELDS.issuperset(data["keys"])):
        return "unavailable", {}
    for name, value in data["keys"].items():
        if not isinstance(value, str) or not re.fullmatch(r"[!-~]{1,1024}", value) or "," in value:
            return "unavailable", {}
        if name == "CROSSREF_MAILTO" and (not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", value)
                or value.lower().endswith(("example.com", "localhost"))):
            return "unavailable", {}
    return "readable", data["keys"]


def _child_env(*keep: str) -> dict[str, str]:
    """Do not forward retrieval secrets to unrelated executables."""
    return {k: v for k, v in os.environ.items() if k not in MANAGED_ENV_KEYS or k in keep}


def load_credentials(explicit_env_file: str | None = None, *, config: dict[str, str] | None = None) -> list[str]:
    """Resolve each provider independently, preserving exported variables."""
    _CREDENTIAL_SOURCES.clear()
    used: set[str] = set()

    def add_layer(pairs, source):
        selected = set()
        for k, value in pairs.items():
            family = _ALIASES.get(k, k)
            if k not in MANAGED_ENV_KEYS or family in used or not value.strip():
                continue
            if source != "process_env":
                os.environ[k] = value
            _CREDENTIAL_SOURCES[k] = source
            selected.add(family)
            if k in SECRET_ENV_KEYS:
                _register_secret(value.strip())
        used.update(selected)

    add_layer(os.environ, "process_env")
    home = _optional_home()
    state_dir = _bear_state_dir()
    primary = state_dir / ".env" if state_dir else None
    retrieval = state_dir / "retrieval-keys.json" if state_dir else None
    candidates = [primary]
    if explicit_env_file:
        try:
            candidates.insert(0, Path(explicit_env_file).expanduser())
        except (OSError, RuntimeError):
            candidates.insert(0, None)
    if home:
        candidates.extend([home / ".bear-research" / ".env", home / ".env"])

    def add_plugin():
        status, pairs = _read_retrieval_keys(retrieval)
        if config is not None:
            config.update(retrieval_status=status, retrieval_path=_display_path(retrieval) if retrieval else "")
        if retrieval and status == "readable":
            add_layer(pairs, _display_path(retrieval))

    loaded_files: list[str] = []
    if not explicit_env_file:
        add_plugin()
    for index, path in enumerate(dict.fromkeys(candidates)):
        status, text = _read_optional(path)
        if index == 0 and config is not None:
            config.update(path=_display_path(path) if path else "", status=status)
        if path and status == "readable":
            loaded_files.append(_display_path(path))
            add_layer(_parse_dotenv(text), _display_path(path))
        if index == 0 and explicit_env_file:
            add_plugin()
    return loaded_files


def init_env_file(target_path: Path | None = None) -> dict[str, Any]:
    """Safely initialize ~/.bear-research/.env without overwriting existing keys."""
    state_dir = _bear_state_dir()
    if target_path is None and state_dir is None:
        raise OSError("No accessible configuration directory")
    env_path = target_path if target_path is not None else state_dir / ".env"
    if env_path.name.casefold() == "retrieval-keys.json":
        raise OSError("The plugin settings file cannot be used as a dotenv template")
    env_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    template_keys = [
        ("BOHR_ACCESS_KEY", "可选。玻尔已就绪时留空。个人账户与安全 → AccessKey → 创建 https://www.bohrium.com/settings/account"),
        ("OPENALEX_API_KEY", "可选。登录 OpenAlex 后在 API 设置页获取 https://openalex.org/settings/api"),
        ("NCBI_API_KEY", "可选。PubMed 个人密钥 https://www.ncbi.nlm.nih.gov/account/settings/"),
        ("S2_API_KEY", "可选。Semantic Scholar 个人密钥 https://www.semanticscholar.org/product/api#api-key-form"),
        ("CROSSREF_MAILTO", "可选。检索联系邮箱，也可能发给 PubMed、OpenAlex 等文献库"),
        ("EXA_API_KEY", "论文版本追踪可选付费。首次确认后，两端共用长期授权，可随时撤销。https://dashboard.exa.ai/api-keys"),
        ("PARALLEL_API_KEY", "论文版本追踪可选付费。首次确认后，两端共用长期授权，可随时撤销。https://platform.parallel.ai/"),
    ]
    try:
        if not stat.S_ISREG(env_path.lstat().st_mode):
            raise OSError("Configuration target must be a regular file")
        existing_text = env_path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        existing_text = ""
    existing_keys = set(_parse_dotenv(existing_text).keys())
    for raw_line in existing_text.splitlines():
        s = raw_line.strip()
        if s and not s.startswith("#") and "=" in s:
            existing_keys.add(s.split("=", 1)[0].strip())

    added: list[str] = []
    append_lines: list[str] = []
    if not existing_text:
        append_lines.append("# 可全部留空。用本机文本编辑器在等号右边填写。不要发到聊天、上传或提交此文件。")
    for key, comment in template_keys:
        if key not in existing_keys:
            append_lines.append(f"# {comment}")
            append_lines.append(f"{key}=")
            added.append(key)

    if append_lines:
        prefix = "\n" if existing_text and not existing_text.endswith("\n") else ""
        new_text = existing_text + prefix + "\n".join(append_lines) + "\n"
        _atomic_write_text(env_path, new_text)

    return {
        "ok": True,
        "env_file": _display_path(env_path),
        "added_keys": added,
        "preserved_existing": len(existing_keys),
    }


def _get_key_pool(env_names: tuple[str, ...]) -> tuple[list[str], str]:
    keys: list[str] = []
    src = ""
    for name in env_names:
        raw = os.environ.get(name, "").strip()
        if not raw:
            continue
        if not src:
            src = _CREDENTIAL_SOURCES.get(name, "process_env")
        for part in raw.split(","):
            tok = part.strip()
            if tok and tok not in keys:
                keys.append(tok)
    return keys, src


def get_exa_keys() -> tuple[list[str], str]:
    return _get_key_pool(("BEAR_EXA_API_KEYS", "EXA_API_KEY"))


def get_parallel_keys() -> tuple[list[str], str]:
    return _get_key_pool(("BEAR_PARALLEL_API_KEYS", "PARALLEL_API_KEYS", "PARALLEL_API_KEY"))


def get_firecrawl_keys() -> tuple[list[str], str]:
    return _get_key_pool(("BEAR_FIRECRAWL_API_KEYS", "FIRECRAWL_API_KEY"))


def _get_s2_key() -> tuple[str, str]:
    for name in ("S2_API_KEY", "SEMANTIC_SCHOLAR_API_KEY"):
        val = os.environ.get(name, "").strip()
        if val:
            return val, _CREDENTIAL_SOURCES.get(name, "process_env")
    return "", ""


def _get_mailto() -> tuple[str, str]:
    for name in ("CROSSREF_MAILTO", "NCBI_EMAIL", "USER_EMAIL"):
        val = os.environ.get(name, "").strip()
        if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", val) and not val.endswith(("example.com", "localhost")):
            return val, _CREDENTIAL_SOURCES.get(name, "process_env")
    return "", ""


def probe_credentials(loaded_files: list[str], bohr_probe: dict[str, Any], sci_probe: dict[str, Any] | None = None) -> dict[str, Any]:
    openalex_set = bool(os.environ.get("OPENALEX_API_KEY", "").strip())
    ncbi_set = bool(os.environ.get("NCBI_API_KEY", "").strip())
    s2_key, s2_src = _get_s2_key()
    s2_set = bool(s2_key)
    mailto_val, mailto_src = _get_mailto()
    mailto_set = bool(mailto_val)
    bohr_ak_set = bool(os.environ.get("BOHR_ACCESS_KEY", "").strip())
    sci_ready = bool((sci_probe or {}).get("ready"))
    exa_keys, exa_src = get_exa_keys()
    par_keys, par_src = get_parallel_keys()
    fc_keys, fc_src = get_firecrawl_keys()
    consent = paid_consent_status()

    providers = {
        "bohr": {
            "configured": bool(bohr_probe.get("ready")),
            "ak_in_env": bohr_ak_set,
            "source": _CREDENTIAL_SOURCES.get("BOHR_ACCESS_KEY") if bohr_ak_set else None,
            "tier": "keyed" if bohr_probe.get("ready") else ("skipped" if bohr_probe.get("status") == "skipped" else "unavailable"),
            "apply_url": "https://www.bohrium.com/settings/account",
            "intro_url": "https://www.bohrium.com/bohr-cli/intro",
            "note": "玻尔已就绪时无需填 Key。需要登录时在个人终端运行 bohr auth login。",
        },
        "sci_legacy": {
            "configured": sci_ready,
            "tier": "legacy_ready" if sci_ready else ((sci_probe or {}).get("status") or "unavailable"),
        },
        "openalex": {
            "configured": openalex_set,
            "source": _CREDENTIAL_SOURCES.get("OPENALEX_API_KEY") if openalex_set else None,
            "tier": "keyed" if openalex_set else ("polite_pool" if mailto_set else "free_quota"),
            "rate_limit": "30 req/s, $1/day dedicated" if openalex_set else "10 req/s, $0.10/day shared per IP",
            "apply_url": "https://openalex.org/settings/api",
        },
        "pubmed": {
            "configured": ncbi_set,
            "source": _CREDENTIAL_SOURCES.get("NCBI_API_KEY") if ncbi_set else None,
            "tier": "keyed" if ncbi_set else "free_quota",
            "rate_limit": "10 req/s" if ncbi_set else "3 req/s",
            "apply_url": "https://www.ncbi.nlm.nih.gov/account/settings/",
        },
        "crossref": {
            "configured": mailto_set,
            "source": mailto_src if mailto_set else None,
            "tier": "polite_pool" if mailto_set else "free_quota",
            "rate_limit": "Polite Pool (up to 50 req/s)" if mailto_set else "Public Pool (free, lower priority)",
            "env_var": "CROSSREF_MAILTO",
            "note": "联系邮箱可在检索资源与密钥中设置，也可在个人配置中填写 CROSSREF_MAILTO。",
        },
        "s2": {
            "configured": s2_set,
            "source": s2_src if s2_set else None,
            "tier": "keyed" if s2_set else "on_demand_free",
            "rate_limit": "1 req/s dedicated (auto-enabled)" if s2_set else "Shared public pool (easy 429; opt-in via --sources s2)",
            "apply_url": "https://www.semanticscholar.org/product/api#api-key-form",
        },
        "europepmc": {
            "configured": True,
            "tier": "free_keyless",
            "rate_limit": "Free keyless REST API",
        },
        "arxiv": {
            "configured": True,
            "tier": "free_keyless",
            "rate_limit": "Free keyless Atom API (1 req / 3s)",
        },
        "biorxiv": {
            "configured": True,
            "tier": "free_keyless",
            "rate_limit": "Free keyless life-sciences preprints (Europe PMC PPR + CSHL DOI + OpenAlex failover)",
        },
        "medrxiv": {
            "configured": True,
            "tier": "free_keyless",
            "rate_limit": "Free keyless clinical/medical preprints (Europe PMC PPR + CSHL DOI + OpenAlex failover)",
        },
        "exa": {
            "configured": bool(exa_keys),
            "pool_size": len(exa_keys),
            "source": exa_src if exa_keys else None,
            "tier": "paid_keyed" if exa_keys else "not_configured",
            "enabled_by_default": bool(exa_keys) and consent == "enabled",
            "apply_url": "https://dashboard.exa.ai/api-keys",
        },
        "parallel": {
            "configured": bool(par_keys),
            "pool_size": len(par_keys),
            "source": par_src if par_keys else None,
            "tier": "paid_keyed" if par_keys else "not_configured",
            "enabled_by_default": bool(par_keys) and consent == "enabled",
            "apply_url": "https://platform.parallel.ai/",
        },
        "firecrawl": {
            "configured": bool(fc_keys),
            "pool_size": len(fc_keys),
            "source": fc_src if fc_keys else None,
            "tier": "paid_keyed" if fc_keys else "not_configured",
        },
    }

    state_dir = _bear_state_dir()
    missing_tips = []
    if bohr_probe.get("status") in ("not_installed", "auth_error"):
        missing_tips.append({
            "provider": "bohr-cli",
            "env_or_cmd": "npm install -g @dptech-corp/bohr-cli && bohr auth login",
            "apply_url": "https://www.bohrium.com/settings/account",
        })
    if not openalex_set:
        missing_tips.append({
            "provider": "openalex",
            "env_var": "OPENALEX_API_KEY",
            "apply_url": "https://openalex.org/settings/api",
        })
    if not ncbi_set:
        missing_tips.append({
            "provider": "pubmed",
            "env_var": "NCBI_API_KEY",
            "apply_url": "https://www.ncbi.nlm.nih.gov/account/settings/",
        })
    if not s2_set:
        missing_tips.append({
            "provider": "s2",
            "env_var": "S2_API_KEY",
            "apply_url": "https://www.semanticscholar.org/product/api#api-key-form",
        })
    if not mailto_set:
        missing_tips.append({
            "provider": "crossref",
            "env_var": "CROSSREF_MAILTO",
            "note": "Set your email address in ~/.bear-research/.env to join Crossref Polite Pool",
        })

    return {
        "env_files_loaded": loaded_files,
        "recommended_env_file": _display_path(state_dir / ".env") if state_dir else None,
        "providers": providers,
        "paid_consent": consent,
        "missing_optional_keys": missing_tips,
    }


def evaluate_first_run_onboarding(
    bohr_probe: dict[str, Any],
    sci_probe: dict[str, Any],
    cred_probe: dict[str, Any],
    *,
    force_show: bool = False,
    reset: bool = False,
    read_only: bool = False,
) -> dict[str, Any]:
    """Detect first-time environment setup across any skill and build clear guidance."""
    state_dir = _bear_state_dir()
    state_path = state_dir / "onboarding.json" if state_dir else None
    if reset and not read_only and state_path:
        with contextlib.suppress(OSError):
            state_path.unlink()
    is_first_run = not _read_optional_json(state_path).get("onboarding_v1_seen")
    should_emit = is_first_run or force_show
    bohr_ready = bool(bohr_probe.get("ready"))
    bohr_installed = bool(bohr_probe.get("installed"))
    if bohr_ready:
        message = "玻尔文献检索已就绪，无需另填 API Key。"
    elif sci_probe.get("ready"):
        message = "已检测到兼容检索通道，可直接使用，无需另填 API Key。"
    else:
        reason = {
            "not_installed": "当前环境未检测到玻尔 CLI。",
            "auth_error": "玻尔登录验证未通过。",
            "quota_insufficient": "当前玻尔检索额度不足。",
            "timeout": "玻尔额度查询超时。",
            "network_error": "暂时无法连接玻尔。",
            "skipped": "",
        }.get(bohr_probe.get("status"), "暂时无法确认玻尔检索状态。")
        message = reason + "可先用公开文献库检索，无需 API Key，部分来源可能限流。"

    config = cred_probe.get("config_file") or {}
    path = config.get("path") or cred_probe.get("recommended_env_file")
    providers = cred_probe.get("providers") or {}
    configured = [key for name, key in (
        ("openalex", "OPENALEX_API_KEY"), ("pubmed", "NCBI_API_KEY"),
        ("s2", "S2_API_KEY"), ("crossref", "CROSSREF_MAILTO"),
        ("exa", "EXA_API_KEY"), ("parallel", "PARALLEL_API_KEY"),
    ) if (providers.get(name) or {}).get("configured")]
    if (providers.get("bohr") or {}).get("ak_in_env"):
        configured.insert(0, "BOHR_ACCESS_KEY")
    if force_show:
        if config.get("retrieval_status") == "unavailable":
            message += "无法读取插件的共享设置，请核对本机目录和权限。"
        elif config.get("retrieval_status") == "readable":
            message += "可读取 Bear 检索资源设置。"
        if any(k in configured for k in ("EXA_API_KEY", "PARALLEL_API_KEY")):
            message += {"enabled": "已允许自动使用 Exa 和 Parallel。", "ask": "首次付费补查时将请求一次长期授权。"}.get(cred_probe.get("paid_consent"), "无法核对授权，付费已停用。")
        if config.get("status") == "unavailable":
            message += "当前环境无法读取配置文件，不能据此判断是否已填写。无需提权或把密钥移到项目中。"
        elif config.get("status") == "missing" and not configured:
            if path:
                message += f"未找到 {path}，本次检查没有创建文件。"
            else:
                message += "未找到配置文件，本次检查没有创建文件。"
        elif path and config.get("status") == "readable":
            message += f"可读取配置文件 {path}。"
        message += "切勿把密钥发到对话中。检测到字段不代表密钥已通过服务验证。"
    if is_first_run and not read_only and state_path:
        with contextlib.suppress(OSError):
            _atomic_write_json(state_path, {
                "onboarding_v1_seen": True,
                "first_seen_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "bohr_ready": bohr_ready,
                "bohr_installed": bohr_installed,
            })
    return {
        "first_run": is_first_run,
        "show_onboarding": should_emit,
        "env_file_path": path,
        "bohr_config_path": "~/.bohr-cli/config.yaml",
        "bohr_installed": bohr_installed,
        "bohr_ready": bohr_ready,
        "configured_keys": configured,
        "recommended_keys": [],
        "env_initialized": None,
        "notice": message if should_emit else None,
    }


def _default_open_sources() -> list[str]:
    if _get_s2_key()[0]:
        return list(DEFAULT_OPEN_SOURCES)
    return [s for s in DEFAULT_OPEN_SOURCES if s != "s2"]


def _remaining_time(deadline: float | None) -> float | None:
    if deadline is None:
        return None
    return deadline - time.monotonic()


def _clamp_timeout(default_timeout: float, deadline: float | None) -> float:
    if deadline is None:
        return float(default_timeout)
    rem = deadline - time.monotonic()
    if rem <= 0.5:
        raise BudgetExceededError("Wall-clock time budget exhausted before operation")
    return min(float(default_timeout), max(0.5, rem - 0.1))


def _sleep_with_deadline(seconds: float, deadline: float | None) -> None:
    if seconds <= 0:
        return
    if deadline is not None:
        rem = deadline - time.monotonic()
        if rem <= 0.5 or seconds > rem - 0.5:
            raise BudgetExceededError("Wall-clock time budget insufficient for rate-limit/backoff wait")
    time.sleep(seconds)


def _wait_host_cooldown(host: str, min_interval: float, deadline: float | None = None) -> None:
    """Sleep for host rate-limit cooldown without holding _GLOBAL_SOURCE_SEM."""
    if min_interval <= 0:
        if deadline is not None and (deadline - time.monotonic()) <= 0.5:
            raise BudgetExceededError("Wall-clock time budget exhausted before host call")
        return
    while True:
        with _HOST_META_LOCK:
            last = _HOST_LAST_CALL.get(host, 0.0)
        wait_s = last + min_interval - time.monotonic()
        if wait_s <= 0:
            return
        _sleep_with_deadline(wait_s, deadline)


def _acquire_global_source_sem(deadline: float | None = None) -> None:
    if deadline is not None:
        rem = deadline - time.monotonic()
        if rem <= 0.5:
            raise BudgetExceededError("Wall-clock time budget exhausted waiting for source slot")
        acquired = _GLOBAL_SOURCE_SEM.acquire(timeout=max(0.05, rem - 0.35))
    else:
        acquired = _GLOBAL_SOURCE_SEM.acquire()
    if not acquired:
        raise BudgetExceededError("Global source semaphore timeout")


def _pace_host(host: str, min_interval: float, deadline: float | None = None) -> None:
    if min_interval <= 0:
        if deadline is not None and (deadline - time.monotonic()) <= 0.5:
            raise BudgetExceededError("Wall-clock time budget exhausted before host call")
        return
    with _HOST_META_LOCK:
        lock = _HOST_LOCKS.setdefault(host, threading.Lock())
    with lock:
        now = time.monotonic()
        last = _HOST_LAST_CALL.get(host, 0.0)
        wait_s = last + min_interval - now
        if wait_s > 0:
            _sleep_with_deadline(wait_s, deadline)
        elif deadline is not None and (deadline - now) <= 0.5:
            raise BudgetExceededError("Wall-clock time budget exhausted before host call")
        _HOST_LAST_CALL[host] = time.monotonic()


def _http_cache_key_and_ttl(parsed: urllib.parse.ParseResult, params: dict[str, Any] | None) -> tuple[str, int] | None:
    if parsed.scheme.lower() != "https":
        return None
    host = parsed.netloc.lower()
    if host not in _CACHEABLE_PUBLIC_HOSTS:
        return None
    clean_items = []
    if params:
        for k, v in sorted(params.items()):
            if v is None or v == "":
                continue
            if str(k).lower() in _SECRET_QUERY_PARAMS:
                continue
            clean_items.append((str(k), str(v)))
    # Also strip any secret query params baked directly into base URL
    if parsed.query:
        for k, v in sorted(urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)):
            if k.lower() in _SECRET_QUERY_PARAMS:
                continue
            clean_items.append((k, v))
    canonical = f"GET\n{host}\n{parsed.path}\n{urllib.parse.urlencode(clean_items)}"
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    path_low = parsed.path.lower()
    if (host == "arxiv.org" and re.search(r"v\d+$", path_low)) or (
        host == "export.arxiv.org" and any(k == "id_list" and re.search(r"v\d+(?:,|$)", v) for k, v in clean_items)
    ):
        ttl = _HTTP_CACHE_IMMUTABLE_TTL
    else:
        ttl = _HTTP_CACHE_DEFAULT_TTL
    return digest, ttl


def _read_http_cache(cache_key: str) -> bytes | None:
    if not _HTTP_CACHE_ENABLED or os.environ.get("BEAR_NO_CACHE") == "1":
        return None
    try:
        cache_file = _bear_state_dir() / "cache" / "http_get" / f"{cache_key}.json"
        if not cache_file.is_file() or cache_file.is_symlink():
            return None
        doc = json.loads(cache_file.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            return None
        if float(doc.get("expires_at") or 0) <= time.time():
            return None
        b64 = doc.get("body_b64")
        if isinstance(b64, str):
            return base64.b64decode(b64.encode("ascii"))
    except Exception:  # noqa: BLE001
        return None
    return None


def _write_http_cache(cache_key: str, body: bytes, ttl: int) -> None:
    if not _HTTP_CACHE_ENABLED or os.environ.get("BEAR_NO_CACHE") == "1":
        return
    if len(body) > _HTTP_CACHE_MAX_BYTES:
        return
    try:
        cache_dir = _bear_state_dir() / "cache" / "http_get"
        cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        cache_file = cache_dir / f"{cache_key}.json"
        _atomic_write_json(cache_file, {
            "version": 1,
            "expires_at": time.time() + ttl,
            "body_b64": base64.b64encode(body).decode("ascii"),
        })
    except OSError:
        pass


def _read_bounded_response(resp: Any, max_bytes: int, url: str) -> bytes:
    """Read HTTP response incrementally enforcing byte and gzip decompression caps."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = resp.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HttpFetchError(f"Response exceeded {max_bytes} bytes for {url}")
        chunks.append(chunk)
    raw = b"".join(chunks)
    enc = ""
    hdrs = getattr(resp, "headers", None)
    if hdrs is not None and hasattr(hdrs, "get"):
        enc = str(hdrs.get("Content-Encoding") or "").strip().lower()
    if enc in ("gzip", "x-gzip") and raw:
        max_decomp = max(max_bytes * 3, 24 * 1024 * 1024)
        dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            out = dec.decompress(raw, max_decomp + 1)
            if len(out) > max_decomp or dec.unconsumed_tail:
                raise HttpFetchError(f"Decompressed response exceeded {max_decomp} bytes for {url}")
            tail = dec.flush()
            if len(out) + len(tail) > max_decomp:
                raise HttpFetchError(f"Decompressed response exceeded {max_decomp} bytes for {url}")
            return out + tail
        except zlib.error as exc:
            raise HttpFetchError(f"Invalid gzip response from {url}: {exc}") from exc
    return raw


def _parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    s = value.strip()
    if s.isdigit():
        return min(15.0, float(s))
    return None


def _build_url(base: str, params: dict[str, Any]) -> str:
    clean_params = {k: str(v) for k, v in params.items() if v is not None and v != ""}
    if not clean_params:
        return base
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}{urllib.parse.urlencode(clean_params)}"


def _curl_via_stdin(
    full_url: str,
    headers: dict[str, str],
    timeout: float,
    base_url: str,
    deadline: float | None = None,
    max_bytes: int = 16 * 1024 * 1024,
) -> bytes:
    """Fallback HTTP via curl --config - so URL/headers never appear in process argv."""
    curl_bin = shutil.which("curl")
    if not curl_bin:
        raise HttpFetchError(f"SSL certificate verification failed and curl is unavailable for {base_url}")

    # Escape quotes/backslashes for curl config syntax
    def _cfg_esc(val: str) -> str:
        return val.replace("\\", "\\\\").replace('"', '\\"')

    cfg_lines = [f'url = "{_cfg_esc(full_url)}"']
    for k, v in headers.items():
        cfg_lines.append(f'header = "{_cfg_esc(k)}: {_cfg_esc(v)}"')
    cfg_text = "\n".join(cfg_lines) + "\n"

    eff_t = _clamp_timeout(timeout, deadline)
    max_time_arg = str(max(1, int(math.ceil(eff_t))))
    cmd = [
        curl_bin, "-sSLf", "--compressed", "--max-filesize", str(max_bytes),
        "--max-time", max_time_arg, "-w", "\n%{http_code}", "--config", "-",
    ]
    try:
        proc = subprocess.run(cmd, env=_child_env(), input=cfg_text.encode("utf-8"), capture_output=True, timeout=eff_t + 0.5, check=False)
    except subprocess.TimeoutExpired as exc:
        raise BudgetExceededError(f"curl fallback timed out for {base_url}") from exc
    if proc.returncode == 0:
        idx = proc.stdout.rfind(b"\n")
        body = proc.stdout[:idx] if idx != -1 else proc.stdout
        if len(body) > max(max_bytes * 3, 24 * 1024 * 1024):
            raise HttpFetchError(f"curl response exceeded size limit for {base_url}")
        return body

    stderr_txt = _redact_secrets(proc.stderr.decode("utf-8", errors="replace").strip())
    code_match = re.search(r"\b([45]\d{2})\b", stderr_txt)
    status_code = int(code_match.group(1)) if code_match else None
    raise HttpFetchError(f"HTTP request failed for {base_url}: {stderr_txt}", status_code=status_code)


def _http_get(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 25,
    include_mailto_ua: bool = False,
    min_interval: float = 0.0,
    max_retries: int = 2,
    deadline: float | None = None,
    max_bytes: int = 16 * 1024 * 1024,
    use_cache: bool = True,
) -> bytes:
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower()
    full_url = _build_url(url, params or {})
    mailto, _ = _get_mailto()
    ua = f"bear-research-skills/{BEAR_VERSION} (mailto:{mailto})" if (include_mailto_ua and mailto) else f"bear-research-skills/{BEAR_VERSION}"
    req_headers = {"User-Agent": ua, "Accept-Encoding": "gzip"}
    if headers:
        req_headers.update(headers)

    has_auth_hdr = any(k.lower() in ("authorization", "x-api-key") for k in req_headers)
    cache_info = _http_cache_key_and_ttl(parsed, params) if (use_cache and not has_auth_hdr) else None
    if cache_info is not None:
        cached = _read_http_cache(cache_info[0])
        if cached is not None:
            return cached

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        _wait_host_cooldown(host, min_interval, deadline=deadline)
        _acquire_global_source_sem(deadline=deadline)
        retry_sleep: float | None = None
        try:
            _pace_host(host, min_interval, deadline=deadline)
            eff_timeout = _clamp_timeout(timeout, deadline)
            req = urllib.request.Request(full_url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=eff_timeout) as resp:
                body = _read_bounded_response(resp, max_bytes=max_bytes, url=url)
            if cache_info is not None:
                _write_http_cache(cache_info[0], body, cache_info[1])
            return body
        except urllib.error.HTTPError as exc:
            retry_after = _parse_retry_after(exc.headers.get("Retry-After") if exc.headers else None)
            err = HttpFetchError(f"HTTP {exc.code} from {url}", status_code=exc.code, retry_after=retry_after)
            last_exc = err
            if exc.code in (429, 502, 503, 504) and attempt < max_retries:
                retry_sleep = retry_after if retry_after is not None else min(6.0, 1.2 * (2 ** attempt))
            else:
                raise err from exc
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(reason):
                try:
                    body = _curl_via_stdin(full_url, req_headers, _clamp_timeout(timeout, deadline), url, deadline=deadline, max_bytes=max_bytes)
                    if cache_info is not None:
                        _write_http_cache(cache_info[0], body, cache_info[1])
                    return body
                except HttpFetchError as curl_exc:
                    last_exc = curl_exc
                    if curl_exc.status_code in (429, 502, 503, 504) and attempt < max_retries:
                        retry_sleep = min(6.0, 1.2 * (2 ** attempt))
                    else:
                        raise
            else:
                last_exc = HttpFetchError(f"Network error for {url}: {_redact_secrets(str(reason))}")
                if attempt < max_retries:
                    retry_sleep = min(4.0, 1.0 * (attempt + 1))
                else:
                    raise last_exc from exc
        except BudgetExceededError:
            raise
        except HttpFetchError as exc:
            last_exc = exc
            raise
        except Exception as exc:  # noqa: BLE001
            last_exc = HttpFetchError(f"Request failed for {url}: {_redact_secrets(str(exc))}")
            if attempt < max_retries:
                retry_sleep = 1.0
            else:
                raise last_exc from exc
        finally:
            _GLOBAL_SOURCE_SEM.release()

        if retry_sleep is not None:
            _sleep_with_deadline(retry_sleep, deadline)
            continue

    raise last_exc or HttpFetchError(f"Request failed for {url}")


def _make_bib_key(authors: str, year: str, title: str, doi: str, fallback_idx: int) -> str:
    first_author = ""
    if authors:
        first = re.split(r"\s+and\s+", authors, maxsplit=1)[0].strip()
        if "," in first:
            first_author = first.split(",", 1)[0].strip()
        else:
            parts = [p for p in re.split(r"\s+", first) if p]
            if parts:
                if len(parts) >= 2 and len(parts[-1]) <= 2 and parts[-1].isalpha():
                    first_author = parts[0]
                else:
                    first_author = parts[-1]
    ascii_author = unicodedata.normalize("NFKD", first_author).encode("ascii", "ignore").decode("ascii")
    author_slug = re.sub(r"[^a-z0-9]", "", ascii_author.lower())
    year_slug = year or "nd"
    words = [w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in STOPWORDS_EN]
    kw_slug = words[0] if words else (re.sub(r"[^a-z0-9]", "", doi.lower())[-6:] or f"p{fallback_idx}")
    if not author_slug:
        author_slug = "ref" if kw_slug != f"p{fallback_idx}" else f"ref{fallback_idx}"
    return f"{author_slug}{year_slug}{kw_slug}"


_BIB_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_BIB_ESCAPE_RE = re.compile(r"[\\{}&%$#_~^]")


def _escape_bib(text: str, protect_acronyms: bool = False) -> str:
    s = _clean_text(text)
    if not s:
        return ""
    s = _BIB_ESCAPE_RE.sub(lambda m: _BIB_ESCAPE_MAP[m.group(0)], s)
    if protect_acronyms:
        for acr in PROTECTED_ACRONYMS:
            # Skip acronyms with escaped chars if already altered, otherwise brace exact word
            esc_acr = acr.replace("-", "-")
            s = re.sub(rf"(?<![A-Za-z0-9{{])({re.escape(esc_acr)})(?![A-Za-z0-9}}])", r"{\1}", s)
    return s


_CONF_VENUE_HINTS = (
    "neurips", "iclr", "icml", "cvpr", "iccv", "eccv", "acl", "emnlp", "naacl",
    "coling", "aaai", "ijcai", "kdd", "sigir", "www", "mlsys", "osdi", "sosp",
    "usenix", "chi", "uist", "colm", "proceedings", "conference", "symposium", "workshop",
)
_PREPRINT_DOI_PREFIXES = (
    "10.48550/arxiv.",
    "10.1101/",
    "10.64898/",
    "10.26434/chemrxiv",
    "10.21203/rs.",
    "10.20944/preprints",
    "10.31219/osf.io",
    "10.31234/osf.io",
    "10.2139/ssrn.",
)
_PREPRINT_VENUES = {"arxiv", "biorxiv", "medrxiv", "chemrxiv", "corr", "preprint", "research square", "ssrn"}


def _is_preprint_doi(doi: str) -> bool:
    d = _normalize_doi(doi)
    return bool(d) and d.startswith(_PREPRINT_DOI_PREFIXES)


def _is_preprint_venue(venue: str) -> bool:
    v = _clean_text(venue).lower()
    if not v or v in _PREPRINT_VENUES:
        return True
    return v.startswith(("arxiv", "biorxiv", "medrxiv", "corr"))


def _is_preprint_url(url: str) -> bool:
    u = _clean_text(url).lower()
    if not u:
        return True
    return any(tok in u for tok in ("arxiv.org", "biorxiv.org", "medrxiv.org", "chemrxiv.org", "10.48550/arxiv.", "10.1101/", "10.64898/"))


def _is_formal_record(item: dict[str, Any]) -> bool:
    if bool(item.get("is_preprint")):
        return False
    return not _is_preprint_venue(item.get("venue", ""))


def _first_author_surname(item: dict[str, Any]) -> str:
    raw = _clean_text(item.get("authors"))
    if not raw:
        return ""
    first = re.split(r"[;,]| and ", raw, maxsplit=1)[0].strip()
    if "," in raw and not re.search(r"[;]| and ", raw):
        # e.g. "Dao, Tri" or "Liu, Nelson F.; ..."
        first = raw.split(";")[0].split(",")[0].strip()
    elif "," in first:
        first = first.split(",")[0].strip()
    else:
        toks = first.split()
        first = toks[-1] if toks else ""
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", first.lower())


def _synthesize_bib(item: dict[str, Any], key: str) -> str:
    title = _escape_bib(item.get("title", ""), protect_acronyms=True)
    authors = _escape_bib(item.get("authors", ""))
    year = _clean_text(item.get("year"))
    raw_venue = _clean_text(item.get("venue", ""))
    venue_clean = re.sub(r"\s*\((?:Oral|Spotlight|Poster|Notable|Award)\)\s*$", "", raw_venue, flags=re.IGNORECASE).strip()
    venue = _escape_bib(venue_clean)
    doi = _clean_text(item.get("doi"))
    url = _clean_text(item.get("url"))
    arxiv_id = _clean_text(item.get("arxiv_id"))
    primary_class = _clean_text(item.get("primary_class"))
    is_preprint = bool(item.get("is_preprint")) or _is_preprint_venue(venue_clean)

    if is_preprint or not venue_clean:
        entry_type = "misc"
    elif any(k in venue_clean.lower() for k in _CONF_VENUE_HINTS):
        entry_type = "inproceedings"
    else:
        entry_type = "article"

    doi_for_entry = "" if (entry_type != "misc" and _is_preprint_doi(doi)) else doi

    lines = [f"@{entry_type}{{{key},"]
    if title:
        lines.append(f"  title = {{{title}}},")
    if authors:
        lines.append(f"  author = {{{authors}}},")
    if year:
        lines.append(f"  year = {{{year}}},")
    if entry_type == "inproceedings" and venue:
        lines.append(f"  booktitle = {{{venue}}},")
    elif entry_type == "article" and venue:
        lines.append(f"  journal = {{{venue}}},")
    elif venue:
        lines.append(f"  howpublished = {{{venue}}},")
    if doi_for_entry:
        lines.append(f"  doi = {{{doi_for_entry}}},")
    if arxiv_id:
        lines.append(f"  eprint = {{{arxiv_id}}},")
        lines.append("  archivePrefix = {arXiv},")
        if primary_class:
            lines.append(f"  primaryClass = {{{primary_class}}},")
    if url:
        lines.append(f"  url = {{{url}}},")
    if len(lines) > 1 and lines[-1].endswith(","):
        lines[-1] = lines[-1][:-1]
    lines.append("}")
    return "\n".join(lines)


def _run_bohr_cmd(
    bohr_bin: str,
    args: list[str],
    timeout: float = 90,
    strip_proxy: bool = False,
    deadline: float | None = None,
) -> dict[str, Any]:
    env = _child_env("BOHR_ACCESS_KEY")
    if strip_proxy:
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
            env.pop(k, None)
        env["NO_PROXY"] = "*"
        env["no_proxy"] = "*"
    try:
        eff_t = _clamp_timeout(timeout, deadline)
    except BudgetExceededError as exc:
        return {"returncode": -1, "stdout": "", "stderr": str(exc), "timeout": True, "os_error": None}
    try:
        proc = subprocess.run(
            [bohr_bin, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=eff_t,
            env=env,
            check=False,
        )
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout or "",
            "stderr": proc.stderr or "",
            "timeout": False,
            "os_error": None,
        }
    except subprocess.TimeoutExpired:
        return {"returncode": -1, "stdout": "", "stderr": f"bohr command timed out after {eff_t:.1f}s", "timeout": True, "os_error": None}
    except OSError as exc:
        return {"returncode": -1, "stdout": "", "stderr": str(exc), "timeout": False, "os_error": str(exc)}


def _extract_bohr_json(stdout: str) -> dict[str, Any] | None:
    text = (stdout or "").strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    # Scan backwards for final JSON envelope if prefix banners exist
    lines = text.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].lstrip().startswith("{"):
            candidate = "\n".join(lines[i:])
            try:
                obj = json.loads(candidate)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue
    return None


def probe_bohr(
    mode: str = "low",
    use_cache: bool = True,
    deadline: float | None = None,
) -> dict[str, Any]:
    bohr_bin = shutil.which("bohr")
    if not bohr_bin:
        return {
            "installed": False,
            "ready": False,
            "status": "not_installed",
            "message": "bohr-cli not found in PATH (install via: npm install -g @dptech-corp/bohr-cli)",
        }

    state_dir = _bear_state_dir()
    raw_ak = os.environ.get("BOHR_ACCESS_KEY", "").strip()
    cache_key = hashlib.sha256(raw_ak.encode("utf-8")).hexdigest()[:12] if raw_ak else "default"
    cache_file = state_dir / "cache" / f"bohr_probe_{cache_key}.json" if state_dir and use_cache else None
    if cache_file:
        try:
            cached = _read_optional_json(cache_file)
            c_probe = cached.get("probe") if isinstance(cached, dict) else None
            c_at = cached.get("cached_at") if isinstance(cached, dict) else None
            if (isinstance(c_at, (int, float))
                    and cached.get("bohr_bin") == bohr_bin
                    and isinstance(c_probe, dict)):
                ttl = CACHE_TTL_SECONDS if c_probe.get("ready") else (60 if c_probe.get("status") in ("not_installed", "quota_insufficient") else 0)
                if ttl > 0 and 0 <= time.time() - c_at < ttl:
                    return dict(c_probe, from_cache=True)
        except OSError:
            pass

    used_strip_proxy = False
    res = _run_bohr_cmd(bohr_bin, ["agents", "scimaster", "search-paper", "quota", "-o", "json"], timeout=15, strip_proxy=False, deadline=deadline)
    payload = _extract_bohr_json(res["stdout"])
    err_msg = ((payload or {}).get("error") or {}).get("message", "") or res["stderr"]
    tls_keywords = ("certificate", "tls", "ssl", "x509", "self-signed", "self_signed", "unable to verify", "not trusted")
    if (res["returncode"] != 0 or not (payload or {}).get("ok")) and any(k in err_msg.lower() for k in tls_keywords):
        res2 = _run_bohr_cmd(bohr_bin, ["agents", "scimaster", "search-paper", "quota", "-o", "json"], timeout=15, strip_proxy=True, deadline=deadline)
        payload2 = _extract_bohr_json(res2["stdout"])
        if res2["returncode"] == 0 and (payload2 or {}).get("ok"):
            res = res2
            payload = payload2
            used_strip_proxy = True

    # bohr consumes BOHR_ACCESS_KEY from the environment. Never put a secret in
    # argv or replace the user's persisted browser session during a search.
    if res["timeout"]:
        probe = {"installed": True, "ready": False, "status": "timeout", "bohr_bin": bohr_bin, "message": res["stderr"]}
    elif res["os_error"]:
        probe = {"installed": True, "ready": False, "status": "exec_error", "bohr_bin": bohr_bin, "message": res["os_error"]}
    elif res["returncode"] == 0 and payload and payload.get("ok"):
        data = payload.get("data") or {}
        notice = payload.get("notice") or {}
        billing = notice.get("billing") or {}
        meta = payload.get("meta") or {}
        try:
            free_quota = float(data.get("free_quota") or 0)
        except (TypeError, ValueError):
            free_quota = 0.0
        mode_calls = data.get("mode_calls") or {}
        mode_rem = mode_calls.get(mode)
        raw_suff = billing.get("sufficient")
        billing_sufficient = raw_suff is True or (isinstance(raw_suff, str) and raw_suff.lower() == "true")
        has_mode_calls = isinstance(mode_rem, (int, float)) and mode_rem > 0
        sufficient = billing_sufficient or free_quota > 0 or has_mode_calls
        probe = {
            "installed": True,
            "ready": sufficient,
            "status": "ok" if sufficient else "quota_insufficient",
            "version": meta.get("cli_version") or "unknown",
            "bohr_bin": bohr_bin,
            "strip_proxy": used_strip_proxy,
            "free_quota": data.get("free_quota"),
            "mode_calls": mode_calls,
            "billing": billing,
        }
    else:
        err_obj = (payload or {}).get("error") or {}
        code = str(err_obj.get("code") or "BOHR_UNAVAILABLE")
        msg = str(err_obj.get("message") or _clean_text(res["stderr"] or res["stdout"]))
        low_code = code.lower()
        low_msg = f"{code} {msg}".lower()
        if any(k in low_msg for k in ("auth", "login", "unauthorized", "401", "vouch", "token")):
            status = "auth_error"
        elif any(k in low_code for k in ("network", "timeout")) or any(k in low_msg for k in ("x509", "certificate", "tls", "connection refused")):
            status = "network_error"
        elif any(k in low_code for k in ("billing", "insufficient", "quota", "402")) or "insufficient" in low_msg:
            status = "quota_insufficient"
        else:
            status = f"error:{code}"

        ak_in_env = bool(os.environ.get("BOHR_ACCESS_KEY", "").strip())
        probe = {
            "installed": True,
            "ready": False,
            "status": status,
            "bohr_bin": bohr_bin,
            "message": _redact_secrets(msg),
            "ak_in_env": ak_in_env,
        }
        if status == "auth_error":
            probe["login_hint"] = ("检查本机 BOHR_ACCESS_KEY 是否有效。" if ak_in_env
                                   else "在本机终端运行 bohr auth login，通过浏览器登录。")

    if cache_file and (probe.get("ready") or probe.get("status") in ("not_installed", "quota_insufficient")):
        try:
            _atomic_write_json(cache_file, {"cached_at": time.time(), "bohr_bin": bohr_bin, "probe": probe})
        except OSError:
            pass
    return probe


def search_bohr(
    query: str,
    bohr_bin: str,
    mode: str = "low",
    limit: int = 20,
    preference: str = "English",
    strip_proxy: bool = False,
    timeout: float | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    base_timeout = float(timeout) if timeout is not None else (240.0 if mode in ("mid", "high") else 120.0)
    effective_timeout = _clamp_timeout(base_timeout, deadline)
    cmd = [
        "agents",
        "scimaster",
        "search-paper",
        "submit",
        query,
        "--mode",
        mode,
        "--limit",
        str(max(1, min(50, limit))),
        "--preference",
        preference,
        "--interval",
        "1s",
        "--yes",
        "--wait",
        "-o",
        "json",
    ]
    res = _run_bohr_cmd(bohr_bin, cmd, timeout=effective_timeout, strip_proxy=strip_proxy, deadline=deadline)
    payload = _extract_bohr_json(res["stdout"])
    if res["returncode"] != 0 and not res["timeout"]:
        raw_err = ((payload or {}).get("error") or {}).get("message") or _clean_text(res["stderr"] or res["stdout"])
        if "unknown flag" in raw_err.lower() and "--interval" in raw_err.lower():
            cmd_no_iv = [x for i, x in enumerate(cmd) if x != "--interval" and (i == 0 or cmd[i - 1] != "--interval")]
            res = _run_bohr_cmd(bohr_bin, cmd_no_iv, timeout=effective_timeout, strip_proxy=strip_proxy, deadline=deadline)
            payload = _extract_bohr_json(res["stdout"])
    if res["timeout"]:
        if deadline is not None and (deadline - time.monotonic()) <= 0.6:
            raise BudgetExceededError(f"bohr search-paper timed out at deadline ({effective_timeout:.1f}s)")
        raise RuntimeError(f"bohr search-paper timed out after {effective_timeout:.1f}s")
    if res["returncode"] != 0 or not payload or not payload.get("ok"):
        err_msg = ((payload or {}).get("error") or {}).get("message") or _clean_text(res["stderr"] or res["stdout"])
        raise RuntimeError(f"bohr search-paper failed: {_redact_secrets(err_msg)}")

    raw_items = (payload.get("data") or {}).get("items")
    if not isinstance(raw_items, list):
        raise RuntimeError("bohr search-paper returned malformed response without data.items")

    items: list[dict[str, Any]] = []
    for row in raw_items:
        if not isinstance(row, dict):
            continue
        doi = _normalize_doi(row.get("doi"))
        arxiv_id = _clean_text(row.get("arxivId"))
        url = _clean_text(row.get("url")) or (f"https://doi.org/{doi}" if doi else "")
        raw_cites = row.get("citations")
        citations = int(raw_cites) if isinstance(raw_cites, (int, float)) and raw_cites >= 0 else None
        items.append({
            "title": _strip_markup(row.get("title") or ""),
            "authors": _clean_text(row.get("authors")),
            "year": _extract_year(row.get("year")),
            "venue": _clean_text(row.get("venue")),
            "doi": doi,
            "pmid": "",
            "pmcid": "",
            "arxiv_id": arxiv_id,
            "primary_class": "",
            "is_preprint": bool(arxiv_id and not _clean_text(row.get("venue"))),
            "url": url,
            "abstract": _strip_markup(row.get("abstract") or row.get("description") or row.get("snippet") or ""),
            "abstract_truncated": False,
            "tldr": "",
            "citations": citations,
            "source": "bohr",
            "bib": (row.get("bib") or "").strip(),
        })
    return items


def probe_sci_legacy() -> dict[str, Any]:
    """Detect legacy sci CLI for backward-compatible Tier 2 fallback."""
    sci_bin = shutil.which("sci")
    if not sci_bin:
        return {"installed": False, "ready": False, "status": "not_installed"}
    home = _optional_home()
    cfg = _read_optional_json(home / ".scimaster" / "config.json" if home else None)
    has_creds = isinstance(cfg, dict) and any(
        bool(str(cfg.get(k) or "").strip())
        for k in ("token", "access_key", "accessKey", "api_key", "apiKey", "cookie", "session")
    )
    # Also allow non-empty config dict if sci manages its own auth format
    configured = has_creds or (isinstance(cfg, dict) and len(cfg) > 0)
    return {
        "installed": True,
        "ready": configured,
        "status": "ok" if configured else "not_configured",
        "sci_bin": sci_bin,
    }


def search_sci_legacy(
    query: str,
    sci_bin: str,
    mode: str = "low",
    limit: int = 20,
    timeout: float = 45,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    """Run legacy sci search CLI into a temp dir and normalize JSON output."""
    eff_t = _clamp_timeout(timeout, deadline)
    with tempfile.TemporaryDirectory(prefix="bear_sci_") as tmpdir:
        cmd = [
            sci_bin,
            "search",
            query,
            "--limit",
            str(max(1, min(50, limit))),
            "--mode",
            mode,
            "--out",
            tmpdir,
            "--prefix",
            "leg",
        ]
        try:
            proc = subprocess.run(
                cmd,
                env=_child_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=eff_t,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            if deadline is not None and (deadline - time.monotonic()) <= 0.6:
                raise BudgetExceededError(f"legacy sci CLI timed out at deadline ({eff_t:.1f}s)") from exc
            raise RuntimeError(f"legacy sci CLI timed out after {eff_t:.1f}s") from exc

        json_files = sorted(Path(tmpdir).glob("*.json"))
        if proc.returncode != 0 or not json_files:
            err_msg = _clean_text(proc.stderr or proc.stdout) or f"exit {proc.returncode}"
            raise RuntimeError(f"legacy sci CLI failed: {_redact_secrets(err_msg)}")

        raw_obj = json.loads(json_files[-1].read_text(encoding="utf-8-sig"))
        raw_items = (
            raw_obj
            if isinstance(raw_obj, list)
            else (raw_obj.get("items") or raw_obj.get("results") or (raw_obj.get("data") or {}).get("items") or [])
        )
        if not isinstance(raw_items, list):
            raise RuntimeError("legacy sci CLI returned unexpected JSON structure")

        items: list[dict[str, Any]] = []
        for row in raw_items:
            if not isinstance(row, dict):
                continue
            doi = _normalize_doi(row.get("doi"))
            arxiv_id = _clean_text(row.get("arxivId") or row.get("arxiv_id"))
            url = _clean_text(row.get("url")) or (f"https://doi.org/{doi}" if doi else "")
            raw_cites = row.get("citations")
            citations = int(raw_cites) if isinstance(raw_cites, (int, float)) and raw_cites >= 0 else None
            authors_val = row.get("authors")
            if isinstance(authors_val, list):
                authors_str = " and ".join(_clean_text(a) for a in authors_val if _clean_text(a))
            else:
                authors_str = _clean_text(authors_val)
            items.append({
                "title": _strip_markup(row.get("title") or ""),
                "authors": authors_str,
                "year": _extract_year(row.get("year")),
                "venue": _clean_text(row.get("venue") or row.get("journal")),
                "doi": doi,
                "pmid": _clean_text(row.get("pmid")),
                "pmcid": _clean_text(row.get("pmcid")).upper(),
                "arxiv_id": arxiv_id,
                "primary_class": "",
                "is_preprint": bool(arxiv_id and not _clean_text(row.get("venue") or row.get("journal"))),
                "url": url,
                "abstract": _strip_markup(row.get("abstract") or row.get("description") or row.get("snippet") or ""),
                "abstract_truncated": False,
                "tldr": "",
                "citations": citations,
                "source": "sci_legacy",
                "bib": (row.get("bib") or "").strip(),
            })
        return items


def _rolling_cutoff_date(recent_years: int) -> dt.date:
    return dt.date.today() - dt.timedelta(days=365 * recent_years)


def _parse_iso_date_prefix(val: Any) -> dt.date | None:
    s = _clean_text(val)
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _derive_arxiv_year_month(arxiv_id: str) -> tuple[int, int] | None:
    s = _clean_text(arxiv_id).lower()
    s = re.sub(r"v\d+$", "", s)
    m = re.match(r"^(\d{2})(0[1-9]|1[0-2])\.\d{4,5}$", s)
    if not m:
        return None
    yr = 2000 + int(m.group(1))
    mo = int(m.group(2))
    cur_yr = dt.date.today().year
    if yr < 2007 or yr > cur_yr:
        return None
    return yr, mo


def _filter_recent_items(items: list[dict[str, Any]], recent_years: int | None) -> list[dict[str, Any]]:
    """Unified rolling recent-N-years filter across all backends and direct DOI branches."""
    if not recent_years or recent_years <= 0:
        return list(items)
    cutoff = _rolling_cutoff_date(recent_years)
    cutoff_ym = (cutoff.year, cutoff.month)
    cur_yr = dt.date.today().year
    kept: list[dict[str, Any]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        full_d = _parse_iso_date_prefix(it.get("publication_date")) or _parse_iso_date_prefix(it.get("published_date"))
        if full_d is not None:
            if full_d >= cutoff and full_d.year <= cur_yr + 1:
                it.setdefault("date_precision", "day")
                kept.append(it)
            continue
        yr_str = _extract_year(it.get("year"))
        if yr_str:
            yr_num = int(yr_str)
            if yr_num >= cutoff.year and yr_num <= cur_yr + 1:
                it.setdefault("date_precision", "year_only")
                kept.append(it)
            continue
        ym = _derive_arxiv_year_month(it.get("arxiv_id") or "")
        if ym is not None:
            yr_num, mo_num = ym
            if (yr_num, mo_num) >= cutoff_ym:
                it["year"] = str(yr_num)
                it["date_precision"] = "arxiv_id_month"
                kept.append(it)
    return kept


def search_pubmed(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    term = query
    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        term = f'({query}) AND ("{start_d.strftime("%Y/%m/%d")}"[dp]:"{end_d.strftime("%Y/%m/%d")}"[dp])'

    sort_map = {"relevance": "relevance", "date": "pub_date", "citations": "relevance"}
    es_params: dict[str, Any] = {
        "db": "pubmed",
        "term": term,
        "retmax": max(1, min(50, limit)),
        "sort": sort_map.get(sort, "relevance"),
        "retmode": "json",
        "tool": "bear-research-skills",
    }
    api_key = os.environ.get("NCBI_API_KEY", "").strip()
    if api_key:
        es_params["api_key"] = api_key
    mailto, _ = _get_mailto()
    if mailto:
        es_params["email"] = mailto

    min_interval = 0.12 if api_key else 0.36
    raw_es = _http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi", es_params, min_interval=min_interval, deadline=deadline)
    es_json = json.loads(raw_es.decode("utf-8"))
    id_list = (es_json.get("esearchresult") or {}).get("idlist") or []
    if not id_list:
        return []

    ef_params: dict[str, Any] = {
        "db": "pubmed",
        "id": ",".join(id_list),
        "retmode": "xml",
        "tool": "bear-research-skills",
    }
    if api_key:
        ef_params["api_key"] = api_key
    if mailto:
        ef_params["email"] = mailto

    raw_xml = _http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi", ef_params, min_interval=min_interval, deadline=deadline)
    root = ET.fromstring(raw_xml)
    items: list[dict[str, Any]] = []
    for art in root.findall(".//PubmedArticle"):
        pmid = _clean_text(art.findtext(".//MedlineCitation/PMID"))
        title_el = art.find(".//Article/ArticleTitle")
        title = _clean_text("".join(title_el.itertext())) if title_el is not None else ""
        if not title:
            continue

        abs_parts = []
        for ab in art.findall(".//Article/Abstract/AbstractText"):
            txt = _clean_text("".join(ab.itertext()))
            if not txt:
                continue
            label = _clean_text(ab.get("Label"))
            abs_parts.append(f"{label}: {txt}" if label else txt)
        abstract = " ".join(abs_parts)

        author_names = []
        for au in art.findall(".//Article/AuthorList/Author"):
            coll = _clean_text(au.findtext("CollectiveName"))
            if coll:
                author_names.append(f"{{{coll}}}")
                continue
            fore = _clean_text(au.findtext("ForeName"))
            last = _clean_text(au.findtext("LastName"))
            if last and fore:
                author_names.append(f"{last}, {fore}")
            elif last or fore:
                author_names.append(last or fore)

        year = (
            _extract_year(art.findtext(".//Article/Journal/JournalIssue/PubDate/Year"))
            or _extract_year(art.findtext(".//Article/Journal/JournalIssue/PubDate/MedlineDate"))
            or _extract_year(art.findtext(".//Article/ArticleDate/Year"))
        )
        pub_date = ""
        _pm_map = {
            "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
            "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12",
        }
        ad_y = _clean_text(art.findtext(".//Article/ArticleDate/Year"))
        ad_m = _clean_text(art.findtext(".//Article/ArticleDate/Month"))
        ad_d = _clean_text(art.findtext(".//Article/ArticleDate/Day"))
        if ad_y and ad_y.isdigit():
            mm = ad_m.zfill(2) if ad_m.isdigit() else _pm_map.get(ad_m[:3].lower(), "")
            dd = ad_d.zfill(2) if ad_d.isdigit() else ""
            pub_date = f"{ad_y}-{mm}-{dd}" if (mm and dd) else (f"{ad_y}-{mm}" if mm else ad_y)
        if not pub_date:
            pd_y = _clean_text(art.findtext(".//Article/Journal/JournalIssue/PubDate/Year"))
            pd_m = _clean_text(art.findtext(".//Article/Journal/JournalIssue/PubDate/Month"))
            pd_d = _clean_text(art.findtext(".//Article/Journal/JournalIssue/PubDate/Day"))
            if pd_y and pd_y.isdigit():
                mm = pd_m.zfill(2) if pd_m.isdigit() else _pm_map.get(pd_m[:3].lower(), "")
                dd = pd_d.zfill(2) if pd_d.isdigit() else ""
                pub_date = f"{pd_y}-{mm}-{dd}" if (mm and dd) else (f"{pd_y}-{mm}" if mm else pd_y)
        venue = _clean_text(art.findtext(".//Article/Journal/Title") or art.findtext(".//Article/Journal/ISOAbbreviation"))

        doi = ""
        pmcid = ""
        for aid in art.findall(".//PubmedData/ArticleIdList/ArticleId"):
            id_type = (aid.get("IdType") or "").lower()
            val = _clean_text(aid.text)
            if id_type == "doi" and not doi:
                doi = _normalize_doi(val)
            elif id_type == "pmc" and not pmcid:
                pmcid = val.upper()

        url = f"https://doi.org/{doi}" if doi else (f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "")
        items.append({
            "title": title,
            "authors": " and ".join(author_names),
            "year": year,
            "publication_date": pub_date[:10],
            "venue": venue,
            "doi": doi,
            "pmid": pmid,
            "pmcid": pmcid,
            "arxiv_id": "",
            "primary_class": "",
            "is_preprint": False,
            "url": url,
            "abstract": abstract,
            "abstract_truncated": False,
            "tldr": "",
            "citations": None,
            "source": "pubmed",
            "bib": "",
        })
    return items


def _normalize_europepmc_rows(
    rows: list[Any],
    force_source: str = "",
    force_venue: str = "",
    force_preprint: bool | None = None,
) -> list[dict[str, Any]]:
    cur_year = dt.date.today().year
    items: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = _strip_markup(row.get("title") or "").rstrip(".")
        if not title:
            continue
        doi = _normalize_doi(row.get("doi"))
        pmid = _clean_text(row.get("pmid"))
        pmcid = _clean_text(row.get("pmcid")).upper()
        src_code = _clean_text(row.get("source")).upper()

        author_list = ((row.get("authorList") or {}).get("author") or [])
        structured_authors: list[str] = []
        for au in author_list:
            if not isinstance(au, dict):
                continue
            coll = _clean_text(au.get("collectiveName"))
            if coll:
                structured_authors.append(f"{{{coll}}}")
                continue
            last = _clean_text(au.get("lastName"))
            first = _clean_text(au.get("firstName") or au.get("initials"))
            if last and first:
                structured_authors.append(f"{last}, {first}")
            elif last or _clean_text(au.get("fullName")):
                structured_authors.append(last or _clean_text(au.get("fullName")))

        if structured_authors:
            authors = " and ".join(structured_authors)
        else:
            authors_raw = _clean_text(row.get("authorString"))
            fixed: list[str] = []
            for a in authors_raw.split(","):
                tok = a.strip()
                if not tok:
                    continue
                parts = tok.split()
                if len(parts) >= 2 and len(parts[-1]) <= 3 and parts[-1].isalpha():
                    fixed.append(f"{' '.join(parts[:-1])}, {parts[-1]}")
                else:
                    fixed.append(tok)
            authors = " and ".join(fixed)

        journal_info = row.get("journalInfo") or {}
        journal_obj = journal_info.get("journal") or {}
        publisher = _clean_text((row.get("bookOrReportDetails") or {}).get("publisher"))
        venue = force_venue or _clean_text(journal_obj.get("title") or row.get("journalTitle") or row.get("bookTitle") or publisher)
        abstract = _strip_markup(row.get("abstractText") or "")
        ext_id = _clean_text(row.get("id"))
        url = f"https://doi.org/{doi}" if doi else (
            f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else (
                f"https://europepmc.org/articles/{pmcid}" if pmcid else (
                    f"https://europepmc.org/article/{src_code}/{ext_id}" if (src_code and ext_id) else ""
                )
            )
        )
        pub_yr = _extract_year(row.get("pubYear"))
        first_yr = _extract_year(row.get("firstPublicationDate"))
        year = first_yr if (not pub_yr or (int(pub_yr) > cur_year and first_yr)) else pub_yr
        raw_cites = row.get("citedByCount")
        items.append({
            "title": title,
            "authors": authors,
            "year": year,
            "publication_date": _clean_text(row.get("firstPublicationDate"))[:10],
            "venue": venue,
            "doi": doi,
            "pmid": pmid,
            "pmcid": pmcid,
            "arxiv_id": "",
            "primary_class": _clean_text(row.get("pubType")),
            "is_preprint": force_preprint if force_preprint is not None else (src_code == "PPR"),
            "url": url,
            "abstract": abstract,
            "abstract_truncated": False,
            "tldr": "",
            "citations": int(raw_cites) if raw_cites is not None else None,
            "source": force_source or "europepmc",
            "bib": "",
        })
    return items


def search_europepmc(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    q = query
    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        q = f"({query}) AND FIRST_PDATE:[{start_d.isoformat()} TO {end_d.isoformat()}]"

    sort_map = {"citations": "CITED desc", "date": "FIRST_PDATE_D desc"}
    params: dict[str, Any] = {
        "query": q,
        "format": "json",
        "pageSize": max(1, min(50, limit)),
        "resultType": "core",
    }
    if sort in sort_map:
        params["sort"] = sort_map[sort]

    raw = _http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params, min_interval=0.15, deadline=deadline)
    data = json.loads(raw.decode("utf-8"))
    rows = (data.get("resultList") or {}).get("result") or []
    return _normalize_europepmc_rows(rows)


def _reconstruct_openalex_abstract(inv_idx: Any) -> tuple[str, bool]:
    if not isinstance(inv_idx, dict) or not inv_idx:
        return "", False
    words: dict[int, str] = {}
    truncated = False
    for word, positions in inv_idx.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and pos >= 0:
                if pos >= 15000:
                    truncated = True
                else:
                    words[pos] = word
    if not words:
        return "", truncated
    return _clean_text(" ".join(words[i] for i in sorted(words))), truncated


def search_openalex(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    extra_filter: str = "",
    force_source: str = "",
    force_venue: str = "",
    force_preprint: bool | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    filter_parts = ["is_retracted:false", "type:!paratext"]
    if extra_filter:
        filter_parts.append(extra_filter)
    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        filter_parts.append(f"from_publication_date:{start_d.isoformat()}")
        filter_parts.append(f"to_publication_date:{end_d.isoformat()}")

    params: dict[str, Any] = {
        "search": query,
        "filter": ",".join(filter_parts),
        "per-page": max(1, min(50, limit)),
        "select": "id,doi,ids,title,publication_year,publication_date,authorships,primary_location,locations,biblio,abstract_inverted_index,cited_by_count,type",
    }
    if sort == "citations":
        params["sort"] = "cited_by_count:desc"
    elif sort == "date":
        params["sort"] = "publication_date:desc"

    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if api_key:
        params["api_key"] = api_key
    else:
        mailto, _ = _get_mailto()
        if mailto:
            params["mailto"] = mailto

    min_interval = 0.05 if api_key else 0.15
    raw = _http_get("https://api.openalex.org/works", params, min_interval=min_interval, deadline=deadline)
    data = json.loads(raw.decode("utf-8"))
    rows = data.get("results") or []
    items: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = _strip_markup(row.get("title") or "")
        if not title:
            continue
        doi = _normalize_doi(row.get("doi") or (row.get("ids") or {}).get("doi"))
        pmid_raw = _clean_text((row.get("ids") or {}).get("pmid"))
        pmid_m = re.search(r"(\d+)$", pmid_raw)
        pmid = pmid_m.group(1) if pmid_m else ""
        pmcid_raw = _clean_text((row.get("ids") or {}).get("pmcid"))
        pmcid_m = re.search(r"(PMC\d+)", pmcid_raw, re.IGNORECASE)
        pmcid = pmcid_m.group(1).upper() if pmcid_m else ""

        authors_list = [
            _clean_text((a.get("author") or {}).get("display_name"))
            for a in (row.get("authorships") or [])
            if isinstance(a, dict)
        ]
        authors = " and ".join(a for a in authors_list if a)
        venue = force_venue or _clean_text((((row.get("primary_location") or {}).get("source")) or {}).get("display_name"))
        abstract, idx_trunc = _reconstruct_openalex_abstract(row.get("abstract_inverted_index"))
        oa_id = _clean_text(row.get("id"))
        url = f"https://doi.org/{doi}" if doi else oa_id
        raw_cites = row.get("cited_by_count")
        arxiv_id = ""
        has_submitted = False
        has_published = False
        for loc in (row.get("locations") or []):
            if not isinstance(loc, dict):
                continue
            ver = _clean_text(loc.get("version")).lower()
            if ver == "submittedversion":
                has_submitted = True
            elif ver == "publishedversion":
                has_published = True
            lurl = _clean_text(loc.get("landing_page_url") or "")
            am = re.search(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5}|[a-z-]+/\d{7})(?:v\d+)?", lurl, re.IGNORECASE)
            if am and not arxiv_id:
                arxiv_id = am.group(1)
        if not arxiv_id and doi and doi.startswith("10.48550/arxiv."):
            arxiv_id = doi[len("10.48550/arxiv."):]
        oa_short_id = oa_id.rsplit("/", 1)[-1] if oa_id else ""
        items.append({
            "title": title,
            "authors": authors,
            "year": _extract_year(row.get("publication_year")),
            "publication_date": _clean_text(row.get("publication_date"))[:10],
            "venue": venue,
            "doi": doi,
            "pmid": pmid,
            "pmcid": pmcid,
            "openalex_id": oa_short_id if oa_short_id.startswith("W") else "",
            "arxiv_id": arxiv_id,
            "primary_class": "",
            "is_preprint": force_preprint if force_preprint is not None else (_clean_text(row.get("type")).lower() == "preprint"),
            "has_preprint_pair": bool((has_submitted or arxiv_id) and has_published),
            "url": url,
            "abstract": abstract,
            "abstract_truncated": idx_trunc,
            "tldr": "",
            "citations": int(raw_cites) if raw_cites is not None else None,
            "source": force_source or "openalex",
            "bib": "",
        })
    return items


def search_crossref(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    include_no_abstract: bool = False,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    filter_parts = ["type:journal-article", "type:proceedings-article"]
    if not include_no_abstract:
        filter_parts.append("has-abstract:true")
    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        filter_parts.append(f"from-pub-date:{start_d.isoformat()}")
        filter_parts.append(f"until-pub-date:{end_d.isoformat()}")

    params: dict[str, Any] = {
        "query.bibliographic": query,
        "filter": ",".join(filter_parts),
        "rows": max(1, min(50, limit)),
        "select": "DOI,title,author,published,published-print,published-online,container-title,abstract,is-referenced-by-count,URL,score",
    }
    if sort == "citations":
        params["sort"] = "is-referenced-by-count"
        params["order"] = "desc"
    elif sort == "date":
        params["sort"] = "published"
        params["order"] = "desc"

    mailto, _ = _get_mailto()
    if mailto:
        params["mailto"] = mailto

    min_interval = 0.05 if mailto else 0.25
    raw = _http_get("https://api.crossref.org/works", params, include_mailto_ua=True, min_interval=min_interval, deadline=deadline)
    data = json.loads(raw.decode("utf-8"))
    rows = (data.get("message") or {}).get("items") or []

    # Guard against low-relevance fuzzy noise when query has ASCII terms
    ascii_terms = [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", query) if t.lower() not in STOPWORDS_EN]

    items: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        titles = row.get("title") or []
        raw_title = titles[0] if isinstance(titles, list) and titles else titles
        title = _strip_markup(raw_title or "")
        if not title:
            continue
        abstract = _strip_markup(row.get("abstract") or "")
        if ascii_terms:
            haystack = f"{title} {abstract}".lower()
            matched_n = sum(1 for term in ascii_terms if term in haystack)
            if matched_n < (2 if len(ascii_terms) >= 3 else 1):
                continue

        doi = _normalize_doi(row.get("DOI"))
        author_names = []
        for au in row.get("author") or []:
            if not isinstance(au, dict):
                continue
            given = _clean_text(au.get("given"))
            family = _clean_text(au.get("family"))
            name = _clean_text(au.get("name"))
            if family and given:
                author_names.append(f"{family}, {given}")
            elif family or given:
                author_names.append(family or given)
            elif name:
                author_names.append(f"{{{name}}}")
        authors = " and ".join(author_names)

        year = ""
        pub_date = ""
        for date_key in ("published", "published-online", "published-print"):
            parts = ((row.get(date_key) or {}).get("date-parts") or [])
            if parts and isinstance(parts[0], list) and parts[0]:
                nums = [str(x).zfill(2) for x in parts[0][:3]]
                year = _extract_year(nums[0])
                pub_date = "-".join(nums)
                if year:
                    break

        containers = row.get("container-title") or []
        venue = _strip_markup(containers[0] if isinstance(containers, list) and containers else (containers or ""))
        url = f"https://doi.org/{doi}" if doi else _clean_text(row.get("URL"))
        raw_cites = row.get("is-referenced-by-count")
        items.append({
            "title": title,
            "authors": authors,
            "year": year,
            "publication_date": pub_date[:10],
            "venue": venue,
            "doi": doi,
            "pmid": "",
            "pmcid": "",
            "arxiv_id": "",
            "primary_class": "",
            "is_preprint": False,
            "url": url,
            "abstract": abstract,
            "abstract_truncated": False,
            "tldr": "",
            "citations": int(raw_cites) if raw_cites is not None else None,
            "source": "crossref",
            "bib": "",
        })
    return items


def search_s2(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "query": query,
        "limit": max(1, min(50, limit)),
        "fields": "title,year,publicationDate,authors,venue,externalIds,abstract,url,citationCount,tldr",
    }
    if recent_years and recent_years > 0:
        cur_year = dt.date.today().year
        start_year = _rolling_cutoff_date(recent_years).year
        params["year"] = f"{start_year}-{cur_year}"

    s2_key, _ = _get_s2_key()
    headers = {"x-api-key": s2_key} if s2_key else None
    try:
        raw = _http_get(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params,
            headers=headers,
            min_interval=1.05,
            timeout=20 if s2_key else 6,
            max_retries=1 if s2_key else 0,
            deadline=deadline,
        )
    except HttpFetchError as exc:
        if exc.status_code == 429:
            msg = (
                "Semantic Scholar HTTP 429 (configured S2_API_KEY hit 1 req/s rate limit)"
                if s2_key
                else "Semantic Scholar HTTP 429 (keyless shared IP rate limit); configure S2_API_KEY in ~/.bear-research/.env for dedicated quota"
            )
            raise HttpFetchError(msg, status_code=429) from exc
        raise

    data = json.loads(raw.decode("utf-8"))
    rows = data.get("data") or []
    items: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = _strip_markup(row.get("title") or "")
        if not title:
            continue
        ext = row.get("externalIds") or {}
        doi = _normalize_doi(ext.get("DOI"))
        pmid = _clean_text(ext.get("PubMed"))
        pmcid = _clean_text(ext.get("PubMedCentral")).upper()
        arxiv_id = _clean_text(ext.get("ArXiv"))
        authors = " and ".join(
            _clean_text(au.get("name"))
            for au in (row.get("authors") or [])
            if isinstance(au, dict) and _clean_text(au.get("name"))
        )
        abstract = _strip_markup(row.get("abstract") or "")
        tldr = ""
        if isinstance(row.get("tldr"), dict):
            tldr = _clean_text(row["tldr"].get("text"))
        url = f"https://doi.org/{doi}" if doi else _clean_text(row.get("url"))
        raw_cites = row.get("citationCount")
        items.append({
            "title": title,
            "authors": authors,
            "year": _extract_year(row.get("year")),
            "publication_date": _clean_text(row.get("publicationDate"))[:10],
            "venue": _clean_text(row.get("venue")),
            "doi": doi,
            "pmid": pmid,
            "pmcid": pmcid,
            "arxiv_id": arxiv_id,
            "primary_class": "",
            "is_preprint": bool(arxiv_id and not _clean_text(row.get("venue"))),
            "url": url,
            "abstract": abstract,
            "abstract_truncated": False,
            "tldr": tldr,
            "citations": int(raw_cites) if raw_cites is not None else None,
            "source": "s2",
            "bib": "",
        })

    if sort == "citations":
        items.sort(key=lambda x: int(x.get("citations") or 0), reverse=True)
    elif sort == "date":
        items.sort(key=lambda x: int(x.get("year") or 0), reverse=True)
    return items


def _build_arxiv_query(query: str, recent_years: int | None = None, relax_or: bool = False) -> str:
    q = query.strip()
    has_explicit_field = bool(re.search(r"(?:^|\s)(?:ti|au|abs|cat|all|jr|co|rn):[A-Za-z0-9\"(]", q))
    if has_explicit_field:
        base_q = q
    else:
        # Extract quoted phrases and individual tokens while respecting AND/OR/ANDNOT
        parts = re.findall(r'"[^"]+"|\S+', q)
        clauses: list[str] = []
        pending_op = ""
        term_count = 0
        for tok in parts:
            if tok in ("AND", "OR", "ANDNOT"):
                pending_op = tok
                continue
            if tok.startswith('"') and tok.endswith('"'):
                clause = f"all:{tok}"
            else:
                cleaned = tok.strip(":,;()[]{}")
                if not cleaned or cleaned.lower() in STOPWORDS_EN:
                    continue
                if term_count >= 5:
                    continue
                clause = f"all:{cleaned}"
                term_count += 1
            if clauses:
                op = "OR" if relax_or else (pending_op or "AND")
                clauses.append(op)
            clauses.append(clause)
            pending_op = ""
        base_q = " ".join(clauses) if clauses else f"all:{q}"

    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        base_q = f"({base_q}) AND submittedDate:[{start_d.strftime('%Y%m%d')}0000 TO {end_d.strftime('%Y%m%d')}2359]"
    return base_q


def search_arxiv(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    # If CJK-only, arXiv will yield 0; still run cleanly without throwing
    search_q = _build_arxiv_query(query, recent_years=recent_years, relax_or=False)
    sort_by = "submittedDate" if sort == "date" else "relevance"

    def _fetch(sq: str) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "search_query": sq,
            "start": 0,
            "max_results": max(1, min(50, limit)),
            "sortBy": sort_by,
            "sortOrder": "descending",
        }
        raw_xml = _http_get("https://export.arxiv.org/api/query", params, min_interval=3.0, deadline=deadline)
        root = ET.fromstring(raw_xml)
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "arxiv": "http://arxiv.org/schemas/atom",
        }
        parsed: list[dict[str, Any]] = []
        for entry in root.findall("atom:entry", ns):
            entry_id = _clean_text(entry.findtext("atom:id", default="", namespaces=ns))
            title = _clean_text(entry.findtext("atom:title", default="", namespaces=ns))
            if not title or "/api/errors" in entry_id or title.lower() == "error":
                continue
            published_raw = _clean_text(entry.findtext("atom:published", default="", namespaces=ns))
            updated_raw = _clean_text(entry.findtext("atom:updated", default="", namespaces=ns))
            year = _extract_year(published_raw)
            arxiv_m = re.search(r"arxiv\.org/abs/(.+?)(v\d+)?$", entry_id)
            arxiv_id = arxiv_m.group(1) if arxiv_m else ""
            arxiv_version = (arxiv_m.group(2) or "") if arxiv_m else ""
            doi = _normalize_doi(entry.findtext("arxiv:doi", default="", namespaces=ns))
            authors = " and ".join(
                _clean_text(au.findtext("atom:name", default="", namespaces=ns))
                for au in entry.findall("atom:author", ns)
                if _clean_text(au.findtext("atom:name", default="", namespaces=ns))
            )
            journal_ref = _clean_text(entry.findtext("arxiv:journal_ref", default="", namespaces=ns))
            arxiv_comment = _clean_text(entry.findtext("arxiv:comment", default="", namespaces=ns))
            primary_cat_el = entry.find("arxiv:primary_category", ns)
            cat = primary_cat_el.get("term", "") if primary_cat_el is not None else ""
            abstract = _clean_text(entry.findtext("atom:summary", default="", namespaces=ns))
            url = f"https://doi.org/{doi}" if doi else entry_id
            parsed.append({
                "title": title,
                "authors": authors,
                "year": year,
                "published_date": published_raw[:10],
                "updated_date": updated_raw[:10],
                "venue": journal_ref,
                "doi": doi,
                "pmid": "",
                "pmcid": "",
                "arxiv_id": arxiv_id,
                "arxiv_version": arxiv_version,
                "arxiv_comment": arxiv_comment,
                "primary_class": cat,
                "is_preprint": not bool(journal_ref),
                "url": url,
                "abstract": abstract,
                "abstract_truncated": False,
                "tldr": "",
                "citations": None,
                "source": "arxiv",
                "bib": "",
            })
        return parsed

    items = _fetch(search_q)
    # Fallback pairwise-AND query only when strict multi-term AND returned 0 hits (avoids noisy single-word OR)
    if not items and not re.search(r"\b(?:OR|AND|ti:|au:|abs:|cat:|all:)\b", query) and not _has_cjk(query):
        tokens = [t for t in re.findall(r"[A-Za-z0-9-]+", query) if t.lower() not in STOPWORDS_EN]
        if len(tokens) >= 4:
            pair_q = f"(all:{tokens[0]} AND all:{tokens[1]}) OR (all:{tokens[2]} AND all:{tokens[3]})"
            if recent_years and recent_years > 0:
                start_d = _rolling_cutoff_date(recent_years)
                end_d = dt.date.today()
                pair_q = f"({pair_q}) AND submittedDate:[{start_d.strftime('%Y%m%d')}0000 TO {end_d.strftime('%Y%m%d')}2359]"
            items = _fetch(pair_q)
        elif len(tokens) >= 2:
            pair_q = f"all:{tokens[0]} AND all:{tokens[1]}"
            if recent_years and recent_years > 0:
                start_d = _rolling_cutoff_date(recent_years)
                end_d = dt.date.today()
                pair_q = f"({pair_q}) AND submittedDate:[{start_d.strftime('%Y%m%d')}0000 TO {end_d.strftime('%Y%m%d')}2359]"
            items = _fetch(pair_q)
    return items


def _search_cshl_preprint(
    query: str,
    server_name: str,
    source_tag: str,
    oa_source_id: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    """Fast 3-layer search for bioRxiv/medRxiv: direct CSHL DOI -> Europe PMC PPR -> OpenAlex source failover."""
    doi_m = re.search(r"\b(10\.(?:1101|64898)/[^\s\"'<>]+)", query.strip())
    if doi_m:
        doi = _normalize_doi(doi_m.group(1))
        try:
            raw_doi = _http_get(
                f"https://api.biorxiv.org/details/{source_tag}/{urllib.parse.quote(doi, safe='/')}/na/json",
                {},
                min_interval=0.3,
                timeout=10,
                max_retries=0,
                deadline=deadline,
            )
            coll = json.loads(raw_doi.decode("utf-8")).get("collection") or []
            if coll:
                row = coll[-1]
                pub_doi = _normalize_doi(row.get("published"))
                authors = " and ".join(
                    _clean_text(a) for a in str(row.get("authors") or "").split(";") if _clean_text(a)
                )
                direct_items = [{
                    "title": _strip_markup(row.get("title") or ""),
                    "authors": authors,
                    "year": _extract_year(row.get("date")),
                    "published_date": _clean_text(row.get("date"))[:10],
                    "venue": server_name,
                    "doi": doi,
                    "pmid": "",
                    "pmcid": "",
                    "arxiv_id": "",
                    "primary_class": _clean_text(row.get("category")),
                    "is_preprint": True,
                    "url": f"https://doi.org/{doi}",
                    "abstract": _strip_markup(row.get("abstract") or ""),
                    "abstract_truncated": False,
                    "tldr": f"Published version DOI: {pub_doi}" if (pub_doi and pub_doi != "na") else "",
                    "citations": None,
                    "source": source_tag,
                    "bib": "",
                }]
                return _filter_recent_items(direct_items, recent_years)
        except BudgetExceededError:
            raise
        except Exception:  # noqa: BLE001
            pass

    ppr_q = f'(SRC:PPR) AND (PUBLISHER:"{server_name}") AND ({query})'
    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        ppr_q = f"{ppr_q} AND FIRST_PDATE:[{start_d.isoformat()} TO {end_d.isoformat()}]"

    sort_map = {"citations": "CITED desc", "date": "FIRST_PDATE_D desc"}
    params: dict[str, Any] = {
        "query": ppr_q,
        "format": "json",
        "pageSize": max(1, min(50, limit)),
        "resultType": "core",
    }
    if sort in sort_map:
        params["sort"] = sort_map[sort]

    try:
        raw = _http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params, min_interval=0.15, deadline=deadline)
        data = json.loads(raw.decode("utf-8"))
        rows = (data.get("resultList") or {}).get("result") or []
        items = _normalize_europepmc_rows(rows, force_source=source_tag, force_venue=server_name, force_preprint=True)
        if items:
            return _filter_recent_items(items, recent_years)
    except HttpFetchError:
        pass

    oa_items = search_openalex(
        query,
        limit=limit,
        sort=sort,
        recent_years=recent_years,
        extra_filter=f"primary_location.source.id:{oa_source_id}",
        force_source=source_tag,
        force_venue=server_name,
        force_preprint=True,
        deadline=deadline,
    )
    return _filter_recent_items(oa_items, recent_years)


def _search_cshl_combined(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch bioRxiv + medRxiv together via one Europe PMC PPR request, partitioning locally."""
    ppr_q = f'(SRC:PPR) AND (PUBLISHER:"bioRxiv" OR PUBLISHER:"medRxiv") AND ({query})'
    if recent_years and recent_years > 0:
        start_d = _rolling_cutoff_date(recent_years)
        end_d = dt.date.today()
        ppr_q = f"{ppr_q} AND FIRST_PDATE:[{start_d.isoformat()} TO {end_d.isoformat()}]"

    sort_map = {"citations": "CITED desc", "date": "FIRST_PDATE_D desc"}
    params: dict[str, Any] = {
        "query": ppr_q,
        "format": "json",
        "pageSize": min(50, max(10, limit * 2)),
        "resultType": "core",
    }
    if sort in sort_map:
        params["sort"] = sort_map[sort]

    bio_items: list[dict[str, Any]] = []
    med_items: list[dict[str, Any]] = []
    try:
        raw = _http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params, min_interval=0.15, deadline=deadline)
        data = json.loads(raw.decode("utf-8"))
        rows = (data.get("resultList") or {}).get("result") or []
        for row in rows:
            if not isinstance(row, dict):
                continue
            pub = _clean_text((row.get("bookOrReportDetails") or {}).get("publisher")).lower()
            if "medrxiv" in pub:
                med_items.extend(_normalize_europepmc_rows([row], force_source="medrxiv", force_venue="medRxiv", force_preprint=True))
            elif "biorxiv" in pub:
                bio_items.extend(_normalize_europepmc_rows([row], force_source="biorxiv", force_venue="bioRxiv", force_preprint=True))
    except HttpFetchError:
        pass

    if not bio_items:
        try:
            bio_items = search_biorxiv(query, limit=limit, sort=sort, recent_years=recent_years, deadline=deadline)
        except BudgetExceededError:
            raise
        except Exception:  # noqa: BLE001
            bio_items = []
    if not med_items:
        try:
            med_items = search_medrxiv(query, limit=limit, sort=sort, recent_years=recent_years, deadline=deadline)
        except BudgetExceededError:
            raise
        except Exception:  # noqa: BLE001
            med_items = []
    return _filter_recent_items(bio_items[:limit], recent_years), _filter_recent_items(med_items[:limit], recent_years)


def search_biorxiv(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    return _search_cshl_preprint(
        query=query,
        server_name="bioRxiv",
        source_tag="biorxiv",
        oa_source_id="S4306402567",
        limit=limit,
        sort=sort,
        recent_years=recent_years,
        deadline=deadline,
    )


def search_medrxiv(
    query: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
    deadline: float | None = None,
) -> list[dict[str, Any]]:
    return _search_cshl_preprint(
        query=query,
        server_name="medRxiv",
        source_tag="medrxiv",
        oa_source_id="S3005729997",
        limit=limit,
        sort=sort,
        recent_years=recent_years,
        deadline=deadline,
    )


def _has_strong_id_conflict(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Prevent merging distinct papers with colliding titles but allow preprint-DOI + formal-DOI pairing."""
    for field, norm_fn in (("pmid", _clean_text), ("arxiv_id", lambda x: _clean_text(x).lower())):
        va = norm_fn(a.get(field))
        vb = norm_fn(b.get(field))
        if va and vb and va != vb:
            return True
    da = _normalize_doi(a.get("doi"))
    db = _normalize_doi(b.get("doi"))
    if da and db and da != db:
        if _is_preprint_doi(da) != _is_preprint_doi(db):
            sa = _first_author_surname(a)
            sb = _first_author_surname(b)
            if not sa or not sb or sa == sb:
                return False
        return True
    return False


def _deduplicate_items(
    items: list[dict[str, Any]],
    limit: int,
    abstract_chars: int = 2000,
    sort: str = "relevance",
    query: str = "",
) -> list[dict[str, Any]]:
    seen_doi: dict[str, int] = {}
    seen_pmid: dict[str, int] = {}
    seen_arxiv: dict[str, int] = {}
    seen_title: dict[str, int] = {}
    merged: list[dict[str, Any]] = []

    for item in items:
        item_ranks = dict(item.get("_source_ranks") or {})
        doi = _normalize_doi(item.get("doi"))
        pmid = _clean_text(item.get("pmid"))
        arxiv_id = _clean_text(item.get("arxiv_id")).lower()
        norm_title = _normalize_title(item.get("title"))

        match_idx: int | None = None
        if doi and doi in seen_doi:
            match_idx = seen_doi[doi]
        elif pmid and pmid in seen_pmid:
            match_idx = seen_pmid[pmid]
        elif arxiv_id and arxiv_id in seen_arxiv:
            match_idx = seen_arxiv[arxiv_id]
        elif norm_title and norm_title in seen_title:
            cand = merged[seen_title[norm_title]]
            if not _has_strong_id_conflict(cand, item):
                match_idx = seen_title[norm_title]

        if match_idx is not None:
            existing = merged[match_idx]
            ex_ranks = existing.setdefault("_source_ranks", {})
            for s_k, s_r in item_ranks.items():
                if s_k not in ex_ranks or s_r < ex_ranks[s_k]:
                    ex_ranks[s_k] = s_r
            ex_formal = _is_formal_record(existing)
            it_formal = _is_formal_record(item)
            it_is_preprint_doi = _is_preprint_doi(item.get("doi", ""))

            for field in (
                "abstract", "tldr", "pmid", "pmcid", "openalex_id", "arxiv_id",
                "arxiv_version", "arxiv_comment", "published_date", "updated_date",
                "publication_date", "primary_class", "venue", "authors", "year", "url", "bib",
            ):
                if not existing.get(field) and item.get(field):
                    existing[field] = item[field]
            if not existing.get("doi") and item.get("doi") and not (ex_formal and it_is_preprint_doi):
                existing["doi"] = _normalize_doi(item["doi"])

            if not ex_formal and it_formal:
                if _is_preprint_doi(existing.get("doi", "")):
                    existing["preprint_doi"] = _normalize_doi(existing["doi"])
                existing["has_preprint_pair"] = True
                existing["is_preprint"] = False
                existing["venue"] = item["venue"]
                if item.get("year"):
                    existing["year"] = item["year"]
                if item.get("publication_date"):
                    existing["publication_date"] = item["publication_date"]
                if item.get("doi") and not it_is_preprint_doi:
                    existing["doi"] = _normalize_doi(item["doi"])
                elif _is_preprint_doi(existing.get("doi", "")):
                    existing["doi"] = ""
                if item.get("url") and not _is_preprint_url(item["url"]):
                    existing["url"] = item["url"]
                elif existing.get("doi") and not _is_preprint_doi(existing["doi"]):
                    existing["url"] = f"https://doi.org/{existing['doi']}"
                it_bib = _clean_text(item.get("bib"))
                existing["bib"] = item["bib"] if (it_bib.startswith("@") and not it_bib.lower().startswith("@misc")) else ""
            elif ex_formal and not it_formal:
                existing["has_preprint_pair"] = True
                existing["is_preprint"] = False
                if it_is_preprint_doi and not existing.get("preprint_doi"):
                    existing["preprint_doi"] = _normalize_doi(item["doi"])
                if item.get("arxiv_id") and existing.get("bib") and "eprint" not in existing["bib"].lower():
                    existing["bib"] = ""
            else:
                if item.get("has_preprint_pair"):
                    existing["has_preprint_pair"] = True
                if "is_preprint" in item:
                    existing["is_preprint"] = bool(existing.get("is_preprint") and item.get("is_preprint"))

            if item.get("abstract") and len(item["abstract"]) > len(existing.get("abstract") or ""):
                existing["abstract"] = item["abstract"]
                existing["abstract_truncated"] = bool(item.get("abstract_truncated"))
            c_new = item.get("citations")
            c_old = existing.get("citations")
            if c_new is not None and (c_old is None or int(c_new) > int(c_old)):
                existing["citations"] = int(c_new)
            if item.get("source") and item["source"] not in existing["source"].split("+"):
                existing["source"] = f"{existing['source']}+{item['source']}"

            # Backfill strong-ID indexes on merge
            ex_doi = _normalize_doi(existing.get("doi"))
            if ex_doi and ex_doi not in seen_doi:
                seen_doi[ex_doi] = match_idx
            if doi and doi not in seen_doi:
                seen_doi[doi] = match_idx
            if pmid and pmid not in seen_pmid:
                seen_pmid[pmid] = match_idx
            if arxiv_id and arxiv_id not in seen_arxiv:
                seen_arxiv[arxiv_id] = match_idx
            continue

        idx = len(merged)
        item_copy = dict(item)
        item_copy["_source_ranks"] = item_ranks
        merged.append(item_copy)
        if doi:
            seen_doi[doi] = idx
        if pmid:
            seen_pmid[pmid] = idx
        if arxiv_id:
            seen_arxiv[arxiv_id] = idx
        if norm_title and norm_title not in seen_title:
            seen_title[norm_title] = idx

    if sort == "citations":
        merged.sort(key=lambda x: (x.get("citations") is not None, int(x.get("citations") or 0)), reverse=True)
    elif sort == "date":
        merged.sort(key=lambda x: (int(x.get("year") or 0), _clean_text(x.get("publication_date"))), reverse=True)
    elif sort == "relevance" and any(x.get("_source_ranks") for x in merged):
        q_terms = [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", query or "") if t.lower() not in STOPWORDS_EN]
        unique_q_terms = list(dict.fromkeys(q_terms))
        family_map = {
            "pubmed": "epmc_pubmed",
            "europepmc": "epmc_pubmed",
            "biorxiv": "cshl_ppr",
            "medrxiv": "cshl_ppr",
            "openalex": "openalex",
            "crossref": "crossref",
            "arxiv": "arxiv",
            "s2": "s2",
            "bohr": "bohr",
        }

        def _rrf_score(x: dict[str, Any]) -> float:
            fam_ranks: dict[str, int] = {}
            for src_name, rnk in (x.get("_source_ranks") or {}).items():
                fam = family_map.get(src_name, src_name)
                if fam not in fam_ranks or rnk < fam_ranks[fam]:
                    fam_ranks[fam] = rnk
            rrf = sum(1.0 / (60.0 + float(r)) for r in fam_ranks.values())
            if unique_q_terms:
                hay = f"{x.get('title', '')} {x.get('abstract', '')}".lower()
                cov = sum(1 for t in unique_q_terms if t in hay) / float(len(unique_q_terms))
                rrf += 0.004 * cov
            if not x.get("is_preprint"):
                rrf += 0.0005
            return rrf

        merged.sort(key=_rrf_score, reverse=True)

    for it in merged:
        it.pop("_source_ranks", None)

    final_items = merged[:limit]
    used_keys: set[str] = set()
    for i, item in enumerate(final_items, start=1):
        abs_text, was_trunc = _truncate_text(item.get("abstract") or "", abstract_chars)
        item["abstract"] = abs_text
        item["abstract_truncated"] = bool(item.get("abstract_truncated")) or was_trunc

        if not item.get("bib"):
            base_key = _make_bib_key(item.get("authors", ""), item.get("year", ""), item.get("title", ""), item.get("doi", ""), i)
            key = base_key
            suffix_num = 0
            while key in used_keys:
                suffix_num += 1
                if suffix_num <= 26:
                    key = f"{base_key}{chr(ord('a') + suffix_num - 1)}"
                else:
                    key = f"{base_key}_{suffix_num}"
            used_keys.add(key)
            item["bib"] = _synthesize_bib(item, key)
        else:
            m = re.match(r"@\w+\{([^,]+),", item["bib"].strip())
            if m:
                orig_key = m.group(1).strip()
                if orig_key in used_keys:
                    new_key = f"{orig_key}_{i}"
                    item["bib"] = re.sub(r"^(@\w+\{)([^,]+)(,)", rf"\g<1>{new_key}\3", item["bib"].strip(), count=1)
                    used_keys.add(new_key)
                else:
                    used_keys.add(orig_key)

    return final_items


def run_open_sources(
    query: str,
    sources: list[str],
    limit: int,
    sort: str,
    recent_years: int | None,
    abstract_chars: int = 2000,
    include_no_abstract: bool = False,
    deadline: float | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    unknown = [s for s in sources if s not in ALL_OPEN_SOURCES]
    if unknown:
        raise ValueError(f"Unknown source(s): {', '.join(unknown)}. Valid choices: {', '.join(ALL_OPEN_SOURCES)}")

    per_source_limit = max(5, min(25, limit))
    runners = {
        "pubmed": lambda: search_pubmed(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
        "europepmc": lambda: search_europepmc(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
        "openalex": lambda: search_openalex(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
        "crossref": lambda: search_crossref(
            query,
            limit=per_source_limit,
            sort=sort,
            recent_years=recent_years,
            include_no_abstract=include_no_abstract,
            deadline=deadline,
        ),
        "arxiv": lambda: search_arxiv(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
        "biorxiv": lambda: search_biorxiv(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
        "medrxiv": lambda: search_medrxiv(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
        "s2": lambda: search_s2(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline),
    }
    raw_results: dict[str, list[dict[str, Any]]] = {}
    errors: dict[str, str] = {}
    source_statuses: dict[str, str] = {}

    combine_cshl = (
        "biorxiv" in sources
        and "medrxiv" in sources
        and not re.search(r"\b(10\.(?:1101|64898)/[^\s\"'<>]+)", query.strip())
    )
    tasks: dict[str, Any] = {}
    for src in sources:
        if combine_cshl and src in ("biorxiv", "medrxiv"):
            continue
        tasks[src] = runners[src]
    if combine_cshl:
        tasks["cshl_combined"] = lambda: _search_cshl_combined(query, limit=per_source_limit, sort=sort, recent_years=recent_years, deadline=deadline)

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(len(tasks), 8)))
    future_map = {pool.submit(fn): name for name, fn in tasks.items()}
    try:
        wait_timeout = max(0.01, deadline - time.monotonic()) if deadline is not None else None
        for fut in concurrent.futures.as_completed(future_map, timeout=wait_timeout):
            name = future_map[fut]
            try:
                res = fut.result()
                if name == "cshl_combined":
                    bio_lst, med_lst = res
                    raw_results["biorxiv"] = bio_lst
                    raw_results["medrxiv"] = med_lst
                    source_statuses["biorxiv"] = "ok"
                    source_statuses["medrxiv"] = "ok"
                else:
                    raw_results[name] = res
                    source_statuses[name] = "ok"
            except BudgetExceededError as exc:
                msg = _redact_secrets(str(exc))
                if name == "cshl_combined":
                    for s in ("biorxiv", "medrxiv"):
                        errors[s] = msg
                        source_statuses[s] = "budget_exceeded"
                        raw_results[s] = []
                else:
                    errors[name] = msg
                    source_statuses[name] = "budget_exceeded"
                    raw_results[name] = []
            except Exception as exc:  # noqa: BLE001
                msg = _redact_secrets(str(exc))
                if name == "cshl_combined":
                    for s in ("biorxiv", "medrxiv"):
                        errors[s] = msg
                        source_statuses[s] = "error"
                        raw_results[s] = []
                else:
                    errors[name] = msg
                    source_statuses[name] = "error"
                    raw_results[name] = []
    except concurrent.futures.TimeoutError:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    for fut, name in future_map.items():
        targets = ("biorxiv", "medrxiv") if name == "cshl_combined" else (name,)
        for src in targets:
            if src not in source_statuses:
                fut.cancel()
                errors[src] = "budget_exceeded"
                source_statuses[src] = "budget_exceeded"
                raw_results[src] = []

    ranked_candidates: list[dict[str, Any]] = []
    max_len = max((len(v) for v in raw_results.values()), default=0)
    for idx in range(max_len):
        for src in sources:
            lst = raw_results.get(src, [])
            if idx < len(lst):
                cand = dict(lst[idx])
                cand["_source_ranks"] = {src: idx}
                ranked_candidates.append(cand)

    filtered = _filter_recent_items(ranked_candidates, recent_years)
    deduped = _deduplicate_items(filtered, limit=limit, abstract_chars=abstract_chars, sort=sort, query=query)
    meta = {
        "per_source_counts": {src: len(raw_results.get(src, [])) for src in sources},
        "source_statuses": source_statuses,
        "source_errors": errors,
    }
    return deduped, meta


_QUERY_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_ALLOWED_BATCH_KEYS = frozenset({
    "id", "query_id", "query", "query_original", "phase", "label",
    "backend", "sources", "mode", "limit", "recent_years", "sort", "include_no_abstract",
})
_RESULT_TAIL_RE = re.compile(r"\b(?:results|findings|conclusions|conclusion|interpretation)\s*[:.]\s+", re.IGNORECASE)


def _smart_snippet(abstract: str, max_chars: int = 680) -> tuple[str, bool]:
    """Keep opening Background plus Results/Conclusions tail when truncating structured abstracts."""
    full = _clean_text(abstract)
    if not full:
        return "", False
    if len(full) <= max_chars:
        return full, False
    head_len = 210
    search_start = max(head_len, int(len(full) * 0.25))
    m = _RESULT_TAIL_RE.search(full, pos=search_start)
    if m:
        tail_budget = max_chars - head_len - 5
        tail = full[m.start():m.start() + tail_budget].rstrip()
        if len(tail) >= 120:
            return f"{full[:head_len].rstrip()} ... {tail}", True
    tail_len = max_chars - 245
    return f"{full[:240].rstrip()} ... {full[-tail_len:].lstrip()}", True


def _run_snowball(
    seeds: list[str],
    out_dir: Path,
    limit: int = 20,
    recent_years: int | None = None,
    abstract_chars: int = 2000,
    deadline: float | None = None,
    prefix: str = "snowball",
    query_id: str = "snowball",
) -> tuple[dict[str, Any], int]:
    """1-hop citation graph expansion (backward references + forward citations) via OpenAlex + PubMed elink."""
    resolved_seeds: list[dict[str, Any]] = []
    if out_dir.is_dir():
        lookup_map = _show_items(out_dir, seeds).get("found") or {}
    else:
        lookup_map = {}

    oa_seed_ids: list[str] = []
    dois_to_resolve: list[str] = []
    pmids: list[str] = []
    for raw_s in seeds[:5]:
        s = _clean_text(raw_s)
        if not s:
            continue
        item = lookup_map.get(s)
        if isinstance(item, dict):
            resolved_seeds.append(item)
            oaid = _clean_text(item.get("openalex_id"))
            if oaid and oaid.startswith("W"):
                oa_seed_ids.append(oaid)
            elif item.get("doi"):
                dois_to_resolve.append(_normalize_doi(item["doi"]))
            if item.get("pmid"):
                pmids.append(_clean_text(item["pmid"]))
        elif re.match(r"^W\d+$", s, re.IGNORECASE):
            oa_seed_ids.append(s.upper())
        elif s.lower().startswith("doi:") or re.match(r"^10\.\d{4,9}/", s):
            dois_to_resolve.append(_normalize_doi(s))
        elif s.isdigit():
            pmids.append(s)

    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    mailto, _ = _get_mailto()
    oa_auth: dict[str, Any] = {"api_key": api_key} if api_key else ({"mailto": mailto} if mailto else {})
    min_iv = 0.05 if api_key else 0.15

    def _oa_parse_work(row: dict[str, Any], relation: str) -> dict[str, Any] | None:
        title = _strip_markup(row.get("title") or "")
        if not title:
            return None
        doi = _normalize_doi(row.get("doi") or (row.get("ids") or {}).get("doi"))
        pmid_m = re.search(r"(\d+)$", _clean_text((row.get("ids") or {}).get("pmid")))
        pmcid_m = re.search(r"(PMC\d+)", _clean_text((row.get("ids") or {}).get("pmcid")), re.IGNORECASE)
        authors = " and ".join(
            _clean_text((a.get("author") or {}).get("display_name"))
            for a in (row.get("authorships") or [])
            if isinstance(a, dict) and _clean_text((a.get("author") or {}).get("display_name"))
        )
        venue = _clean_text((((row.get("primary_location") or {}).get("source")) or {}).get("display_name"))
        abstract, idx_trunc = _reconstruct_openalex_abstract(row.get("abstract_inverted_index"))
        oa_url = _clean_text(row.get("id"))
        oa_short = oa_url.rsplit("/", 1)[-1] if oa_url else ""
        raw_cites = row.get("cited_by_count")
        return {
            "title": title,
            "authors": authors,
            "year": _extract_year(row.get("publication_year")),
            "publication_date": _clean_text(row.get("publication_date"))[:10],
            "venue": venue,
            "doi": doi,
            "pmid": pmid_m.group(1) if pmid_m else "",
            "pmcid": pmcid_m.group(1).upper() if pmcid_m else "",
            "openalex_id": oa_short if oa_short.startswith("W") else "",
            "arxiv_id": "",
            "primary_class": "",
            "is_preprint": _clean_text(row.get("type")).lower() == "preprint",
            "url": f"https://doi.org/{doi}" if doi else oa_url,
            "abstract": abstract,
            "abstract_truncated": idx_trunc,
            "tldr": "",
            "citations": int(raw_cites) if raw_cites is not None else None,
            "source": "openalex_snowball",
            "snowball_relation": relation,
            "bib": "",
        }

    oa_select = "id,doi,ids,title,publication_year,publication_date,authorships,primary_location,abstract_inverted_index,cited_by_count,type,referenced_works"
    seed_works: list[dict[str, Any]] = []
    source_errors: dict[str, str] = {}

    if dois_to_resolve or oa_seed_ids:
        filters = []
        if oa_seed_ids:
            filters.append(f"openalex_id:{'|'.join(dict.fromkeys(oa_seed_ids))}")
        if dois_to_resolve:
            filters.append(f"doi:{'|'.join(f'https://doi.org/{d}' for d in dict.fromkeys(dois_to_resolve))}")
        for flt in filters:
            try:
                raw = _http_get(
                    "https://api.openalex.org/works",
                    {"filter": flt, "per-page": 10, "select": oa_select, **oa_auth},
                    min_interval=min_iv,
                    deadline=deadline,
                )
                seed_works.extend((json.loads(raw.decode("utf-8")).get("results") or []))
            except Exception as exc:  # noqa: BLE001
                source_errors["openalex_seeds"] = _redact_secrets(str(exc))

    seed_oa_set: set[str] = set()
    ref_counts: dict[str, int] = {}
    for sw in seed_works:
        if not isinstance(sw, dict):
            continue
        sid = _clean_text(sw.get("id")).rsplit("/", 1)[-1]
        if sid.startswith("W"):
            seed_oa_set.add(sid)
        for rw in (sw.get("referenced_works") or [])[:60]:
            rid = _clean_text(rw).rsplit("/", 1)[-1]
            if rid.startswith("W") and rid not in seed_oa_set:
                ref_counts[rid] = ref_counts.get(rid, 0) + 1

    candidates: list[dict[str, Any]] = []
    # Backward references (prioritize co-referenced across multiple seeds)
    top_refs = [k for k, _ in sorted(ref_counts.items(), key=lambda kv: kv[1], reverse=True)[:15] if k not in seed_oa_set]
    if top_refs:
        try:
            raw_bwd = _http_get(
                "https://api.openalex.org/works",
                {"filter": f"openalex_id:{'|'.join(top_refs)}", "per-page": min(25, len(top_refs)), "select": oa_select, **oa_auth},
                min_interval=min_iv,
                deadline=deadline,
            )
            for row in (json.loads(raw_bwd.decode("utf-8")).get("results") or []):
                rid = _clean_text(row.get("id")).rsplit("/", 1)[-1]
                rel = "co_referenced" if ref_counts.get(rid, 0) >= 2 else "backward_ref"
                parsed_w = _oa_parse_work(row, rel)
                if parsed_w:
                    candidates.append(parsed_w)
        except Exception as exc:  # noqa: BLE001
            source_errors["openalex_backward"] = _redact_secrets(str(exc))

    # Forward citations
    if seed_oa_set:
        try:
            flt_parts = [f"cites:{'|'.join(sorted(seed_oa_set))}", "is_retracted:false", "type:!paratext"]
            if recent_years and recent_years > 0:
                flt_parts.append(f"from_publication_date:{_rolling_cutoff_date(recent_years).isoformat()}")
            raw_fwd = _http_get(
                "https://api.openalex.org/works",
                {"filter": ",".join(flt_parts), "sort": "cited_by_count:desc", "per-page": min(25, limit), "select": oa_select, **oa_auth},
                min_interval=min_iv,
                deadline=deadline,
            )
            for row in (json.loads(raw_fwd.decode("utf-8")).get("results") or []):
                rid = _clean_text(row.get("id")).rsplit("/", 1)[-1]
                if rid not in seed_oa_set:
                    parsed_w = _oa_parse_work(row, "forward_cite")
                    if parsed_w:
                        candidates.append(parsed_w)
        except Exception as exc:  # noqa: BLE001
            source_errors["openalex_forward"] = _redact_secrets(str(exc))

    # PubMed elink fallback if OpenAlex yielded nothing and we have PMIDs
    if not candidates and pmids:
        ncbi_key = os.environ.get("NCBI_API_KEY", "").strip()
        try:
            el_params: dict[str, Any] = {
                "dbfrom": "pubmed", "db": "pubmed", "id": ",".join(dict.fromkeys(pmids)),
                "linkname": "pubmed_pubmed_citedin", "retmode": "json",
            }
            if ncbi_key:
                el_params["api_key"] = ncbi_key
            raw_el = _http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi", el_params, min_interval=0.12 if ncbi_key else 0.36, deadline=deadline)
            el_json = json.loads(raw_el.decode("utf-8"))
            link_ids: list[str] = []
            for ls in (el_json.get("linksets") or []):
                for ldb in (ls.get("linksetdbs") or []):
                    for lid in (ldb.get("links") or [])[:limit]:
                        sid = str(lid)
                        if sid.isdigit() and sid not in pmids and sid not in link_ids:
                            link_ids.append(sid)
            if link_ids:
                ef_params: dict[str, Any] = {"db": "pubmed", "id": ",".join(link_ids[:limit]), "retmode": "xml", "tool": "bear-research-skills"}
                if ncbi_key:
                    ef_params["api_key"] = ncbi_key
                raw_ef = _http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi", ef_params, min_interval=0.12 if ncbi_key else 0.36, deadline=deadline)
                root = ET.fromstring(raw_ef)
                for art in root.findall(".//PubmedArticle"):
                    pmid_v = _clean_text(art.findtext(".//MedlineCitation/PMID"))
                    t_el = art.find(".//Article/ArticleTitle")
                    t_v = _clean_text("".join(t_el.itertext())) if t_el is not None else ""
                    if not t_v:
                        continue
                    abs_v = " ".join(_clean_text("".join(ab.itertext())) for ab in art.findall(".//Article/Abstract/AbstractText"))
                    doi_v = ""
                    for aid_el in art.findall(".//PubmedData/ArticleIdList/ArticleId"):
                        if (aid_el.get("IdType") or "").lower() == "doi":
                            doi_v = _normalize_doi(aid_el.text)
                            break
                    yr_v = _extract_year(art.findtext(".//Article/Journal/JournalIssue/PubDate/Year"))
                    candidates.append({
                        "title": t_v, "authors": "", "year": yr_v, "publication_date": "",
                        "venue": _clean_text(art.findtext(".//Article/Journal/Title")),
                        "doi": doi_v, "pmid": pmid_v, "pmcid": "", "arxiv_id": "",
                        "primary_class": "", "is_preprint": False,
                        "url": f"https://doi.org/{doi_v}" if doi_v else f"https://pubmed.ncbi.nlm.nih.gov/{pmid_v}/",
                        "abstract": abs_v, "abstract_truncated": False, "tldr": "",
                        "citations": None, "source": "pubmed_elink", "snowball_relation": "forward_cite", "bib": "",
                    })
        except Exception as exc:  # noqa: BLE001
            source_errors["pubmed_elink"] = _redact_secrets(str(exc))

    filtered = _filter_recent_items(candidates, recent_years)
    # Prefer co_referenced > forward_cite > backward_ref, then citations
    rel_rank = {"co_referenced": 3, "forward_cite": 2, "backward_ref": 1}
    filtered.sort(key=lambda x: (rel_rank.get(str(x.get("snowball_relation")), 0), int(x.get("citations") or 0)), reverse=True)
    items = _deduplicate_items(filtered, limit=limit, abstract_chars=abstract_chars, sort="relevance")

    out_dir.mkdir(parents=True, exist_ok=True)
    attempt_id = _allocate_attempt_id(out_dir, query_id)
    for idx, it in enumerate(items, start=1):
        it["item_id"] = f"{attempt_id}:{idx}"

    retrieved_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    status = "partial" if (source_errors and items) else ("all_failed" if (source_errors and not items) else "ok")
    exit_code = 3 if status == "all_failed" else 0
    result_doc = {
        "record_type": "bear_search_result",
        "ok": status != "all_failed",
        "status": status,
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": query_id,
        "attempt_id": attempt_id,
        "query": f"snowball: {', '.join(seeds[:5])}",
        "backend_used": "snowball(openalex+pubmed)",
        "mode": "snowball",
        "phase": "snowball",
        "warnings": list(source_errors.values()),
        "count": len(items),
        "open_meta": {"source_errors": source_errors, "seed_count": len(seed_works) or len(pmids)},
        "items": items,
    }
    bib_entries = [it["bib"].strip() for it in items if it.get("bib")]
    bib_text = "\n\n".join(bib_entries) + ("\n" if bib_entries else "")
    jp, bp = _commit_query_outputs(out_dir, prefix, attempt_id, result_doc, bib_text)
    digest = []
    for it in items:
        snip, was_tr = _smart_snippet(it.get("abstract") or it.get("tldr") or "")
        entry = {
            "item_id": it["item_id"],
            "title": it["title"],
            "year": it["year"],
            "venue": it.get("venue", ""),
            "first_author": _first_author_surname(it),
            "doi": it["doi"],
            "source": it["source"],
            "snowball_relation": it.get("snowball_relation", ""),
            "is_preprint": bool(it.get("is_preprint")),
            "citations": it["citations"],
            "abstract_truncated": bool(it.get("abstract_truncated")) or was_tr,
            "snippet": snip,
        }
        if it.get("publication_date"):
            entry["publication_date"] = it["publication_date"]
        digest.append(entry)
    return {
        "ok": status != "all_failed",
        "status": status,
        "version": BEAR_VERSION,
        "query_id": query_id,
        "attempt_id": attempt_id,
        "backend_used": "snowball(openalex+pubmed)",
        "count": len(items),
        "out_dir": str(out_dir),
        "json_file": jp,
        "bib_file": bp,
        "warnings": list(source_errors.values()),
        "digest": digest,
    }, exit_code


def _allocate_attempt_id_unlocked(ledger: dict[str, Any], query_id: str) -> str:
    counts = ledger.setdefault("query_id_counts", {})
    prev = int(counts.get(query_id, 0))
    counts[query_id] = prev + 1
    return query_id if prev == 0 else f"{query_id}#{prev + 1}"


def _allocate_attempt_id(out_dir: Path, query_id: str) -> str:
    lock_path = out_dir / ".ledger.lock"
    ledger_path = out_dir / "run_ledger.json"
    with _file_lock(lock_path):
        ledger = _load_run_ledger_unlocked(ledger_path)
        aid = _allocate_attempt_id_unlocked(ledger, query_id)
        _atomic_write_json(ledger_path, ledger)
        return aid


def _load_run_ledger_unlocked(ledger_path: Path) -> dict[str, Any]:
    if ledger_path.is_file():
        try:
            doc = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
            if isinstance(doc, dict):
                doc.setdefault("record_type", "bear_run_ledger")
                doc.setdefault("run_id", uuid.uuid4().hex[:12])
                doc.setdefault("query_id_counts", {})
                doc.setdefault("batches", [])
                return doc
        except Exception:  # noqa: BLE001
            pass
    return {
        "record_type": "bear_run_ledger",
        "version": BEAR_VERSION,
        "run_id": uuid.uuid4().hex[:12],
        "query_id_counts": {},
        "batches": [],
    }


def _pid_is_alive(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0 or os.name == "nt":
        return False
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _reconcile_ledger_usage_unlocked(ledger: dict[str, Any], now_epoch: float) -> tuple[int, float]:
    total_queries = 0
    total_elapsed = 0.0
    my_pid = os.getpid()
    for b in ledger.get("batches") or []:
        if not isinstance(b, dict):
            continue
        if b.get("status") == "in_flight":
            started = float(b.get("started_epoch") or now_epoch)
            tb = float(b.get("time_budget") or 0.0)
            elapsed_so_far = max(0.0, now_epoch - started)
            est = min(tb, elapsed_so_far) if tb > 0 else elapsed_so_far
            owner_pid = b.get("owner_pid")
            if (
                isinstance(owner_pid, int)
                and owner_pid != my_pid
                and _pid_is_alive(owner_pid)
                and (tb <= 0 or elapsed_so_far <= tb + 30.0)
            ):
                total_queries += int(b.get("reserved_queries") or 0)
                total_elapsed += est
                continue
            b["status"] = "recovered_killed"
            b["elapsed_s"] = round(est, 3)
            b["queries_charged"] = int(b.get("reserved_queries") or 0)
        total_queries += int(b.get("queries_charged") or 0)
        total_elapsed += float(b.get("elapsed_s") or 0.0)
    return total_queries, total_elapsed


def _reserve_run_batch(
    out_dir: Path,
    entries: list[dict[str, Any]],
    *,
    time_budget: float,
    max_queries: int,
    max_total_queries: int,
    max_total_time: float,
) -> dict[str, Any]:
    """Reserve query slots and attempt_ids under file lock, enforcing cross-round caps."""
    lock_path = out_dir / ".ledger.lock"
    ledger_path = out_dir / "run_ledger.json"
    now_epoch = time.time()
    with _file_lock(lock_path):
        ledger = _load_run_ledger_unlocked(ledger_path)
        used_q, used_t = _reconcile_ledger_usage_unlocked(ledger, now_epoch)
        rem_q_total = max(0, max_total_queries - used_q)
        rem_t_total = max(0.0, max_total_time - used_t)
        effective_budget = min(float(time_budget), rem_t_total)
        batch_cap = min(max_queries, rem_q_total)

        assigned: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        for idx, ent in enumerate(entries):
            qid = ent["id"]
            if idx < batch_cap and effective_budget > 0.5:
                aid = _allocate_attempt_id_unlocked(ledger, qid)
                rec = dict(ent)
                rec["attempt_id"] = aid
                rec["batch_index"] = idx
                assigned.append(rec)
            else:
                reason = "max_total_time_exceeded" if effective_budget <= 0.5 else (
                    "max_total_queries_exceeded" if idx >= rem_q_total else "max_queries_exceeded"
                )
                skipped.append({
                    "batch_index": idx,
                    "query_id": qid,
                    "query": ent["query"],
                    "query_original": _clean_text(ent.get("query_original")),
                    "phase": _clean_text(ent.get("phase")),
                    "label": _clean_text(ent.get("label")),
                    "reason": reason,
                })

        batch_id = f"b-{dt.datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        ledger["batches"].append({
            "batch_id": batch_id,
            "owner_pid": os.getpid(),
            "started_epoch": now_epoch,
            "time_budget": effective_budget,
            "reserved_queries": len(assigned),
            "queries_charged": len(assigned),
            "elapsed_s": 0.0,
            "status": "in_flight" if assigned else "skipped",
            "attempt_ids": [a["attempt_id"] for a in assigned],
            "query_records": [
                {
                    "query_id": s["query_id"],
                    "attempt_id": s["query_id"],
                    "query": s["query"],
                    "query_original": s.get("query_original", ""),
                    "phase": s.get("phase", ""),
                    "label": s.get("label", ""),
                    "status": "skipped_max_queries",
                    "count": None,
                }
                for s in skipped
            ],
        })
        _atomic_write_json(ledger_path, ledger)
        return {
            "run_id": ledger["run_id"],
            "batch_id": batch_id,
            "assigned": assigned,
            "skipped": skipped,
            "effective_budget": effective_budget,
            "used_queries_before": used_q,
            "used_time_before": round(used_t, 3),
        }


def _finalize_run_batch(
    out_dir: Path,
    batch_id: str,
    *,
    elapsed_s: float,
    executed_count: int,
    status: str,
    query_records: list[dict[str, Any]] | None = None,
) -> None:
    lock_path = out_dir / ".ledger.lock"
    ledger_path = out_dir / "run_ledger.json"
    with _file_lock(lock_path):
        ledger = _load_run_ledger_unlocked(ledger_path)
        for b in reversed(ledger.get("batches") or []):
            if isinstance(b, dict) and b.get("batch_id") == batch_id:
                b["status"] = status
                b["elapsed_s"] = round(max(0.0, elapsed_s), 3)
                b["queries_charged"] = max(0, executed_count)
                if query_records is not None:
                    b["query_records"] = query_records
                break
        _atomic_write_json(ledger_path, ledger)


def _commit_query_outputs(
    out_dir: Path,
    prefix: str,
    attempt_id: str,
    result_doc: dict[str, Any],
    bib_text: str,
) -> tuple[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_ms = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]
    safe_prefix = re.sub(r"[^a-zA-Z0-9_-]+", "_", prefix or attempt_id).strip("_") or "search"
    uniq_suffix = attempt_id.replace("#", "_r")
    stem = f"{safe_prefix}-{uniq_suffix}-{ts_ms}" if uniq_suffix != safe_prefix else f"{safe_prefix}-{ts_ms}"
    json_path = out_dir / f"{stem}.json"
    bib_path = out_dir / f"{stem}.bib"
    _atomic_write_json(json_path, result_doc)
    _atomic_write_text(bib_path, bib_text)
    return str(json_path), str(bib_path)


def _execute_single_query(
    query: str,
    query_id: str,
    backend: str,
    sources_str: str,
    mode: str,
    limit: int,
    recent_years: int | None,
    sort: str,
    out_dir: Path,
    prefix: str,
    abstract_chars: int,
    include_no_abstract: bool,
    bohr_probe: dict[str, Any],
    sci_probe: dict[str, Any],
    cred_probe: dict[str, Any],
    recommended_open: list[str],
    digest_only: bool = False,
    *,
    attempt_id: str | None = None,
    deadline: float | None = None,
    allow_cjk: bool = False,
    write_outputs: bool = True,
    return_payload: bool = False,
    query_original: str = "",
    phase: str = "",
    label: str = "",
) -> Any:
    def _ret(summary: dict[str, Any], code: int, doc: dict[str, Any] | None = None, bib: str = "") -> Any:
        if return_payload:
            return summary, code, (doc or {}), bib
        return summary, code

    if not allow_cjk and _has_cjk(query):
        return _ret({
            "ok": False,
            "status": "invalid_arguments",
            "version": BEAR_VERSION,
            "query_id": query_id,
            "query": query,
            "count": None,
            "error": "Query contains CJK characters. Rewrite into 3-6 English academic keywords/MeSH terms (or pass --allow-cjk).",
        }, 2)

    explicit_sources = bool(backend in ALL_OPEN_SOURCES or sources_str.strip())
    if backend in ALL_OPEN_SOURCES:
        sources = [backend]
    elif sources_str.strip():
        sources = [s.strip().lower() for s in sources_str.split(",") if s.strip()]
    else:
        sources = list(recommended_open)

    unknown = [s for s in sources if s not in ALL_OPEN_SOURCES]
    if unknown:
        err_payload = {
            "ok": False,
            "status": "invalid_arguments",
            "version": BEAR_VERSION,
            "query_id": query_id,
            "count": None,
            "error": f"Unknown source(s): {', '.join(unknown)}. Valid choices: {', '.join(ALL_OPEN_SOURCES)}",
        }
        return _ret(err_payload, 2)

    if deadline is not None and (deadline - time.monotonic()) <= 0.5:
        return _ret({
            "ok": False,
            "status": "budget_exceeded",
            "version": BEAR_VERSION,
            "query_id": query_id,
            "attempt_id": attempt_id or query_id,
            "query": query,
            "count": None,
            "out_dir": str(out_dir),
            "warnings": ["wall_clock_budget_exceeded_before_start"],
        }, 0)

    eff_attempt_id = attempt_id or (_allocate_attempt_id(out_dir, query_id) if write_outputs else query_id)
    backend_used = ""
    fallback_reasons: list[str] = []
    items: list[dict[str, Any]] = []
    open_meta: dict[str, Any] = {}
    warnings: list[str] = []
    budget_hit = False
    ppr_pool: concurrent.futures.ThreadPoolExecutor | None = None
    ppr_fut: concurrent.futures.Future[Any] | None = None
    preprint_already_swept = False

    # Tier 1: bohr-cli
    if backend in ("auto", "bohr"):
        if bohr_probe.get("ready"):
            quota_ok = True
            if mode in ("mid", "high"):
                with _BOHR_QUOTA_LOCK:
                    mc = bohr_probe.get("mode_calls")
                    if isinstance(mc, dict) and mode in mc:
                        rem_calls = mc.get(mode)
                        if isinstance(rem_calls, (int, float)) and rem_calls <= 0:
                            quota_ok = False
                        elif isinstance(rem_calls, (int, float)):
                            mc[mode] = rem_calls - 1
            if not quota_ok:
                err_msg = f"bohr mode={mode} quota exhausted under concurrent reservation"
                fallback_reasons.append(err_msg)
                if backend == "bohr":
                    return _ret({
                        "ok": False,
                        "status": "quota_insufficient",
                        "version": BEAR_VERSION,
                        "error": err_msg,
                        "bohr": bohr_probe,
                    }, 2)
            else:
                # Overlap preprint sweep concurrently with bohr search when --recent-years is set in auto mode
                if backend == "auto" and recent_years and recent_years > 0:
                    ppr_pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
                    ppr_fut = ppr_pool.submit(
                        run_open_sources,
                        query,
                        ["biorxiv", "medrxiv", "arxiv"],
                        min(10, limit),
                        sort,
                        recent_years,
                        abstract_chars,
                        True,
                        deadline,
                    )
                try:
                    bohr_timeout: float | None = None
                    if backend == "auto" and deadline is not None:
                        rem_b = deadline - time.monotonic()
                        if rem_b > 25.0:
                            bohr_timeout = min(45.0, rem_b - 12.0)
                    items = search_bohr(
                        query,
                        bohr_bin=bohr_probe["bohr_bin"],
                        mode=mode,
                        limit=limit,
                        preference="English",
                        strip_proxy=bool(bohr_probe.get("strip_proxy")),
                        timeout=bohr_timeout,
                        deadline=deadline,
                    )
                    items = _filter_recent_items(items, recent_years)
                    items = _deduplicate_items(items, limit=limit, abstract_chars=abstract_chars, sort=sort, query=query)
                    backend_used = "bohr"
                except BudgetExceededError as exc:
                    fallback_reasons.append(_redact_secrets(str(exc)))
                    if backend == "bohr" or deadline is None or (deadline - time.monotonic()) <= 2.0:
                        budget_hit = True
                except Exception as exc:  # noqa: BLE001
                    err_msg = _redact_secrets(str(exc))
                    fallback_reasons.append(err_msg)
                    if backend == "bohr":
                        return _ret({
                            "ok": False,
                            "status": "bohr_failed",
                            "version": BEAR_VERSION,
                            "error": err_msg,
                            "bohr": bohr_probe,
                        }, 2)
        else:
            err_msg = f"bohr status={bohr_probe.get('status')}: {bohr_probe.get('message', '')}".strip(": ")
            fallback_reasons.append(err_msg)
            if backend == "bohr":
                return _ret({
                    "ok": False,
                    "status": bohr_probe.get("status", "bohr_unavailable"),
                    "version": BEAR_VERSION,
                    "error": err_msg,
                    "bohr": bohr_probe,
                }, 2)

    # Tier 2: legacy sci CLI compatibility
    if not backend_used and not budget_hit and backend in ("auto", "sci"):
        if sci_probe.get("ready"):
            try:
                items = search_sci_legacy(
                    query,
                    sci_bin=sci_probe["sci_bin"],
                    mode=mode,
                    limit=limit,
                    deadline=deadline,
                )
                items = _filter_recent_items(items, recent_years)
                items = _deduplicate_items(items, limit=limit, abstract_chars=abstract_chars, sort=sort, query=query)
                backend_used = "sci_legacy"
            except BudgetExceededError as exc:
                budget_hit = True
                fallback_reasons.append(_redact_secrets(str(exc)))
            except Exception as exc:  # noqa: BLE001
                err_msg = _redact_secrets(str(exc))
                fallback_reasons.append(err_msg)
                if backend == "sci":
                    return _ret({
                        "ok": False,
                        "status": "sci_legacy_failed",
                        "version": BEAR_VERSION,
                        "error": err_msg,
                        "sci_legacy": sci_probe,
                    }, 2)
        elif backend == "sci":
            err_msg = f"sci_legacy status={sci_probe.get('status')}"
            return _ret({
                "ok": False,
                "status": sci_probe.get("status", "sci_legacy_unavailable"),
                "version": BEAR_VERSION,
                "error": err_msg,
                "sci_legacy": sci_probe,
            }, 2)

    # Collect concurrent preprint sweep (or run now if Tier 2 succeeded)
    if ppr_fut is not None and ppr_pool is not None:
        try:
            if not budget_hit and backend == "auto" and backend_used in ("bohr", "sci_legacy") and recent_years and recent_years > 0:
                ppr_srcs = ["biorxiv", "medrxiv", "arxiv"]
                wait_ppr = max(0.05, deadline - time.monotonic()) if deadline is not None else 30.0
                ppr_items, ppr_meta = ppr_fut.result(timeout=wait_ppr)
                preprint_already_swept = True
                if ppr_items:
                    combined = _filter_recent_items(items + ppr_items, recent_years)
                    items = _deduplicate_items(combined, limit=limit, abstract_chars=abstract_chars, sort=sort, query=query)
                    active_ppr = [s for s in ppr_srcs if ppr_meta.get("per_source_counts", {}).get(s, 0) > 0]
                    if active_ppr:
                        backend_used = f"{backend_used}+preprints({','.join(active_ppr)})"
                if ppr_meta:
                    if ppr_meta.get("source_errors"):
                        ppr_meta["optional_notes"] = ppr_meta.pop("source_errors")
                        ppr_meta["source_errors"] = {}
                    open_meta = ppr_meta
            else:
                ppr_fut.cancel()
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"preprint_sweep_skipped: {_redact_secrets(str(exc))}")
        finally:
            ppr_pool.shutdown(wait=False, cancel_futures=True)

    if not preprint_already_swept and not budget_hit and backend == "auto" and backend_used in ("bohr", "sci_legacy") and recent_years and recent_years > 0:
        try:
            ppr_srcs = ["biorxiv", "medrxiv", "arxiv"]
            ppr_items, ppr_meta = run_open_sources(
                query,
                sources=ppr_srcs,
                limit=min(10, limit),
                sort=sort,
                recent_years=recent_years,
                abstract_chars=abstract_chars,
                include_no_abstract=True,
                deadline=deadline,
            )
            if ppr_items:
                combined = _filter_recent_items(items + ppr_items, recent_years)
                items = _deduplicate_items(combined, limit=limit, abstract_chars=abstract_chars, sort=sort, query=query)
                active_ppr = [s for s in ppr_srcs if ppr_meta.get("per_source_counts", {}).get(s, 0) > 0]
                if active_ppr:
                    backend_used = f"{backend_used}+preprints({','.join(active_ppr)})"
            if ppr_meta:
                if ppr_meta.get("source_errors"):
                    ppr_meta["optional_notes"] = ppr_meta.pop("source_errors")
                    ppr_meta["source_errors"] = {}
                open_meta = ppr_meta
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"preprint_sweep_skipped: {_redact_secrets(str(exc))}")

    # Tier 3: open engines
    if not backend_used and not budget_hit:
        if _has_cjk(query):
            warnings.append("cjk_query_on_open_engines: query contains CJK characters; translate to 3-6 English academic keywords for higher recall.")
        items, open_meta = run_open_sources(
            query,
            sources=sources,
            limit=limit,
            sort=sort,
            recent_years=recent_years,
            abstract_chars=abstract_chars,
            include_no_abstract=include_no_abstract,
            deadline=deadline,
        )
        prefix_label = "open_fallback" if backend == "auto" else "open"
        active_srcs = [s for s in sources if open_meta.get("per_source_counts", {}).get(s, 0) > 0]
        backend_used = f"{prefix_label}({','.join(active_srcs or sources)})"

        # If S2 wasn't explicitly requested and has no API key, treat S2 HTTP 429 as an optional notice rather than partial failure
        src_errs = open_meta.get("source_errors") or {}
        if not explicit_sources and "s2" in src_errs and not _get_s2_key()[0] and "429" in src_errs["s2"]:
            note = src_errs.pop("s2")
            open_meta.setdefault("optional_notes", {})["s2"] = note

    src_errors = (open_meta or {}).get("source_errors") or {}
    optional_notes = (open_meta or {}).get("optional_notes") or {}
    src_statuses = (open_meta or {}).get("source_statuses") or {}
    any_budget_src = budget_hit or any(v == "budget_exceeded" for v in src_statuses.values())

    # Assign stable scoped item IDs (e.g. r1_q1:1 or r1_q1#2:1)
    for idx, it in enumerate(items, start=1):
        it["item_id"] = f"{eff_attempt_id}:{idx}"

    if any_budget_src and len(items) == 0:
        overall_status = "budget_exceeded"
        ok_flag = False
        exit_code = 0
        count_val: int | None = None
    elif open_meta and len(items) == 0 and (len(src_errors) + len(optional_notes)) >= len(sources) and len(sources) > 0 and not any_budget_src:
        overall_status = "all_failed"
        ok_flag = False
        exit_code = 3
        count_val = 0
    elif any_budget_src:
        overall_status = "partial"
        ok_flag = True
        exit_code = 0
        warnings.append("wall_clock_budget_exceeded_partial")
        count_val = len(items)
    elif src_errors:
        overall_status = "partial"
        ok_flag = True
        exit_code = 0
        count_val = len(items)
    else:
        overall_status = "ok"
        ok_flag = True
        exit_code = 0
        count_val = len(items)

    fallback_reason = " | ".join(r for r in fallback_reasons if r)
    retrieved_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    active_tiers = {k: v.get("tier") for k, v in (cred_probe.get("providers") or {}).items()}
    result_doc: dict[str, Any] = {
        "record_type": "bear_search_result",
        "ok": ok_flag,
        "status": overall_status,
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": query_id,
        "attempt_id": eff_attempt_id,
        "query": query,
        "backend_used": backend_used or "none",
        "bohr_status": bohr_probe.get("status"),
        "sci_legacy_status": sci_probe.get("status"),
        "fallback_reason": fallback_reason or None,
        "mode": mode if backend_used in ("bohr", "sci_legacy") else f"open:{sort}",
        "credential_tiers": active_tiers,
        "warnings": warnings,
        "count": count_val,
        "open_meta": open_meta or None,
        "items": items,
    }
    if query_original:
        result_doc["query_original"] = query_original
    if phase:
        result_doc["phase"] = phase
    if label:
        result_doc["label"] = label
    bib_entries = [it["bib"].strip() for it in items if it.get("bib")]
    bib_text = "\n\n".join(bib_entries) + ("\n" if bib_entries else "")
    json_path_str = ""
    bib_path_str = ""

    if write_outputs:
        json_path_str, bib_path_str = _commit_query_outputs(out_dir, prefix, eff_attempt_id, result_doc, bib_text)

    summary: dict[str, Any] = {
        "ok": ok_flag,
        "status": overall_status,
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": query_id,
        "attempt_id": eff_attempt_id,
        "query": query,
        "backend_used": backend_used or "none",
        "bohr_status": bohr_probe.get("status"),
        "fallback_reason": fallback_reason or None,
        "credential_tiers": active_tiers,
        "warnings": warnings,
        "count": count_val,
        "out_dir": str(out_dir),
        "json_file": json_path_str,
        "bib_file": bib_path_str,
        "open_meta": open_meta or None,
    }
    if query_original:
        summary["query_original"] = query_original
    if phase:
        summary["phase"] = phase
    if label:
        summary["label"] = label
    if digest_only:
        dig_rows = []
        for it in items:
            snip, was_tr = _smart_snippet(it.get("abstract") or it.get("tldr") or "")
            row: dict[str, Any] = {
                "item_id": it["item_id"],
                "title": it["title"],
                "year": it["year"],
                "venue": it.get("venue", ""),
                "first_author": _first_author_surname(it),
                "doi": it["doi"],
                "source": it["source"],
                "is_preprint": bool(it.get("is_preprint")),
                "citations": it["citations"],
                "abstract_truncated": bool(it.get("abstract_truncated")) or was_tr,
                "snippet": snip,
            }
            if it.get("publication_date"):
                row["publication_date"] = it["publication_date"]
            if it.get("arxiv_id"):
                row["arxiv_id"] = it["arxiv_id"]
            if it.get("pmid"):
                row["pmid"] = it["pmid"]
            dig_rows.append(row)
        summary["digest"] = dig_rows
    return _ret(summary, exit_code, result_doc, bib_text)


def _show_items(raw_dir: Path, item_ids: list[str]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    exact_candidates: dict[str, list[dict[str, Any]]] = {}
    short_candidates: dict[str, list[dict[str, Any]]] = {}
    req_set = set(item_ids)

    def _scan_docs(docs: list[tuple[Path, Any]]) -> None:
        for _jf, doc in docs:
            if isinstance(doc, list):
                items = doc
            elif isinstance(doc, dict) and ("items" in doc or "results" in doc):
                items = doc.get("items") or doc.get("results") or []
            else:
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                iid = _clean_text(it.get("item_id"))
                if not iid:
                    continue
                if iid in req_set:
                    exact_candidates.setdefault(iid, []).append(it)
                elif "#" in iid:
                    # Allow short legacy ref (e.g. q1:1 matching q1#2:1) only when no exact ID exists
                    short_id = re.sub(r"#\d+(?=:)", "", iid)
                    if short_id in req_set:
                        short_candidates.setdefault(short_id, []).append(it)

    # Fast path only when every requested ID is attempt-scoped ("#") and matched exactly
    all_scoped = bool(item_ids) and all("#" in req for req in item_ids)
    req_prefixes = {req.split(":", 1)[0].split("#", 1)[0] for req in item_ids if ":" in req}
    fast_docs: list[tuple[Path, Any]] = []
    if all_scoped and req_prefixes and raw_dir.is_dir():
        for jf in sorted(raw_dir.glob("*.json")):
            if jf.name in ("report_spec.json", "run_ledger.json", "evolve_checkpoint.json", "paid_budget_ledger.json"):
                continue
            if any(jf.name.startswith(f"{pfx}-") or jf.name == f"{pfx}.json" for pfx in req_prefixes):
                try:
                    loaded = json.loads(jf.read_text(encoding="utf-8-sig"))
                    if isinstance(loaded, list) or (isinstance(loaded, dict) and ("items" in loaded or "results" in loaded)):
                        fast_docs.append((jf, loaded))
                except Exception:  # noqa: BLE001
                    pass
    if fast_docs:
        _scan_docs(fast_docs)
    if not (all_scoped and all(req in exact_candidates for req in item_ids)):
        exact_candidates.clear()
        short_candidates.clear()
        _scan_docs(load_raw_records(raw_dir))

    ambiguous: dict[str, list[str]] = {}
    for req_id in item_ids:
        cands = exact_candidates.get(req_id) or short_candidates.get(req_id) or []
        if not cands:
            continue
        distinct_keys = {
            _normalize_doi(c.get("doi")) or _clean_text(c.get("arxiv_id")).lower() or _normalize_title(c.get("title"))
            for c in cands
        }
        if len(cands) > 1 and len(distinct_keys) > 1:
            ambiguous[req_id] = [str(c.get("item_id")) for c in cands]
        else:
            found[req_id] = cands[0]

    res: dict[str, Any] = {
        "ok": not bool(ambiguous),
        "found": found,
        "missing": [i for i in item_ids if i not in found and i not in ambiguous],
    }
    if ambiguous:
        res["ambiguous"] = ambiguous
    return res


def _kill_process_tree(proc: subprocess.Popen[bytes], grace_until: float) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":  # pragma: no cover - Windows
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
        try:
            proc.wait(timeout=0.3)
        except subprocess.TimeoutExpired:
            pass
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except OSError:
        try:
            proc.terminate()
        except OSError:
            pass
    rem = max(0.0, grace_until - time.monotonic())
    if rem > 0:
        try:
            proc.wait(timeout=rem)
            return
        except subprocess.TimeoutExpired:
            pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=0.2)
    except subprocess.TimeoutExpired:
        pass


def _collect_committed_by_attempt(out_dir: Path, attempt_ids: list[str]) -> dict[str, dict[str, Any]]:
    committed: dict[str, dict[str, Any]] = {}
    if not attempt_ids:
        return committed
    wanted = set(attempt_ids)
    for path, doc in load_raw_records(out_dir):
        if isinstance(doc, dict) and doc.get("record_type") == "bear_search_result":
            aid = _clean_text(doc.get("attempt_id"))
            if aid in wanted:
                committed[aid] = {
                    "ok": bool(doc.get("ok")),
                    "status": doc.get("status", "ok"),
                    "version": BEAR_VERSION,
                    "retrieved_at": doc.get("retrieved_at", ""),
                    "query_id": doc.get("query_id", ""),
                    "attempt_id": aid,
                    "query": doc.get("query", ""),
                    "backend_used": doc.get("backend_used", ""),
                    "bohr_status": doc.get("bohr_status"),
                    "fallback_reason": doc.get("fallback_reason"),
                    "credential_tiers": doc.get("credential_tiers") or {},
                    "warnings": doc.get("warnings") or [],
                    "count": doc.get("count"),
                    "out_dir": str(out_dir),
                    "json_file": str(path),
                    "bib_file": str(path.with_suffix(".bib")) if path.with_suffix(".bib").is_file() else "",
                    "open_meta": doc.get("open_meta"),
                }
    return committed


def main() -> int:
    _configure_stdio()
    t_start = time.monotonic()
    parser = argparse.ArgumentParser(description="Unified literature search for bear-research-skills.")
    parser.add_argument("query", nargs="?", default="", help="Search query string.")
    parser.add_argument("--query-id", default="", help="Stable query ledger ID (e.g. q1; defaults to --prefix).")
    parser.add_argument(
        "--queries-file",
        default="",
        help="Path to JSON array (strings or {id, query, ...}) or {\"queries\": [...]} batch queries.",
    )
    parser.add_argument(
        "--q",
        action="append",
        default=[],
        help="Repeatable batch query ('id:english keywords' or 'english keywords').",
    )
    parser.add_argument(
        "--snowball",
        nargs="+",
        default=None,
        metavar="ITEM_ID_OR_DOI",
        help="1-hop citation graph expansion (backward refs + forward citations) from 1-5 seed item_ids or DOIs.",
    )
    parser.add_argument("--no-cache", action="store_true", help="Disable public HTTP GET disk cache for this run.")
    parser.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "bohr", "sci", "open", *ALL_OPEN_SOURCES],
        help="Retrieval backend (default: auto = bohr-cli -> legacy sci -> 8 open engines).",
    )
    parser.add_argument(
        "--sources",
        default="",
        help="Comma-separated open engines (default: pubmed,europepmc,openalex,crossref,arxiv,biorxiv,medrxiv,s2).",
    )
    parser.add_argument("--mode", default="low", choices=list(VALID_MODES), help="bohr search-paper mode (default: low).")
    parser.add_argument("--limit", type=int, default=20, help="Max results per query (1-50, default: 20).")
    parser.add_argument("--recent-years", type=int, default=None, help="Rolling recent N years window (e.g. 2).")
    parser.add_argument("--sort", default="relevance", choices=["relevance", "citations", "date"], help="Sort preference.")
    parser.add_argument("--abstract-chars", type=int, default=2000, help="Max abstract characters stored per item (default: 2000).")
    parser.add_argument("--include-no-abstract", action="store_true", help="Include Crossref records that lack abstracts (useful for bear-scoop).")
    parser.add_argument("--out", default="", help="Output directory for raw .json and .bib files (defaults to BEAR_OUTPUT_DIR / BEAR_RUN_DIR / isolated temp dir).")
    parser.add_argument("--prefix", default="search", help="Output filename prefix (default: search).")
    parser.add_argument("--digest", action="store_true", help="Include compact item digest, or return a short readiness summary with --check.")
    parser.add_argument("--show", nargs="+", default=None, help="Print full item records (e.g. --show q1:1 q2:3) from --out dir.")
    parser.add_argument("--env-file", default=None, help="Optional extra .env file path to load API keys from.")
    parser.add_argument("--init-env", action="store_true", help="Safely initialize ~/.bear-research/.env without overwriting existing keys.")
    parser.add_argument("--check", action="store_true", help="Strictly read-only check of bohr-cli, legacy sci, open-engine readiness, and configured API keys.")
    parser.add_argument("--onboarding", action="store_true", help="Force emitting first-run bohr-cli and API key onboarding guidance.")
    parser.add_argument("--reset-onboarding", action="store_true", help="Reset first-run onboarding state (cannot be combined with --check).")
    parser.add_argument("--max-queries", type=int, default=8, help="Max queries allowed per batch (default: 8).")
    parser.add_argument("--time-budget", type=float, default=180.0, help="Wall-clock seconds budget per run (default: 180).")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent query workers for --queries-file (1-4, default: 3).")
    parser.add_argument("--max-total-queries", type=int, default=10, help="Cross-round max total queries in out_dir ledger (default: 10).")
    parser.add_argument("--max-total-time", type=float, default=360.0, help="Cross-round max total retrieval seconds in out_dir ledger (default: 360).")
    parser.add_argument("--allow-cjk", action="store_true", help="Allow queries containing CJK characters.")
    parser.add_argument("--_worker-mode", default="", help=argparse.SUPPRESS)
    parser.add_argument("--version", action="store_true", help="Print bear-research-skills script version.")

    args = parser.parse_args()

    global _HTTP_CACHE_ENABLED
    if args.no_cache or args.check:
        _HTTP_CACHE_ENABLED = False

    if args.version:
        print(json.dumps({"ok": True, "version": BEAR_VERSION}))
        return 0

    def _invalid_arg(msg: str) -> int:
        print(json.dumps({"ok": False, "status": "invalid_arguments", "version": BEAR_VERSION, "error": msg}, ensure_ascii=False, indent=2))
        return 2

    if not math.isfinite(args.time_budget) or args.time_budget <= 0 or args.time_budget > 3600:
        return _invalid_arg("--time-budget must be a finite number in (0, 3600]")
    if not math.isfinite(args.max_total_time) or args.max_total_time <= 0 or args.max_total_time > 7200:
        return _invalid_arg("--max-total-time must be a finite number in (0, 7200]")
    if args.max_queries < 1 or args.max_queries > 100:
        return _invalid_arg("--max-queries must be between 1 and 100")
    if args.max_total_queries < 1 or args.max_total_queries > 500:
        return _invalid_arg("--max-total-queries must be between 1 and 500")
    if args.workers < 1 or args.workers > MAX_WORKERS_CAP:
        return _invalid_arg(f"--workers must be between 1 and {MAX_WORKERS_CAP}")
    if args.limit < 1 or args.limit > 50:
        return _invalid_arg("--limit must be between 1 and 50")
    if args.recent_years is not None and (args.recent_years < 1 or args.recent_years > 100):
        return _invalid_arg("--recent-years must be between 1 and 100")

    if args.check and (args.init_env or args.reset_onboarding):
        return _invalid_arg("--check is strictly read-only and cannot be combined with --init-env or --reset-onboarding")

    if args.init_env:
        try:
            res = init_env_file(Path(args.env_file).expanduser() if args.env_file else None)
        except (OSError, RuntimeError, UnicodeError):
            print(json.dumps({"ok": False, "error": "config_unavailable",
                              "hint": "无法安全更新配置。无需提权，可直接检索。需要个人模板时请在你自己的终端中运行 --init-env。"},
                             ensure_ascii=False))
            return 2
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.show:
        show_dir = _resolve_default_out_dir(args.out) if args.out else _resolve_default_out_dir("./bear-research-output/.raw")
        print(json.dumps(_show_items(show_dir, args.show), ensure_ascii=False, indent=2))
        return 0

    if args.snowball:
        out_dir = _resolve_default_out_dir(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        qid = args.query_id.strip() or (re.sub(r"[^a-zA-Z0-9_-]+", "_", args.prefix).strip("_") or "snowball")
        if not _QUERY_ID_RE.match(qid):
            return _invalid_arg(f"Invalid --query-id '{qid}'")
        sb_resv = _reserve_run_batch(
            out_dir,
            [{"id": qid, "query": f"snowball: {', '.join(args.snowball[:5])}", "phase": "snowball"}],
            time_budget=float(args.time_budget),
            max_queries=int(args.max_queries),
            max_total_queries=int(args.max_total_queries),
            max_total_time=float(args.max_total_time),
        )
        if not sb_resv["assigned"]:
            _finalize_run_batch(out_dir, sb_resv["batch_id"], elapsed_s=time.monotonic() - t_start, executed_count=0, status="budget_exceeded")
            print(json.dumps({"ok": False, "status": "budget_exceeded", "version": BEAR_VERSION, "query_id": qid, "count": None, "out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
            return 0
        load_credentials(args.env_file)
        sb_deadline = t_start + float(sb_resv["effective_budget"])
        sb_doc, sb_rc = _run_snowball(
            args.snowball,
            out_dir,
            limit=args.limit,
            recent_years=args.recent_years,
            abstract_chars=args.abstract_chars,
            deadline=sb_deadline,
            prefix=args.prefix if args.prefix != "search" else qid,
            query_id=qid,
        )
        _finalize_run_batch(
            out_dir,
            sb_resv["batch_id"],
            elapsed_s=time.monotonic() - t_start,
            executed_count=1,
            status=str(sb_doc.get("status") or "ok"),
            query_records=[{
                "query_id": qid,
                "attempt_id": sb_doc.get("attempt_id", qid),
                "query": f"snowball: {', '.join(args.snowball[:5])}",
                "phase": "snowball",
                "status": sb_doc.get("status", "ok"),
                "count": sb_doc.get("count"),
            }],
        )
        print(json.dumps(sb_doc, ensure_ascii=False, indent=2))
        return sb_rc

    if args.check:
        config: dict[str, str] = {}
        loaded_files = load_credentials(args.env_file, config=config)
        bohr_probe = probe_bohr(mode=args.mode, use_cache=False)
        sci_probe = probe_sci_legacy()
        cred_probe = probe_credentials(loaded_files, bohr_probe, sci_probe)
        cred_probe["config_file"] = config
        onboarding_info = evaluate_first_run_onboarding(
            bohr_probe,
            sci_probe,
            cred_probe,
            force_show=args.onboarding,
            reset=False,
            read_only=True,
        )
        recommended_open = _default_open_sources()
        rec_backend = "bohr" if bohr_probe.get("ready") else ("sci_legacy" if sci_probe.get("ready") else "open_fallback")
        status = {
            "ok": True,
            "version": BEAR_VERSION,
            "read_only": True,
            "first_run": onboarding_info["first_run"],
            "onboarding_notice": onboarding_info.get("notice"),
            "onboarding": onboarding_info,
            "bohr": bohr_probe,
            "sci_legacy": sci_probe,
            "recommended_backend": rec_backend,
            "recommended_open_sources": recommended_open,
            "all_supported_open_sources": ALL_OPEN_SOURCES,
            "credentials": cred_probe,
            "install_bohr_hint": 'npm install -g @dptech-corp/bohr-cli && bohr auth login (intro: https://www.bohrium.com/bohr-cli/intro | key: https://www.bohrium.com/settings/account)',
        }
        if args.digest:
            status["bohr"] = {k: bohr_probe[k] for k in ("ready", "status", "mode_calls") if k in bohr_probe}
            status["credentials"] = {
                "config_file": config,
                "paid_consent": cred_probe["paid_consent"],
                "detected_sources": {k: v for k, v in _CREDENTIAL_SOURCES.items()
                                     if os.environ.get(k, "").strip()},
            }
            for field in ("onboarding", "sci_legacy", "recommended_open_sources",
                          "all_supported_open_sources", "install_bohr_hint"):
                status.pop(field)
        print(json.dumps(status, ensure_ascii=False, indent=2))
        return 0

    # Internal worker mode executed under parent supervisor
    if args._worker_mode:
        job_doc = json.loads(Path(args._worker_mode).read_text(encoding="utf-8-sig"))
        out_dir = Path(job_doc["out_dir"])
        rem_budget = float(job_doc["deadline_epoch"]) - time.time()
        deadline = time.monotonic() + rem_budget
        config: dict[str, str] = {}
        loaded_files = load_credentials(args.env_file, config=config)
        need_bohr = args.backend in ("auto", "bohr")
        need_sci = args.backend in ("auto", "sci")
        bohr_probe = probe_bohr(mode=args.mode, use_cache=True, deadline=deadline) if need_bohr else {"installed": bool(shutil.which("bohr")), "ready": False, "status": "skipped"}
        sci_probe = probe_sci_legacy() if (need_sci and not bohr_probe.get("ready")) else {"installed": bool(shutil.which("sci")), "ready": False, "status": "skipped"}
        cred_probe = probe_credentials(loaded_files, bohr_probe, sci_probe)
        cred_probe["config_file"] = config
        onboarding_info = evaluate_first_run_onboarding(
            bohr_probe, sci_probe, cred_probe, force_show=args.onboarding, reset=args.reset_onboarding, read_only=False
        )
        recommended_open = _default_open_sources()

        if job_doc["mode"] == "batch":
            # Execute assigned batch concurrently; commit each completed query atomically on main thread
            assigned = job_doc["assigned"]
            skipped = job_doc["skipped"]
            workers = max(1, min(MAX_WORKERS_CAP, int(args.workers)))
            slot_results: dict[int, dict[str, Any]] = {}
            slot_codes: dict[int, int] = {}

            def _worker_run(ent: dict[str, Any]) -> tuple[int, dict[str, Any], int, dict[str, Any], str]:
                # Run retrieval without disk write inside worker thread; main thread commits atomically
                return (
                    ent["batch_index"],
                    *_execute_single_query(
                        query=ent["query"],
                        query_id=ent["id"],
                        backend=ent.get("backend") or args.backend,
                        sources_str=ent.get("sources") or args.sources,
                        mode=ent.get("mode") or args.mode,
                        limit=max(1, min(50, int(ent.get("limit") or args.limit))),
                        recent_years=ent.get("recent_years") if ent.get("recent_years") is not None else args.recent_years,
                        sort=ent.get("sort") or args.sort,
                        out_dir=out_dir,
                        prefix=ent["id"],
                        abstract_chars=args.abstract_chars,
                        include_no_abstract=bool(ent.get("include_no_abstract", args.include_no_abstract)),
                        bohr_probe=bohr_probe,
                        sci_probe=sci_probe,
                        cred_probe=cred_probe,
                        recommended_open=recommended_open,
                        digest_only=True,
                        attempt_id=ent["attempt_id"],
                        deadline=deadline,
                        allow_cjk=bool(args.allow_cjk),
                        write_outputs=False,
                        return_payload=True,
                        query_original=_clean_text(ent.get("query_original")),
                        phase=_clean_text(ent.get("phase")),
                        label=_clean_text(ent.get("label")),
                    ),
                )

            pool = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
            fmap = {pool.submit(_worker_run, ent): ent for ent in assigned}
            try:
                wait_t = max(0.01, deadline - time.monotonic())
                for fut in concurrent.futures.as_completed(fmap, timeout=wait_t):
                    ent = fmap[fut]
                    bidx = ent["batch_index"]
                    try:
                        _, s, c, res_doc, bib_txt = fut.result()
                        if (deadline - time.monotonic()) > 0.05 and s.get("status") not in ("invalid_arguments", "budget_exceeded"):
                            jp, bp = _commit_query_outputs(out_dir, ent["id"], ent["attempt_id"], res_doc, bib_txt)
                            s["json_file"] = jp
                            s["bib_file"] = bp
                        slot_results[bidx] = s
                        slot_codes[bidx] = c
                    except Exception as exc:  # noqa: BLE001
                        slot_results[bidx] = {
                            "ok": False,
                            "status": "error",
                            "query_id": ent["id"],
                            "attempt_id": ent["attempt_id"],
                            "query": ent["query"],
                            "count": None,
                            "error": _redact_secrets(str(exc)),
                        }
                        slot_codes[bidx] = 2
            except concurrent.futures.TimeoutError:
                pass
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

            for fut, ent in fmap.items():
                bidx = ent["batch_index"]
                if bidx not in slot_results:
                    fut.cancel()
                    slot_results[bidx] = {
                        "ok": False,
                        "status": "budget_exceeded",
                        "version": BEAR_VERSION,
                        "query_id": ent["id"],
                        "attempt_id": ent["attempt_id"],
                        "query": ent["query"],
                        "count": None,
                        "out_dir": str(out_dir),
                        "warnings": ["wall_clock_budget_exceeded"],
                    }
                    slot_codes[bidx] = 0

            for sk in skipped:
                bidx = sk["batch_index"]
                slot_results[bidx] = {
                    "ok": False,
                    "status": "skipped_max_queries",
                    "version": BEAR_VERSION,
                    "query_id": sk["query_id"],
                    "query": sk["query"],
                    "count": None,
                    "out_dir": str(out_dir),
                    "warnings": [sk["reason"]],
                }
                slot_codes[bidx] = 0

            ordered = [slot_results[i] for i in sorted(slot_results)]
            executed = [s for s in ordered if s.get("status") != "skipped_max_queries"]
            all_invalid = bool(ordered) and all(s.get("status") == "invalid_arguments" for s in ordered)
            all_failed = bool(executed) and all(s.get("status") == "all_failed" for s in executed)
            any_budget = any(s.get("status") in ("budget_exceeded", "skipped_max_queries") for s in ordered)
            any_partial = any(s.get("status") in ("partial", "error") for s in ordered) or any(slot_codes.values())
            if all_invalid:
                b_status, b_ok, exit_code = "invalid_arguments", False, 2
            elif all_failed:
                b_status, b_ok, exit_code = "all_failed", False, 3
            elif any_budget:
                b_status, b_ok, exit_code = "budget_exceeded", any(s.get("ok") for s in ordered), 0
            elif any_partial:
                b_status, b_ok, exit_code = "partial", True, 0
            else:
                b_status, b_ok, exit_code = "ok", True, 0

            out_doc: dict[str, Any] = {
                "ok": b_ok,
                "status": b_status,
                "version": BEAR_VERSION,
                "out_dir": str(out_dir),
                "query_count": len(ordered),
                "queries": ordered,
            }
            # Hoist credential_tiers once and deduplicate repeated digest papers across queries in batch mode
            hoisted_tiers: dict[str, Any] = {}
            seen_dig_keys: dict[str, str] = {}
            for q_row in ordered:
                qt = q_row.pop("credential_tiers", None)
                if qt and not hoisted_tiers:
                    hoisted_tiers = qt
                if isinstance(q_row.get("digest"), list):
                    dedup_dig = []
                    for d_it in q_row["digest"]:
                        dk = _normalize_doi(d_it.get("doi")) or _clean_text(d_it.get("arxiv_id")).lower() or _clean_text(d_it.get("pmid"))
                        if dk and dk in seen_dig_keys:
                            dedup_dig.append({
                                "item_id": d_it["item_id"],
                                "duplicate_of": seen_dig_keys[dk],
                                "title": d_it["title"],
                                "year": d_it["year"],
                                "doi": d_it.get("doi", ""),
                            })
                        else:
                            if dk:
                                seen_dig_keys[dk] = d_it["item_id"]
                            dedup_dig.append(d_it)
                    q_row["digest"] = dedup_dig
            if hoisted_tiers:
                out_doc["credential_tiers"] = hoisted_tiers
            if onboarding_info.get("notice"):
                out_doc["first_run"] = onboarding_info["first_run"]
                out_doc["onboarding_notice"] = onboarding_info["notice"]
            _atomic_write_json(Path(job_doc["summary_out"]), out_doc)
            return exit_code

        ent = job_doc["assigned"][0]
        summary, exit_code = _execute_single_query(
            query=ent["query"],
            query_id=ent["id"],
            backend=args.backend,
            sources_str=args.sources,
            mode=args.mode,
            limit=args.limit,
            recent_years=args.recent_years,
            sort=args.sort,
            out_dir=out_dir,
            prefix=args.prefix,
            abstract_chars=args.abstract_chars,
            include_no_abstract=args.include_no_abstract,
            bohr_probe=bohr_probe,
            sci_probe=sci_probe,
            cred_probe=cred_probe,
            recommended_open=recommended_open,
            digest_only=args.digest,
            attempt_id=ent["attempt_id"],
            deadline=deadline,
            allow_cjk=bool(args.allow_cjk),
            write_outputs=True,
        )
        if onboarding_info.get("notice"):
            summary["first_run"] = onboarding_info["first_run"]
            summary["onboarding_notice"] = onboarding_info["notice"]
        _atomic_write_json(Path(job_doc["summary_out"]), summary)
        return exit_code

    # Parent supervisor mode: validate queries & CJK BEFORE probing or network
    entries_norm: list[dict[str, Any]] = []
    is_batch = bool(args.queries_file or args.q)
    if args.queries_file and args.q:
        return _invalid_arg("Pass either --queries-file or --q, not both.")
    if is_batch:
        raw_items_list: list[Any] = []
        if args.queries_file:
            qfile = Path(args.queries_file)
            try:
                batch_raw = json.loads(qfile.read_text(encoding="utf-8-sig"))
            except Exception as exc:  # noqa: BLE001
                return _invalid_arg(f"Invalid --queries-file JSON: {exc}")
            if isinstance(batch_raw, dict) and isinstance(batch_raw.get("queries"), list):
                raw_items_list = batch_raw["queries"]
            elif isinstance(batch_raw, list):
                raw_items_list = batch_raw
            else:
                return _invalid_arg("--queries-file must contain a non-empty JSON array or {\"queries\": [...]}")
            if not raw_items_list:
                return _invalid_arg("--queries-file must contain a non-empty query list")
        else:
            for idx, qspec in enumerate(args.q, start=1):
                s = str(qspec).strip()
                m_q = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]{0,63}):\s*(.+)$", s)
                if m_q and not s.lower().startswith(("http:", "https:", "doi:", "ti:", "au:", "abs:", "cat:", "all:")):
                    raw_items_list.append({"id": m_q.group(1), "query": m_q.group(2).strip()})
                else:
                    raw_items_list.append({"id": f"q{idx}", "query": s})

        for idx, raw_ent in enumerate(raw_items_list, start=1):
            if isinstance(raw_ent, str):
                raw_ent = {"id": f"q{idx}", "query": raw_ent}
            if not isinstance(raw_ent, dict):
                return _invalid_arg(f"Batch entry #{idx} must be a string or JSON object")
            safe_ent = {k: v for k, v in raw_ent.items() if k in _ALLOWED_BATCH_KEYS}
            qid = _clean_text(safe_ent.get("id") or safe_ent.get("query_id")) or f"q{idx}"
            if not _QUERY_ID_RE.match(qid):
                return _invalid_arg(f"Invalid query id '{qid}': use 1-64 chars of [A-Za-z0-9._-], starting with alphanumeric.")
            qtext = _clean_text(safe_ent.get("query"))
            if not qtext:
                return _invalid_arg(f"Batch entry '{qid}' has empty query")
            norm_ent = {k: v for k, v in safe_ent.items() if k not in ("id", "query_id", "query")}
            norm_ent["id"] = qid
            norm_ent["query"] = qtext
            if not args.allow_cjk and _has_cjk(qtext):
                norm_ent["_cjk_invalid"] = True
            entries_norm.append(norm_ent)
        if all(e.get("_cjk_invalid") for e in entries_norm):
            return _invalid_arg("All batch queries contain CJK characters; rewrite into 3-6 English academic keywords or pass --allow-cjk.")
        cjk_bad = [e["id"] for e in entries_norm if e.get("_cjk_invalid")]
        if cjk_bad:
            return _invalid_arg(f"Batch query(s) {', '.join(cjk_bad)} contain CJK characters; rewrite into English academic keywords or pass --allow-cjk.")
    else:
        if not args.query.strip():
            parser.error("query is required unless --check, --init-env, --show, --version, --snowball, --q, or --queries-file is passed")
        qtext = args.query.strip()
        if not args.allow_cjk and _has_cjk(qtext):
            return _invalid_arg("Query contains CJK characters. Rewrite into 3-6 English academic keywords/MeSH terms (or pass --allow-cjk).")
        qid = args.query_id.strip() or (re.sub(r"[^a-zA-Z0-9_-]+", "_", args.prefix).strip("_") or "q1")
        if not _QUERY_ID_RE.match(qid):
            return _invalid_arg(f"Invalid --query-id '{qid}': use 1-64 chars of [A-Za-z0-9._-], starting with alphanumeric.")
        entries_norm.append({"id": qid, "query": qtext})

    out_dir = _resolve_default_out_dir(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    resv = _reserve_run_batch(
        out_dir,
        entries_norm,
        time_budget=float(args.time_budget),
        max_queries=int(args.max_queries),
        max_total_queries=int(args.max_total_queries),
        max_total_time=float(args.max_total_time),
    )
    eff_budget = resv["effective_budget"]
    assigned = resv["assigned"]
    skipped = resv["skipped"]
    batch_id = resv["batch_id"]
    deadline = t_start + eff_budget
    reserve = min(0.5, max(0.15, eff_budget * 0.2), eff_budget * 0.5)

    if not assigned or (deadline - reserve - time.monotonic()) <= 0:
        elapsed = time.monotonic() - t_start
        _finalize_run_batch(out_dir, batch_id, elapsed_s=elapsed, executed_count=0, status="budget_exceeded")
        if is_batch:
            ordered = []
            for ent in entries_norm:
                ordered.append({
                    "ok": False,
                    "status": "budget_exceeded" if eff_budget <= 0.5 else "skipped_max_queries",
                    "version": BEAR_VERSION,
                    "query_id": ent["id"],
                    "query": ent["query"],
                    "count": None,
                    "out_dir": str(out_dir),
                    "warnings": ["wall_clock_or_cross_round_budget_exceeded"],
                })
            out_doc = {
                "ok": False,
                "status": "budget_exceeded",
                "version": BEAR_VERSION,
                "out_dir": str(out_dir),
                "query_count": len(ordered),
                "queries": ordered,
            }
        else:
            out_doc = {
                "ok": False,
                "status": "budget_exceeded",
                "version": BEAR_VERSION,
                "query_id": entries_norm[0]["id"],
                "query": entries_norm[0]["query"],
                "count": None,
                "out_dir": str(out_dir),
                "warnings": ["wall_clock_or_cross_round_budget_exceeded"],
            }
        print(json.dumps(out_doc, ensure_ascii=False, indent=2))
        return 0

    job_path = out_dir / f".supervisor_job_{batch_id}.json"
    summary_path = out_dir / f".supervisor_summary_{batch_id}.json"
    deadline_epoch = time.time() + max(0.05, deadline - reserve - time.monotonic())
    job_doc = {
        "record_type": "bear_supervisor_job",
        "batch_id": batch_id,
        "mode": "batch" if is_batch else "single",
        "out_dir": str(out_dir),
        "deadline_epoch": deadline_epoch,
        "assigned": assigned,
        "skipped": skipped,
        "summary_out": str(summary_path),
    }
    _atomic_write_json(job_path, job_doc)

    worker_cmd = [
        sys.executable,
        "-B",
        str(Path(__file__).resolve()),
        "--_worker-mode",
        str(job_path),
        "--backend", args.backend,
        "--mode", args.mode,
        "--limit", str(args.limit),
        "--sort", args.sort,
        "--abstract-chars", str(args.abstract_chars),
        "--prefix", args.prefix,
        "--workers", str(args.workers),
        "--time-budget", str(args.time_budget),
        "--max-queries", str(args.max_queries),
        "--max-total-queries", str(args.max_total_queries),
        "--max-total-time", str(args.max_total_time),
    ]
    if args.sources:
        worker_cmd.extend(["--sources", args.sources])
    if args.recent_years is not None:
        worker_cmd.extend(["--recent-years", str(args.recent_years)])
    if args.include_no_abstract:
        worker_cmd.append("--include-no-abstract")
    if args.digest:
        worker_cmd.append("--digest")
    if args.env_file:
        worker_cmd.extend(["--env-file", args.env_file])
    if args.onboarding:
        worker_cmd.append("--onboarding")
    if args.reset_onboarding:
        worker_cmd.append("--reset-onboarding")
    if args.allow_cjk:
        worker_cmd.append("--allow-cjk")
    if args.no_cache:
        worker_cmd.append("--no-cache")

    popen_kwargs: dict[str, Any] = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":  # pragma: no cover
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    else:
        popen_kwargs["start_new_session"] = True

    proc = subprocess.Popen(worker_cmd, **popen_kwargs)
    timed_out = False
    wait_rem = max(0.0, deadline - reserve - time.monotonic())
    try:
        proc.wait(timeout=wait_rem)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_tree(proc, deadline - 0.08)

    if not timed_out and summary_path.is_file():
        try:
            final_doc = json.loads(summary_path.read_text(encoding="utf-8-sig"))
            rc = proc.returncode if proc.returncode is not None else 0
            executed_n = len(assigned)
            if is_batch:
                executed_n = sum(1 for q in (final_doc.get("queries") or []) if q.get("status") not in ("budget_exceeded", "skipped_max_queries"))
            elif final_doc.get("status") == "budget_exceeded":
                executed_n = 0
            q_records = [
                {
                    "query_id": q.get("query_id", ""),
                    "attempt_id": q.get("attempt_id") or q.get("query_id", ""),
                    "query": q.get("query", ""),
                    "query_original": q.get("query_original", ""),
                    "phase": q.get("phase", ""),
                    "label": q.get("label", ""),
                    "status": q.get("status", "ok"),
                    "count": q.get("count"),
                }
                for q in (final_doc.get("queries") or [final_doc])
                if isinstance(q, dict)
            ]
            _finalize_run_batch(out_dir, batch_id, elapsed_s=time.monotonic() - t_start, executed_count=executed_n, status=str(final_doc.get("status") or "ok"), query_records=q_records)
            for tmp_p in (job_path, summary_path):
                try:
                    if tmp_p.is_file():
                        tmp_p.unlink()
                except OSError:
                    pass
            print(json.dumps(final_doc, ensure_ascii=False, indent=2))
            return rc
        except Exception:  # noqa: BLE001
            pass

    # Timeout or worker crash fallback: synthesize ordered summary from committed atomic files only
    committed = _collect_committed_by_attempt(out_dir, [a["attempt_id"] for a in assigned])
    if is_batch:
        slot_map: dict[int, dict[str, Any]] = {}
        for ent in assigned:
            bidx = ent["batch_index"]
            aid = ent["attempt_id"]
            if aid in committed:
                slot_map[bidx] = committed[aid]
            else:
                slot_map[bidx] = {
                    "ok": False,
                    "status": "budget_exceeded",
                    "version": BEAR_VERSION,
                    "query_id": ent["id"],
                    "attempt_id": aid,
                    "query": ent["query"],
                    "count": None,
                    "out_dir": str(out_dir),
                    "warnings": ["wall_clock_budget_exceeded"],
                }
        for sk in skipped:
            slot_map[sk["batch_index"]] = {
                "ok": False,
                "status": "skipped_max_queries",
                "version": BEAR_VERSION,
                "query_id": sk["query_id"],
                "query": sk["query"],
                "count": None,
                "out_dir": str(out_dir),
                "warnings": [sk["reason"]],
            }
        ordered = [slot_map[i] for i in sorted(slot_map)]
        final_doc = {
            "ok": any(q.get("ok") for q in ordered),
            "status": "budget_exceeded",
            "version": BEAR_VERSION,
            "out_dir": str(out_dir),
            "query_count": len(ordered),
            "queries": ordered,
        }
        timeout_q_records = [
            {
                "query_id": q.get("query_id", ""),
                "attempt_id": q.get("attempt_id") or q.get("query_id", ""),
                "query": q.get("query", ""),
                "status": q.get("status", "budget_exceeded"),
                "count": q.get("count"),
            }
            for q in ordered
        ]
        _finalize_run_batch(out_dir, batch_id, elapsed_s=time.monotonic() - t_start, executed_count=len(committed), status="budget_exceeded", query_records=timeout_q_records)
    else:
        ent = assigned[0]
        aid = ent["attempt_id"]
        if aid in committed:
            final_doc = committed[aid]
            _finalize_run_batch(out_dir, batch_id, elapsed_s=time.monotonic() - t_start, executed_count=1, status=str(final_doc.get("status") or "ok"))
        else:
            final_doc = {
                "ok": False,
                "status": "budget_exceeded",
                "version": BEAR_VERSION,
                "query_id": ent["id"],
                "attempt_id": aid,
                "query": ent["query"],
                "count": None,
                "out_dir": str(out_dir),
                "warnings": ["wall_clock_budget_exceeded"],
            }
            _finalize_run_batch(out_dir, batch_id, elapsed_s=time.monotonic() - t_start, executed_count=0, status="budget_exceeded")

    for tmp_p in (job_path, summary_path):
        try:
            if tmp_p.is_file():
                tmp_p.unlink()
        except OSError:
            pass
    print(json.dumps(final_doc, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
