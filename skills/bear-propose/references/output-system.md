# bear-* 输出体系与确定性渲染契约

每次运行在当前研究目录下创建 `./<ascii-slug>/`，最终交付 **3 个文件 + 终端 TUI 摘要**（原始检索文件统一收在 `./<ascii-slug>/.raw/`）：

```text
<ascii-slug>/
├── .raw/               ← bear_search.py 原始 JSON / .bib 与 report_spec.json
├── report.md           ← 结构化 Markdown（含 YAML front matter 与 Mermaid）
├── report.html         ← 自包含单文件 HTML + SVG 可视化（全部 8 个技能统一命名 report.html）
└── references.bib      ← 全局去重并完成 LaTeX 转义的 BibTeX
```

> **核心规范**：**严禁模型手写 400 行 HTML/CSS/SVG 或手动拼合并 `.bib`！**
> 模型只需把分析判断、关系说明、英文摘要的**中文学术要点提炼（2–3 句）**写入 `report_spec.json`，由确定性渲染脚本 `bear_render.py` 自动从 `.raw/*.json` 回填真实题录（标题、作者、年份、期刊、DOI、原始 Abstract）并一次性生成全部产物。

---

## 执行渲染两步走

### 1. 编写 `./<slug>/.raw/report_spec.json` 并执行 `--lint` 校验

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
```

若退出码为 `4`，按返回的 JSON `errors` 修正字段或 `ref` 引用后重跑。

### 2. 生成全部交付物

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

（脚本会自动以 `report_spec.json` 所在 `.raw` 为原始数据目录，以父目录 `./<slug>` 为交付目录；如需显式指定也支持 `--raw-dir` / `--out-dir`。）
脚本会直接把 TUI 摘要打印到 stdout，并原子写出 `report.md`、`report.html` 与 `references.bib`。

---

## `report_spec.json` 数据契约

### 公共顶层字段（8 个技能共用）

```json
{
  "skill": "bear-support | bear-counter | bear-scoop | bear-map | bear-trace | bear-review | bear-onboard | bear-propose",
  "topic": "用户输入的原始主题或主张",
  "verdict": {
    "eyebrow": "核心判断小标题",
    "title": "一句话具体结论（不要写‘本次检索发现…’）",
    "note": "证据边界与局限说明",
    "signal": "强 | 中 | 弱 | 混合"
  },
  "metrics": [
    { "value": "8", "label": "采纳文献" },
    { "value": "5", "label": "检索方向" },
    { "value": "中", "label": "总体信号" },
    { "value": "1", "label": "空结果" }
  ],
  "queries": [
    {
      "id": "q1",
      "label": "检索角度名称",
      "query": "actual english query",
      "query_original": "可选：原始中文表述",
      "note": "选用或空结果说明"
    }
  ],
  "evidence": [
    {
      "id": "E1",
      "ref": "q1:1",
      "kind": "direct | partial | indirect",
      "category": "仅 counter/review/propose 反证填: contradiction | boundary | alternative | method | replication",
      "level": 3,
      "level_label": "强 | 中 | 弱 | 高 | 中 | 低",
      "relation": "一句话说明这篇文献如何支撑/威胁/靠近主题（不要复述摘要）",
      "response": "仅反证填写：回应方向一句话",
      "abstract_zh": "2–3 句中文学术要点提炼（AI 改写；脚本会自动保留英文 Original Abstract 对照）",
      "query_id": "q1",
      "claim_ids": ["C1"],
      "primary": true,
      "phase": "工作流必填: support | counter | scoop | map | trace"
    }
  ],
  "actions": [
    { "scene": "写 Introduction", "action": "优先引用 [E1] 支撑核心背景", "basis": "[E1] 为大样本前瞻研究" }
  ]
}
```

> **重要限制**：`evidence[]` 中**禁止**自编或覆盖 `title`、`authors`、`year`、`doi`、`bib`；脚本强制以 `ref`（即 `bear_search.py` 输出的 `item_id` 如 `"q1:1"`，或精确 DOI）从 `.raw/*.json` 自动关联提取，从根源杜绝转录错误与幻觉引用。

---

### 各技能专属扩展字段

1. **`bear-support`**
   - 可选 `"unsupported_claims": [{ "claim_id": "C2", "text": "...", "advice": "..." }]`。
   - `evidence[].kind` 取 `"direct"` / `"partial"` / `"indirect"`；最强的首选引用标 `"primary": true`。

2. **`bear-counter`**
   - 必须覆盖五类 `category`：`contradiction`、`boundary`、`alternative`、`method`、`replication`；每条反证写明 `level`（3=高, 2=中, 1=低）与 `response`；最危险反证标 `"primary": true`。

3. **`bear-scoop`**
   - 每条 `evidence[]` 增加 `"angle_index": 0..5` 与四轴评分 `"axes": { "problem": 2, "method": 2, "conclusion": 1, "setting": 2 }`（每轴 `0|1|2`，由脚本按确定性规则自动归入 `direct` / `method_twin` / `problem_twin` / `neighbor` 并在极坐标雷达图中防碰撞布点）。
   - 顶层增加：
     ```json
     "scoop": {
       "angles": ["字面表述", "方法中心", "问题中心", "结论中心", "相邻领域", "抢发标题"],
       "crowded_zone": "拥挤区描述",
       "quiet_zone": "安静区描述"
     }
     ```

4. **`bear-map`**
   - 顶层增加：
     ```json
     "map": {
       "center": { "label": "中心概念" },
       "neighbors": [
         {
           "label": "邻居概念名",
           "relation": "提供方法",
           "what": "2–3 句实质性解释（是什么与工作原理）",
           "link": "1 句与中心概念的联系",
           "eids": ["E1", "E3"]
         }
       ]
     }
     ```
   - 脚本自动生成带防重叠胶囊避让的 SVG 星图与安全的 `flowchart LR` Mermaid 图。

5. **`bear-trace`**
   - 顶层增加：
     ```json
     "trace": {
       "core_question": "一直被重新回答的核心问题",
       "open_edge": "下一步前沿方向",
       "gap_summary": "检索缺口总结（无则写‘无已知缺口’）",
       "nodes": [
         { "eid": "E1", "year": "2016", "turning": "方法转向", "changed": "改变了什么", "edge": "方法来源", "candidate": false },
         { "is_gap": true, "year": "2017–2019", "note": "该时间段未检索到明确过渡工作" }
       ]
     }
     ```

6. **`bear-review`**
   - `verdict` 改用三栏结构 `"verdict": { "tri": [ {"phase":"support","eyebrow":"支持侧最强","title":"...","note":"..."}, {"phase":"","eyebrow":"综合证据格局","title":"...","note":"..."}, {"phase":"counter","eyebrow":"反对侧最高威胁","title":"...","note":"..."} ] }`。
   - 顶层增加 `"cross_analysis": { "support_only": ["角度1：说明 [E1]"], "counter_only": ["角度2：说明 [E2]"] }`。
   - `evidence[]` 分别标 `"phase": "support"` 或 `"phase": "counter"`。

7. **`bear-onboard`**
   - 顶层同时包含 `"map"` 与 `"trace"`（可在 `neighbors[]` 和 `nodes[]` 标 `"is_hub": true`），并增加：
     `"hubs": [{ "name": "枢纽概念", "what": "2–3 句解释", "why_hub": "为什么同时位于版图和脉络中心", "eids": ["E1", "E4"] }]`。
   - `evidence[]` 按侧别标 `"phase": "map"` 或 `"phase": "trace"`。

8. **`bear-propose`**
   - `verdict` 使用三栏 `"tri"`（`scoop` / 主判断 / `counter`）。
   - 顶层增加 `"scoop"`（可在 `"quiet_angle_indices": [2, 4]` 高亮标注安静区扇区），`evidence[]` 分别标 `"phase": "scoop"` / `"support"` / `"counter"`。
