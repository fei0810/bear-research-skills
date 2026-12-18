# Bear Research

从一个问题出发，查英文文献，读原始证据，再沿着有疑问的地方追问。你可以先看[一份 ctDNA 调研报告](https://kaopubear.top/bear-research-skills/cases/bear-support/report.html)，或看 [21 秒插件演示](https://kaopubear.top/bear-research-skills/assets/films/dsh.mp4)。

**在 DeepSeek Harness 桌面版或 Web 版里使用**，请[安装 DSH 插件](#安装-dsh-插件)。插件内置全部调研技能，提供报告中心、选段追问和返回原文的功能，无需重复安装 Skills。

**在 Codex、Claude Code、Cursor 等助手里使用**，请[安装 Bear Research Skills](#快速安装)。在玻尔科学空间里使用，请看[首次使用说明](#第一次在玻尔科学空间使用)。一个路由入口可以帮你从九个执行技能里选择方法，也可以直接指定技能。

两种用法共用这个仓库，插件与 Skills 分别发布版本。[官网与示例](https://kaopubear.top/bear-research-skills/)　[版本更新说明](#版本更新说明)　[全部版本](https://github.com/fei0810/bear-research-skills/releases)

## 安装 DSH 插件

以下命令适用于已安装 `dsh` 命令行的 macOS。先启动一次 DeepSeek Harness 桌面版，保存工作并完全退出。首次安装和从 0.4.0 升级都用以下命令。下载 [0.4.1 安装包](https://github.com/fei0810/bear-research-skills/releases/download/dsh-v0.4.1/dsh-bear-research-0.4.1.tgz)和 [SHA256SUMS](https://github.com/fei0810/bear-research-skills/releases/download/dsh-v0.4.1/SHA256SUMS)，保留原名并放在同一个新目录，避免误用旧版校验文件。在该目录的终端中运行以下命令。

```sh
shasum -a 256 -c SHA256SUMS &&
dsh plugin --profile desktop add --offline "$PWD/dsh-bear-research-0.4.1.tgz"
```

重新打开 DSH，在「插件」中确认 Bear Research 已启用。在「设置 → 模型」选好模型，选择工作区，在「Bear Research 文献调研」里提问。报告生成后，打开「报告中心」，选中一句话点「追问选段」，检查草稿并补充问题后再发送。追问会话每轮最多补查一次 Europe PMC，不能写文件或生成新报告。需要独立报告时，点「另开调研」，在新会话中写明问题并发送。模型费用按 DSH 中所选服务计算。

Web 版请把命令中的 `desktop` 换成 `web`。[模型与检索密钥设置](#检索通道与-api-key-配置指南)　[安装与卸载说明](https://github.com/fei0810/bear-research-skills/blob/main/dsh/README.md)　[插件源码](https://github.com/fei0810/bear-research-skills/tree/main/dsh)　[发布记录](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.4.1)

## 第一次在玻尔科学空间使用

在桌面端选择「本地」并绑定工作空间。在「智能体广场」的「技能」中确认已启用所需的 Bear 技能。也可以把仓库 `skills/` 下需要的 `bear-*` 文件夹放在该空间的 `.bohrium/skills/` 下，每个文件夹内直接包含 `SKILL.md`。使用 `bear-research` 路由时请一并安装需要的执行技能，体检示例默认使用 `bear-support`。

可以先问「帮我快速入门检索增强生成，给出关键论文和阅读顺序」。玻尔桌面端的模型配置与文献库密钥分开管理。

## 快速安装

### 方式 A：通用 Agent Skills CLI（Claude Code / Codex / Antigravity / Cursor 等）

```bash
npx skills add fei0810/bear-research-skills
```

### 方式 B：Claude Code 插件安装

```text
/plugin marketplace add fei0810/bear-research-skills
/plugin install bear-research@bear-research
```

### 方式 C：本地克隆＋软链接（源码开发 / 本地验证推荐）

```bash
git clone https://github.com/fei0810/bear-research-skills.git
mkdir -p ~/.claude/skills ~/.agents/skills
for d in bear-research-skills/skills/bear-*; do
  ln -sfn "$(pwd)/$d" "$HOME/.claude/skills/$(basename "$d")"
  ln -sfn "$(pwd)/$d" "$HOME/.agents/skills/$(basename "$d")"
done
```

> 上述通配符 `bear-research-skills/skills/bear-*` 已同步包含路由入口 `bear-research` 与全部 9 个执行技能；所有用户默认均为常规个人用户安装路径，无需企业 SSO 或额外跳转步骤。

---

## 检索通道与 API Key 配置指南

**先用公开来源就可以开始。** 在 DSH 中发送问题需要一个可用模型。读本地报告无需调用模型。使用 PubMed、Europe PMC 等公开来源可以先不填文献检索密钥，具体可用性和额度取决于服务与网络。

| 要做的事 | 在哪里设置 |
| --- | --- |
| 给 DSH 配置模型 | 按首次启动引导，或打开 DSH「设置 → 模型」，在所选服务里配置模型凭据。其他 AI 助手使用各自的模型设置。 |
| 选择默认来源、调研范围和语言 | 打开「设置 → Bear Research」。这里只保存三项偏好，没有密钥输入框。要使用这些偏好，请点「填入草稿」或「追加要求」。 |
| 为正式调研启用玻尔或提高公开库额度 | 插件和独立 Skills 都使用运行检索脚本的环境。可沿用已有玻尔 CLI 登录，或在个人电脑的 `~/.bear-research/.env` 按需配置检索凭据。该文件不用于填写 DSH 的模型密钥。 |

### 先检查可用来源

在「Bear Research 文献调研」的空白输入框上方选「环境体检」，点「填入草稿」，检查后发送。使用独立 Skills 时也可以说「检查 Bear 文献检索配置，只告诉我哪些来源可用，先别查论文」。在 DSH 的「报告追问」会话里只能补查 Europe PMC，没有环境体检功能。

在仓库根目录可以直接运行以下命令。单独安装的用户请将路径换成已安装执行技能里的 `scripts/bear_search.py`。

```sh
python3 skills/bear-support/scripts/bear_search.py --check --onboarding
```

`--check` 是只读检查，不会创建配置或执行登录。Skills 1.3.0 的首次体检提示可能误称「已自动生成空模板」。如果文件不存在，请按下一节创建。首次实际检索也可能创建模板。体检显示已识别某个字段，只说明脚本读到了配置，服务是否接受仍要看实际请求。

### 按需配置文献检索密钥

如果只使用公开来源，可以跳过这一步。要创建或补齐个人模板，请单独运行下列命令。已填的字段会保留。

```sh
python3 skills/bear-support/scripts/bear_search.py --init-env
```

用本机文本编辑器打开 `~/.bear-research/.env`，只填用到的字段并保存。macOS 可以在访达按 ⇧⌘G，输入 `~/.bear-research/`，再按 ⇧⌘. 显示隐藏文件。不要把密钥发到对话、报告或 Git 仓库。

| 服务 | 个人配置字段 | 获取方式 |
| --- | --- | --- |
| 玻尔 CLI | `BOHR_ACCESS_KEY` | 已登录时可跳过。参阅[玻尔 CLI 说明](https://www.bohrium.com/bohr-cli/intro)和[账户与安全](https://www.bohrium.com/settings/account)。 |
| OpenAlex | `OPENALEX_API_KEY` | [API 设置](https://openalex.org/settings/api) |
| PubMed | `NCBI_API_KEY` | [NCBI 账户设置](https://www.ncbi.nlm.nih.gov/account/settings/) |
| Semantic Scholar | `S2_API_KEY` | [申请 API Key](https://www.semanticscholar.org/product/api#api-key-form) |
| Crossref | `CROSSREF_MAILTO` | 可选填联系邮箱。 |

保存后在实际使用的助手里再次体检。桌面端、远程主机和终端的可读目录可能不同。如果当前环境读不到个人配置，请保留原有权限并先用公开来源。Skills 1.3.0 在实际检索时可能使用已配置的 `BOHR_ACCESS_KEY` 尝试登录玻尔 CLI。使用 Exa 或 Parallel 等付费服务前请确认费用。

### 文献检索通道

常规检索优先尝试玻尔 CLI，再尝试兼容的 `sci` 和公开学术库。公开来源包括 PubMed、Europe PMC、Crossref、OpenAlex、Semantic Scholar、arXiv、bioRxiv 与 medRxiv。可以指定 `--backend open` 使用公开库。论文版本追踪可用 `--no-paid` 跳过付费增强。在 DSH 中选「仅公开来源」并将要求填入草稿，发送前确认限制已经写入。

### 检索深度与多轮迭代机制（默认 2–3 轮深挖）

- **同轮批量并发，跨轮术语校准**：所有技能默认采用 **2–3 轮渐进式深挖**（同一轮多角度写入 `queries_r1.json`、`queries_r2.json` 并发调度，累计 6–15+ 条查询），而非单一查询一把过。Agent 会阅读首轮摘要中的精准学术专名与靶点线索后再发起第 2 轮校正检索与缺口追索。
- **`bohr-cli` 阶梯升档（`ultra_low → low → mid`）**：第 1 轮广度探路优先使用免费快速的 `ultra_low`；聚焦高价值方向后第 2 轮升级 `low`（语义重排）；遇到疑难关键论点且余量充足时，第 3 轮可按需升级 `mid` 深度评估。
- **工作流因果分轮**：例如 `bear-propose` 严格先跑第 1 轮撞车排查定位“安静区”，再携带安静区精准切入点启动第 2 轮支撑与反证检索；`bear-onboard` 先扫版图锁定“枢纽概念”，再沿着枢纽做历史溯源。

### 检索语种与适用范围说明

- 本技能集专注于**国际英文学术文献检索**（暂不支持中文论文库检索）。
- 无论你用中文还是英文描述研究主题或科学假设，Agent 均会在执行检索前将其自动提炼为 3–6 个标准英文学术检索词 / MeSH 术语，并在报告的检索透明度账本中同时记录你的原始中文输入与实际英文检索式。

---

## 技能总览与统一交付结构

### 1 个智能路由入口（`bear-research`）

- **何时调用 `bear-research`**：当你只有宽泛想法、不确定该选哪款 `bear-*` 技能、需要规划多阶段串联路线（如先 `bear-onboard` 冷启动再 `bear-propose` 开题评估），或想做套件环境与密钥体检时，直接触发 `bear-research`（如说「帮我做文献调研」「不知道用哪个 bear 技能」「规划调研路径」）。它会在最多 1 轮澄清后推荐合适方案并交接执行。
- **何时直调专项技能**：如果需求已经明确指向具体任务（例如查重用 `bear-scoop`、找反证用 `bear-counter`、预印本双向溯源或 `.bib` 升级用 `bear-paper-evolve`），直接调用对应技能即可，无需经由路由中转。
- **轻量结构**：`skills/bear-research/` 仅含 `SKILL.md`，不内置重复脚本与参考文档，实际检索、版图生成与渲染均由交接后的目标执行技能完成。

### 6 个基础与专题技能

| 技能 | 定位 | 核心输出与可视化特色 |
| :--- | :--- | :--- |
| **`bear-support`** | 正面支撑证据检索与强度分级 | 三档证据强度阶梯图 + 主张映射表 |
| **`bear-counter`** | 五维反面证据与审稿压力测试 | 5×3 威胁热力矩阵 + 最危险反证应对卡 |
| **`bear-scoop`** | 撞车查重（支持 `-r` 近 2 年抢发） | 四轴撞车判别（direct/twin/neighbor）+ 极坐标防重叠雷达图 |
| **`bear-map`** | 核心概念周边科研版图测绘 | 椭圆胶囊防重叠 SVG 星图 + 合规 Mermaid 版图 |
| **`bear-trace`** | 研究问题历史脉络与范式演进 | 贯通时间脊线图 + 空白年代诚实断层标记 |
| **`bear-paper-evolve`** | 预印本⇄正式发表双向溯源、版本 Diff 与审稿解剖 | 生命周期泳道（`Since v1 ↔ 日历轴`）与结构偏移哑铃图 + `.bib` 保 Key 升级 + `watchlist.json` 增量追更 |

![Bear Research Skills 五大核心基础动作：支撑、挑战、版图、撞车与溯源（v1.2.0 另增 bear-paper-evolve）](https://raw.githubusercontent.com/fei0810/bear-research-skills/gh-pages/assets/core-skills.png)

### 3 个组合工作流

| 工作流 | 串联阶段 | 典型使用场景 |
| :--- | :--- | :--- |
| **`bear-review`** | 正面支撑 ＋ 反面压力测试 | 投稿前自查或客观评估一条存在争议的科学假设（三栏判决 + 张力条） |
| **`bear-onboard`** | 概念版图 ＋ 演进脉络 | 跨方向冷启动调研，自动提取共现枢纽概念（Hubs）与新手精读路线 |
| **`bear-propose`** | 查重 → 前提支撑 → 反证压力测试 | 形成开题计划前评估想法可行性、安全切入角与定位微调策略 |

![Bear Research Skills 三个组合工作流：论点攻防、领域入门与立项评估](https://raw.githubusercontent.com/fei0810/bear-research-skills/gh-pages/assets/workflows.png)

---

## 跨学科实测样板库（免安装直接预览）

无需安装任何技能包或配置检索密钥，即可直接查看全部 9 个执行技能在不同学科上的真实检索结果、图表排版与文献溯源。  
所有样板报告均独立托管在 **`gh-pages` 孤立分支**（与 `main` 代码完全隔离）：使用 `npx skills add` 或 Claude Code 插件安装时 **不会下载任何样板报告、0 字节额外体积增量**。

- **在线官网（4 支短片介绍、交互式场景选型、9 份实测报告）**：<https://kaopubear.top/bear-research-skills/>
- **GitHub 直看 Markdown**：点击下表 `report.md` 即可在 GitHub 页面直接阅读全文；点击 `report.html` 可直接在官网预览交互图表，点击 `.bib` 可下载标准 BibTeX。

| 技能 | 学科领域 | 实测研究课题 | 文献规模 | 免安装直看 | 交互报告 | 引文 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`bear-support`** | 临床肿瘤学 | ctDNA MRD 指导 II/III 期结直肠癌辅助化疗升降级 | 11 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-support/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-support/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-support/references.bib) |
| **`bear-counter`** | 临床神经病学 | 抗 Aβ 单抗清除斑块阻止早期阿尔茨海默病认知衰退反证压测 | 11 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-counter/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-counter/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-counter/references.bib) |
| **`bear-scoop`** | 固态电池材料 | 原位聚合氟代凝胶抑制硫化物全固态电池枝晶穿透（`-r` 近 2 年） | 11 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-scoop/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-scoop/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-scoop/references.bib) |
| **`bear-map`** | 生命与空间组学 | 空间转录组测序成像流派、单细胞解卷积与微环境互作版图 | 11 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-map/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-map/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-map/references.bib) |
| **`bear-trace`** | 结构与计算生物 | 从共进化接触预测到 AlphaFold2/3 与扩散从头蛋白设计演进 | 11 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-trace/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-trace/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-trace/references.bib) |
| **`bear-paper-evolve`** | AI 系统＋生信交叉 | Exact Flow（NeurIPS 2026）/ StreamingLLM（ICLR 2024）/ scGPT（bioRxiv→Nat Methods） | 3 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-paper-evolve/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-paper-evolve/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-paper-evolve/references.bib) |
| **`bear-review`** | 内分泌与代谢医学 | GLP-1 受体激动剂减重伴随瘦体重流失：生理调节还是肌少症隐患？ | 12 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-review/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-review/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-review/references.bib) |
| **`bear-onboard`** | 化学与电催化 | 铜基催化剂电催化 CO2RR 高选择性制备多碳产物（C2+）冷启动 | 12 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-onboard/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-onboard/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-onboard/references.bib) |
| **`bear-propose`** | 生物医学工程 | 智能手表多波长 PPG 心率变异性融合稀疏校准的夜间低血糖预警 | 12 篇 | [report.md](https://github.com/fei0810/bear-research-skills/blob/gh-pages/cases/bear-propose/report.md) | [report.html](https://kaopubear.top/bear-research-skills/cases/bear-propose/report.html) | [.bib](https://kaopubear.top/bear-research-skills/cases/bear-propose/references.bib) |

### 每次运行的统一产出目录

所有技能在当前研究目录下按主题生成 `./<ascii-slug>/`，结构完全一致：

```text
./<ascii-slug>/
├── .raw/               # bear_search.py 原始 JSON / .bib 与 report_spec.json（唯一真源）
├── report.md           # 8 段式深度结构化 Markdown 报告（总研判、主题脉络、行动方案、研究方向与逐篇精读）
├── report.html         # 由 bear_render.py 确定性渲染的独立单文件 HTML + SVG 深度研究报告（含单篇精读卡、主题卡片、行动方案与 A4 打印）
└── references.bib      # 全局去重并完成 LaTeX 特殊字符转义的标准 BibTeX
```

![Bear Research Skills 统一四件套输出：TUI 摘要、report.md、report.html 与 references.bib](https://raw.githubusercontent.com/fei0810/bear-research-skills/gh-pages/assets/four-piece-output.png)

---

## 边界与真实性原则

- **零编造铁律**：渲染脚本 `bear_render.py` 强制校验每条证据的 `ref`（`item_id` 或 DOI）均真实存在于 `.raw/*.json`，从源头阻断幻觉引用与年份/作者转录漂移。
- **缺口与断网诚实降级**：某方向搜不到、部分引擎 429 或全部网络不可达（`status == "all_failed"`，退出码 `3`）时，绝不将“失败或未命中”伪装为“领域空白”，而是如实报错或标明检索缺口。

---

## 版本更新说明

DSH 插件和 Skills 单独编号。下列两个插件版本均内含 Skills 1.3.0。完整记录见 [CHANGELOG](CHANGELOG.md)。

### DSH 插件 0.4.1（2026 年 12 月 18 日）

修复了选段追问时漏掉论文出处的问题。以前选中 `2年RFS` 后紧跟的 E1，编号会与英文粘在一起。现在完整选中的引用显示为 `2年RFS[E1]`，能够从当前报告唯一匹配时，草稿会带上论文题名和可用的 DOI。重复引用只带一次，最多三条。追问指令也改为默认简答，要求有原文或检索依据才能给出具体数字及统计限定条件。[查看 0.4.1](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.4.1)

### DSH 插件 0.4.0（2026 年 12 月 18 日）

首次公开发布 DeepSeek Harness 桌面版和 Web 版插件。新增文献调研工具栏、报告中心、选段追问和返回原文。追问可以补查 Europe PMC，不能直接启动报告任务。需要独立报告时，由用户另开调研并手动发送。[查看 0.4.0](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.4.0)

### Skills 1.3.0（2026 年 12 月 15 日）
- **强预算护栏与进程级超时守卫（`bear_search.py` / `bear_evolve.py`）**：新增进程组超时强杀（`--time-budget 180` / `300`）、单批上限（`--max-queries 8` / `--max-targets 20`）、并发上限 `--workers 3` 与跨轮账本 `.raw/run_ledger.json`（默认累计封顶 10 条查询 / 360 秒）；`--check` 改为严格只读且中文检索词前置拦截提前至任何探测/联网之前。
- **可恢复与防重复计费（`bear_evolve.py`）**：新增线程与文件双锁付费预算账本 `paid_budget_ledger.json` 与断点续跑 `--resume`；1:1 槽位隔离网络失败/预算不足与真实未命中，彻底杜绝全源失败时伪造 `preprint_only` 与 BibTeX。
- **9 技能门禁、分段装配与两阶段原子发布（`bear_render.py`）**：新增 `--init-spec` / `--merge-spec` / `--stdin` / `--draft` / `--partial`，强制校验原始 `record_type`、引用防歧义、Union-Find BibTeX 去重、9 技能专属结构与 `[eid]` 引用完整性，并通过 `.releases/<id>/` + `.current_release.json` + `--verify-output` / `--recover-output` 保障发布一致性。
- **单过 `_escape_bib` 修复与离线测试套件**：修复 LaTeX 反斜杠双重转义，统一 10 份 `SKILL.md` 与包清单为 `MIT AND CC-BY-NC-SA-4.0`（v1.3.0），并新增纯标准库 `tests/` 离线回归测试与产物清洁门禁。

### v1.2.0 (2026-12-11)
- **新增专题技能 `bear-paper-evolve`（双向版本溯源与审稿解剖）**：新增 `shared/scripts/bear_evolve.py` 与 `skills/bear-paper-evolve/SKILL.md`，支持：
  - **双向追更**：预印本（arXiv / bioRxiv / medRxiv）→ 正式会议/期刊（含最新 OpenReview 放榜 & 会议日程页），以及正式会议/期刊（如 NeurIPS 2026）→ 早期预印本历次版本反查与会议年份自动校准；
  - **开放全文结构化 Diff**：纯标准库直读 `arXiv HTML / e-print LaTeX` 与 `bioRxiv JATS ↔ PMC XML`，提取标题降调、摘要逐词变动、新增章节/图表与新增对比引用；
  - **可选付费加速（`EXA_API_KEY` / `PARALLEL_API_KEY`）**：按需穿透非 OpenReview 最新顶会日程/官方仓库与公开 OpenReview 论坛审稿记录（`verified_review_record`），与 Diff 推演物理分栏并受单次调用硬预算约束；
  - **手稿 `.bib` 保 Key 升级 & `watchlist.json` 增量刷新**：仅对确证发表条目升级 BibTeX 且 100% 保留原 Citation Key。
- **全套 9 技能统一视觉语言（Bear Editorial System v2）**：在 `shared/scripts/bear_render.py` 完成 9 个技能的视觉、交互与无障碍统一：
  - 采用纯白/中性冷灰纸面基底（支持 `data-theme="auto"` 自动暗色适配与 WCAG AA 对比度自动校验），色相仅编码 5 类语义角色，技能差异通过 `24×24` 线性 SVG 徽记与刊头 3px 低彩度指示线表达；
  - 统一 `<details class="folio">` 精读档案卡、HTML Grid/百分比线性图表（`390px` 移动端零溢出）与 `_SvgLayout` 防碰撞极坐标雷达/星图。
- **正式出处优先覆盖 ＋ 默认中文 STE 说人话文风门禁**：
  - `bear_search.py` 去重时自动配对预印本与正式出版物，并以正式会议/期刊的出处、年份、DOI 与 URL 覆盖预印本条目（`@inproceedings` / `@article` 自动剔除 arXiv 预印本 DOI）；
  - `bear_render.py --lint` 默认强制简体中文正文输出（输入英文论文标题/DOI 时同样默认中文，仅显式 `"lang": "en"` 放行英文），并拦截汇报黑话、工程俚语、零信息套话、错词与超 95 字长难句。

### v1.1.0 (2026-12-07)
- **渐进式多轮深挖与阶梯升档**：在 [search-backends.md](shared/references/search-backends.md) 与 8 份 `SKILL.md` 中重建多轮渐进检索协议（`queries_r1.json → queries_r2.json → queries_r3.json`），支持术语雪球校准、`bohr-cli` `ultra_low → low → mid` 阶梯升档、重点文献 `--show` 全文摘要核验，以及 `bear-propose`/`bear-onboard`/`bear-review` 因果分轮执行。
- **核心检索迁移**：将默认推荐检索命令从旧版 `scimaster-cli` 正式迁移升级至新版玻尔 CLI（`bohr-cli`，<https://www.bohrium.com/bohr-cli/intro>），并在 `bear_search.py` 逻辑中保留对旧版 `sci` CLI（`scimaster-cli`）登录态的第二顺位向后兼容。
- **八大开源与预印本分级引擎**：新增 PubMed、Europe PMC、OpenAlex、Crossref、arXiv、**bioRxiv**、**medRxiv**、Semantic Scholar 并发检索与自动兜底；全部支持个人 API Key / Polite Email 配置读取（`~/.bear-research/.env` 与环境变量），有 Key 提速、无 Key 免费直用，且携带 `--recent-years` 时自动融汇三大预印本源提升近两年抢发排查覆盖度。
- **确定性可视化与深度研报引擎（`bear_render.py`）**：将 8 个技能的 HTML 与 Markdown 交付统一升级为教学级深度研究报告（Unified `report.html` + 8 段式 `report.md`）。在确定性生成极坐标碰撞雷达图、椭圆胶囊避让星图、贯通时间脊线、5×3 威胁矩阵的基础上，新增**综合主题研判（`synthesis`）**、默认展开的**单篇研究精读卡（研究设计与对象、2–4 条核心发现、对本主题启示与边界、预印本徽章与可折叠英文原文）**、分级**可执行行动方案（`actions` 含 P0/P1 与步骤）**以及**潜在研究方向与避坑指南（`research_directions`）**，并在 `--lint` 阶段执行强内容丰度门禁。
- **工程与规范收敛（奥卡姆剃刀重构）**：提取 `shared/` 单一真源目录（`scripts/sync_shared.py` 自动同步与检查），统一 8 份 `SKILL.md` Frontmatter、边界声明与中译英学术检索词硬约束。

### v1.0.0
- 初始公开发布 5 个基础调研技能与 3 个组合工作流。

---

## 许可证

- 代码脚本：MIT License
- 技能文档与模板：[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
