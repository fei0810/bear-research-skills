# Maintainer Guide (bear-research-skills)

- **Single Source of Truth**: Shared scripts (`bear_search.py`, `bear_evolve.py`, `bear_render.py`) and shared specs (`search-backends.md`, `output-system.md`) live in `shared/` and are mirrored into all 9 execution `skills/bear-*/` directories (`SKILL_NAMES`) by `scripts/sync_shared.py`.
- **Lightweight Router (`skills/bear-research/`)**: `skills/bear-research/` (`ROUTER_SKILL`) is a lightweight triage/routing entry point containing only `SKILL.md` (no mirrored `scripts/` or `references/`). `scripts/sync_shared.py --check` enforces its frontmatter, `< 500`-line cap, absence of `scripts/`/`references/`, and routing coverage of all 9 execution skills.
- **Sync & Verify**: After any change under `shared/`, `skills/bear-*/SKILL.md`, `plugin.json`, `marketplace.json`, or `README.md`, run:
  ```bash
  python3 scripts/sync_shared.py --sync
  python3 scripts/sync_shared.py --check
  ```
- **Hard Conventions**:
  1. Never edit mirrored copies inside the 9 execution skills' `scripts/` or `references/` directly — edit `shared/` and run `--sync`.
  2. Never introduce legacy brand terms in user docs/manifests outside `CHANGELOG.md` and the `## 版本更新说明` section of `README.md` (`--check` enforces this).
  3. Keep `bear_search.py`, `bear_evolve.py`, and `bear_render.py` pure Python 3 standard library (zero pip dependencies) and preserve English-query discipline across all 9 execution skills.
