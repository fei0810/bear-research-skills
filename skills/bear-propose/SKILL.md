---
name: bear-propose
description: >
  Evaluate and stress-test a candidate research idea across three stages—novelty/scooping check,
  supporting premise grounding, and counter-evidence stress testing—to deliver a concrete
  positioning and feasibility judgment. Use when the user pitches an idea, prepares a proposal, or
  says "开题评估/评估选题/想法可行吗". Do not use when doing a pure novelty check (bear-scoop).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-propose — 研究想法三阶开题评估工作流

严格遵循**因果分轮检索**：先执行撞车排查找出“安静区（Quiet Zone）”，再携带安静区的精准切入点去深挖前提支撑与致命反证，确保后两步围绕真正可差异化的定位展开，而非在拥挤原题里打转。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid`、`./<slug>/.raw` 分轮保存与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约，三阶段 `phase` + `verdict.tri` + `scoop` + 反证五维）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与三轮配额硬约束：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。同一输出目录内的 Bear 检索受跨轮上限约束（默认累计 **≤ 10 条查询 / ≤ 6 分钟**），建议按 **R1=5 + R2=4 + R3=1** 分配，配合 `bear_render.py --init-spec` / `--merge-spec` 分阶段写入。

**报告交付**。用同一份证据和大纲写清撞车判断、正反证据和首个验证实验。若宿主同时启用学术写作，先对齐篇幅、引用和文档格式，复用选文与正文，避免完成一稿后再从头检索和写第二稿。用户只要调研或评估报告时，校验通过就交付报告和文献库。若用户已确认扩写要求或宿主需要保存文档，复用同一稿完成这些要求。证据不足的结论标明缺口。

## 工作流（严格因果分轮，禁止单轮盲跑全三阶）

### 1. Round 1（阶段 1，查重探路，`queries_r1.json`，配额 5 条）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。将想法压缩为 **5 条正交查重英文查询**（例如：0 字面与方法重叠、1 核心机理/算法、2 目标问题与场景、3 相邻领域迁移、4 近期抢发与预印本专线 `--recent-years 2`）写入 `./<slug>/.raw/queries_r1.json` 并发执行（`bohr-cli` 宽泛角度用 `--mode ultra_low`，抢发视角加 `recent_years: 2` 自动融合 `biorxiv,medrxiv,arxiv`）：
- 将抢发、方法重叠和核心机理放在同批的前三个位置，保持角度编号不变。第二轮将支撑与反证放进同一批，开头各放一条。
- 同时可用 `bear_render.py --init-spec --skill bear-propose` 初始化 `./<slug>/.raw/report_spec.json`。
- 阅读 Round 1 `--digest`，明确界定哪些象限已被占据（**拥挤区**）、哪些切入角度尚具差异化空间（**安静区** `quiet_angle_indices`）。

### 2. Round 2（阶段 2 & 3，聚焦安静区攻防，`queries_r2.json`，配额 4 条）
**基于 Round 1 锁定的安静区切入点**，提取首轮文献的精准领域专名，升级 **`--mode low`** 写入 `queries_r2.json`（合计 4 条）并发执行：
1. **安静区前提支撑（2 条，`phase: "support"`）**：专门检索能支撑该安静区切入角度成立的核心机制、临床关联或工具链基石。
2. **安静区潜在挑战（2 条，`phase: "counter"`）**：专门针对安静区核心假设检索直接矛盾、混杂因子、方法批评与临床样本外推风险。

### 3. Round 3（按需攻坚与全文核验，`queries_r3.json`，配额 1 条）
若安静区某条关键前提支撑偏弱或遭遇高威胁审稿质疑（且 `credential_tiers` 显示 `mid` 余量充足），追加 **1 条** `queries_r3.json` 升级 **`--mode mid`**（可按需加 `--snowball`）确认最终边界与破解思路。仅对 `abstract_truncated: true` 的关键卡片调用 `--show <item_id>` 读完整英文摘要，并可用 `bear_render.py --merge-spec` 分段合并入 `report_spec.json`。

### 4. 三阶深度综合、编码与渲染
`evidence[].id` 建议用 `sc-1…`、`sp-1…`、`ct-1…`（均必填 `study_design`、`key_findings`、`implication`），查重文献（`phase: "scoop"`）逐篇填写 `axes` 的 `problem`、`method`、`conclusion`、`setting` 四项重合度（各为 0 到 2 的整数），或使用已有的 `scoop_layer`。在 `verdict.tri` 总结三阶结论，并必须补全：
- **深度综述（`synthesis`）**：串联“原构想撞车诊断 → 调整后的新命题定位 → 安静区机理与工具基石 → 审稿致命风险化解逻辑”。
- **行动方案（`actions`）与研究方向（`research_directions`）**：按优先级列出立项实验设计、基线对照与预答辩方案，并给出 2–3 条差异化演进备选课题。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 哪怕 Round 1 发现存在直接撞车（`direct`），也必须基于调整后的安静区切入角跑完 Round 2 支撑与反证，才能给出可落地的绕避建议。
- 产出：终端 TUI 三阶评估摘要 + `./<slug>/report.md`、`report.html`、`references.bib`。
