# bear-* 输出体系与深度学术报告渲染契约

正文引用由渲染器统一按文献档案顺序显示为普通数字，如 `[1, 2]`。输入仍须使用真实证据 ID，如 `[E1][E2]`。不要自行重排编号、绘制色块或添加重复的文献标签。HTML 与 Markdown 共用编号，原始 ID 继续用于跳转、校验和选段追问。

## 目录

1. [输出目录与零编造铁律](#bear--输出体系与深度学术报告渲染契约)
2. [执行渲染两步走（`--lint` + 生成）](#执行渲染两步走)
3. [深度 `report_spec.json` 公共数据契约](#深度-report_specjson-公共数据契约)
4. [各技能专属顶层字段扩展约定](#各技能专属顶层字段扩展约定)

每次运行在当前研究目录下创建 `./<ascii-slug>/`，最终交付 **3 个文件 + 终端 TUI 摘要**（原始检索文件统一收在 `./<ascii-slug>/.raw/`）：

```text
<ascii-slug>/
├── .raw/               ← bear_search.py 原始 JSON / .bib 与 report_spec.json
├── report.md           ← 深度结构化 Markdown（含综述、行动方案、研究方向与分篇精读）
├── report.html         ← 自包含单文件 HTML + SVG 可视化（默认展开深度文献精读卡）
└── references.bib      ← 全局去重并完成 LaTeX 转义的 BibTeX
```

> **零编造前提下的深度综合铁律**：
> 1. **禁止模型手写 HTML/CSS/SVG**；所有题录元数据由 `bear_render.py` 强制回填，绝不编造 DOI、作者、样本量或未在原文摘要出现的定量指标（若英文摘要未写明具体 `n` 或统计量，须如实写“摘要未披露具体样本量/效应量”）。
> 2. **拒绝一两句敷衍**：每份报告必须提供可读性强、适合初学者/研究生顺畅掌握进展的**专题综述（`synthesis`）**、**默认展开的单篇研究精读卡（`study_design` + `key_findings` + `implication`）**、**分步可落地行动方案（`actions`）**及**基于缺口与前沿的潜在研究方向（`research_directions`）**。

---

## 写结论前对照原始研究

逐句核对核心判断所引用的原始摘要。把样本量、分母、比较组、时间点、结局和检验类型放在一起核对。区分入组与可评估人数，不用另一篇论文补数。摘要未提供的数字应删去并注明缺口。AI TLDR 和报告解读不能替代原文。

非劣效判断要紧跟对应文献编号，写清比较策略、预设终点、时间和界值。随访结果相近或差异无统计学意义不等于通过非劣效检验。只在原研究检验的时间和人群范围内下结论。区分研究结果、作者解释和待验证的推断，不据此直接给出个人治疗决定。

正式和部分报告检查单篇卡片中的明确人数，也检查带年份的非劣效结论。程序只能筛查部分明显矛盾，无法证明整段论证成立。出现错误时回查原文并修订，不能删除引文规避检查。

## 语言与「说人话」学术写作规范（`--lint` 硬门禁）

1. **默认全程简体中文（强制 `--lint` 校验）**：
   - 无论用户输入中文问题、英文论文标题（如 `A multi-agent system for automating scientific discovery`）、DOI、arXiv ID、英文关键词还是 `.bib` 文件，报告主体、结论、综述、单篇精读与行动方案**默认一律使用简体中文**；对话中的最终总结也必须使用简体中文。
   - **仅在用户用完整指令明确要求英文报告时**（如「请用英文写报告」 / `"Write the report in English"`），才可在 `report_spec.json` 顶层填写 `"lang": "en"` 放行英文报告。
   - 论文原标题、作者姓氏、期刊/会议名、专业缩写（`LLM`、`CUDA`、`API`）以及 `Original Abstract` 折叠区保留英文原文。
2. **去黑话、去大词、去空洞套话**：
   - 禁用互联网汇报黑话与营销词：`赋能`、`抓手`、`组合拳`、`护城河`、`飞轮`、`品牌势能`、`增长势能`、`心智`、`一站式`、`拉通`、`颗粒度`。
   - 禁用工程内审俚语：`落盘`（改用「保存到本地文件」）、`收口`（改用「确定边界 / 完成收敛」）、`透传`（改用「原样传递」）、`兜底`（改用「备选 / 降级方案」）、`坐实`（改用「经实测确认」）、`撞墙早退`（改用「报错中止」）、`词元`（改用 `Token`）、`计费点`。
   - 禁用零信息过渡语：`值得注意的是`、`综上所述`、`不难发现`、`众所周知`、`毋庸置疑`、`总而言之`。保留具有明确学科含义的学术/工程专业术语，不乱改专名。
3. **STE 简明学术表达**：
   - **一句一事，控制句长**：单句尽量控制在 **35–55 汉字**（超过 95 汉字会触发 `--lint` 阻断报错），一个复杂观点拆成 2–3 句讲清「条件 → 做法/发现 → 边界或影响」。
   - **直白动词＋实证紧贴**：少用「针对……进行了深入研究 / 开展了全面分析」等绕弯词，直接写谁在什么条件/样本上测出了什么结果；每个判断旁注明对应文献 `[E*]`、样本或对比基线。
   - 正文不用中文破折号（`——`），少用生造四字/六字机制复合词。
   - 不用间隔点：正文、标题和标签都不用居中的小圆点（U+00B7）作分隔，改用逗号、顿号、冒号或换行。论文原题和人名保持原样。

---

## 执行渲染与发布校验流程

### 1. 骨架初始化与分段装配（推荐多阶段工作流使用）

```bash
# 1) 初始化对应技能的合法骨架 report_spec.json
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec \
  --skill <skill> --topic "<主题>" --out-spec "./<slug>/.raw/report_spec.json"

# 2) 按阶段/轮次合并增量补丁（--merge-spec 或 --merge-stdin，也支持渲染时 --stdin）
python3 "$SKILL_DIR/scripts/bear_render.py" --spec "./<slug>/.raw/report_spec.json" \
  --merge-spec "./<slug>/.raw/patch_r1.json"
```

### 2. 编写精简 `./<slug>/.raw/report_spec.json` 并执行 `--fix` / `--lint` 校验

`bear_render.py` 会从 `.raw/*.json` 与 `run_ledger.json` 自动回填 `queries`、`query_id`、`level_label`、`scoop_layer`（当提供完整四轴 `axes` 时）等派生字段，无需手写冗余字段（精简契约可直接减少 30% 以上输出开销）。若正文中混入中文破折号 `——`、正文间隔点 `U+00B7` 或常见错词，可先加 `--fix` 自动规范化叙事字段后再严格校验：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
```

- **模式区分**：
  - 默认严格模式（终稿）：强制 9 技能专属契约、全部 `[eid]` 引用完整性（含 `study_design`、`key_findings`、`map`、`trace`、`hubs`、`scoop` 与演化字段）、`synthesis/actions/research_directions` 丰富度（去重文献 ≤ 2 篇时自动按小样本放宽门槛），默认中文检查按整篇汉字占比判定（避免误拦纯统计条目）；禁用营销黑话（如 `品牌势能`）与终稿中文破折号 `——` 仍直接阻断（exit `4`），常见错词、套话、超长句与歧义专业词降为警告提示。
  - `--fix`（可选自动规范化）：仅修正作者叙事字段中的中文破折号 `——`、正文 `U+00B7` 与常见错词，绝不改动原始题录元数据；传入 `--spec` 或位置路径时自动写回原文件。
  - `--partial`（部分结果模式）：保留 9 技能契约与引用完整性校验，将 `——` 降为警告，并在 HTML/MD 顶部插入显著「部分结果范围说明」横幅；未执行查询 `result_count: null` 在表格中诚实显示为 `—` / `—（未执行/超时）`。
  - `--draft`（草稿模式）：跳过丰富度、文风与完整结构门禁，仅校验原始文献 `ref` 绑定与真实元数据回填，便于中途预览。
  - `--allow-minimal`：仅用于历史极简报告兼容。
- **原始 Schema 与引用防歧义**：`bear_render.py` 仅读取带 `record_type` (`bear_search_result` / `bear_evolve_result`) 或含 `items`/`results` 的原始结果 JSON；显式 `ref` 绝不静默降级 `doi`；若同一标题或 DOI 对应多篇不同原始条目会直接报错（exit `4`）提示改用精确 `item_id`；`references.bib` 基于 DOI / arXiv / PMID Union-Find 去重。

### 3. 两阶段原子发布与一致性核验

```bash
# 1) 渲染并通过原子快照切换发布 report.md / report.html / references.bib
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"

# 2) 校验 .current_release.json 与顶层 3 件套 SHA-256 一致性（异常时可用 --recover-output 自愈恢复）
python3 "$SKILL_DIR/scripts/bear_render.py" --verify-output "./<slug>"
```

---

## 深度 `report_spec.json` 公共数据契约

```json
{
  "skill": "bear-support | bear-counter | bear-scoop | bear-map | bear-trace | bear-review | bear-onboard | bear-propose | bear-paper-evolve",
  "lang": "可选: zh(默认) | en（仅用户明确要求英文报告时填 en）",
  "topic": "研究主题或科学假设",
  "verdict": {
    "eyebrow": "核心判断小标题",
    "title": "一句话明确结论（不要写‘本次检索发现…’）",
    "note": "证据边界与适用范围说明",
    "signal": "强 | 中 | 弱 | 混合"
  },
  "report_options": {
    "card_open": "可选: all | first | none（默认 8 个常规技能为 all，bear-paper-evolve 为 first）"
  },
  "metrics": [
    { "value": "3 轮 / 10 条", "label": "渐进检索规模" },
    { "value": "8", "label": "采纳文献" }
  ],
  "synthesis": {
    "title": "研究进展深度综述与专题脉络",
    "overview": [
      "第1段综述（>=80字）：阐明该主题的演进背景、学界当前主要共识及证据来源构成，并在文中嵌入真实编号如 [E1][E2]。",
      "第2段综述（>=80字）：对比不同研究群体的方法学差异、核心争议焦点或转化瓶颈，点出关键文献缺口 [E3]。"
    ],
    "themes": [
      {
        "title": "专题维度1：如机制通路 / 核心技术路线",
        "tag": "共识主线 | 高频争议 | 安静切入",
        "analysis": "围绕该专题的深入串联评述（>=80字），讲清前因后果与文献之间的递进/对照关系 [E1][E3]。",
        "takeaways": ["关键结论要点1", "关键结论要点2"],
        "eids": ["E1", "E3"]
      }
    ]
  },
  "evidence": [
    {
      "id": "E1",
      "ref": "r1_q1:1",
      "kind": "direct | partial | indirect",
      "stance": "可选(bear-review/propose): support | counter（不填则优先读 phase）",
      "category": "仅 counter/review/propose 反证填: contradiction | boundary | alternative | method | replication",
      "level": 3,
      "relation": "一句话点明这篇论文对本主题的核心定位（粗体引导句）",
      "study_design": "研究设计与对象（>=12字）：样本队列/模型系统/实验或综述范围（摘要未写明具体例数则如实标注）",
      "key_findings": [
        "核心发现1：具体机理、实验观测或方法学结果（禁止空泛套话）",
        "核心发现2：关键边界条件、亚群分化或与对照基线的差异"
      ],
      "implication": "对本主题的启示与边界（>=45字）：2-4句说清为何采纳此文、适用条件及论文撰写/实验设计中如何具体引用或规避。",
      "response": "仅反证填写：审稿回应口径与补充实验预案",
      "phase": "工作流必填: support | counter | scoop | map | trace"
    }
  ],
  "actions": [
    {
      "priority": "P0 必做 | P1 建议",
      "scene": "使用场景（如 Introduction 立论 / 实验对照设计）",
      "action": "具体可执行的行动标题",
      "detail": "详细操作说明与为什么这么做（>=45字）",
      "steps": ["可执行步骤1", "可执行步骤2"],
      "basis": "结合 [E1][E2] 说明依据"
    }
  ],
  "research_directions": [
    {
      "title": "潜在开放课题标题",
      "type": "机制深挖 | 方法突破 | 临床转化 | 空白填补",
      "rationale": "立题依据与现有文献未解决的核心缺口（附 [E*] 编号）",
      "approach": "建议的技术切入路线、关键对照或验证实验设计",
      "pitfall": "潜在风险、混杂因素及避坑提醒",
      "eids": ["E1", "E4"]
    }
  ]
}
```

---

## 各技能专属顶层字段扩展约定

1. **`bear-support`**：可选 `unsupported_claims: [{ "claim_id": "C3", "text": "...", "advice": "..." }]`。
2. **`bear-counter`**：必须尽量覆盖五类 `category`；高威胁反证必须填具体可执行 `response`。
3. **`bear-scoop`**：每条 `evidence[]` 必填 `"angle_index": 0..5` 与四轴 `"axes": { "problem": 0..2, "method": 0..2, "conclusion": 0..2, "setting": 0..2 }`；顶层填 `"scoop": { "angles": [...], "crowded_zone": "...", "quiet_zone": "..." }`。
4. **`bear-map`**：顶层填 `"map": { "center": { "label": "..." }, "neighbors": [{ "label": "...", "relation": "...", "what": "2-3句原理", "link": "1句联系", "eids": ["E1"], "unanchored_hypothesis": false, "hypothesis_rationale": "仅无直接文献锚定假设填写" }] }`（最多 8 个邻居）。
5. **`bear-trace`**：顶层填 `"trace": { "core_question": "...", "open_edge": "...", "gap_summary": "...", "nodes": [{ "eid": "E1", "year": "2018", "turning": "...", "changed": "...", "edge": "...", "candidate": false }, { "is_gap": true, "year": "2019–2021", "note": "..." }] }`。
6. **`bear-review`**：`verdict` 用三栏 `"tri"`；顶层填 `"cross_analysis": { "support_only": [...], "counter_only": [...] }`；`evidence[]` 标 `"phase": "support" | "counter"`。
7. **`bear-onboard`**：顶层同时包含 `"map"`、`"trace"`（枢纽标 `"is_hub": true`）与 `"hubs": [{ "name": "...", "what": "...", "why_hub": "...", "eids": [...] }]`；`evidence[]` 标 `"phase": "map" | "trace"`。
8. **`bear-propose`** 的 `verdict.tri` 恰有三栏，每栏填写 `eyebrow` 和 `title`。`scoop.angles` 列出 3 至 6 个查重角度，`quiet_angle_indices` 和每篇文献的 `angle_index` 均按这张表从 0 编号，不按并发返回顺序编号。`evidence[]` 按阶段标 `"phase": "scoop" | "support" | "counter"`。每条 `scoop` 证据在首次写入时就要给出四项重合度 `axes`，例如 `{"problem":2,"method":1,"conclusion":0,"setting":1}`。各项按实际证据填 0 到 2 的整数，分别表示不同、部分重合和重合。已有明确的查重分层 `scoop_layer` 时也可直接使用。
9. **`bear-paper-evolve`**：每条 `evidence[]` 须绑定 `bear_evolve.py` 产出的 `item_id`（含 `raw.evolve` 元数据），并填写 `evolve_analysis`:
   - `observed_summary`: 基于实测 `diff` 提炼的客观版本演化概述（标题/摘要/新增章节/图表/新增对比引用）；
   - `verified_review_points`: **仅当**原始条目 `evolve.review_evidence_tier == "verified_review_record"` 时才允许填写（`--lint` 强制校验）；
   - `inferred_reviewer_pushback`: 基于实测改动推演的审稿人关切（支持字符串数组，或对象 `{ "hypothesis", "grounds": [...], "rival": "..." }` 显式标注实测依据与替代非审稿解释）；
   - `modified_axes`: 映射 `claim_calibration | added_baselines | added_ablations | method_rigor | narrative_pivot` 至 `"verified" | "observed" | "inferred"`（`diff_tier` 为 `single_snapshot` 或 `metadata_only` 时严禁编造改动轴，`--lint` 强制阻断）。
   - 时间锚点与契约隔离：`preprint_revision_days`（`v1→vN`）与 `publication_lag_days`（`v1→formal_date`）严格分开统计，`formal_date` 缺失时标 `formal_date_missing`；`@inproceedings`/`@article` 仅使用正式 `formal_doi`（绝不混填 `10.48550/arxiv.*`）。
