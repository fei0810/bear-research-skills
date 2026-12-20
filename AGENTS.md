# Maintainer Guide (bear-research-skills)

- **Single Source of Truth**: Shared scripts (`bear_search.py`, `bear_evolve.py`, `bear_render.py`) and shared specs (`search-backends.md`, `output-system.md`) live in `shared/` and are mirrored into all 9 execution `skills/bear-*/` directories (`SKILL_NAMES`) by `scripts/sync_shared.py`.
- **Lightweight Router (`skills/bear-research/`)**: `skills/bear-research/` (`ROUTER_SKILL`) is a triage and routing entry point containing only `SKILL.md` (no mirrored `scripts/` or `references/`). `scripts/sync_shared.py --check` enforces its frontmatter, `< 500`-line cap, absence of `scripts/` and `references/`, and routing coverage of all 9 execution skills.
- **Exact Commands**:
  - Sync shared assets and clean build/OS artifacts: `python3 -B scripts/sync_shared.py --sync`
  - Run full offline verification gate (tamper guard, sync check, Python tests, zip pack, `npm test`): `bash scripts/check.sh`
  - Force the host `dsh` CLI integration test instead of skipping when `dsh` is absent: `REQUIRE_DSH_CLI=1 npm test`
- **Hard Conventions**:
  1. Never edit mirrored copies inside the 9 execution skills' `scripts/` or `references/` directly, because `scripts/sync_shared.py --sync` overwrites them from `shared/`.
  2. Never introduce legacy brand terms outside `CHANGELOG.md` and the `## 版本更新说明` section of `README.md`, and never use middle separator dots (`U+00B7` and look-alikes) in user docs, manifests, or distributed sources (`sync_shared.py --check` and `dsh/test/release.test.mjs` fail on them).
  3. Keep `bear_search.py`, `bear_evolve.py`, and `bear_render.py` pure Python 3.9+ standard library (zero pip dependencies) with `sys.dont_write_bytecode = True` before sibling imports, because global skill symlinks point into the package tree and `__pycache__` breaks `--check`; preserve English-query discipline across all 9 execution skills.
  4. Keep `"private": true` in root `package.json`: it blocks accidental `npm publish` from the repo root, while `dsh/pack.mjs` strips `private` and `scripts` only inside the staged 65-file `@insightpaper/dsh-bear-research` tarball.
  5. `AGENTS.md` is the canonical instruction file and `CLAUDE.md` is a relative symlink to `AGENTS.md` (Windows contributors should enable `git config core.symlinks true` before checkout so the symlink resolves cleanly). Do not modify or bypass paths listed in `scripts/protected-paths.txt` without explicit human review.
