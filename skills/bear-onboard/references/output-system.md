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
  "skill": "bear-support | bear-counter | bear-scoop | bear-map | bear-trace | bear-review | bear-onboard | bear-propose",
  "topic": "研究主题或科学假设",
  "verdict": {
    "eyebrow": "核心判断小标题",
    "title": "一句话明确结论（不要写‘本次检索发现…’）",
    "note": "证据边界与适用范围说明",
    "signal": "强 | 中 | 弱 | 混合"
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
