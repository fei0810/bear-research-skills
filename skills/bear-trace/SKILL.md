---
name: bear-trace
description: >
  Reconstruct the chronological intellectual lineage, paradigm shifts, turning points, and open
  frontier around a research question or method. Use when the user asks how a problem evolved,
  requests seminal milestones, or says "梳理发展脉络/技术演进史/学术源流". Do not use for static
  neighbor landscaping (bear-map) or full domain onboarding (bear-onboard).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-trace — 研究问题演进脉络与范式跃迁溯源

沿着时间轴通过多轮回溯还原研究问题从早期奠基、范式转折到当前开放前沿的完整演进链条。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid` 与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约与确定性生成贯通时间脊线报告）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。常规任务建议 ≤ 2 轮、单次 ≤ 8 条 / 180 秒、累计 ≤ 10 条 / 360 秒；始终传入英文学术检索词；同时拆分高被引奠基检索（`--sort citations`）与近 2–3 年前沿检索（`--recent-years 3 --sort date`）。

## 工作流（首尾锚定 × 中段断层追索）

### 1. Round 1：首尾双端与综述锚定（`--q` 或 `queries_r1.json`）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。并发执行：
- 早期高被引奠基与演进综述检索（`--sort citations`）
- 近 2–3 年前沿进展与预印本检索（`--recent-years 3 --sort date`）

### 2. Round 2–3：关键转折与中间断层补查（`queries_r2.json`）
审阅首尾结果后，从综述与奠基论文中提取**历史专名、代际方法跃迁词与分支流派名**，发起第 2–3 轮定向深挖（`--mode low` / `mid`）：
- 专项补查早期到前沿之间的过渡代表作与核心范式拐点；
- 若某时间段初次出现大片空白，必须换 1 轮过渡术语或 `--snowball` 补查后再决定是否标为 `is_gap: true` 检索断层。仅对 `abstract_truncated: true` 的重点转折点调用 `--show` 精读摘要。

### 3. 编排时间轴、演进分析与渲染
在 `report_spec.json` 按年份升序填好 `trace.core_question`、`open_edge`、`gap_summary` 与 `nodes[]`（重要未定论进展标 `"candidate": true`，真缺口标 `"is_gap": true`），并必须补全：
- **单篇精读**：每篇里程碑填写 `study_design`、`key_findings` 与 `implication`（改写了哪项假设及被后续哪条路线接续）。
- **深度综述（`synthesis`）**：剖析历次范式跃迁的瓶颈驱动力与并行演化分支分歧。
- **行动方案（`actions`）与研究方向（`research_directions`）**：提供按演进阶段由浅入深的文献精读顺序，以及基于演进断层与开放前沿推导的下一代课题。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-trace --topic "<核心问题>" --out-spec "./<slug>/.raw/report_spec.json"
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 禁止将不确定的早期前驱强行连成单一线性因果；平行分支须在 `changed` 与 `edge` 中如实写明分叉来源。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`、`report.html`、`references.bib`。
