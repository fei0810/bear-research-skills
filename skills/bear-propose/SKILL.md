---
name: bear-propose
description: >
  Evaluate and stress-test a candidate research idea across three stages—novelty/scooping check,
  supporting premise grounding, and counter-evidence stress testing—to deliver a concrete
  positioning and feasibility judgment. Use when the user pitches an idea, prepares a proposal, or
  says "开题评估/评估选题/想法可行吗". Do not use when doing a pure novelty check (bear-scoop).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-propose — 研究想法三阶开题评估工作流

对一个候选研究构想串联“新意查重 → 前提支撑 → 反面压力测试”三阶检索，明确指出想法哪里安全、前提是否成立、审稿人最可能卡在哪里，以及如何微调定位。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约（三阶段 `phase` 标识 + `verdict.tri` + `scoop` + 反证五维）及 `bear_render.py` 渲染。

## 工作流（三阶一体化执行）

### 1. 三阶英文检索规划
先执行 `bear_search.py --check`，将三阶检索合并写入 `./<slug>/.raw/queries.json` 一次调度执行：
1. **查重阶（`phase: "scoop"`）**：6 角度英文查重（重点捕捉直接撞车与近两年抢发；携带 `recent_years: 2` 时自动结合 `biorxiv`、`medrxiv`、`arxiv` 预印本扫库）。
2. **支撑阶（`phase: "support"`）**：针对构想最依赖的 1–2 个隐含核心假设找正面文献基石。
3. **反证阶（`phase: "counter"`）**：覆盖失败边界、混淆因子与替代解释（至少保留强威胁与边界失效风险）。

### 2. 三阶编号与联合定位
- 为避免跨阶段编号冲突，建议 `evidence[].id` 采用分阶段前缀：`sc-1, sc-2…`（查重，附 `axes` 与 `angle_index`）、`sp-1, sp-2…`（支撑）、`ct-1, ct-2…`（反证，附 `category` 与 `response`）。
- 在 `scoop.quiet_angle_indices` 标出尚未拥挤的切入方向；在 `verdict.tri` 分别总结撞车安全区、核心前提强度与最致命审稿质疑，并在 `actions[]` 给出具体可落地的想法修正路线。

### 3. 校验与渲染
写入 `./<slug>/.raw/report_spec.json`，执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 哪怕查重发现存在直接撞车（`direct`），也继续跑完支撑与反证两阶，才能回答“能否通过微调问题域或方法组合完成差异化绕开”。
- 产出：终端 TUI 三阶评估摘要 + `./<slug>/report.md`、`report.html`（含三阶段步进器与 Tab 切换视图）、`references.bib`。
