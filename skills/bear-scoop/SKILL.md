---
name: bear-scoop
description: >
  Check research novelty and overlap risk across peer-reviewed literature and preprints, mapping
  collisions into direct overlaps, method twins, problem twins, and neighbors. Use when the user
  asks whether an idea has been done, requests a novelty/scoop check, or says "查重/防撞车/创新性评估"
  (optionally pass -r for recent 2-year preprints). Do not use for concept landscaping (bear-map).
license: CC-BY-NC-SA-4.0
metadata:
  author: 熊言熊语
  version: "1.1.0"
---

# bear-scoop — 研究撞车排查与四轴重叠判别

判断拟开展的研究想法是否已有完全撞车、同题异法或同法异题工作，并给出拥挤区与安静区避让建议。

## 运行约定

先读取并遵守本技能目录的两份共享规范：
- `references/search-backends.md`：Step 0 `--check` 探测、`SKILL_DIR` 绝对路径调用、`./<slug>/.raw` 存储与**英文检索式**硬约束。
- `references/output-system.md`：`report_spec.json` 契约与 `bear_render.py` 确定性渲染（`report.html` 内置防重叠极坐标碰撞雷达图）。

> 参数提示：若用户传入 `-r` 或强调“近期抢发 / 近两年预印本”，在检索配置中开启 `--recent-years 2 --sort date --include-no-abstract`；脚本会自动联合 **`biorxiv`、`medrxiv` 与 `arxiv`** 扫库以捕捉最新生命科学、临床医学及计算领域未正式刊印预印本。

## 工作流

### 1. 六角度正交检索
将用户研究想法拆成 6 个英文检索视角（对应极坐标 `angle_index: 0..5`）写入 `./<slug>/.raw/queries.json` 执行：
- `0` 字面表述（完整想法核心术语）
- `1` 方法中心（相同技术路线 / 模型 / 算法）
- `2` 问题中心（相同科学问题 / 任务目标）
- `3` 结论中心（相同现象或预期规律）
- `4` 相邻领域（近亲问题或同族方法）
- `5` 抢发标题与预印本专线（模拟最直接撞车的论文标题关键词；生命/医学方向联合 `biorxiv,medrxiv`，计算/交叉方向联合 `arxiv`；开 `-r` 时加 `--recent-years 2 --sort date`）

### 2. 四轴重叠打分与分层判定
对每条精选论文按四轴打分（`0`=不同、`1`=部分重叠、`2`=相同），写入 `axes: { "problem": 0..2, "method": 0..2, "conclusion": 0..2, "setting": 0..2 }`：

| `problem` | `method` | `conclusion` | `setting` | 自动归类 (`scoop_layer`) |
| :--- | :--- | :--- | :--- | :--- |
| ≥1 且 total ≥ 7 | ≥1 | ≥1 | 0..2 | `direct`（直接撞车） |
| 0 或 1 | 2 | 0..2 | 0..2 | `method_twin`（同法异题） |
| 2 | 0 或 1 | 0..2 | 0..2 | `problem_twin`（同题异法） |
| 2 | 2 | ≥1 | 0..2 | `direct`（核心三轴全撞） |
| 2 | 2 | 0 | 0..2 | `problem_twin`（同题同法但结论相反） |
| 其余组合 | — | — | — | `neighbor`（邻近相关） |

同时总结 `scoop.crowded_zone`（已扎堆方向）与 `scoop.quiet_zone`（空白可切入角度）。

### 3. 校验与渲染
写入 `./<slug>/.raw/report_spec.json`，执行：

```bash
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json" --lint
python3 "$SKILL_DIR/scripts/bear_render.py" "./<slug>/.raw/report_spec.json"
```

## 边界

- **缺位说明**：未搜索专利库、在审闭源投稿、会议口头报告与非公开预印本，须在结论局限中明确写出。
- 产出：终端 TUI 摘要（撞车风险信号、拥挤区与安静区建议）+ `./<slug>/report.md`、`report.html`、`references.bib`。
