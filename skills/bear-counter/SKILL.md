---
name: bear-counter
description: >
  Hunt for contradictions, boundary failures, alternative mechanisms, methodological critiques,
  and replication failures that challenge a claim or research premise. Use when the user asks for
  counter-evidence, weaknesses, or "找反证/找缺陷/压力测试". Do not use when asking only for
  supporting evidence (bear-support) or a balanced two-sided audit (bear-review).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-counter — 反面证据搜寻与五维压力测试

围绕研究主张或核心假设系统性搜寻反证、局限与替代解释，并评估审稿人可能提出的最危险质疑。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约与 `bear_render.py` 确定性生成 `report.md` / `report.html` / `references.bib`。

> 跨语言强制：始终将用户主题转译为 **3–6 个英文学术反证关键词**（如 `negative`, `failed to replicate`, `artifact`, `confounder`, `limitation`）。遇到 `status == "all_failed"`（退出码 `3`）时立即终止，不得把网络不可达解释为“没有反证”。

## 工作流

### 1. 五类反证攻击面设计
根据主张生成覆盖以下五类攻击角度的英文 `queries.json`（先运行 `--check` 再批量执行）：

| `category` 枚举 | 攻击面 | 英文检索线索示例 |
| :--- | :--- | :--- |
| `contradiction` | 直接相反结果 / 零效应研究 | `"<topic>" negative OR null result OR no association` |
| `boundary` | 适用边界坍塌（跨物种/高噪声/新场景） | `"<topic>" boundary OR out-of-distribution OR failure mode` |
| `alternative` | 混淆因素 / 替代因果解释 | `"<topic>" confounder OR alternative mechanism OR artifact` |
| `method` | 核心方法或基准数据集缺陷 | `"<method>" bias OR benchmark leakage OR limitation` |
| `replication` | 后续无法复现或独立验证失败 | `"<topic>" replication failure OR inconsistent` |

### 2. 威胁评级与回应策略
对每条精选反证：
- 标定 `level`（`3`=高威胁、`2`=中威胁、`1`=低威胁）与对应的 `category`。
- 将最危险的反证标为 `"primary": true`。
- 填写一条实质性的 `response`（实验补充、限定结论范围或敏感性分析方向）与 `abstract_zh`（2–3 句中文要点提炼）。

### 3. 确定性校验与渲染
写入 `./<slug>/.raw/report_spec.json`（含 `queries[]` 透明度账本与未检索到反证的零命中角度说明），执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 哪怕某一类攻击面真实检索零命中，也必须留在检索账本并声明“当前关键词下未见相关反证”，不得虚构反方文献。
- 产出：终端 TUI 摘要（标出最强反证与五维矩阵覆盖情况）+ `./<slug>/report.md`、`report.html`（含 5×3 威胁矩阵）、`references.bib`。
