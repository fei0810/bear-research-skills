---
name: bear-review
description: >
  Conduct a balanced two-sided literature review by auditing both supporting evidence and
  counter-evidence/limitations for a claim, hypothesis, or manuscript argument, then synthesize an
  overall evidence posture. Use when the user asks to evaluate a hypothesis objectively, do a
  two-sided audit, or says "正反双侧审视/客观评估主张/双面综述". Do not use when proposing a new
  topic (bear-propose) or one-sided support/counter queries.
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.0"
---

# bear-review — 正反双侧文献审视工作流

对同一研究主张分两轮独立推进“正面支撑检索 ＋ 反面五维压力测试 ＋ 焦点靶向对冲”，交叉对比两方证据后给出客观判决。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、强制 ≥2 轮渐进深挖、`ultra_low → low → mid` 与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约、`verdict.tri` 三栏判决与 `cross_analysis`）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。双轮总预算严格控制为累计 ≤ 10 条查询 / ≤ 6 分钟（Round 1 最多 8 条 / 180 秒，Round 2 最多 2 条焦点对冲；每条证据禁止自相矛盾，且不支持/反方空缺需如实填 `empty_stance_reason`）。

## 工作流（必须至少 2 轮，支持焦点对冲补查）

### 1. Round 1：正反双路并发初筛（`queries_r1.json`，≤ 8 条）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。将正方多主张查询（3–4 条，`phase: "support"`）与反方五维挑战查询（4 条，`phase: "counter"`，合计 ≤ 8 条触发 `--max-queries 8` 内单批并发）写入 `./<slug>/.raw/queries_r1.json` 初筛（`bohr-cli` 下可先用 `ultra_low` 或 `low`）。

### 2. Round 2：交锋焦点双向对冲精搜（`queries_r2.json`，≤ 2 条）
对比 Round 1 正反摘要，识别双方分歧最尖锐的 **1–2 个具体争议焦点**（如特定亚群失效、效应量不一致或方法学混杂因素）：
- 提取首轮出现的精准领域术语，以 **`--mode low`**（关键争端且余量充足时升级 `mid`，可按需加 `--snowball`）写入 `queries_r2.json`（≤ 2 条）做正反双侧深度复核与补漏；仅对 `abstract_truncated: true` 的重点论文用 `--show` 调阅完整英文摘要。

### 3. 交叉审视、深度裁决与渲染
- 正方标 `"phase": "support"`（`kind`: `direct` / `partial` / `indirect`），反方标 `"phase": "counter"`（`category` 含五类 + `response`）；每篇补充 `study_design`、`key_findings` 与 `implication`。
- 重点提炼 `cross_analysis`、`verdict.tri` 三栏判断，并在 **`synthesis` 深度裁决两侧证据在样本规模、实验设计、指标定义上的权重差异与冲突根因**，在 **`actions` 给出审慎学术表述改写与决定性验证实验**，在 **`research_directions` 提出弥合正反分歧的开放课题**，执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-review --topic "<争议主张>" --out-spec "./<slug>/.raw/report_spec.json"
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 正反两侧统一写入单一 `./<slug>/references.bib` 全局去重；判决必须指明哪侧占优及成立条件，禁用模棱两可表述。
- 产出：终端 TUI 双侧总结 + `./<slug>/report.md`、`report.html`、`references.bib`。
