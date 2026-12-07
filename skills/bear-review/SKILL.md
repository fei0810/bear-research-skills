---
name: bear-review
description: >
  Conduct a balanced two-sided literature review by auditing both supporting evidence and
  counter-evidence/limitations for a claim, hypothesis, or manuscript argument, then synthesize an
  overall evidence posture. Use when the user asks to evaluate a hypothesis objectively, do a
  two-sided audit, or says "正反双侧审视/客观评估主张/双面综述". Do not use when proposing a new
  topic (bear-propose) or one-sided support/counter queries.
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-review — 正反双侧文献审视工作流

对同一研究主张独立运行“正面支撑检索”与“反面压力测试”，交叉对比两方证据后给出客观、审慎的综合判决。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约（含三栏判决 `verdict.tri` 与跨侧独有洞察 `cross_analysis`）及 `bear_render.py` 确定性生成。

## 工作流（单次会话一体化流水线）

### 1. 正反独立双路检索
先执行 `bear_search.py --check`，将正方多主张检索与反方五维攻击检索共同写入 `./<slug>/.raw/queries.json` 并统一执行：
- 正方记录标 `"phase": "support"`（`kind`: `direct` / `partial` / `indirect`）。
- 反方记录标 `"phase": "counter"`（`category`: `contradiction` / `boundary` / `alternative` / `method` / `replication` + `response` 回应方向）。

### 2. 交叉审视与三栏判决
避免简单罗列正反清单，重点提炼 `cross_analysis`：
- `support_only`：只有综合正方全局才能识别的核心支撑支点。
- `counter_only`：正方检索系统性忽略、但在反方检索中暴露的关键限制。
- `verdict.tri`：左栏支持侧最强结论、中栏综合证据格局（自动配张力条）、右栏反对侧最高威胁。

### 3. 统一去重渲染
写入 `./<slug>/.raw/report_spec.json`，依次执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 正反两侧统一写入单一 `./<slug>/references.bib`，由 `bear_render.py` 自动完成全局 DOI 去重与 LaTeX 转义；结论必须显式标出哪侧占优及前提条件，禁用“既支持又反对”的模棱两可表述。
- 产出：终端 TUI 双侧总结 + `./<slug>/report.md`、`report.html`、`references.bib`。
