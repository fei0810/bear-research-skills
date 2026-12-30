# Changelog

Bear Research for DSH and Bear Research Skills are versioned separately. DSH 0.6.2 bundles Skills 1.5.2.

## [DSH 0.6.2](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.6.2) and [Skills 1.5.2](https://github.com/fei0810/bear-research-skills/releases/tag/v1.5.2) (2026-12-30)

* Support both session-relative and location-based workspace file APIs, including Blob reads on DSH 0.4. Verify that plugin installation and removal preserve the host's own default mode.
* Preserve comparisons in search abstracts and follow-up excerpts. Reserve room for each original abstract within the existing limits and identify missing abstracts and AI summaries.
* Check explicit sample counts against each paper's abstract and flag mismatched follow-up times and endpoints in noninferiority claims. These checks do not establish that a paper supports every interpretation.

## [DSH 0.6.1](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.6.1) and [Skills 1.5.1](https://github.com/fei0810/bear-research-skills/releases/tag/v1.5.1) (2026-12-22)

- **`bear_search.py` retrieval, batching and digest**:
  - Added repeatable `--q` inline batching, flexible `--queries-file` parsing with strict `query_id` validation, `--snowball` 1-hop citation expansion (OpenAlex `referenced_works` and `cites:`, PubMed `elink` fallback), and independent index-family RRF consensus ranking.
  - Added safe public HTTPS GET disk caching (`--no-cache` and `--check` bypass), gzip compression, 64 KiB streaming byte/decompression caps, Bohr probe caching with `--interval 1s` fallback, concurrent `--recent-years` preprint sweeps, combined CSHL Europe PMC PPR queries, and default skipping of `s2` when no `S2_API_KEY` is configured.
  - Enriched `--digest` with venue, first author, publication date, preprint flags, IDs, `abstract_truncated`, and opening plus `Results/Conclusions` smart snippets; hoisted `credential_tiers` once per batch and folded duplicate digest items with `duplicate_of`.
  - Fixed `_execute_single_query` early-return 4-tuple packing, added `10.64898/` preprint detection, and enforced exact-ID precedence plus cross-file ambiguity checks in `_show_items`.
- **`bear_evolve.py` accuracy and safety**:
  - Fixed Crossref `include_mailto_ua` forwarding, added DOI mismatch rejection (`id_mismatch`), and gated `is_formal` so `posted-content` preprints are never promoted to `published_confirmed`.
  - Added direct `fetch_openreview_forum_by_id` with deterministic miss caching, `include_v1=bool(deep_diff)`, bounded TeX bundle extraction (200 members / 3 MiB per file / 12 MiB total), normalized structural diffs (subfigure filtering, `Figure/Fig` and ref-key normalization, non-comparable refs zeroed, false `has_fulltext_both` delta removed), `naacl`/`aistats`/`uai`/`corl` and acronym protection in `_build_evolve_bib`, already-formal entry skipping in `--bib`, `10.64898/` preprint detection, and supervisor `stderr` reporting (`worker_error`).
- **`bear_render.py` validation, prose fixes and atomic publishing**:
  - Added `--fix` to normalize narrative em-dashes, stray prose `U+00B7` separators, and common typos without mutating raw paper metadata; calibrated STE prose lint (keeping `品牌势能` and final `——` blocking, softening colliding science terms/typos/cliches/long sentences to warnings, and checking `lang` by document-wide CJK ratio) and scaled richness thresholds for `<=2` distinct papers.
  - Completed `[E*]` citation closure across `study_design`, `key_findings`, `evolve`, `map`, `trace`, `hubs`, and `scoop`; enforced full 4-axis `axes` validation; prevented `#N` short aliases from colliding with exact `item_id`s; unioned `run_ledger.json` `query_records`; used exact `attempt_id` attribution; rendered Markdown in a single pass; minified Section 8 JSON; and omitted redundant `queries` from `_init_spec_skeleton`.
  - Hardened two-phase release publishing to flip `.current_release.json` last and automatically prune superseded `.releases/` snapshots matching `_RELEASE_ID_RE`, and added symlink/traversal checks plus `.publish.lock` to `--verify-output` and `--recover-output`.
- **DSH plugin follow-up context and report center**:
  - Raised `bear_lookup` `abstractText` cap from 1,050 to 3,500 chars with `abstract_truncated`, added self-contained `evidenceContext()` attaching verified Section 6 cards and abstract excerpts (2,200 chars/paper, 5,500 total) to follow-up drafts, raised `cordis.patch.yml` `--abstract-chars` to 2,500 and `tool-result-pruner` to `65536/45056/16384`.
  - Added a single 25ms retry on transient `'damaged'` reads during concurrent pointer flips in `dsh/report-data.mjs`, and changed `returnToReport` in `dsh/report-center.mjs` to resolve by directory (`expected.dir`) so updated reports open the latest valid version directly.

## [DSH 0.6.0](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.6.0) and [Skills 1.5.0](https://github.com/fei0810/bear-research-skills/releases/tag/v1.5.0) (2026-12-18)

正文引用改用普通数字编号，如 `[1, 2]`。每个数字都能跳到对应文献，段落下方不再重复显示引用色块。Markdown 使用相同编号。

论文版本追踪首次付费时确认一次，DSH 和独立 Skills 共用授权。可随时撤销，单次任务仍可指定仅用公开来源。旧版的单次确认不会自动转换为长期授权。

- Show plain numbered references in HTML and Markdown. Keep individual source links and the stable IDs used by follow-up questions.
- Request durable local approval before the first paid lookup. Both distributions share the decision for Exa and Parallel. Revocation keeps the keys. Public-only runs and per-run limits still apply.

## [DSH 0.5.0](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.5.0) and [Skills 1.4.0](https://github.com/fei0810/bear-research-skills/releases/tag/v1.4.0) (2026-12-18)

- Manage seven retrieval settings in DSH separately from model credentials. Updated standalone skills read the same local settings. Environment variables and explicit environment files retain priority.
- Disable paid paper tracking by default. The shared transport requires local confirmation before each Exa or Parallel request, including retries. Cancellation, timeout and unavailable dialogs stop further paid attempts for that run. Added a provider filter and confirmation history without key values.
- Show credential sources in read-only checks, avoid creating templates on startup and preserve public search when private settings are unavailable. Improved rendering for multiple evidence labels while retaining older report previews.
- Update standalone installations separately. Earlier releases do not gain the new protections from installing the DSH plugin.

## [DSH 0.4.1](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.4.1) (2026-12-18)

- Fixed lost references when selected HTML included a citation immediately after letters, numbers or another reference. Complete labels are bracketed in the editable draft. Up to three uniquely matched titles and available DOIs are attached from the current report.
- Updated the discussion instructions to favor short answers and require evidence for numbers, denominators, units and adjustment claims. The model may still make mistakes.
- Added [plugin sources](dsh/), [setup instructions](dsh/README.md) and separate guidance for model and literature search credentials to the main branch. Existing DSH users can install the new archive with the same offline command.

## [DSH 0.4.0](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.4.0) (2026-12-18)

- First public plugin for DeepSeek Harness Desktop and Web. Added the research toolbar, report center, selection-based questions, editable drafts and a return to the reading position.
- Report discussions can issue at most one Europe PMC query per turn. They cannot invoke report skills or write workspace files. New research starts in a separate session when the user sends a question.

## v1.3.0 (2026-12-15)

- **Hard Execution Budgets, Process Supervision & Read-Only `--check` (`shared/scripts/bear_search.py`, `shared/scripts/bear_evolve.py`)**:
  - Added OS process-group wall-clock supervisors (`Popen(..., start_new_session=True)` / `CREATE_NEW_PROCESS_GROUP` + tree teardown) with inner cooperative `deadline` propagation, global source semaphore (`_GLOBAL_SOURCE_SEM`), and per-round/cross-round limits (`--max-queries 8`, `--time-budget 180.0`, `--workers 3`, `--max-total-queries 10`, `--max-total-time 360.0` via file-locked `.raw/run_ledger.json`).
  - Made `bear_search.py --check` strictly read-only (`use_cache=False`, `allow_auto_login=False`, `read_only=True`; conflicts with `--init-env`/`--reset-onboarding`).
  - Moved CJK query validation before probe/network I/O (`exit 2`, unless `--allow-cjk`) and unified `--recent-years` filtering across `bohr`, `sci_legacy`, `open_sources`, bioRxiv DOI direct lookup, and post-preprint merges (dropping undated records unless a valid non-future arXiv `YYMM.xxxxx` ID exists).
  - Replaced `_escape_bib` with a single-pass regex translator eliminating `\textbackslash\{\}` double-escaping.
- **`bear_evolve.py` Reliability, Paid Ledger & No-Fabrication Guarantees**:
  - Thread-safe + file-locked `PaidBudgetTracker` (`paid_budget_ledger.json`) reserving budget BEFORE every HTTP POST (including failover attempts) and deduplicating across `--resume`.
  - Refactored `resolve_papers` to 1:1 indexed slots (`verified` / `not_found` / `unverified_network_failed` / `budget_exceeded` / `skipped_max_targets`), atomic checkpoints (`evolve_checkpoint.json`), strict status precedence (`all_failed` exit 3 > `budget_exceeded` > `partial` > `ok`), and zero fabrication of `preprint_only`/BibTeX when all metadata sources failed.
  - Preserved original `.bib` and watchlist snapshot/`last_checked_at` when refresh targets fail or hit limits.
- **Strict 9-Skill Rendering Gates, Spec Scaffolding & Two-Phase Atomic Release (`shared/scripts/bear_render.py`)**:
  - Enforced raw record isolation (`record_type: "bear_search_result" | "bear_evolve_result"`), ambiguous reference blocking (`_AMBIGUOUS_REF` with conflicting `item_id`s), strict `angle_index` type validation, full query ledger union preserving `result_count: None`, Union-Find BibTeX deduplication, `[eid]` citation integrity, and all 9 skill structural gates (with explicit `zero_evidence_reason`, `empty_phase_reason`, `empty_stance_reason`, and `bear-map` `unanchored_hypothesis`).
  - Upgraded `——` in prose to a hard lint error in default `final` mode while keeping warning level in `--partial` mode.
  - Added `--init-spec`, `--merge-spec`, `--merge-stdin`, `--stdin`, `--draft`, `--partial`, two-phase `.releases/<id>/` + `.current_release.json` atomic publishing under `.publish.lock`, `--verify-output`, and `--recover-output`.
- **Packaging, Licensing & Automated Verification (`scripts/sync_shared.py`, `tests/`)**:
  - Unified SPDX declaration to `MIT AND CC-BY-NC-SA-4.0` and version `1.3.0` across `plugin.json`, `marketplace.json`, all 10 `SKILL.md`s, and Python entrypoints, with cleanliness checks banning stray files, `__pycache__`, and `.DS_Store` under `shared/` and `skills/`.
  - Added pure-stdlib offline `unittest` suite under `tests/` with fixtures for all 9 skills.

### Migration Notes (v1.2.0 → v1.3.0)
- `bear_search.py --check` no longer writes `~/.bear-research/.env` or cache files; run `bear_search.py --init-env` explicitly to scaffold `.env`.
- Legacy minimal `report_spec.json` files must pass `--allow-minimal`; default `final` mode now blocks missing 9-skill structural fields, dangling `[eid]` citations, ambiguous refs, invalid `modified_axes`/`diff_tier`, and `——` dashes in prose.
- `.gitignore` now ignores `bear-evolve-output/`.

## v1.2.0 (2026-12-11)

- **New Skill `bear-paper-evolve` (`shared/scripts/bear_evolve.py`)**: Added bidirectional preprint↔published lineage tracking, multi-version full-text structural diffing (`arXiv HTML/e-print LaTeX`, `bioRxiv JATS <-> PMC XML`), topic-level peer-review evolution sampling (`--from-raw`), key-preserving `.bib` upgrades (`--bib`), and incremental snapshot tracking (`--watchlist --refresh`).
- **Paid API Boost & Budget Controls**: Added optional `EXA_API_KEY` / `PARALLEL_API_KEY` (and `BEAR_*` key-pool aliases) support in `bear_search.py` and `bear_evolve.py` for non-OpenReview conference schedule discovery, OA full-text extraction, and verified public OpenReview review record extraction, guarded by strict per-run call caps and automatic keyless fallback.
- **Bear Editorial System v2 (`shared/scripts/bear_render.py`)**: Unified all 9 skills under a crisp white / neutral cool light-gray surface system (`#ffffff` / `#f7f8fa`, with `data-theme="auto"` dark-mode token parity `#0d1016` / `#131720` and WCAG AA >= 4.5:1 verification), two orthogonal visual channels (hue strictly reserved for 5 semantic evidence roles + `24×24` skill SVG sigil & 3px masthead top accent), unified `<details class="folio">` dossier cards (removing nested summary buttons, auto-expanding in print), HTML Grid / percentage linear visuals (zero-overflow on `390px` mobile, `Since v1 ↔ Calendar` Passage, Cobalt bidirectional Dumbbell, 5×3 hatched Counter matrix, bilateral Review tension, 3-stage Propose bar), `_SvgLayout`-guarded polar radar & constellation, and honest missing-state rendering without fabricated defaults.
- **Chinese-Default & STE Plain-Chinese `--lint` Gate (`shared/scripts/bear_render.py`, `shared/references/output-system.md`)**: Enforces Simplified Chinese narrative output by default even on English paper titles/DOIs/keywords (unless `"lang": "en"` is explicitly set), blocks corporate buzzwords, internal engineering slang, zero-info clichés, typos, and >95-character run-on sentences.
- **Formal Venue Metadata Priority (`shared/scripts/bear_search.py`)**: Deduplication automatically pairs preprint and formal records and lets published conference/journal metadata override preprint `venue`, `year`, `doi`, `url`, and `@inproceedings`/`@article` BibTeX while stripping arXiv/bioRxiv preprint DOIs from formal entries.

## v1.1.0 (2026-12-07)

- **Retrieval Backend Migration**: Migrated the primary recommended CLI from legacy `scimaster-cli` (`sci`) to **Bohr-CLI** (`@dptech-corp/bohr-cli`, <https://www.bohrium.com/bohr-cli/intro>), while keeping legacy `sci` CLI compatibility as Tier 2 for existing users.
- **Progressive Multi-Round Deep Retrieval**: Rebuilt iterative 2–3 round retrieval guidance (`queries_r1.json` -> `queries_r2.json` -> `queries_r3.json`) with terminology snowballing, `bohr-cli` `ultra_low -> low -> mid` mode escalation, full-abstract `--show` inspection, and causal round separation across `bear-propose`, `bear-onboard`, and `bear-review`.
- **8 Open & Preprint Engines + Key Acceleration**: Added automatic Tier 3 concurrent fallback across `pubmed`, `europepmc`, `openalex`, `crossref`, `arxiv`, `biorxiv`, `medrxiv`, and `s2` (Semantic Scholar), plus automatic `biorxiv + medrxiv + arxiv` preprint sweep whenever `--recent-years` is used with `bohr-cli`. Includes optional personal key detection (`~/.bear-research/.env`, `~/.env`, process env) and `--init-env` template bootstrapping (`OPENALEX_API_KEY`, `NCBI_API_KEY`, `S2_API_KEY`, `CROSSREF_MAILTO`).
- **English Academic Query Scope**: Standardized query normalization so both Chinese and English prompts dispatch concise 3–6 English scholarly keywords for international literature search.
- **Deterministic Deep-Report Rendering Engine (`shared/scripts/bear_render.py`)**: Replaced shallow summaries with a deterministic pure-stdlib deep-report generator producing matching rich `report.html` and 8-section `report.md` outputs alongside `references.bib`. Features a calm editorial layout (unified hairline surfaces, clean underline tabs, inline dotted citation links replacing pill clutter, and generous breathing spacing around radar/map visuals), **Executive Thematic Synthesis (`synthesis.overview` & `themes`)**, default-expanded **Per-Paper Reading Breakdowns (`study_design`, `key_findings`, `implication`, preprint metadata, collapsible Original Abstract)**, prioritized **Action Playbooks (`actions` with steps)**, **Future Research Directions (`research_directions`)**, and strict `--lint` richness gates (`--allow-minimal` opt-out).
- **First-Run Environment & API Key Onboarding (`shared/scripts/bear_search.py`)**: On the user's first run of any `bear-*` skill, automatically inspects `bohr-cli` and configured API keys, initializes `~/.bear-research/.env` (including `BOHR_ACCESS_KEY` and optional open-engine keys without overwriting existing keys), bridges `BOHR_ACCESS_KEY` into `bohr auth login` when present, emits clear non-blocking setup/path instructions (`https://www.bohrium.com/bohr-cli/intro`), and informs the user when free open-access fallback runs with discounted depth/reranking quality.
- **Agent Skills Specification Compliance**: Added `compatibility` frontmatter, PEP 723 `# /// script` headers, relative reference/script links with explicit triggers across all 8 `SKILL.md` files, tables of contents in long reference docs, unified MIT + CC-BY-NC-SA-4.0 `LICENSE`, and strict automated enforcement inside `scripts/sync_shared.py --check`.
- **SSoT & Skill Simplification**: Consolidated shared scripts/references under `shared/` managed by `scripts/sync_shared.py`, simplified all 8 `SKILL.md` prompts via Occam's Razor, and aligned SPDX manifest metadata (`CC-BY-NC-SA-4.0`).

## v1.0.0

- Initial release of 5 atomic literature skills (`bear-support`, `bear-counter`, `bear-scoop`, `bear-map`, `bear-trace`) and 3 combined workflows (`bear-review`, `bear-onboard`, `bear-propose`).
