---
name: bear-paper-evolve
description: >
  Track bidirectional paper lifecycle between preprints (arXiv, bioRxiv, medRxiv) and peer-reviewed
  conferences/journals (NeurIPS, ICLR, CVPR, ACL, nature/OA journals), diff full-text revisions
  (v1 vs vN or OA XML) to surface peer-review pushback and topic-level acceptance bars, upgrade
  .bib files preserving citation keys, and refresh watchlists. Use when the user asks "这篇预印本发到哪个会了",
  "从NeurIPS/顶会反查预印本", "对比初版和正式版改了什么/审稿人提了什么意见", "分析这个方向的过审门槛",
  "更新bib里的预印本", or "追踪论文进度". Do not use for static concept landscaping (bear-map).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli, EXA_API_KEY, PARALLEL_API_KEY for latest conference pages & public peer-review extraction."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-paper-evolve — 论文双向溯源、版本演化与审稿解剖

双向关联「早期预印本 ⇄ 正式会议/期刊」，对开放全文进行多版本结构化 Diff，还原同行评议真实改造轨迹，并支持 `.bib` 保 Key 升级与 `watchlist.json` 增量追更。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行 Step 0 环境检测与检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py) 与 [scripts/bear_evolve.py](scripts/bear_evolve.py)：支持 `EXA_API_KEY` / `PARALLEL_API_KEY` 付费加速与单次硬预算上限，无 Key 自动降级免费公开源）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`bear-paper-evolve` 专属字段与防伪造审稿意见 `--lint` 门禁）。
- **默认中文与说人话文风**：即使输入只是英文论文标题（如 `A multi-agent system...`）、DOI 或 arXiv ID，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文；仅用户明确要求英文输出时才设 `"lang": "en"`）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 铁律：严禁把通过 Diff 推演的审稿意图写成“公开审稿原话”——只有 `review_evidence_tier == "verified_review_record"` 时才可填写 `verified_review_points`；无早期对照稿（`diff_tier == "single_snapshot"` 或 `"metadata_only"`）严禁编造版本演化与 `modified_axes`；`modified_axes` 键值均受严格枚举校验。默认单次批处理上限 `--max-targets 20 --time-budget 300 --workers 3`，中断后可加 `--resume` 断点续跑并防止付费 API 重复计费；不覆盖 CMT/HotCRP 等闭源双盲在审状态。

如用户询问密钥配置，优先引导至新版 DSH「设置 → 检索资源与密钥」。独立技能会读取同账户、同目录的插件设置。没有该入口时参照 `references/search-backends.md` 的本机配置方法，不索要密钥。追踪论文版本时，已配置 Exa 或 Parallel 且确需补查才使用付费通道。首次付费由脚本弹出本机窗口，请用户本人确认一次长期授权。已授权时不再询问。用户要求免费或仅公开来源时必须传 --no-paid，限定服务时传 --paid-provider exa 或 --paid-provider parallel。保留调用次数上限。禁止代点、模拟确认、写入授权记录或绕过脚本。取消、超时或无法确认后本轮只用公开来源。

常规模式 A / B 直接调用对应脚本即可，无需先单独运行 `bear_search.py --check --digest`；纯模式 C `--bib` 保 Key 升级也跳过 `bear_search.py --check` 与 `bear_render.py`（仅当同时要求生成对比核查报告时才渲染）。仅用户明确问配置或排查连接时才运行 `python3 "$SKILL_DIR/scripts/bear_search.py" --check --digest`。预印本核查无需自备 Key，直接开始。个人配置不可读时继续使用公开源，不要求提权、安装或填写密钥。用户指定私有配置文件时，体检与每次检索都传相同的 `--env-file`。按 `paid_usage.confirmations` 如实说明实际调用情况。仅当用户明确要求撤销授权时才运行 `python3 "$SKILL_DIR/scripts/bear_evolve.py" --revoke-paid`。

## 三大工作流模式

### 模式 A：单篇 / 多篇双向溯源与审稿解剖
1. 调用 [scripts/bear_evolve.py](scripts/bear_evolve.py) 解析目标（支持 arXiv ID、DOI、OpenReview URL、会议/期刊论文标题或 `--papers-file`）：
   ```bash
   python3 "$SKILL_DIR/scripts/bear_evolve.py" <targets...> --out "./<slug>/.raw" --prefix evolve
   ```
   - 正向（预印本 → 会议/期刊）：批量联查 `arXiv (v1..vN + comment)`、`OpenAlex`、`S2`（自动校准会议年份）、`Crossref`、`OpenReview` 与 `bioRxiv/medRxiv`；未决条目按需动用 `Parallel / Exa` 查最新会议日程与 GitHub 录用页。
   - 反向（会议/期刊 → 预印本）：支持从 NeurIPS 2026 等最新会议反查早期 `arXiv v1..vN` 或 `bioRxiv` 初版。
   - 开放全文结构化 Diff：`arXiv HTML / e-print TeX` 与 `bioRxiv JATS ↔ PMC XML / OA Extract` 提取标题收敛、摘要逐词变动、新增章节/图表与新增对比引用。
2. 必要时用 `--show ev:1 ...` 核对完整 Diff 与公开审稿摘录，撰写 `./<slug>/.raw/report_spec.json`（`"skill": "bear-paper-evolve"`），执行 `--lint` 与渲染：
   ```bash
   python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
   python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
   ```

### 模式 B：研究话题「过审演进与隐性审稿门槛」深度调研
当用户输入一个研究话题（而非指定论文）并想了解“该方向论文在审稿前后普遍改了什么、过审门槛在哪里”时：
1. 先用 `bear_search.py` 按多轮英文学术关键词检索该话题近期代表作与含预印本配对的论文，保存到 `./<slug>/.raw/`。
2. 运行 `--from-raw` 自动抽取高配对价值代表作并执行双版本全文 Diff 与公开审稿提取：
   ```bash
   python3 "$SKILL_DIR/scripts/bear_evolve.py" --from-raw "./<slug>/.raw" --limit 6 --out "./<slug>/.raw" --prefix topic_evolve
   ```
3. 综合共性演进规律写入 `report_spec.json` 渲染输出领域「过审演进研报」。

### 模式 C：手稿 `.bib` 保 Key 升级与 `watchlist.json` 增量巡检
- **`.bib` 转正升级**：仅对确证 `published_confirmed`（或显式加 `--include-accepted`）条目升级为 `@inproceedings`/`@article`，**100% 保留原始 Citation Key**：
  ```bash
  python3 "$SKILL_DIR/scripts/bear_evolve.py" --bib "./references.bib" --out "./<slug>/.raw"
  ```
- **同时要求逐篇对比或核查报告时**，保留脚本生成的升级库和核查账本，按模式 A 第 2 步使用本次 `.raw/` 中的真实条目生成 `report_spec.json`，完成校验和渲染。用 `python3 "$SKILL_DIR/scripts/bear_render.py" --verify-output "./<slug>"` 验收。以原稿逐项核对 `references_upgraded.bib` 的引文键和年份，核对会议链接是否属于同一论文。交付升级库、`report.md`、`report.html` 和 `references.bib`，明确投稿替换用升级库。若只有元数据或部分接口限流，照实说明可核对的范围。
- **持续追踪增量刷新**：维护本地快照账本，跳过已归档终态条目，仅刷新活跃预印本并输出状态变更 Diff：
  ```bash
  python3 "$SKILL_DIR/scripts/bear_evolve.py" <targets...> --watchlist "./<slug>/watchlist.json" --refresh --out "./<slug>/.raw"
  ```

## 边界与产出
- 无法探测闭源审稿系统内部阶段（如未公开审稿中的 Under Review / Rebuttal）。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`、`report.html`、`references.bib`（以及 `.bib` 模式下 `references_upgraded.bib` / `bib_upgrade_report.md` 或追踪模式下 `watchlist.json`）。
