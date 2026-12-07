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

围绕研究主张或核心假设执行多轮渐进式反证搜寻，系统暴露矛盾结果、失效边界与审稿高危质疑。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、渐进式多轮深挖协议（`ultra_low → low → mid`、`./<slug>/.raw` 分轮落盘）与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约与 `bear_render.py` 确定性生成 `report.md` / `report.html` / `references.bib`。

> 跨语言强制：始终将反证视角转译为 **3–6 个英文学术反证关键词**（如 `negative`, `failed to replicate`, `artifact`, `confounder`, `limitation`）。遇 `status == "all_failed"`（退出码 `3`）立即停止，绝不把网络不可达说成“无反证”。

## 工作流（五维探路 × 多轮深挖）

### 1. Round 1：五类攻击面并发探路（`queries_r1.json`）
运行 `--check` 后，构造覆盖以下五类攻击维的 5–6 条英文 `queries_r1.json` 探路：

| `category` 枚举 | 攻击面 | 英文检索线索示例 |
| :--- | :--- | :--- |
| `contradiction` | 直接相反结果 / 零效应研究 | `"<topic>" negative OR null result OR no association` |
| `boundary` | 适用边界坍塌（跨物种/高噪声/新场景） | `"<topic>" boundary OR out-of-distribution OR failure mode` |
| `alternative` | 混淆因素 / 替代因果解释 | `"<topic>" confounder OR alternative mechanism OR artifact` |
| `method` | 核心方法或基准数据集缺陷 | `"<method>" bias OR benchmark leakage OR limitation` |
| `replication` | 后续无法复现或独立验证失败 | `"<topic>" replication failure OR inconsistent` |

### 2. Round 2–3：聚焦最强质疑与补漏（`queries_r2.json`）
细读 Round 1 `--digest` 中浮现的具体混淆因子、基线反超现象或失败亚群名：
- 针对首轮命中信号最危险的 2–3 个攻击维，提取精确术语升级 `--mode low`（核心疑难在 `mid` 有余量时升 `mid`）深入复跑。
- 对 Round 1 零命中的攻击维换方法学批评词或上位词至少补搜 1 轮；依然零命中才标为“未检出相关反证”。

### 3. 威胁评级、核验与渲染
用 `--show <item_id>` 核对高威胁反证完整摘要，标定 `level`（`3` 高 / `2` 中 / `1` 低）与 `category`，将最危险反证标 `"primary": true` 并填写 `response` 回应方向与 `abstract_zh`。写入 `./<slug>/.raw/report_spec.json` 执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 哪怕某类攻击面经两轮补搜仍零命中，也必须在检索账本保留记录并如实声明，严禁虚构反方文献。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`、`report.html`（含 5×3 威胁矩阵）、`references.bib`。
