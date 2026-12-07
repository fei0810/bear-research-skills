---
name: bear-map
description: >
  Map the neighboring concepts, competing paradigms, adjacent methods, and upstream/downstream
  relationships around a core concept or method. Use when the user asks what neighbors a topic
  has, wants a conceptual landscape, or says "画研究版图/周边概念关系/相关方向". Do not use for
  historical lineage (bear-trace) or combined onboarding (bear-onboard).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-map — 领域周边概念版图测绘

以某一核心概念、技术或研究主题为圆心，向外扫出直接邻居、上游方法与下游替代方案，产出可交互学术星图与知识卡片。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约与 `bear_render.py` 确定性渲染（`report.html` 自动生成带防碰撞胶囊避让的 SVG 星图）。

> 跨语言强制：将核心主题及其高关联邻域术语翻译为标准英文检索词；最多精选 6–8 个高相关邻域概念，避免星图过密失焦。

## 工作流

### 1. 四方向邻域检索
围绕中心概念设计 4 条英文 `queries.json` 批量检索（先 `--check`）：
1. **核心概念主干**：综述与基础定义文献
2. **上游方法与理论底座**：提供表征、算法或实验手段的邻域
3. **平行竞争与替代路线**：解决同问题的对照路线
4. **下游应用与延拓场景**：该概念落地或交叉的新领域

### 2. 构建邻域知识图（`map` 对象）
在 `report_spec.json` 的 `map` 字段写清 `center.label` 与 `neighbors[]`（建议 5–8 个节点）：
- 每个邻居包含：`label`（精炼概念名）、`relation`（短关系标签，如 `提供方法` / `竞争路线` / `上游理论` / `下游应用`）、`what`（**2–3 句实质性原理说明**，禁用一句空泛定义）、`link`（1 句与中心概念的精确联系）、`eids`（绑定的真实文献 ID，如 `["E1", "E3"]`）。
- 同步撰写各绑定文献的 `abstract_zh`（2–3 句中文要点）与 `relation`。

### 3. 校验与渲染
写入 `./<slug>/.raw/report_spec.json`，执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 每一个星图节点必须有至少 1 篇可追溯的真实检索文献（`eids`）支撑，不允许无文献支撑的臆想概念上榜。
- 产出：终端 TUI 摘要（中心定位 + 关键邻域）+ `./<slug>/report.md`（含合法 Mermaid `flowchart LR`）、`report.html`、`references.bib`。
