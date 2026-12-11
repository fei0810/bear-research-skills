# Maintainer Guide (bear-research-skills)

- **Single Source of Truth**: Shared scripts (`bear_search.py`, `bear_evolve.py`, `bear_render.py`) and shared specs (`search-backends.md`, `output-system.md`) live in `shared/` and are mirrored into all 9 `skills/bear-*/` directories by `scripts/sync_shared.py`.
- **Sync & Verify**: After any change under `shared/`, `skills/bear-*/SKILL.md`, `plugin.json`, `marketplace.json`, or `README.md`, run:
  ```bash
  python3 scripts/sync_shared.py --sync
  python3 scripts/sync_shared.py --check
  ```
- **Hard Conventions**:
  1. Never edit copies inside `skills/bear-*/scripts/` or `skills/bear-*/references/` directly — edit `shared/` and run `--sync`.
  2. Never introduce legacy brand terms in user docs/manifests outside `CHANGELOG.md` and the `## 版本更新说明` section of `README.md` (`--check` enforces this).
  3. Keep `bear_search.py`, `bear_evolve.py`, and `bear_render.py` pure Python 3 standard library (zero pip dependencies) and preserve English-query discipline across all 9 skills.
