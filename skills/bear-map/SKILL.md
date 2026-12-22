---
name: bear-map
description: >
  Map the neighboring concepts, competing paradigms, adjacent methods, and upstream/downstream
  relationships around a core concept or method. Use when the user asks what neighbors a topic
  has, wants a conceptual landscape, or says "画研究版图/周边概念关系/相关方向". Do not use for
  historical lineage (bear-trace) or combined onboarding (bear-onboard).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-map — 领域周边概念版图测绘

以核心概念或方法为圆心，经过多轮文献检索扫出直接邻居、上游底座与平行竞争路线，产出可交互学术星图与知识卡片。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid` 与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约与确定性渲染防碰撞胶囊星图）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。常规任务建议 ≤ 2 轮、单次 ≤ 8 条 / 180 秒、累计 ≤ 10 条 / 360 秒；将核心主题及其邻域术语转译为标准英文检索词；最多精选 6–8 个高相关邻域概念（`neighbors <= 8` 上限），避免星图过密失焦。

## 工作流（初版图扫描 × 邻域分支锚定）

### 1. Round 1：四向邻域广度检索（`--q` 或 `queries_r1.json`）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。围绕中心概念设计 4–6 条英文查询（`bohr-cli` 可先用 `ultra_low`/`low`，需更广多源覆盖可用 `--backend open`）：
1. **核心概念主干**：高被引综述与基础定义（可用 `--sort citations`）
2. **上游方法与理论底座**：支撑表征、算法或实验手段的邻域
3. **平行竞争与替代路线**：同问题的对照解法
4. **下游应用与延拓场景**：最新落地或交叉方向

### 2. Round 2：邻域分支深挖与多篇交叉锚定（`queries_r2.json`）
阅读 Round 1 综述与摘要后，提炼出 6–8 个真实高频邻域专名：
- 对代表性文献尚不足 2 篇的邻域分支或竞争路线，发起第 2 轮精准补充检索（`queries_r2.json`，可按需加 `--snowball`，升档 `--mode low`），确保核心邻居均有扎实文献锚定；仅对 `abstract_truncated: true` 的重点综述调用 `--show` 查看完整摘要。

### 3. 构建 `map` 与深度综述后渲染
在 `report_spec.json` 写清 `center.label` 与 `neighbors[]`（含 `label`、`relation`、**2–3 句实质性 `what` 原理**、`link` 与绑定 `eids`），并必须补全：
- **单篇精读**：每篇支撑文献填 `study_design`、`key_findings` 与 `implication`（说明在领域版图中的坐标与作用）。
- **深度综述（`synthesis`）**：串讲中心概念的上下游依赖链条，并横向对比不同邻域流派/技术路线的适用前提与优劣权衡。
- **行动方案（`actions`）与研究方向（`research_directions`）**：提供面向不同科研目标的技术选型路径，以及跨邻域交叉融合的开放研究方向。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-map --topic "<核心概念>" --out-spec "./<slug>/.raw/report_spec.json"
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 常规邻域节点（`neighbors[]`，最多 8 个）必须至少绑定 1 篇真实检索文献（`eids`）；仅针对经检索证实暂无直接文献关联但机理重要的过渡/边界假设，才允许设置 `"unanchored_hypothesis": true` 并填写 `hypothesis_rationale` 说明推断依据，严禁伪造 `eids` 或混充已实证邻居。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`（含合法 Mermaid `flowchart LR`）、`report.html`、`references.bib`。
