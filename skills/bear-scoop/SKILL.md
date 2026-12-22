---
name: bear-scoop
description: >
  Check research novelty and overlap risk across peer-reviewed literature and preprints, mapping
  collisions into direct overlaps, method twins, problem twins, and neighbors. Use when the user
  asks whether an idea has been done, requests a novelty/scoop check, or says "查重/防撞车/创新性评估"
  (optionally pass -r for recent 2-year preprints). Do not use for concept landscaping (bear-map).
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-scoop — 研究撞车排查与四轴重叠判别

通过多轮正交查重判断研究想法是否已有直接撞车、同题异法或同法异题工作，并定位拥挤区与安静区切入角。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- 执行环境说明与构造多轮英文检索前，读取 [references/search-backends.md](references/search-backends.md)（[scripts/bear_search.py](scripts/bear_search.py)：`--q` / `--queries-file` 并发检索、`--snowball` 引文雪球、富化 `--digest`、`bohr-cli` 阶梯升档 `ultra_low → low → mid` 与**英文检索式**硬约束）。
- 编写 `report_spec.json` 与执行渲染前，读取 [references/output-system.md](references/output-system.md)（[scripts/bear_render.py](scripts/bear_render.py)：`report_spec.json` 深度契约与确定性渲染 `report.html` 极坐标防碰撞雷达图）。
- **默认中文与说人话文风**：即使输入只是英文论文标题、DOI、arXiv ID 或英文关键词，报告正文与回复也必须默认用简体中文（论文原标题、专名缩写与 Original Abstract 保留英文）；禁用汇报黑话/工程俚语（赋能、抓手、落盘、兜底、词元等）、空洞过渡语（值得注意的是、综上所述）与超长难句，按 STE 原则一句一事、直写具体对象与数据边界。

> 首次引导与预算约定：`bear_search.py --check --digest` 只读。首次最多用一句 `onboarding_notice` 说明通道，直接开始检索。个人配置不可读时不提权、不要求填 Key。仅用户询问时按共享规范解释设置位置。常规任务建议 ≤ 2 轮、单次 ≤ 8 条 / 180 秒、累计 ≤ 10 条 / 360 秒；若用户传入 `-r` 或强调“近期抢发 / 近两年预印本”，开启 `--recent-years 2 --sort date --include-no-abstract`；脚本会自动联合 **`biorxiv`、`medrxiv` 与 `arxiv`** 扫库并剔除无日期不确定条目。

## 工作流（广度六维 × 重点升档复跑）

### 1. Round 1：六角度正交宽扫（`queries_r1.json`）
常规任务直接检索，无需先单独跑 `--check --digest`（批次输出自动返回 `credential_tiers`）。拆解 6 个英文视角（对应雷达 `angle_index: 0..5`）写入 `queries_r1.json` 并发探路（`bohr-cli` 下宽泛角度先用 `--mode ultra_low`，需更广多源覆盖可用 `--backend open`）：
- `0` 字面表述、`1` 方法中心、`2` 问题中心、`3` 结论中心、`4` 相邻领域（同义术语）
- `5` 抢发标题与预印本专线（生医加 `biorxiv,medrxiv`，计算/工程加 `arxiv`，开 `-r` 时加 `recent_years: 2`）

### 2. Round 2–3：锁定高危象限升档精查（`queries_r2.json`）
审阅 Round 1 撞车信号，聚焦疑似撞车最密的 2–3 个高危象限与近两年预印本：
- 提取竞品论文真实使用的领域黑话与核心方法名，升级 **`--mode low`**（最关键模糊边界可升 `mid`）深度复跑；生医/临床方向建议追加一轮 `biorxiv,medrxiv,arxiv` 预印本专线（`--recent-years 2`）防止漏掉刚挂出的预印本。
- 仅对 `abstract_truncated: true` 的高危撞车候选调用 `--show <item_id>` 读完整摘要后完成四轴打分。

### 3. 四轴打分与分层判定
按四轴打分（`0`=不同、`1`=部分重叠、`2`=相同），写入 `axes: { "problem": 0..2, "method": 0..2, "conclusion": 0..2, "setting": 0..2 }`：

| `problem` | `method` | `conclusion` | `setting` | 自动归类 (`scoop_layer`) |
| :--- | :--- | :--- | :--- | :--- |
| ≥1 且 total ≥ 7 | ≥1 | ≥1 | 0..2 | `direct`（直接撞车） |
| 0 或 1 | 2 | 0..2 | 0..2 | `method_twin`（同法异题） |
| 2 | 0 或 1 | 0..2 | 0..2 | `problem_twin`（同题异法） |
| 2 | 2 | ≥1 | 0..2 | `direct`（核心三轴全撞） |
| 2 | 2 | 0 | 0..2 | `problem_twin`（同题同法但结论相反） |
| 其余组合 | — | — | — | `neighbor`（邻近相关） |

提炼 `scoop.crowded_zone` 与 `scoop.quiet_zone`，写入 `./<slug>/.raw/report_spec.json` 时必须补全：
- **单篇精读**：每篇竞品填写 `study_design`、`key_findings`（拆解其具体数据集/方法设置）与 `implication`（清晰说明与你想法的差异及撞车风险点）。
- **深度综述（`synthesis`）**：分析拥挤区为何扎堆、横向比较最危险直接撞车/孪生竞品的技术分水岭，论证安静区的差异化壁垒。
- **行动方案（`actions`）与研究方向（`research_directions`）**：给出选题定位微调/标题改写方案，以及避开撞车的高潜力衍生切入课题。

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" --init-spec --skill bear-scoop --topic "<想法标题>" --out-spec "./<slug>/.raw/report_spec.json"
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --fix --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- **缺位说明**：未覆盖专利库、在审闭源投稿、会议口头报告与非公开预印本，须在结论局限中如实写出。
- 产出：终端 TUI 摘要 + `./<slug>/report.md`、`report.html`、`references.bib`。
