# Changelog

## v1.1.0 (2026-12-07)

- **Retrieval Backend Migration**: Migrated the primary recommended CLI from legacy `scimaster-cli` (`sci`) to **Bohr-CLI** (`@dptech-corp/bohr-cli`, <https://www.bohrium.com/bohr-cli/intro>), while keeping legacy `sci` CLI compatibility as Tier 2 for existing users.
- **Progressive Multi-Round Deep Retrieval**: Rebuilt iterative 2–3 round retrieval guidance (`queries_r1.json` -> `queries_r2.json` -> `queries_r3.json`) with terminology snowballing, `bohr-cli` `ultra_low -> low -> mid` mode escalation, full-abstract `--show` inspection, and causal round separation across `bear-propose`, `bear-onboard`, and `bear-review`.
- **8 Open & Preprint Engines + Key Acceleration**: Added automatic Tier 3 concurrent fallback across `pubmed`, `europepmc`, `openalex`, `crossref`, `arxiv`, `biorxiv`, `medrxiv`, and `s2` (Semantic Scholar), plus automatic `biorxiv + medrxiv + arxiv` preprint sweep whenever `--recent-years` is used with `bohr-cli`. Includes optional personal key detection (`~/.bear-research/.env`, `~/.env`, process env) and `--init-env` template bootstrapping (`OPENALEX_API_KEY`, `NCBI_API_KEY`, `S2_API_KEY`, `CROSSREF_MAILTO`).
- **English Academic Query Scope**: Standardized query normalization so both Chinese and English prompts dispatch concise 3–6 English scholarly keywords for international literature search.
- **Deterministic Deep-Report Rendering Engine (`shared/scripts/bear_render.py`)**: Replaced shallow summaries with a deterministic pure-stdlib deep-report generator producing matching rich `report.html` and 8-section `report.md` outputs alongside `references.bib`. Includes skill-specific SVG visuals (collision radar, capsule constellation map, timeline spine, 5×3 counter matrix), **Executive Thematic Synthesis (`synthesis.overview` & `themes`)**, default-expanded **Per-Paper Reading Breakdowns (`study_design`, `key_findings`, `implication`, preprint pill, collapsible Original Abstract)**, prioritized **Action Playbooks (`actions` with steps)**, **Future Research Directions (`research_directions`)**, and strict `--lint` richness gates (`--allow-minimal` opt-out).
- **SSoT & Skill Simplification**: Consolidated shared scripts/references under `shared/` managed by `scripts/sync_shared.py`, simplified all 8 `SKILL.md` prompts via Occam's Razor, and aligned SPDX manifest metadata (`CC-BY-NC-SA-4.0`).

## v1.0.0

- Initial release of 5 atomic literature skills (`bear-support`, `bear-counter`, `bear-scoop`, `bear-map`, `bear-trace`) and 3 combined workflows (`bear-review`, `bear-onboard`, `bear-propose`).
