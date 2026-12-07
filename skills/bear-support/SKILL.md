---
name: bear-support
description: >
  Find peer-reviewed literature supporting a research claim, premise, or mechanism, assess
  evidence strength (direct, partial, indirect), and export structured reports with verified
  BibTeX. Use when the user asks to find supporting evidence, check prior studies backing a claim,
  or "找支持证据/找文献支撑". Do not use when hunting for counter-evidence (bear-counter) or
  full two-sided review (bear-review).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-support — 正面文献支撑检索与强度分级

检索并分级评估支撑研究主张的已发表文献证据，所有题录由脚本严格绑定真实检索数据后确定性渲染。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约与 `bear_render.py` 确定性生成 `report.md` / `report.html` / `references.bib`。

> 跨语言强制：无论用户用中文还是英文提问，传给 `bear_search.py` 的检索式必须为 **3–6 个标准英文学术关键词**（不支持中文库）。若检索过程中任一步返回 `status == "all_failed"`（退出码 `3`），立即停止报告生成。

## 工作流

### 1. 拆解主张（最多 4 个原子主张）
将输入拆分为 1–4 个可独立验证的原子主张（`C1`, `C2`, …）。若含关键方法或材料，追加 1 条方法支撑检索。

### 2. 多角度英文检索
先运行 `python3 "$SKILL_DIR/scripts/bear_search.py" --check`，再将多条英文检索式写入 `./<slug>/.raw/queries.json` 批量执行：
- 对每个原子主张优先覆盖核心机制与代表性结论；按需用 `bear_search.py --show <item_id>` 调取全文摘要。
- 每条精选证据写入 2–3 句**中文学术要点提炼（`abstract_zh`）**，保留原始英文摘要对照。

### 3. 强度分级与报告生成
按三档评估每篇文献：`strong`（`level: 3`，研究问题/模型/结论直接一致）、`medium`（`level: 2`，方向一致但场景或样本有迁移）、`weak`（`level: 1`，仅原理或相关性提示）；并在 `kind` 中标注 `direct` / `partial` / `indirect`。将完整分析写入 `./<slug>/.raw/report_spec.json`，依次执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 只收录经真实检索返回且可核验的英文文献，严禁编造 DOI、作者或引用；若证据强弱分歧，如实标注而不强行归为 `strong`。
- 产出：终端 TUI 摘要（含未采纳原因与证据边界说明）+ `./<slug>/report.md`、`report.html`、`references.bib`。
