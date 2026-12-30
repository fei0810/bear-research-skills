---
name: bear-support
description: >
  Find peer-reviewed literature supporting a research claim, premise, or mechanism, assess
  evidence strength (direct, partial, indirect), and export structured reports with verified
  BibTeX. Use when the user asks to find supporting evidence, check prior studies backing a claim,
  or "找支持证据/找文献支撑". Do not use when hunting for counter-evidence (bear-counter) or
  full two-sided review (bear-review).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.2"
---

# bear-support — 正面文献支撑检索与强度分级

通过渐进式多轮检索寻找支撑研究主张的已发表英文文献，并完成三级强度评定与真实题录绑定渲染。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid`、`./<slug>/.raw` 分轮保存与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约与确定性生成 `report.md` / `report.html` / `references.bib`）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。常规任务建议 ≤ 2 轮、单次 ≤ 8 条 / 180 秒、累计 ≤ 10 条 / 360 秒；检索式必须为 **3–6 个标准英文学术关键词**；遇 `status == "all_failed"`（退出码 `3`）立即停止。

## 工作流（渐进式多轮深挖）

### 1. 拆解主张（最多 4 个原子主张）
将输入拆分为 1–4 个可独立验证的原子主张（`C1`, `C2`, …）。常规任务直接启动检索，无需先单独调用 `--check --digest`（脚本会在批次输出顶层自动返回 `credential_tiers`）。

### 2. Round 1：多角度广度探路（`--q` 或 `queries_r1.json`）
针对各原子主张铺开 4–6 条正交英文查询（兼顾“直接结论验证 + 关键机制/方法基石”；`bohr-cli` 可先用 `--mode ultra_low` 或 `low`，单条默认约 5 篇，需更广多源覆盖时用 `--backend open`），支持可重复 `--q` 内联或写入 `./<slug>/.raw/queries_r1.json` 并发执行。

### 3. Round 2–3：术语雪球校准与引文扩展（`queries_r2.json`）
审阅 Round 1 富化 `--digest`（含 `venue`、`first_author`、`publication_date`、`abstract_truncated` 与保留 `Results/Conclusions` 尾段的关键摘要）后，提取精准分子/机制/队列/算法专名，构造 `queries_r2.json`（可按需加 `--snowball`）二次深挖（所有轮次写入同一个 `--out "./<slug>/.raw"`）：
- 对核心高价值主张升档至 `--mode low`（若核心主张仍仅获弱支撑且 `credential_tiers` 显示 `mid` 余量充足，可追加 `queries_r3.json` 升级 `--mode mid`）。
- 对首轮命中薄弱或零命中的子主张换同义专名/上位词补搜；仅对 `abstract_truncated: true` 且拟作 `primary: true` / `level: 3` 的重点文献用 `--show <item_id>` 读完整英文摘要。
*(轻量例外：极窄单一事实在 Round 1 已获多篇高置信直接证据时可提前收尾。)*

### 4. 深度综合、强度分级与报告生成
按 `strong`（`level: 3`，研究对象/变量/结论直接一致）、`medium`（`level: 2`，方向一致但场景迁移）、`weak`（`level: 1`，原理或背景提示）三档分级，并在 `kind` 标 `direct` / `partial` / `indirect`。写入 `./<slug>/.raw/report_spec.json` 时必须补全：
- **单篇精读**：每篇填写 `study_design`、`key_findings`（2–4 条）与 `implication`（2–4 句说明为何支撑主张及边界）。
- 写首屏结论前，逐句核查样本量、研究对象、终点、时间及检验类型，附对应文献编号。将随访观察与预设检验分开陈述，不能把相近结果写成已证明等效或非劣效。
- **深度综述（`synthesis`）**：按各原子主张（`C1..C4`）分析证据链厚度、临床/机理证据落差与局限。
- **行动方案（`actions`）与研究方向（`research_directions`）**：给出论文 Introduction / Methods / Discussion 的具体引证编排步骤，以及针对“仅获部分支撑”主张的补强实验方向。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-support --topic "<主题>" --out-spec "./<slug>/.raw/report_spec.json"
# 按轮追加或整包写入后：
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 只收录真实检索返回且可核验的英文文献，严禁编造 DOI、作者或引用；若证据仅达部分支撑，首屏结论明确说明不可拔高。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`、`report.html`、`references.bib`。
