---
name: bear-onboard
description: >
  Rapidly onboard a researcher onto an unfamiliar topic or domain by combining conceptual
  neighbor mapping (spatial landscape) with historical lineage reconstruction (temporal
  evolution) and highlighting shared hub concepts. Use when the user asks to quickly learn a new
  field, get a crash course/primer, or says "快速入门新方向/冷启动调研". Do not use when asking
  for novelty check or research proposal framing (bear-propose).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-onboard — 新领域快速入门工作流（版图＋脉络双维导图）

通过「Round 1 版图锁定枢纽 → Round 2 沿枢纽脉络溯源」两轮因果串联，帮冷启动研究者一次性掌握领域周边结构、历史演化与精读起点。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid` 与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约，同时填写 `map`、`trace`、`hubs`）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。建议 ≤ 2 轮、单次 ≤ 8 条 / 180 秒、累计 ≤ 10 条 / 360 秒；可使用 `bear_render.py --init-spec` 与 `--merge-spec` 逐阶段装配 `report_spec.json`。

**报告交付**。用同一份证据和大纲写清技术版图、发展脉络和分周阅读安排。若宿主同时启用学术写作，先对齐篇幅、引用和文档格式，复用选文与正文，避免完成一稿后再从头检索和写第二稿。用户只要调研或评估报告时，校验通过就交付报告和文献库。若用户已确认扩写要求或宿主需要保存文档，复用同一稿完成这些要求。证据不足的结论标明缺口。

## 工作流（先版图锁枢纽，后脉络深挖）

### 1. Round 1：空间邻域与综述探路（`--q` 或 `queries_r1.json`）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。针对核心主题的“高被引综述（`--sort citations`）/ 上游方法 / 平行竞争路线 / 下游应用”铺开 4–5 条英文查询并发检索，初步锁定 **2–4 个反复出现的核心枢纽概念（Hubs）**。

### 2. Round 2：围绕枢纽的历史脉络与前沿深挖（`queries_r2.json`）
带着 Round 1 识别出的枢纽概念精准英文术语，以 **`--mode low`**（关键转折可选 `mid`）写入 `queries_r2.json` 执行：
- 定向追索这几个枢纽概念的早期奠基来源（`--sort citations`）、中间范式拐点，以及近 2–3 年前沿转折（`--recent-years 3 --sort date`）。
- 第二轮将前沿、奠基和转折查询排在同一批的前三位，让预印本补检与历史溯源同时开始。
- 对 `abstract_truncated: true` 的核心枢纽文献用 `--show <item_id> <item_id> ...` 读完整摘要后写入双维模型；如需扩展奠基引文可加 `--snowball`。

### 3. 双维建模、学习课表与渲染
在 `report_spec.json` 同时填写 `map`（`phase: "map"`）、`trace`（`phase: "trace"`）与 `hubs`（共现枢纽在两侧标 `"is_hub": true`），并必须补全：
- **单篇精读**：每篇必填 `study_design`、`key_findings` 与 `implication`（明确告诉新手读这篇重点收获什么）。
- **深度综述（`synthesis`）**：面向跨界研究者撰写全景导论，解释枢纽概念如何串联空间版图与时间演进，拆解初学者最易踩的概念误区。
- **行动方案（`actions`）与研究方向（`research_directions`）**：制定“第 1 周建框架 → 第 2 周读方法 → 第 3 周追前沿”的分步精读课表（含具体步骤），以及适合新手切入的入门级研究方向。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-onboard --topic "<领域主题>" --out-spec "./<slug>/.raw/report_spec.json"
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 版图节点与历史节点共享同一文献池去重计数，不得割裂重复计数；缺少过渡文献的年代如实标成断层节点。
- 产出：终端 TUI 导览 + `./<slug>/report.md`、`report.html`、`references.bib`。
