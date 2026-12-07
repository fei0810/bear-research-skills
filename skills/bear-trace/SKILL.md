---
name: bear-trace
description: >
  Reconstruct the chronological intellectual lineage, paradigm shifts, turning points, and open
  frontier around a research question or method. Use when the user asks how a problem evolved,
  requests seminal milestones, or says "梳理发展脉络/技术演进史/学术源流". Do not use for static
  neighbor landscaping (bear-map) or full domain onboarding (bear-onboard).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-trace — 研究问题演进脉络与范式跃迁溯源

沿着时间轴还原某核心问题从早期奠基、关键方法转向到当前开放前沿的完整演进链条，并在缺失年份如实标注检索断层。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约与 `bear_render.py` 确定性生成贯通时间脊线 HTML 报告。

> 跨语言强制：传给脚本的检索词必须为英文；为兼顾奠基论文与近期突破，在 `queries.json` 中显式拆分高被引里程碑检索（`--sort citations`）与近 2–3 年前沿检索（`--recent-years 3 --sort date`）。

## 工作流

### 1. 分时段里程碑检索
先运行 `--check`，再执行涵盖“早期奠基 / 核心转折 / 近三年进展”的多条英文 `queries.json`：
- 重点关注被后续综述高频引用的奠基工作，以及引入新范式（如从手工特征到端到端大模型）的转折点论文。
- 对时间轴上的空白跨度，尝试补搜 1 轮关键词确认是“真实发展空白”还是“需标注的检索缺口”。

### 2. 编排时间轴与断层节点（`trace` 对象）
在 `report_spec.json` 中构建按年份升序的 `trace.nodes[]`：
- **核心问题锚点**：`trace.core_question`（一以贯之的核心问题）、`trace.open_edge`（当前尚未解决的前沿）、`trace.gap_summary`。
- **论文节点**：`{ "eid": "E1", "year": "2018", "turning": "方法转向/奠基/验证拓展", "changed": "具体改写了哪项前提或瓶颈", "edge": "承自哪条前序方法", "candidate": false }`（重要但未成定论的新近进展标 `"candidate": true`）。
- **断层节点**：若某段时间未检出明确过渡工作，插入 `{ "is_gap": true, "year": "2019–2021", "note": "当前检索未检出过渡工作" }`。

### 3. 校验与渲染
写入 `./<slug>/.raw/report_spec.json`，执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 禁止将不确定的早期前驱强行连成单一线性因果；若多个方向并行演化，在 `changed` 与 `edge` 中如实交代分支来源。
- 产出：终端 TUI 摘要（核心问题、关键拐点与前沿缺口）+ `./<slug>/report.md`、`report.html`、`references.bib`。
