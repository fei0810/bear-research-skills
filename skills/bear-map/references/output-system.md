# bear-* 输出体系与深度学术报告渲染契约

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

## 语言与「说人话」学术写作规范（`--lint` 硬门禁）

1. **默认全程简体中文（强制 `--lint` 校验）**：
   - 无论用户输入中文问题、英文论文标题（如 `A multi-agent system for automating scientific discovery`）、DOI、arXiv ID、英文关键词还是 `.bib` 文件，报告主体、结论、综述、单篇精读与行动方案**默认一律使用简体中文**；对话中的最终总结也必须使用简体中文。
   - **仅在用户用完整指令明确要求英文报告时**（如「请用英文写报告」 / `"Write the report in English"`），才可在 `report_spec.json` 顶层填写 `"lang": "en"` 放行英文报告。
   - 论文原标题、作者姓氏、期刊/会议名、专业缩写（`LLM`、`CUDA`、`API`）以及 `Original Abstract` 折叠区保留英文原文。
2. **去黑话、去大词、去空洞套话**：
   - 禁用互联网汇报黑话与营销词：`赋能`、`抓手`、`组合拳`、`护城河`、`飞轮`、`势能`、`心智`、`一站式`、`拉通`、`颗粒度`。
   - 禁用工程内审俚语：`落盘`（改用「保存到本地文件」）、`收口`（改用「确定边界 / 完成收敛」）、`透传`（改用「原样传递」）、`兜底`（改用「备选 / 降级方案」）、`坐实`（改用「经实测确认」）、`撞墙早退`（改用「报错中止」）、`词元`（改用 `Token`）、`计费点`。
   - 禁用零信息过渡语：`值得注意的是`、`综上所述`、`不难发现`、`众所周知`、`毋庸置疑`、`总而言之`。保留具有明确学科含义的学术/工程专业术语，不乱改专名。
3. **STE 简明学术表达**：
   - **一句一事，控制句长**：单句尽量控制在 **35–55 汉字**（超过 95 汉字会触发 `--lint` 阻断报错），一个复杂观点拆成 2–3 句讲清「条件 → 做法/发现 → 边界或影响」。
   - **直白动词＋实证紧贴**：少用「针对……进行了深入研究 / 开展了全面分析」等绕弯词，直接写谁在什么条件/样本上测出了什么结果；每个判断旁注明对应文献 `[E*]`、样本或对比基线。
   - 正文不用中文破折号（`——`），少用生造四字/六字机制复合词。

---

## 执行渲染两步走

### 1. 编写 `./<slug>/.raw/report_spec.json` 并执行严格 `--lint` 校验

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
```

`--lint` 会同步校验真实文献绑定与报告丰富度门禁（`synthesis.overview >= 2 段`、`themes >= 2`、每篇 `study_design / key_findings >= 2 / implication`、`actions >= 2`、`research_directions >= 2`）。若退出码为 `4`，按返回的 JSON `errors` 补全对应字段后重跑。（历史极简格式可附加 `--allow-minimal` 跳过丰富度校验。）

### 2. 生成全部交付物

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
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
      "level_label": "强 | 中 | 弱 | 高 | 中 | 低",
      "relation": "一句话点明这篇论文对本主题的核心定位（粗体引导句）",
      "study_design": "研究设计与对象（>=12字）：样本队列/模型系统/实验或综述范围（摘要未写明具体例数则如实标注）",
      "key_findings": [
        "核心发现1：具体机理、实验观测或方法学结果（禁止空泛套话）",
        "核心发现2：关键边界条件、亚群分化或与对照基线的差异"
      ],
      "implication": "对本主题的启示与边界（>=45字）：2-4句说清为何采纳此文、适用条件及论文撰写/实验设计中如何具体引用或规避。",
      "response": "仅反证填写：审稿回应口径与补充实验预案",
      "query_id": "r1_q1",
      "claim_ids": ["C1"],
      "primary": true,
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
4. **`bear-map`**：顶层填 `"map": { "center": { "label": "..." }, "neighbors": [{ "label": "...", "relation": "...", "what": "2-3句原理", "link": "1句联系", "eids": ["E1"] }] }`。
5. **`bear-trace`**：顶层填 `"trace": { "core_question": "...", "open_edge": "...", "gap_summary": "...", "nodes": [{ "eid": "E1", "year": "2018", "turning": "...", "changed": "...", "edge": "...", "candidate": false }, { "is_gap": true, "year": "2019–2021", "note": "..." }] }`。
6. **`bear-review`**：`verdict` 用三栏 `"tri"`；顶层填 `"cross_analysis": { "support_only": [...], "counter_only": [...] }`；`evidence[]` 标 `"phase": "support" | "counter"`。
7. **`bear-onboard`**：顶层同时包含 `"map"`、`"trace"`（枢纽标 `"is_hub": true`）与 `"hubs": [{ "name": "...", "what": "...", "why_hub": "...", "eids": [...] }]`；`evidence[]` 标 `"phase": "map" | "trace"`。
8. **`bear-propose`**：`verdict` 用三栏 `"tri"`；顶层填 `"scoop"`（可含 `"quiet_angle_indices"`）；`evidence[]` 按阶段标 `"phase": "scoop" | "support" | "counter"`。
9. **`bear-paper-evolve`**：每条 `evidence[]` 须绑定 `bear_evolve.py` 产出的 `item_id`（含 `raw.evolve` 元数据），并填写 `evolve_analysis`:
   - `observed_summary`: 基于实测 `diff` 提炼的客观版本演化概述（标题/摘要/新增章节/图表/新增对比引用）；
   - `verified_review_points`: **仅当**原始条目 `evolve.review_evidence_tier == "verified_review_record"` 时才允许填写（`--lint` 强制校验）；
   - `inferred_reviewer_pushback`: 基于实测改动推演的审稿人关切（支持字符串数组，或对象 `{ "hypothesis", "grounds": [...], "rival": "..." }` 显式标注实测依据与替代非审稿解释）；
   - `modified_axes`: 映射 `claim_calibration | added_baselines | added_ablations | method_rigor | narrative_pivot` 至 `"verified" | "observed" | "inferred"`（`diff_tier` 为 `single_snapshot` 或 `metadata_only` 时严禁编造改动轴，`--lint` 强制阻断）。
   - 时间锚点与契约隔离：`preprint_revision_days`（`v1→vN`）与 `publication_lag_days`（`v1→formal_date`）严格分开统计，`formal_date` 缺失时标 `formal_date_missing`；`@inproceedings`/`@article` 仅使用正式 `formal_doi`（绝不混填 `10.48550/arxiv.*`）。
