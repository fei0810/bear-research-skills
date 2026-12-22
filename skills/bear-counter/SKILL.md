---
name: bear-counter
description: >
  Hunt for contradictions, boundary failures, alternative mechanisms, methodological critiques,
  and replication failures that challenge a claim or research premise. Use when the user asks for
  counter-evidence, weaknesses, or "找反证/找缺陷/压力测试". Do not use when asking only for
  supporting evidence (bear-support) or a balanced two-sided audit (bear-review).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-counter — 反面证据搜寻与五维压力测试

围绕研究主张或核心假设执行多轮渐进式反证搜寻，系统暴露矛盾结果、失效边界与审稿高危质疑。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid`、`./<slug>/.raw` 分轮保存与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约与确定性生成 `report.md` / `report.html` / `references.bib`）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。常规任务建议 ≤ 2 轮、单次 ≤ 8 条 / 180 秒、累计 ≤ 10 条 / 360 秒；始终将反证视角转译为 **3–6 个英文学术反证关键词**（如 `negative`, `failed to replicate`, `artifact`, `confounder`, `limitation`）；遇 `status == "all_failed"`（退出码 `3`）立即停止，绝不把网络不可达说成“无反证”。

## 工作流（五维探路 × 多轮深挖）

### 1. Round 1：五类攻击面并发探路（`--q` 或 `queries_r1.json`）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。构造覆盖以下五类攻击维的 5–6 条英文查询（`--q` 内联或 `queries_r1.json`）探路：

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

### 3. 威胁评级、深度解析与渲染
依据富化 `--digest`（若 `abstract_truncated: true` 再用 `--show <item_id>` 核对完整摘要）标定 `level`（`3` 高 / `2` 中 / `1` 低）与 `category`，将最危险反证标 `"primary": true`。写入 `./<slug>/.raw/report_spec.json` 时必须补全：
- **单篇精读**：每篇填写 `study_design`、`key_findings`、`implication` 及可执行 `response` 预案。
- **深度综述（`synthesis`）**：深度剖析反证背后的混杂机制与边界坍塌根因，对比不同攻击维的威胁权重。
- **行动方案（`actions`）与研究方向（`research_directions`）**：按优先级列出审稿人攻防话术与必做对照/消融步骤，并提炼“将当前研究限制转化为新课题”的衍生方向。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-counter --topic "<主题>" --out-spec "./<slug>/.raw/report_spec.json"
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- 哪怕某类攻击面经两轮补搜仍零命中，也必须在检索账本保留记录并如实声明，严禁虚构反方文献。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`、`report.html`（含 5×3 威胁矩阵）、`references.bib`。
