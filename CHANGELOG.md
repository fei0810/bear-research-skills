# Changelog

## v1.1.0 (2026-12-07)

- **Retrieval Backend Migration**: Migrated the primary recommended CLI from legacy `scimaster-cli` (`sci`) to **Bohr-CLI** (`@dptech-corp/bohr-cli`, <https://www.bohrium.com/bohr-cli/intro>), while keeping legacy `sci` CLI compatibility as Tier 2 for existing users.
- **Progressive Multi-Round Deep Retrieval**: Rebuilt iterative 2–3 round retrieval guidance (`queries_r1.json` -> `queries_r2.json` -> `queries_r3.json`) with terminology snowballing, `bohr-cli` `ultra_low -> low -> mid` mode escalation, full-abstract `--show` inspection, and causal round separation across `bear-propose`, `bear-onboard`, and `bear-review`.
- **8 Open & Preprint Engines + Key Acceleration**: Added automatic Tier 3 concurrent fallback across `pubmed`, `europepmc`, `openalex`, `crossref`, `arxiv`, `biorxiv`, `medrxiv`, and `s2` (Semantic Scholar), plus automatic `biorxiv + medrxiv + arxiv` preprint sweep whenever `--recent-years` is used with `bohr-cli`. Includes optional personal key detection (`~/.bear-research/.env`, `~/.env`, process env) and `--init-env` template bootstrapping (`OPENALEX_API_KEY`, `NCBI_API_KEY`, `S2_API_KEY`, `CROSSREF_MAILTO`).
- **English Academic Query Scope**: Standardized query normalization so both Chinese and English prompts dispatch concise 3–6 English scholarly keywords for international literature search.
- **Deterministic Rendering Engine (`shared/scripts/bear_render.py`)**: Replaced LLM hand-coded HTML with deterministic pure-stdlib SVG/HTML/Markdown/BibTeX generation (unified `report.html` output, collision-free radar and constellation maps, timeline spine, 5×3 counter matrix, dual light/dark themes, and bilingual abstract preservation bound strictly to `.raw/*.json`).
- **SSoT & Skill Simplification**: Consolidated shared scripts/references under `shared/` managed by `scripts/sync_shared.py`, simplified all 8 `SKILL.md` prompts via Occam's Razor, and aligned SPDX manifest metadata (`CC-BY-NC-SA-4.0`).

## v1.0.0

- Initial release of 5 atomic literature skills (`bear-support`, `bear-counter`, `bear-scoop`, `bear-map`, `bear-trace`) and 3 combined workflows (`bear-review`, `bear-onboard`, `bear-propose`).
