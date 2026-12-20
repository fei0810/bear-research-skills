#!/usr/bin/env python3
"""Synchronize shared scripts/references across all 9 execution bear-* skills and validate repo invariants."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SHARED_DIR = ROOT / "shared"
SKILLS_DIR = ROOT / "skills"
ROUTER_SKILL = "bear-research"
SKILL_NAMES = [
    "bear-support",
    "bear-counter",
    "bear-scoop",
    "bear-map",
    "bear-trace",
    "bear-review",
    "bear-onboard",
    "bear-propose",
    "bear-paper-evolve",
]
MANIFEST_PAIRS = [
    (ROOT / "plugin.json", ROOT / ".claude-plugin" / "plugin.json"),
    (ROOT / "marketplace.json", ROOT / ".claude-plugin" / "marketplace.json"),
]
FORBIDDEN_GLOBAL = (
    "scimaster.bohrium.com",
    "vibe-write",
    "跳转企业",
    "企业sso",
    "外部学员",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _clean_bytecode_and_os_artifacts() -> None:
    for watch_root in (SHARED_DIR, SKILLS_DIR):
        if not watch_root.exists():
            continue
        candidates = sorted(
            (
                p
                for p in watch_root.rglob("*")
                if p.name == "__pycache__" or p.suffix in (".pyc", ".pyo") or p.name == ".DS_Store"
            ),
            key=lambda p: len(p.parts),
            reverse=True,
        )
        for p in candidates:
            if not p.exists() and not p.is_symlink():
                continue
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)


def sync_all() -> None:
    _clean_bytecode_and_os_artifacts()
    src_scripts = sorted(p for p in (SHARED_DIR / "scripts").glob("*.py") if p.is_file())
    src_refs = sorted(p for p in (SHARED_DIR / "references").glob("*.md") if p.is_file())
    valid_script_names = {p.name for p in src_scripts}
    valid_ref_names = {p.name for p in src_refs}

    for skill in SKILL_NAMES:
        sdir = SKILLS_DIR / skill
        dst_scripts = sdir / "scripts"
        dst_refs = sdir / "references"
        dst_scripts.mkdir(parents=True, exist_ok=True)
        dst_refs.mkdir(parents=True, exist_ok=True)

        for old in dst_scripts.iterdir():
            if old.name not in valid_script_names:
                if old.is_dir() and not old.is_symlink():
                    shutil.rmtree(old)
                else:
                    old.unlink()
        for old in dst_refs.iterdir():
            if old.name not in valid_ref_names:
                if old.is_dir() and not old.is_symlink():
                    shutil.rmtree(old)
                else:
                    old.unlink()

        for src in src_scripts:
            dst = dst_scripts / src.name
            shutil.copy2(src, dst)
            dst.chmod(0o755)
        for src in src_refs:
            shutil.copy2(src, dst_refs / src.name)

    for src, dst in MANIFEST_PAIRS:
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    print(f"Synced {len(src_scripts)} scripts and {len(src_refs)} references into {len(SKILL_NAMES)} execution skills.")


SEPARATOR_DOTS = tuple(map(chr, (0x00B7, 0x2022, 0x2027, 0x2219, 0x30FB)))


def _readme_outside_changelog(text: str) -> str:
    marker = "## 版本更新说明"
    idx = text.find(marker)
    if idx == -1:
        return text
    before = text[:idx]
    rest = text[idx + len(marker):]
    next_h2 = re.search(r"\n## ", rest)
    after = rest[next_h2.start():] if next_h2 else ""
    return before + after


EXPECTED_LICENSE = "MIT AND CC-BY-NC-SA-4.0"


def _read_canonical_version(errors: list[str]) -> str:
    search_py = SHARED_DIR / "scripts" / "bear_search.py"
    evolve_py = SHARED_DIR / "scripts" / "bear_evolve.py"
    render_py = SHARED_DIR / "scripts" / "bear_render.py"
    m_search = re.search(r'(?m)^BEAR_VERSION\s*=\s*"([^"]+)"', search_py.read_text(encoding="utf-8"))
    if not m_search:
        errors.append(f"Missing BEAR_VERSION in {search_py}")
        return ""
    ver = m_search.group(1)
    for derived in (evolve_py, render_py):
        text = derived.read_text(encoding="utf-8")
        if "BEAR_VERSION = bs.BEAR_VERSION" in text:
            continue
        m_drv = re.search(r'(?m)^BEAR_VERSION\s*=\s*"([^"]+)"', text)
        if not m_drv or m_drv.group(1) != ver:
            errors.append(f"BEAR_VERSION mismatch in {derived} (expected '{ver}')")
    return ver


def _validate_skill_md(
    skill: str, skill_md: Path, errors: list[str], expected_version: str = ""
) -> tuple[str, str] | None:
    if not skill_md.is_file():
        errors.append(f"Missing SKILL.md in {skill_md.parent}")
        return None
    skill_text = skill_md.read_text(encoding="utf-8")
    if "scimaster" in skill_text.lower():
        errors.append(f"Forbidden 'scimaster' mention in {skill_md}")

    # Agent Skills specification checks (frontmatter, line cap)
    skill_lines = skill_text.splitlines()
    if len(skill_lines) >= 500:
        errors.append(f"SKILL.md exceeds 500-line soft cap ({len(skill_lines)} lines): {skill_md}")
    fm_match = re.match(r"^---\n(.*?)\n---\n", skill_text, flags=re.DOTALL)
    body_text = skill_text
    if not fm_match:
        errors.append(f"Missing YAML frontmatter block in {skill_md}")
    else:
        fm = fm_match.group(1)
        body_text = skill_text[fm_match.end():]
        for req_key in ("name:", "description:", "license:", "compatibility:", "metadata:"):
            if req_key not in fm:
                errors.append(f"Missing '{req_key.rstrip(':')}' frontmatter field in {skill_md}")
        name_m = re.search(r"(?m)^name:\s*(\S+)\s*$", fm)
        if not name_m or name_m.group(1) != skill:
            errors.append(f"Frontmatter name mismatch in {skill_md} (expected '{skill}')")
        elif not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}[a-z0-9]?", name_m.group(1)):
            errors.append(f"Invalid Agent Skills name format in {skill_md}: {name_m.group(1)}")
        lic_m = re.search(r'(?m)^license:\s*"?([^\n"]+)"?\s*$', fm)
        if not lic_m or lic_m.group(1).strip() != EXPECTED_LICENSE:
            errors.append(f"Frontmatter license mismatch in {skill_md} (expected '{EXPECTED_LICENSE}')")
        if expected_version:
            ver_m = re.search(r'(?m)^\s+version:\s*"?([^"\n]+)"?\s*$', fm)
            if not ver_m or ver_m.group(1).strip() != expected_version:
                errors.append(f"Frontmatter version mismatch in {skill_md} (expected '{expected_version}')")
    return skill_text, body_text


def check_all() -> int:
    errors: list[str] = []
    expected_version = _read_canonical_version(errors)
    license_file = ROOT / "LICENSE"
    if not license_file.is_file():
        errors.append(f"Missing LICENSE file at {license_file}")

    # Cleanliness check: reject __pycache__, .pyc/.pyo, and .DS_Store under shared/ and skills/
    for watch_root in (SHARED_DIR, SKILLS_DIR):
        for p in watch_root.rglob("*"):
            if p.name == "__pycache__" or p.suffix in (".pyc", ".pyo") or p.name == ".DS_Store":
                errors.append(f"Forbidden build/OS artifact in package tree: {p}")

    src_scripts = sorted(p for p in (SHARED_DIR / "scripts").glob("*.py") if p.is_file())
    src_refs = sorted(p for p in (SHARED_DIR / "references").glob("*.md") if p.is_file())
    valid_script_names = {p.name for p in src_scripts}
    valid_ref_names = {p.name for p in src_refs}

    for skill in SKILL_NAMES:
        sdir = SKILLS_DIR / skill
        skill_md = sdir / "SKILL.md"
        parsed = _validate_skill_md(skill, skill_md, errors, expected_version=expected_version)
        if parsed is None:
            continue
        skill_text, _ = parsed
        for req_link in ("(references/search-backends.md)", "(references/output-system.md)"):
            if req_link not in skill_text:
                errors.append(f"Missing clickable relative link {req_link} in {skill_md}")

        dst_scripts_dir = sdir / "scripts"
        if dst_scripts_dir.is_dir():
            for existing in dst_scripts_dir.iterdir():
                if existing.name not in valid_script_names:
                    errors.append(f"Stray non-mirrored file in scripts/: {existing}")
        dst_refs_dir = sdir / "references"
        if dst_refs_dir.is_dir():
            for existing in dst_refs_dir.iterdir():
                if existing.name not in valid_ref_names:
                    errors.append(f"Stray non-mirrored file in references/: {existing}")

        for src in src_scripts:
            dst = sdir / "scripts" / src.name
            if not dst.is_file() or _sha256(dst) != _sha256(src):
                errors.append(f"Script drift: {dst} differs from {src}")
            elif not os.access(dst, os.X_OK):
                errors.append(f"Script is not executable (+x): {dst}")
            elif "# /// script" not in dst.read_text(encoding="utf-8")[:200]:
                errors.append(f"Missing PEP 723 inline metadata block in {dst}")
        for src in src_refs:
            dst = sdir / "references" / src.name
            if not dst.is_file() or _sha256(dst) != _sha256(src):
                errors.append(f"Reference drift: {dst} differs from {src}")

    # Lightweight router skill validation (no mirrored shared scripts/references)
    router_dir = SKILLS_DIR / ROUTER_SKILL
    router_md = router_dir / "SKILL.md"
    router_parsed = _validate_skill_md(ROUTER_SKILL, router_md, errors, expected_version=expected_version)
    if router_parsed is not None:
        _, router_body = router_parsed
        for target_skill in SKILL_NAMES:
            if not re.search(rf"(?<![a-z0-9-]){re.escape(target_skill)}(?![a-z0-9-])", router_body):
                errors.append(f"Router SKILL.md missing reference to '{target_skill}': {router_md}")
    for forbidden_subdir in ("scripts", "references"):
        sub = router_dir / forbidden_subdir
        if sub.exists():
            errors.append(f"Router skill '{ROUTER_SKILL}' must not contain {forbidden_subdir}/: {sub}")

    for ref in src_refs:
        if "scimaster" in ref.read_text(encoding="utf-8").lower():
            errors.append(f"Forbidden 'scimaster' mention in {ref}")

    render_py = SHARED_DIR / "scripts" / "bear_render.py"
    if "scimaster" in render_py.read_text(encoding="utf-8").lower():
        errors.append(f"Forbidden 'scimaster' mention in {render_py}")

    agents_md = ROOT / "AGENTS.md"
    claude_md = ROOT / "CLAUDE.md"
    if not agents_md.is_file() or agents_md.is_symlink():
        errors.append("Missing canonical AGENTS.md (must be a regular file, not a symlink)")
    if claude_md.is_symlink():
        target = os.readlink(claude_md)
        if target != "AGENTS.md" or not agents_md.is_file() or claude_md.resolve() != agents_md.resolve():
            errors.append(f"CLAUDE.md symlink must point directly to AGENTS.md (got '{target}')")
    elif claude_md.is_file():
        if os.name == "nt" and claude_md.read_text(encoding="utf-8").strip() == "AGENTS.md":
            pass
        else:
            errors.append("CLAUDE.md must be a relative symlink to AGENTS.md")
    else:
        errors.append("Missing CLAUDE.md symlink pointing to AGENTS.md")

    for doc_path in (agents_md, claude_md):
        if doc_path.is_file() and "scimaster" in doc_path.read_text(encoding="utf-8").lower():
            errors.append(f"Forbidden 'scimaster' mention in {doc_path.name}")

    readme = ROOT / "README.md"
    if readme.is_file():
        outside = _readme_outside_changelog(readme.read_text(encoding="utf-8"))
        if "scimaster" in outside.lower():
            errors.append("Forbidden 'scimaster' mention in README.md outside '## 版本更新说明'")

    for src, dst in MANIFEST_PAIRS:
        if not src.is_file() or not dst.is_file():
            errors.append(f"Missing manifest pair: {src} / {dst}")
            continue
        try:
            obj_src = json.loads(src.read_text(encoding="utf-8"))
            json.loads(dst.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {src}/{dst}: {exc}")
            continue
        if _sha256(src) != _sha256(dst):
            errors.append(f"Manifest drift: {dst} differs from {src}")
        raw_text = src.read_text(encoding="utf-8").lower()
        if "scimaster" in raw_text:
            errors.append(f"Forbidden 'scimaster' mention in {src}")
        if src.name == "plugin.json":
            if obj_src.get("license") != EXPECTED_LICENSE:
                errors.append(f"Invalid license in {src}: expected '{EXPECTED_LICENSE}', got '{obj_src.get('license')}'")
            if expected_version and obj_src.get("version") != expected_version:
                errors.append(f"Version mismatch in {src}: expected '{expected_version}', got '{obj_src.get('version')}'")
        elif src.name == "marketplace.json":
            plugins_list = obj_src.get("plugins") or []
            if not isinstance(plugins_list, list) or not plugins_list:
                errors.append(f"Missing plugins array in {src}")
            elif expected_version:
                for p_entry in plugins_list:
                    if not isinstance(p_entry, dict) or p_entry.get("version") != expected_version:
                        errors.append(f"Version mismatch in {src} plugin entry: expected '{expected_version}'")

    # Global forbidden strings check across docs & skills
    scan_targets = [
        ROOT / "README.md",
        ROOT / "AGENTS.md",
        ROOT / "CLAUDE.md",
        SKILLS_DIR / ROUTER_SKILL / "SKILL.md",
        *[SKILLS_DIR / s / "SKILL.md" for s in SKILL_NAMES],
        *src_refs,
    ]
    for path in scan_targets:
        if not path.is_file():
            continue
        low = path.read_text(encoding="utf-8").lower()
        for bad in FORBIDDEN_GLOBAL:
            if bad in low:
                errors.append(f"Forbidden phrase '{bad}' in {path}")

    # User-facing output and docs never use separator dots (U+00B7 and look-alikes).
    for path in [*scan_targets, *src_scripts, *sorted((ROOT / "docs").rglob("*.md")), *sorted((ROOT / "docs").rglob("*.html")),
                 *[src for src, _ in MANIFEST_PAIRS]]:
        if path.is_file() and any(ch in path.read_text(encoding="utf-8") for ch in SEPARATOR_DOTS):
            errors.append(f"Forbidden separator dot in {path}")

    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return 1
    print(
        f"[PASS] All {len(SKILL_NAMES)} execution skills, {ROUTER_SKILL} router skill, "
        f"shared scripts/references, and manifests verified cleanly."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync shared assets and verify bear-research-skills parity.")
    parser.add_argument("--sync", action="store_true", help="Copy shared assets to all 9 execution skills and sync plugin manifests.")
    parser.add_argument("--check", action="store_true", help="Verify parity, JSON syntax, and documentation constraints.")
    args = parser.parse_args()
    if not args.sync and not args.check:
        args.check = True
    if args.sync:
        sync_all()
    if args.check:
        return check_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
