---
name: bear-onboard
description: >
  Rapidly onboard a researcher onto an unfamiliar topic or domain by combining conceptual
  neighbor mapping (spatial landscape) with historical lineage reconstruction (temporal
  evolution) and highlighting shared hub concepts. Use when the user asks to quickly learn a new
  field, get a crash course/primer, or says "快速入门新方向/冷启动调研". Do not use when asking
  for novelty check or research proposal framing (bear-propose).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-onboard — 新领域快速入门工作流（版图＋脉络双维导图）

为跨领域或冷启动研究者在单次运行中同时建立“周围有哪些核心概念（版图）”与“问题如何一步步走到今天（脉络）”，并提炼横跨双维度的枢纽概念与推荐精读起点。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约（同时填写 `map`、`trace`、`hubs`）及 `bear_render.py` 确定性生成。

## 工作流（双维串联，不重复检索）

### 1. 联合英文检索设计
先运行 `--check`，设计合并覆盖空间邻域（核心定义 / 上游方法 / 竞争路线 / 下游应用）与时间脉络（高被引奠基 `--sort citations` + 近三年进展 `--recent-years 3 --sort date`）的 `queries.json` 并一次执行。

### 2. 双维建模与枢纽提取
在 `report_spec.json` 中同时填写：
- **`map`**（邻域星图，标注 `phase: "map"` 证据）：5–7 个核心邻域概念及实质性 `what` / `link` 解释。
- **`trace`**（演进时间轴，标注 `phase: "trace"` 证据）：按年份升序排列的关键转折与断层。
- **`hubs`**（枢纽概念）：识别同时出现在邻域版图与历史脉络交汇处的 2–4 个关键枢纽概念（分别在 `neighbors` 与 `nodes` 标 `"is_hub": true`），说明 `why_hub`，并在 `actions[]` 给出新手精读顺序（第 1 篇读什么综述，第 2 篇看哪条方法线）。

### 3. 统一校验渲染
写入 `./<slug>/.raw/report_spec.json`，执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 版图节点与历史节点共享同一个精选文献池去重计数，不得对同一篇高被引综述做相互割裂的重复计数；缺少过渡文献的年份如实标成断层节点。
- 产出：终端 TUI 导览（关键枢纽 + 推荐入门路径）+ `./<slug>/report.md`、`report.html`（内置版图星图与演进时间线切换视图）、`references.bib`。
