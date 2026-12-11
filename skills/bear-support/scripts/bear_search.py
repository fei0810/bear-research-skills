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
  1. --env-file <path>
  2. process environment
  3. ~/.bear-research/.env (recommended canonical config)
  4. ~/.env

Raw secret values are never emitted to stdout, stderr, or output JSON files.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


BEAR_VERSION = "1.2.0"
ALL_OPEN_SOURCES = ["pubmed", "europepmc", "openalex", "crossref", "arxiv", "biorxiv", "medrxiv", "s2"]
DEFAULT_OPEN_SOURCES = list(ALL_OPEN_SOURCES)
VALID_MODES = ("ultra_low", "low", "mid", "high")
CACHE_TTL_SECONDS = 300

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
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    # Second pass in case entities encoded HTML tags (e.g. &lt;i&gt;...&lt;/i&gt;)
    if "<" in text and ">" in text:
        text = re.sub(r"</?[a-zA-Z][a-zA-Z0-9:-]*[^>]*>", " ", text)
    return _clean_text(text)


def _truncate_text(text: str, max_chars: int) -> tuple[str, bool]:
    if max_chars <= 0 or len(text) <= max_chars:
        return text, False
    cut = text[:max_chars].rsplit(" ", 1)[0].strip()
    if len(cut) < int(max_chars * 0.6):
        cut = text[:max_chars].strip()
    return f"{cut}...", True


def _display_path(path: Path) -> str:
    home = Path.home()
    try:
        rel = path.resolve().relative_to(home.resolve())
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


def _parse_dotenv_file(path: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return parsed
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


def _bear_state_dir() -> Path:
    override = os.environ.get("BEAR_STATE_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".bear-research"


def _register_secret(val: str) -> None:
    if not val:
        return
    _LOADED_SECRETS.add(val)
    for part in val.split(","):
        tok = part.strip()
        if len(tok) >= 4:
            _LOADED_SECRETS.add(tok)


def load_credentials(explicit_env_file: str | None = None) -> list[str]:
    """Load credentials without overriding exported shell env vars."""
    for k in MANAGED_ENV_KEYS:
        val = os.environ.get(k, "").strip()
        if val:
            _CREDENTIAL_SOURCES[k] = "process_env"
            if k in SECRET_ENV_KEYS:
                _register_secret(val)

    candidate_files: list[Path] = []
    if explicit_env_file:
        candidate_files.append(Path(explicit_env_file).expanduser())
    candidate_files.extend([
        _bear_state_dir() / ".env",
        Path.home() / ".bear-research" / ".env",
        Path.home() / ".env",
    ])

    loaded_files: list[str] = []
    seen_resolved: set[str] = set()
    for path in candidate_files:
        try:
            resolved = str(path.resolve())
        except OSError:
            continue
        if resolved in seen_resolved or not path.is_file():
            continue
        seen_resolved.add(resolved)
        loaded_files.append(_display_path(path))
        pairs = _parse_dotenv_file(path)
        for k, v in pairs.items():
            if k in MANAGED_ENV_KEYS and not os.environ.get(k, "").strip():
                os.environ[k] = v
                _CREDENTIAL_SOURCES[k] = _display_path(path)
                if k in SECRET_ENV_KEYS:
                    _register_secret(v)
    return loaded_files


def init_env_file(target_path: Path | None = None) -> dict[str, Any]:
    """Safely initialize ~/.bear-research/.env without overwriting existing keys."""
    env_path = target_path or (_bear_state_dir() / ".env")
    env_path.parent.mkdir(parents=True, exist_ok=True)
    template_keys = [
        ("BOHR_ACCESS_KEY", "Recommended primary engine: Get AccessKey at https://www.bohrium.com/settings/account (install bohr-cli: npm install -g @dptech-corp/bohr-cli; intro: https://www.bohrium.com/bohr-cli/intro)"),
        ("OPENALEX_API_KEY", "Optional: Free $1/day & 30 req/s at https://openalex.org/settings/api"),
        ("NCBI_API_KEY", "Optional: Raises PubMed rate limit to 10 req/s at https://www.ncbi.nlm.nih.gov/account/settings/"),
        ("S2_API_KEY", "Optional: Dedicated 1 req/s quota at https://www.semanticscholar.org/product/api#api-key-form"),
        ("CROSSREF_MAILTO", "Optional: Your email address (e.g. name@uni.edu) to enter Crossref 50 req/s Polite Pool"),
        ("EXA_API_KEY", "Optional paid boost (bear-paper-evolve): Exa search & OA page extraction"),
        ("PARALLEL_API_KEY", "Optional paid boost (bear-paper-evolve): Parallel web discovery, conference schedules & OpenReview extraction"),
    ]
    existing_text = env_path.read_text(encoding="utf-8-sig", errors="replace") if env_path.is_file() else ""
    existing_keys = set(_parse_dotenv_file(env_path).keys())
    for raw_line in existing_text.splitlines():
        s = raw_line.strip()
        if s and not s.startswith("#") and "=" in s:
            existing_keys.add(s.split("=", 1)[0].strip())

    added: list[str] = []
    append_lines: list[str] = []
    if not existing_text:
        append_lines.append("# bear-research-skills API configuration (leave blank to use free public quotas)")
    for key, comment in template_keys:
        if key not in existing_keys:
            append_lines.append(f"# {comment}")
            append_lines.append(f"{key}=")
            added.append(key)

    if append_lines:
        prefix = "\n" if existing_text and not existing_text.endswith("\n") else ""
        with env_path.open("a", encoding="utf-8") as fh:
            fh.write(prefix + "\n".join(append_lines) + "\n")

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

    providers = {
        "bohr": {
            "configured": bool(bohr_probe.get("ready")),
            "ak_in_env": bohr_ak_set,
            "tier": "keyed" if bohr_probe.get("ready") else ("skipped" if bohr_probe.get("status") == "skipped" else "unavailable"),
            "apply_url": "https://www.bohrium.com/settings/account",
            "intro_url": "https://www.bohrium.com/bohr-cli/intro",
            "note": "登录账户页点击 AccessKey 获取密钥，运行 bohr auth login --ak \"<AccessKey>\"",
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
            "note": "无需申请 Key，在 ~/.bear-research/.env 设置 CROSSREF_MAILTO=你的邮箱 即可进入 Polite Pool",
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
            "tier": "paid_keyed" if exa_keys else "free_mcp_fallback",
            "rate_limit": "Paid Exa REST /search & /contents" if exa_keys else "Hosted MCP fallback (rate-limited)",
        },
        "parallel": {
            "configured": bool(par_keys),
            "pool_size": len(par_keys),
            "source": par_src if par_keys else None,
            "tier": "paid_keyed" if par_keys else "free_mcp_fallback",
            "rate_limit": "Paid Parallel REST /v1/search & /v1beta/extract" if par_keys else "Hosted MCP fallback (rate-limited)",
        },
        "firecrawl": {
            "configured": bool(fc_keys),
            "pool_size": len(fc_keys),
            "source": fc_src if fc_keys else None,
            "tier": "paid_keyed" if fc_keys else "not_configured",
        },
    }

    missing_tips = []
    if not bohr_probe.get("ready") and bohr_probe.get("status") != "skipped":
        missing_tips.append({
            "provider": "bohr-cli",
            "env_or_cmd": "npm install -g @dptech-corp/bohr-cli && bohr auth login --ak \"<AccessKey>\"",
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
        "recommended_env_file": _display_path(_bear_state_dir() / ".env"),
        "providers": providers,
        "missing_optional_keys": missing_tips,
    }


def _onboarding_state_path() -> Path:
    return _bear_state_dir() / "onboarding.json"


def evaluate_first_run_onboarding(
    bohr_probe: dict[str, Any],
    sci_probe: dict[str, Any],
    cred_probe: dict[str, Any],
    *,
    force_show: bool = False,
    reset: bool = False,
) -> dict[str, Any]:
    """Detect first-time environment setup across any skill and build clear guidance."""
    state_path = _onboarding_state_path()
    if reset and state_path.is_file():
        try:
            state_path.unlink()
        except OSError:
            pass

    state_doc: dict[str, Any] = {}
    if state_path.is_file():
        try:
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                state_doc = loaded
        except Exception:  # noqa: BLE001
            state_doc = {}

    already_seen = bool(state_doc.get("onboarding_v1_seen"))
    is_first_run = not already_seen
    should_emit = is_first_run or force_show

    env_path_display = _display_path(_bear_state_dir() / ".env")
    env_initialized = None
    if should_emit:
        try:
            env_initialized = init_env_file(_bear_state_dir() / ".env")
        except OSError:
            env_initialized = None

    providers = cred_probe.get("providers") or {}
    bohr_ready = bool(bohr_probe.get("ready"))
    bohr_installed = bool(bohr_probe.get("installed"))
    sci_ready = bool(sci_probe.get("ready"))

    open_key_vars = [
        ("OPENALEX_API_KEY", "OpenAlex（提升至 30 req/s、每日 $1 免费额度）"),
        ("NCBI_API_KEY", "PubMed（提升至 10 req/s）"),
        ("S2_API_KEY", "Semantic Scholar（启用专属 1 req/s 通道，避免共享 429）"),
        ("CROSSREF_MAILTO", "Crossref（填入邮箱进入 50 req/s Polite Pool）"),
    ]
    configured_keys: list[str] = []
    unconfigured_keys: list[str] = []
    if bohr_ready:
        configured_keys.append("bohr-cli")
    elif os.environ.get("BOHR_ACCESS_KEY", "").strip():
        configured_keys.append("BOHR_ACCESS_KEY")
    for k, desc in open_key_vars:
        prov_key = {"OPENALEX_API_KEY": "openalex", "NCBI_API_KEY": "pubmed", "S2_API_KEY": "s2", "CROSSREF_MAILTO": "crossref"}[k]
        if (providers.get(prov_key) or {}).get("configured"):
            configured_keys.append(k)
        else:
            unconfigured_keys.append(f"{k}（{desc}）")

    lines: list[str] = []
    if should_emit:
        lines.append("【首次运行环境与 API Key 检测】")
        lines.append(
            f"- 当前环境检测：bohr-cli = {'已安装且已就绪' if bohr_ready else ('已安装但未完成登录/额度校验' if bohr_installed else '未检测到安装')}"
            + (f"；已配置 Key：{', '.join(configured_keys)}" if configured_keys else "；未检测到个人 API Key")
            + f"；配置文件模板路径：{env_path_display}"
        )
        if not bohr_ready:
            if not bohr_installed:
                lines.append(
                    "- 强烈建议安装并配置玻尔 CLI（bohr-cli）作为首选检索引擎："
                    "介绍页 https://www.bohrium.com/bohr-cli/intro ｜ "
                    "安装 `npm install -g @dptech-corp/bohr-cli` ｜ "
                    "获取 AccessKey：https://www.bohrium.com/settings/account"
                )
            else:
                lines.append(
                    "- 已检测到 bohr-cli，建议补充玻尔 AccessKey 完成认证（获取地址：https://www.bohrium.com/settings/account）"
                )
            lines.append(
                f"- 密钥设置路径：执行 `bohr auth login --ak \"<AccessKey>\"`（凭证保存在 ~/.bohr-cli/config.yaml），"
                f"或在 `{env_path_display}` 中填写 `BOHR_ACCESS_KEY=<你的AccessKey>`（已自动生成空模板，不会覆盖已有配置）。"
            )
            if sci_ready:
                lines.append("- 已检测到老版本 sci CLI 可用，当前将优先走兼容通道；仍建议尽早升级至 bohr-cli。")
            else:
                lines.append(
                    "- 免配置自动降级提示：若暂不安装玻尔 CLI 或暂不配置任何 API Key，"
                    "本次与后续检索仍将通过公开免费的英文学术引擎（PubMed、Europe PMC、OpenAlex、Crossref、arXiv、bioRxiv、medRxiv 等）自动完成，不会阻塞使用；"
                    "但相比玻尔 CLI，检索深度、语义重排精度与并发配额会有一定折扣。"
                )
        if unconfigured_keys:
            lines.append(
                f"- 可选公开引擎提速 Key（可在 `{env_path_display}` 或 `~/.env` 中按需补充）："
                + "；".join(unconfigured_keys)
            )

    if is_first_run:
        try:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(
                json.dumps(
                    {
                        "onboarding_v1_seen": True,
                        "first_seen_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "bohr_ready": bohr_ready,
                        "bohr_installed": bohr_installed,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    return {
        "first_run": is_first_run,
        "show_onboarding": should_emit,
        "env_file_path": env_path_display,
        "bohr_config_path": "~/.bohr-cli/config.yaml",
        "bohr_installed": bohr_installed,
        "bohr_ready": bohr_ready,
        "configured_keys": configured_keys,
        "recommended_keys": ["BOHR_ACCESS_KEY", "OPENALEX_API_KEY", "NCBI_API_KEY", "S2_API_KEY", "CROSSREF_MAILTO"],
        "env_initialized": env_initialized,
        "notice": "\n".join(lines) if lines else None,
    }


def _default_open_sources() -> list[str]:
    return list(DEFAULT_OPEN_SOURCES)


def _pace_host(host: str, min_interval: float) -> None:
    if min_interval <= 0:
        return
    with _HOST_META_LOCK:
        lock = _HOST_LOCKS.setdefault(host, threading.Lock())
    with lock:
        now = time.monotonic()
        last = _HOST_LAST_CALL.get(host, 0.0)
        wait_s = last + min_interval - now
        if wait_s > 0:
            time.sleep(wait_s)
        _HOST_LAST_CALL[host] = time.monotonic()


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


def _curl_via_stdin(full_url: str, headers: dict[str, str], timeout: int, base_url: str) -> bytes:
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

    cmd = [curl_bin, "-sSLf", "--max-time", str(timeout), "-w", "\n%{http_code}", "--config", "-"]
    proc = subprocess.run(cmd, input=cfg_text.encode("utf-8"), capture_output=True, check=False)
    if proc.returncode == 0:
        idx = proc.stdout.rfind(b"\n")
        return proc.stdout[:idx] if idx != -1 else proc.stdout

    stderr_txt = _redact_secrets(proc.stderr.decode("utf-8", errors="replace").strip())
    code_match = re.search(r"\b([45]\d{2})\b", stderr_txt)
    status_code = int(code_match.group(1)) if code_match else None
    raise HttpFetchError(f"HTTP request failed for {base_url}: {stderr_txt}", status_code=status_code)


def _http_get(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 25,
    include_mailto_ua: bool = False,
    min_interval: float = 0.0,
    max_retries: int = 2,
) -> bytes:
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower()
    full_url = _build_url(url, params or {})
    mailto, _ = _get_mailto()
    ua = f"bear-research-skills/{BEAR_VERSION} (mailto:{mailto})" if (include_mailto_ua and mailto) else f"bear-research-skills/{BEAR_VERSION}"
    req_headers = {"User-Agent": ua}
    if headers:
        req_headers.update(headers)

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        _pace_host(host, min_interval)
        try:
            req = urllib.request.Request(full_url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            retry_after = _parse_retry_after(exc.headers.get("Retry-After") if exc.headers else None)
            err = HttpFetchError(f"HTTP {exc.code} from {url}", status_code=exc.code, retry_after=retry_after)
            last_exc = err
            if exc.code in (429, 502, 503, 504) and attempt < max_retries:
                time.sleep(retry_after if retry_after is not None else min(6.0, 1.2 * (2 ** attempt)))
                continue
            raise err from exc
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(reason):
                try:
                    return _curl_via_stdin(full_url, req_headers, timeout, url)
                except HttpFetchError as curl_exc:
                    last_exc = curl_exc
                    if curl_exc.status_code in (429, 502, 503, 504) and attempt < max_retries:
                        time.sleep(min(6.0, 1.2 * (2 ** attempt)))
                        continue
                    raise
            last_exc = HttpFetchError(f"Network error for {url}: {_redact_secrets(str(reason))}")
            if attempt < max_retries:
                time.sleep(min(4.0, 1.0 * (attempt + 1)))
                continue
            raise last_exc from exc
        except Exception as exc:  # noqa: BLE001
            last_exc = HttpFetchError(f"Request failed for {url}: {_redact_secrets(str(exc))}")
            if attempt < max_retries:
                time.sleep(1.0)
                continue
            raise last_exc from exc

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


def _escape_bib(text: str, protect_acronyms: bool = False) -> str:
    s = _clean_text(text)
    if not s:
        return ""
    replacements = (
        ("\\", "\\textbackslash{}"),
        ("{", "\\{"),
        ("}", "\\}"),
        ("&", "\\&"),
        ("%", "\\%"),
        ("$", "\\$"),
        ("#", "\\#"),
        ("_", "\\_"),
        ("~", "\\textasciitilde{}"),
        ("^", "\\textasciicircum{}"),
    )
    for src, dst in replacements:
        s = s.replace(src, dst)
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
    return any(tok in u for tok in ("arxiv.org", "biorxiv.org", "medrxiv.org", "chemrxiv.org", "10.48550/arxiv.", "10.1101/"))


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


def _run_bohr_cmd(bohr_bin: str, args: list[str], timeout: int = 90, strip_proxy: bool = False) -> dict[str, Any]:
    env = os.environ.copy()
    if strip_proxy:
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
            env.pop(k, None)
        env["NO_PROXY"] = "*"
        env["no_proxy"] = "*"
    try:
        proc = subprocess.run(
            [bohr_bin, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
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
        return {"returncode": -1, "stdout": "", "stderr": f"bohr command timed out after {timeout}s", "timeout": True, "os_error": None}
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


def _probe_cache_path() -> Path:
    return _bear_state_dir() / "cache" / "bohr_probe.json"


def _try_bohr_ak_login(bohr_bin: str, ak: str) -> bool:
    """Attempt non-interactive bohr auth login using configured BOHR_ACCESS_KEY."""
    for strip_proxy in (False, True):
        res = _run_bohr_cmd(bohr_bin, ["auth", "login", "--ak", ak, "--no-interactive"], timeout=15, strip_proxy=strip_proxy)
        if res["returncode"] == 0:
            return True
        if "tls" not in res["stderr"].lower() and "x509" not in res["stderr"].lower() and "certificate" not in res["stderr"].lower():
            break
    return False


def probe_bohr(mode: str = "low", use_cache: bool = True) -> dict[str, Any]:
    bohr_bin = shutil.which("bohr")
    if not bohr_bin:
        return {
            "installed": False,
            "ready": False,
            "status": "not_installed",
            "message": "bohr-cli not found in PATH (install via: npm install -g @dptech-corp/bohr-cli)",
        }

    cache_file = _probe_cache_path()
    if use_cache and cache_file.is_file():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if time.time() - float(cached.get("cached_at", 0)) < CACHE_TTL_SECONDS and cached.get("bohr_bin") == bohr_bin:
                result = dict(cached["probe"])
                result["from_cache"] = True
                return result
        except Exception:  # noqa: BLE001
            pass

    used_strip_proxy = False
    res = _run_bohr_cmd(bohr_bin, ["agents", "scimaster", "search-paper", "quota", "-o", "json"], timeout=15, strip_proxy=False)
    payload = _extract_bohr_json(res["stdout"])
    err_msg = ((payload or {}).get("error") or {}).get("message", "") or res["stderr"]
    tls_keywords = ("certificate", "tls", "ssl", "x509", "self-signed", "self_signed", "unable to verify", "not trusted")
    if (res["returncode"] != 0 or not (payload or {}).get("ok")) and any(k in err_msg.lower() for k in tls_keywords):
        res2 = _run_bohr_cmd(bohr_bin, ["agents", "scimaster", "search-paper", "quota", "-o", "json"], timeout=15, strip_proxy=True)
        payload2 = _extract_bohr_json(res2["stdout"])
        if res2["returncode"] == 0 and (payload2 or {}).get("ok"):
            res = res2
            payload = payload2
            used_strip_proxy = True

    # Auto-login if auth failed and BOHR_ACCESS_KEY was provided in .env / env
    ak_env = os.environ.get("BOHR_ACCESS_KEY", "").strip()
    err_low_pre = f"{((payload or {}).get('error') or {}).get('code', '')} {err_msg}".lower()
    if ak_env and (res["returncode"] != 0 or not (payload or {}).get("ok")) and any(k in err_low_pre for k in ("auth", "login", "unauthorized", "401", "vouch", "token")):
        if _try_bohr_ak_login(bohr_bin, ak_env):
            res_re = _run_bohr_cmd(bohr_bin, ["agents", "scimaster", "search-paper", "quota", "-o", "json"], timeout=15, strip_proxy=used_strip_proxy)
            payload_re = _extract_bohr_json(res_re["stdout"])
            if res_re["returncode"] == 0 and (payload_re or {}).get("ok"):
                res = res_re
                payload = payload_re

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

        ak_src = _CREDENTIAL_SOURCES.get("BOHR_ACCESS_KEY", "")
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
            if ak_in_env and ak_src == "process_env":
                probe["login_hint"] = 'bohr auth login --ak "$BOHR_ACCESS_KEY"'
            elif ak_in_env:
                probe["login_hint"] = (
                    f"BOHR_ACCESS_KEY found in {ak_src}; run: read -rs BOHR_AK && bohr auth login --ak \"$BOHR_AK\"; unset BOHR_AK"
                )
            else:
                probe["login_hint"] = "Get AccessKey at https://www.bohrium.com/settings/account then run: bohr auth login --ak \"<AccessKey>\""

    if use_cache and probe.get("status") in ("ok", "auth_error", "quota_insufficient"):
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(
                json.dumps({"cached_at": time.time(), "bohr_bin": bohr_bin, "probe": probe}, ensure_ascii=False),
                encoding="utf-8",
            )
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
    timeout: int | None = None,
) -> list[dict[str, Any]]:
    effective_timeout = timeout if timeout is not None else (240 if mode in ("mid", "high") else 120)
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
        "--yes",
        "--wait",
        "-o",
        "json",
    ]
    res = _run_bohr_cmd(bohr_bin, cmd, timeout=effective_timeout, strip_proxy=strip_proxy)
    payload = _extract_bohr_json(res["stdout"])
    if res["timeout"]:
        raise RuntimeError(f"bohr search-paper timed out after {effective_timeout}s")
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
    cfg_path = Path.home() / ".scimaster" / "config.json"
    if not cfg_path.is_file():
        return {"installed": True, "ready": False, "status": "not_configured", "sci_bin": sci_bin}
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        cfg = {}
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
    timeout: int = 45,
) -> list[dict[str, Any]]:
    """Run legacy sci search CLI into a temp dir and normalize JSON output."""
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
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"legacy sci CLI timed out after {timeout}s") from exc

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


def search_pubmed(query: str, limit: int = 15, sort: str = "relevance", recent_years: int | None = None) -> list[dict[str, Any]]:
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
    raw_es = _http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi", es_params, min_interval=min_interval)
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

    raw_xml = _http_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi", ef_params, min_interval=min_interval)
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


def search_europepmc(query: str, limit: int = 15, sort: str = "relevance", recent_years: int | None = None) -> list[dict[str, Any]]:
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

    raw = _http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params, min_interval=0.15)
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
    raw = _http_get("https://api.openalex.org/works", params, min_interval=min_interval)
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
        items.append({
            "title": title,
            "authors": authors,
            "year": _extract_year(row.get("publication_year")),
            "publication_date": _clean_text(row.get("publication_date"))[:10],
            "venue": venue,
            "doi": doi,
            "pmid": pmid,
            "pmcid": pmcid,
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
    raw = _http_get("https://api.crossref.org/works", params, include_mailto_ua=True, min_interval=min_interval)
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
            if not any(term in haystack for term in ascii_terms):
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
        for date_key in ("published", "published-online", "published-print"):
            parts = ((row.get(date_key) or {}).get("date-parts") or [])
            if parts and isinstance(parts[0], list) and parts[0]:
                year = _extract_year(parts[0][0])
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


def search_s2(query: str, limit: int = 15, sort: str = "relevance", recent_years: int | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "query": query,
        "limit": max(1, min(50, limit)),
        "fields": "title,year,authors,venue,externalIds,abstract,url,citationCount,tldr",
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


def search_arxiv(query: str, limit: int = 15, sort: str = "relevance", recent_years: int | None = None) -> list[dict[str, Any]]:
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
        raw_xml = _http_get("https://export.arxiv.org/api/query", params, min_interval=3.0)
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
    # Fallback relaxed OR only if strict multi-term AND returned 0 hits and query wasn't already custom boolean
    if not items and not re.search(r"\b(?:OR|AND|ti:|au:|abs:|cat:|all:)\b", query) and not _has_cjk(query):
        tokens = [t for t in re.findall(r"[A-Za-z0-9-]+", query) if t.lower() not in STOPWORDS_EN]
        if len(tokens) >= 4:
            relaxed_q = _build_arxiv_query(" ".join(tokens[:4]), recent_years=recent_years, relax_or=True)
            items = _fetch(relaxed_q)
    return items


def _search_cshl_preprint(
    query: str,
    server_name: str,
    source_tag: str,
    oa_source_id: str,
    limit: int = 15,
    sort: str = "relevance",
    recent_years: int | None = None,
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
            )
            coll = json.loads(raw_doi.decode("utf-8")).get("collection") or []
            if coll:
                row = coll[-1]
                pub_doi = _normalize_doi(row.get("published"))
                authors = " and ".join(
                    _clean_text(a) for a in str(row.get("authors") or "").split(";") if _clean_text(a)
                )
                return [{
                    "title": _strip_markup(row.get("title") or ""),
                    "authors": authors,
                    "year": _extract_year(row.get("date")),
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
        raw = _http_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params, min_interval=0.15)
        data = json.loads(raw.decode("utf-8"))
        rows = (data.get("resultList") or {}).get("result") or []
        items = _normalize_europepmc_rows(rows, force_source=source_tag, force_venue=server_name, force_preprint=True)
        if items:
            return items
    except HttpFetchError:
        pass

    return search_openalex(
        query,
        limit=limit,
        sort=sort,
        recent_years=recent_years,
        extra_filter=f"primary_location.source.id:{oa_source_id}",
        force_source=source_tag,
        force_venue=server_name,
        force_preprint=True,
    )


def search_biorxiv(query: str, limit: int = 15, sort: str = "relevance", recent_years: int | None = None) -> list[dict[str, Any]]:
    return _search_cshl_preprint(
        query=query,
        server_name="bioRxiv",
        source_tag="biorxiv",
        oa_source_id="S4306402567",
        limit=limit,
        sort=sort,
        recent_years=recent_years,
    )


def search_medrxiv(query: str, limit: int = 15, sort: str = "relevance", recent_years: int | None = None) -> list[dict[str, Any]]:
    return _search_cshl_preprint(
        query=query,
        server_name="medRxiv",
        source_tag="medrxiv",
        oa_source_id="S3005729997",
        limit=limit,
        sort=sort,
        recent_years=recent_years,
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
) -> list[dict[str, Any]]:
    seen_doi: dict[str, int] = {}
    seen_pmid: dict[str, int] = {}
    seen_arxiv: dict[str, int] = {}
    seen_title: dict[str, int] = {}
    merged: list[dict[str, Any]] = []

    for item in items:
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
            ex_formal = _is_formal_record(existing)
            it_formal = _is_formal_record(item)
            it_is_preprint_doi = _is_preprint_doi(item.get("doi", ""))

            for field in (
                "abstract", "tldr", "pmid", "pmcid", "arxiv_id",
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
        merged.append(item)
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
        merged.sort(key=lambda x: int(x.get("year") or 0), reverse=True)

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
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    unknown = [s for s in sources if s not in ALL_OPEN_SOURCES]
    if unknown:
        raise ValueError(f"Unknown source(s): {', '.join(unknown)}. Valid choices: {', '.join(ALL_OPEN_SOURCES)}")

    per_source_limit = max(5, min(25, limit))
    runners = {
        "pubmed": lambda: search_pubmed(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
        "europepmc": lambda: search_europepmc(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
        "openalex": lambda: search_openalex(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
        "crossref": lambda: search_crossref(
            query,
            limit=per_source_limit,
            sort=sort,
            recent_years=recent_years,
            include_no_abstract=include_no_abstract,
        ),
        "arxiv": lambda: search_arxiv(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
        "biorxiv": lambda: search_biorxiv(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
        "medrxiv": lambda: search_medrxiv(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
        "s2": lambda: search_s2(query, limit=per_source_limit, sort=sort, recent_years=recent_years),
    }
    raw_results: dict[str, list[dict[str, Any]]] = {}
    errors: dict[str, str] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(sources) or 1) as pool:
        future_map = {pool.submit(runners[src]): src for src in sources}
        for fut in concurrent.futures.as_completed(future_map):
            src = future_map[fut]
            try:
                raw_results[src] = fut.result()
            except Exception as exc:  # noqa: BLE001
                errors[src] = _redact_secrets(str(exc))
                raw_results[src] = []

    interleaved: list[dict[str, Any]] = []
    max_len = max((len(v) for v in raw_results.values()), default=0)
    for idx in range(max_len):
        for src in sources:
            lst = raw_results.get(src, [])
            if idx < len(lst):
                interleaved.append(lst[idx])

    deduped = _deduplicate_items(interleaved, limit=limit, abstract_chars=abstract_chars, sort=sort)
    meta = {
        "per_source_counts": {src: len(raw_results.get(src, [])) for src in sources},
        "source_errors": errors,
    }
    return deduped, meta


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
) -> tuple[dict[str, Any], int]:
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
            "error": f"Unknown source(s): {', '.join(unknown)}. Valid choices: {', '.join(ALL_OPEN_SOURCES)}",
        }
        return err_payload, 2

    backend_used = ""
    fallback_reasons: list[str] = []
    items: list[dict[str, Any]] = []
    open_meta: dict[str, Any] = {}
    warnings: list[str] = []

    # Tier 1: bohr-cli
    if backend in ("auto", "bohr"):
        if bohr_probe.get("ready"):
            try:
                items = search_bohr(
                    query,
                    bohr_bin=bohr_probe["bohr_bin"],
                    mode=mode,
                    limit=limit,
                    preference="English",
                    strip_proxy=bool(bohr_probe.get("strip_proxy")),
                )
                if recent_years and recent_years > 0:
                    min_yr = _rolling_cutoff_date(recent_years).year
                    items = [it for it in items if not it.get("year") or int(it["year"]) >= min_yr]
                items = _deduplicate_items(items, limit=limit, abstract_chars=abstract_chars, sort=sort)
                backend_used = "bohr"
            except Exception as exc:  # noqa: BLE001
                err_msg = _redact_secrets(str(exc))
                fallback_reasons.append(err_msg)
                if backend == "bohr":
                    return {
                        "ok": False,
                        "status": "bohr_failed",
                        "version": BEAR_VERSION,
                        "error": err_msg,
                        "bohr": bohr_probe,
                    }, 2
        else:
            err_msg = f"bohr status={bohr_probe.get('status')}: {bohr_probe.get('message', '')}".strip(": ")
            fallback_reasons.append(err_msg)
            if backend == "bohr":
                return {
                    "ok": False,
                    "status": bohr_probe.get("status", "bohr_unavailable"),
                    "version": BEAR_VERSION,
                    "error": err_msg,
                    "bohr": bohr_probe,
                }, 2

    # Tier 2: legacy sci CLI compatibility
    if not backend_used and backend in ("auto", "sci"):
        if sci_probe.get("ready"):
            try:
                items = search_sci_legacy(
                    query,
                    sci_bin=sci_probe["sci_bin"],
                    mode=mode,
                    limit=limit,
                )
                if recent_years and recent_years > 0:
                    min_yr = _rolling_cutoff_date(recent_years).year
                    items = [it for it in items if not it.get("year") or int(it["year"]) >= min_yr]
                items = _deduplicate_items(items, limit=limit, abstract_chars=abstract_chars, sort=sort)
                backend_used = "sci_legacy"
            except Exception as exc:  # noqa: BLE001
                err_msg = _redact_secrets(str(exc))
                fallback_reasons.append(err_msg)
                if backend == "sci":
                    return {
                        "ok": False,
                        "status": "sci_legacy_failed",
                        "version": BEAR_VERSION,
                        "error": err_msg,
                        "sci_legacy": sci_probe,
                    }, 2
        elif backend == "sci":
            err_msg = f"sci_legacy status={sci_probe.get('status')}"
            return {
                "ok": False,
                "status": sci_probe.get("status", "sci_legacy_unavailable"),
                "version": BEAR_VERSION,
                "error": err_msg,
                "sci_legacy": sci_probe,
            }, 2

    # When backend=auto uses primary CLI with --recent-years (e.g. bear-scoop -r), sweep preprints across bioRxiv/medRxiv/arXiv
    if backend == "auto" and backend_used in ("bohr", "sci_legacy") and recent_years and recent_years > 0:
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
            )
            if ppr_items:
                items = _deduplicate_items(items + ppr_items, limit=limit, abstract_chars=abstract_chars, sort=sort)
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

    # Tier 3: 8 open engines
    if not backend_used:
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
        )
        prefix_label = "open_fallback" if backend == "auto" else "open"
        active_srcs = [s for s in sources if open_meta.get("per_source_counts", {}).get(s, 0) > 0]
        backend_used = f"{prefix_label}({','.join(active_srcs or sources)})"

        # If S2 wasn't explicitly requested and has no API key, treat S2 HTTP 429 as an optional notice rather than partial failure
        src_errs = open_meta.get("source_errors") or {}
        if not explicit_sources and "s2" in src_errs and not _get_s2_key()[0] and "429" in src_errs["s2"]:
            note = src_errs.pop("s2")
            open_meta.setdefault("optional_notes", {})["s2"] = note

    # Assign stable item IDs (e.g. q1:1)
    for idx, it in enumerate(items, start=1):
        it["item_id"] = f"{query_id}:{idx}"

    src_errors = (open_meta or {}).get("source_errors") or {}
    optional_notes = (open_meta or {}).get("optional_notes") or {}
    if open_meta and len(items) == 0 and (len(src_errors) + len(optional_notes)) >= len(sources) and len(sources) > 0:
        overall_status = "all_failed"
        ok_flag = False
        exit_code = 3
    elif src_errors:
        overall_status = "partial"
        ok_flag = True
        exit_code = 0
    else:
        overall_status = "ok"
        ok_flag = True
        exit_code = 0

    fallback_reason = " | ".join(r for r in fallback_reasons if r)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_ms = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]
    safe_prefix = re.sub(r"[^a-zA-Z0-9_-]+", "_", prefix or query_id).strip("_") or "search"
    json_path = out_dir / f"{safe_prefix}-{ts_ms}.json"
    bib_path = out_dir / f"{safe_prefix}-{ts_ms}.bib"
    retrieved_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    active_tiers = {k: v.get("tier") for k, v in cred_probe["providers"].items()}
    result_doc = {
        "ok": ok_flag,
        "status": overall_status,
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": query_id,
        "query": query,
        "backend_used": backend_used,
        "bohr_status": bohr_probe.get("status"),
        "sci_legacy_status": sci_probe.get("status"),
        "fallback_reason": fallback_reason or None,
        "mode": mode if backend_used in ("bohr", "sci_legacy") else f"open:{sort}",
        "credential_tiers": active_tiers,
        "warnings": warnings,
        "count": len(items),
        "open_meta": open_meta or None,
        "items": items,
    }
    json_path.write_text(json.dumps(result_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    bib_entries = [it["bib"].strip() for it in items if it.get("bib")]
    bib_path.write_text("\n\n".join(bib_entries) + ("\n" if bib_entries else ""), encoding="utf-8")

    summary: dict[str, Any] = {
        "ok": ok_flag,
        "status": overall_status,
        "version": BEAR_VERSION,
        "retrieved_at": retrieved_at,
        "query_id": query_id,
        "query": query,
        "backend_used": backend_used,
        "bohr_status": bohr_probe.get("status"),
        "fallback_reason": fallback_reason or None,
        "credential_tiers": active_tiers,
        "warnings": warnings,
        "count": len(items),
        "json_file": str(json_path),
        "bib_file": str(bib_path),
        "open_meta": open_meta or None,
    }
    if digest_only:
        summary["digest"] = [
            {
                "item_id": it["item_id"],
                "title": it["title"],
                "year": it["year"],
                "doi": it["doi"],
                "source": it["source"],
                "citations": it["citations"],
                "snippet": _truncate_text(it["abstract"] or it["tldr"], 280)[0],
            }
            for it in items
        ]
    return summary, exit_code


def _show_items(raw_dir: Path, item_ids: list[str]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for jf in sorted(raw_dir.glob("*.json")):
        try:
            doc = json.loads(jf.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(doc, dict):
            continue
        for it in doc.get("items") or []:
            if not isinstance(it, dict):
                continue
            iid = it.get("item_id")
            if iid in item_ids:
                found[iid] = it
    return {"ok": True, "found": found, "missing": [i for i in item_ids if i not in found]}


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Unified literature search for bear-research-skills.")
    parser.add_argument("query", nargs="?", default="", help="Search query string.")
    parser.add_argument("--query-id", default="", help="Stable query ledger ID (e.g. q1; defaults to --prefix).")
    parser.add_argument(
        "--queries-file",
        default="",
        help="Path to JSON array of batch queries [{id, query, mode?, limit?, sources?, sort?, recent_years?}].",
    )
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
    parser.add_argument("--out", default="./bear-research-output/.raw", help="Output directory for raw .json and .bib files.")
    parser.add_argument("--prefix", default="search", help="Output filename prefix (default: search).")
    parser.add_argument("--digest", action="store_true", help="Include compact item digest in stdout summary.")
    parser.add_argument("--show", nargs="+", default=None, help="Print full item records (e.g. --show q1:1 q2:3) from --out dir.")
    parser.add_argument("--env-file", default=None, help="Optional extra .env file path to load API keys from.")
    parser.add_argument("--init-env", action="store_true", help="Safely initialize ~/.bear-research/.env without overwriting existing keys.")
    parser.add_argument("--check", action="store_true", help="Check bohr-cli, legacy sci, open-engine readiness, and configured API keys.")
    parser.add_argument("--onboarding", action="store_true", help="Force emitting first-run bohr-cli and API key onboarding guidance.")
    parser.add_argument("--reset-onboarding", action="store_true", help="Reset first-run onboarding state before running check.")
    parser.add_argument("--version", action="store_true", help="Print bear-research-skills script version.")

    args = parser.parse_args()

    if args.version:
        print(json.dumps({"ok": True, "version": BEAR_VERSION}))
        return 0

    if args.init_env:
        res = init_env_file(Path(args.env_file).expanduser() if args.env_file else None)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.show:
        print(json.dumps(_show_items(Path(args.out), args.show), ensure_ascii=False, indent=2))
        return 0

    loaded_files = load_credentials(args.env_file)
    need_bohr = args.check or args.backend in ("auto", "bohr")
    need_sci = args.check or args.backend in ("auto", "sci")
    bohr_probe = probe_bohr(mode=args.mode, use_cache=True) if need_bohr else {"installed": bool(shutil.which("bohr")), "ready": False, "status": "skipped"}
    sci_probe = probe_sci_legacy() if need_sci else {"installed": bool(shutil.which("sci")), "ready": False, "status": "skipped"}

    cred_probe = probe_credentials(loaded_files, bohr_probe, sci_probe)
    onboarding_info = evaluate_first_run_onboarding(
        bohr_probe,
        sci_probe,
        cred_probe,
        force_show=args.onboarding,
        reset=args.reset_onboarding,
    )
    recommended_open = _default_open_sources()

    if args.check:
        rec_backend = "bohr" if bohr_probe.get("ready") else ("sci_legacy" if sci_probe.get("ready") else "open_fallback")
        status = {
            "ok": True,
            "version": BEAR_VERSION,
            "first_run": onboarding_info["first_run"],
            "onboarding_notice": onboarding_info.get("notice"),
            "onboarding": onboarding_info,
            "bohr": bohr_probe,
            "sci_legacy": sci_probe,
            "recommended_backend": rec_backend,
            "recommended_open_sources": recommended_open,
            "all_supported_open_sources": ALL_OPEN_SOURCES,
            "credentials": cred_probe,
            "install_bohr_hint": 'npm install -g @dptech-corp/bohr-cli && bohr auth login --ak "<AccessKey>" (intro: https://www.bohrium.com/bohr-cli/intro | key: https://www.bohrium.com/settings/account)',
        }
        print(json.dumps(status, ensure_ascii=False, indent=2))
        return 0

    out_dir = Path(args.out)

    if args.queries_file:
        qfile = Path(args.queries_file)
        batch = json.loads(qfile.read_text(encoding="utf-8-sig"))
        if not isinstance(batch, list) or not batch:
            parser.error("--queries-file must contain a non-empty JSON array")
        summaries = []
        worst_code = 0
        for idx, entry in enumerate(batch, start=1):
            qid = _clean_text(entry.get("id")) or f"q{idx}"
            qtext = _clean_text(entry.get("query"))
            if not qtext:
                continue
            summary, code = _execute_single_query(
                query=qtext,
                query_id=qid,
                backend=entry.get("backend") or args.backend,
                sources_str=entry.get("sources") or args.sources,
                mode=entry.get("mode") or args.mode,
                limit=max(1, min(50, int(entry.get("limit") or args.limit))),
                recent_years=entry.get("recent_years") if entry.get("recent_years") is not None else args.recent_years,
                sort=entry.get("sort") or args.sort,
                out_dir=out_dir,
                prefix=qid,
                abstract_chars=args.abstract_chars,
                include_no_abstract=bool(entry.get("include_no_abstract", args.include_no_abstract)),
                bohr_probe=bohr_probe,
                sci_probe=sci_probe,
                cred_probe=cred_probe,
                recommended_open=recommended_open,
                digest_only=True,
            )
            summaries.append(summary)
            if code != 0:
                worst_code = code
        all_failed = bool(summaries) and all(not s.get("ok") for s in summaries)
        out_doc: dict[str, Any] = {
            "ok": not all_failed,
            "status": "all_failed" if all_failed else ("partial" if worst_code else "ok"),
            "version": BEAR_VERSION,
            "query_count": len(summaries),
            "queries": summaries,
        }
        if onboarding_info.get("notice"):
            out_doc["first_run"] = onboarding_info["first_run"]
            out_doc["onboarding_notice"] = onboarding_info["notice"]
        print(json.dumps(out_doc, ensure_ascii=False, indent=2))
        return 3 if all_failed else 0

    if not args.query.strip():
        parser.error("query is required unless --check, --init-env, --show, --version, or --queries-file is passed")

    qid = args.query_id.strip() or (re.sub(r"[^a-zA-Z0-9_-]+", "_", args.prefix).strip("_") or "q1")
    summary, exit_code = _execute_single_query(
        query=args.query.strip(),
        query_id=qid,
        backend=args.backend,
        sources_str=args.sources,
        mode=args.mode,
        limit=max(1, min(50, args.limit)),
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
    )
    if onboarding_info.get("notice"):
        summary["first_run"] = onboarding_info["first_run"]
        summary["onboarding_notice"] = onboarding_info["notice"]
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
