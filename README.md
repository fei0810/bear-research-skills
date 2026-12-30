# Bear Research

从一个问题出发，查英文文献，读原始证据，再沿着有疑问的地方追问。你可以先看[一份 ctDNA 调研报告](https://kaopubear.top/bear-research-skills/cases/bear-support/report.html)，或看 [21 秒插件演示](https://kaopubear.top/bear-research-skills/assets/films/dsh.mp4)。

**在 DeepSeek Harness 桌面版或 Web 版里使用**，请[安装 DSH 插件](#安装-dsh-插件)。插件内置全部调研技能，提供报告中心、选段追问和返回原文的功能，无需重复安装 Skills。

**在 Codex、Claude Code、Cursor 等助手里使用**，请[安装 Bear Research Skills](#快速安装)。在玻尔科学空间里使用，请看[首次使用说明](#第一次在玻尔科学空间使用)。一个路由入口可以帮你从九个执行技能里选择方法，也可以直接指定技能。

两种用法共用这个仓库，插件与 Skills 分别发布版本。[官网与示例](https://kaopubear.top/bear-research-skills/)　[版本更新说明](#版本更新说明)　[全部版本](https://github.com/fei0810/bear-research-skills/releases)

## 安装 DSH 插件

Bear Research 0.6.2 内置 Skills 1.5.2，兼容 DSH `^0.3.0-rc.4 || ^0.4.0-alpha.1`。在 macOS 上先启动一次 DeepSeek Harness，保存工作并完全退出。确认终端可以运行 `dsh`。Web 版把命令里的 `desktop` 换成 `web`。

如果安装过 0.6.0 或更早的无作用域离线包，先运行 `dsh plugin --profile desktop remove dsh-bear-research`。原有报告和检索密钥会保留。已经使用 `@insightpaper/dsh-bear-research` 的用户可直接升级。

从 [GitHub 发布页](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.6.2) 下载 [0.6.2 安装包](https://github.com/fei0810/bear-research-skills/releases/download/dsh-v0.6.2/insightpaper-dsh-bear-research-0.6.2.tgz) 和 [SHA256SUMS](https://github.com/fei0810/bear-research-skills/releases/download/dsh-v0.6.2/SHA256SUMS)。保留原名，放在同一个新目录中，在该目录执行以下命令。

```sh
shasum -a 256 -c SHA256SUMS &&
dsh plugin --profile desktop add --offline "$PWD/insightpaper-dsh-bear-research-0.6.2.tgz"
```

如果 [npm 版本列表](https://www.npmjs.com/package/@insightpaper/dsh-bear-research?activeTab=versions)中已有 0.6.2，也可以运行 `dsh plugin --profile desktop add @insightpaper/dsh-bear-research@0.6.2`。DSH 0.4 不兼容插件 0.6.1。

重新打开 DSH，在「插件」中确认 Bear Research 已启用。在「设置 → 模型」选好模型，选择工作区，在「Bear Research 文献调研」里提问。报告生成后，打开「报告中心」，选中一句话点「追问选段」，检查草稿并补充问题后再发送。追问会话每轮最多补查一次 Europe PMC，不能写文件或生成新报告。需要独立报告时，点「另开调研」，在新会话中写明问题并发送。模型费用按 DSH 中所选服务计算。

[模型与检索密钥设置](#检索通道与-api-key-配置指南)　[安装与卸载说明](https://github.com/fei0810/bear-research-skills/blob/main/dsh/README.md)　[插件源码](https://github.com/fei0810/bear-research-skills/tree/main/dsh)　[发布记录](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.6.1)

## 第一次在玻尔科学空间使用

**先提研究问题，不需要先申请 API Key。** 在桌面端选择「本地」并绑定工作空间。已经安装时，打开「智能体广场」的「技能」，确认「我的 Skill」中已启用所需的 Bear 技能。可以直接问「帮我快速入门检索增强生成，给出关键论文和阅读顺序」。想先体检就说「检查 Bear 文献检索配置，告诉我现在能用哪些来源，先别查论文」。

手动安装到单个工作空间时，将本仓库 `skills/` 里的十个 `bear-*` 文件夹放在该空间的 `.bohrium/skills/` 下，每个文件夹内直接包含 `SKILL.md`。重新打开技能页核对「项目级」标签，开新任务使用。也可以只装需要的执行技能。`bear-research` 只负责分诊与引导，需配合至少一个执行技能才能体检或检索。

首次体检会查询玻尔文献检索额度。玻尔已就绪即可使用，也可以用公开学术库，部分来源可能限流。体检不登录、不写配置文件，不会为了读取个人配置要求扩大权限。**玻尔的模型「自有 API」与文献库密钥是两种设置。**

## 快速安装

独立使用请安装 [Skills 1.5.2](https://github.com/fei0810/bear-research-skills/releases/tag/v1.5.2)。升级时请更新实际启用的技能副本并新建会话。仅更新 DSH 插件不会升级 Codex 或 Claude Code 中的旧版。也可下载 [Skills 压缩包](https://github.com/fei0810/bear-research-skills/releases/download/v1.5.2/bear-research-skills-1.5.2.zip)与[校验文件](https://github.com/fei0810/bear-research-skills/releases/download/v1.5.2/SHA256SUMS)，在专用目录执行 `shasum -a 256 -c SHA256SUMS` 后解压，将所需的 `skills/bear-*` 文件夹放入项目的 `.agents/skills/` 或 `.claude/skills/`。可只装需要的技能。建议同时更新路由入口与已使用的执行技能。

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

**先分清三个入口。** DSH 的「设置 → 模型」用于模型服务。「设置 → Bear Research」保存来源、范围和语言偏好。DSH 插件提供「设置 → 检索资源与密钥」，可分别保存、更换和移除玻尔 AccessKey、PubMed、OpenAlex、Semantic Scholar、Exa 和 Parallel 的密钥，以及 Crossref 联系邮箱。普通检索可直接用公开库。

**插件和独立 Skills 共用一份设置。** 更新后的执行技能随下次运行读取同一系统账户下的 `~/.bear-research/retrieval-keys.json`。这是本机明文文件，macOS 和 Linux 保存时文件权限为 0600。同一账号下的其他进程也可能读取它。不要上传或提交该文件。另设 `BEAR_STATE_DIR` 时，双方需指向同一绝对目录。插件不会改写旧的 `.env`。移除只清除此页写入的值，旧配置仍可能生效。卸载插件不会删除这份共享文件。Skills 1.3.0 及更早版本不会读取此文件，需单独升级。

**付费补查只需确认一次。** 配置密钥后，论文版本追踪首次需要用 Exa 或 Parallel 补查时，由本机系统窗口请求一次长期授权。保存密钥不会自动授权。macOS 请填数字 `1`，再点「同意并记住」。授权覆盖两家服务的网页检索和正文提取，包括以后新增或更换的密钥，费用按服务商套餐计算。同一账户、同一配置目录下的 DSH 和独立 Skills 共用授权，以后不再询问。取消、超时或无法弹窗时，本轮停止付费。

可在「设置 → 检索资源与密钥」点「撤销授权」，或在源码仓库根目录运行 `python3 "skills/bear-paper-evolve/scripts/bear_evolve.py" --revoke-paid`。撤销会保留密钥。指定 `--no-paid` 可仅对当前任务停用付费。

系统确认支持 macOS、Windows 和安装了 `/usr/bin/zenity` 的 Linux 图形桌面。无窗口环境仍可使用公开库。`--no-paid` 始终优先。可用 `--paid-provider exa` 或 `--paid-provider parallel` 限定一家服务，用 `--max-paid-searches` 和 `--max-paid-extracts` 限制请求次数。此保护覆盖 Bear 自带的 Exa 和 Parallel 请求，模型用量、其他工具或用户自行调用的 API 由各自服务管理。

**只在需要时配置。** 玻尔显示已就绪时，保留现有登录即可。额度不足、网络超时和未登录的处理方式不同。只有登录验证失败时才需要检查账号。可在个人电脑的终端运行 `bohr auth login`，按浏览器提示登录。未安装 CLI 的用户可参照[玻尔官方安装与登录说明](https://www.bohrium.com/bohr-cli/intro)。脚本不会替你执行登录，也不会把密钥作为命令参数传递。

| 想使用的服务 | 去哪里获取 | 在本地文件里填写的字段 |
| :--- | :--- | :--- |
| 玻尔 CLI 的个人 AccessKey，可用浏览器登录时可跳过 | [账户与安全](https://www.bohrium.com/settings/account)里的 AccessKey，点击「创建」 | `BOHR_ACCESS_KEY` |
| OpenAlex | 登录后打开 [API 设置](https://openalex.org/settings/api) | `OPENALEX_API_KEY` |
| PubMed | [NCBI 账户设置](https://www.ncbi.nlm.nih.gov/account/settings/) | `NCBI_API_KEY` |
| Semantic Scholar | [申请 API Key](https://www.semanticscholar.org/product/api#api-key-form) | `S2_API_KEY` |
| Crossref | 可选填联系邮箱 | `CROSSREF_MAILTO` |

**玻尔桌面端。** 可以说「复查 Bear 检索配置，只告诉我现在可用的来源和识别到的配置项」。如果提示个人配置不可读，表示当前任务无法判断文件内容。保留现有登录或使用公开库即可。即使把 `.env` 放进工作空间，也可能被保护。不要为此扩大权限、改文件名或把密钥发到聊天里。

**个人终端。** 想用个人 Key 时，在仓库根目录运行下面的命令。独立安装时将路径换成已安装执行技能内 `scripts/bear_search.py` 的实际位置。只读检查不会生成模板。第二条命令按需创建或补齐个人文件，保留已有内容。

```bash
python3 skills/bear-support/scripts/bear_search.py --check --onboarding --digest
python3 skills/bear-support/scripts/bear_search.py --init-env
```

默认文件为 `~/.bear-research/.env`。Mac 访达按 ⇧⌘G 输入 `~/.bear-research/`，再按 ⇧⌘. 显示隐藏文件。用本机纯文本编辑器打开 `.env`，在所需字段的等号右边填写并保存，其他行留空。不要上传或提交密钥。Exa 和 Parallel 是可选付费服务，普通核查无需填写。

**填写后在同一环境重跑第一条命令。** `credentials.detected_sources` 会列出检测到的字段与来源，`bohr.ready` 表示玻尔额度探测结果。其他服务的 Key 需要实际请求才能验证。终端识别成功不代表桌面端也能读到。新版按服务依次读取环境变量、显式 `--env-file`、插件共享文件、`$BEAR_STATE_DIR/.env`（如另设）、`~/.bear-research/.env` 和 `~/.env`。同一服务只用首个有值的来源。不会自动加载项目文件。在 DSH「文献调研」中也可以用工具栏的「环境体检」核对。

### 文献检索通道

常规检索依次尝试玻尔 CLI、旧版 `sci` 和公开学术库。可用 `--backend open` 指定公开库，包括 PubMed、Europe PMC、OpenAlex、Crossref、arXiv、bioRxiv、medRxiv 与 Semantic Scholar。近期检索用 `--recent-years` 时还会合并预印本结果。预印本追更有独立的核查逻辑，可加 `--no-paid` 禁用付费增强。

### 检索深度与多轮迭代机制（默认 2–3 轮深挖）

- **同轮批量并发，跨轮术语校准**：所有技能默认采用 **2–3 轮渐进式深挖**（同轮支持可重复 `--q` 内联并发或 `queries_r1.json`/`queries_r2.json` 批量文件，默认累计最多 10 条查询；第 2 轮可按需使用 `--snowball` 做引文扩展），而非单一查询一把过。Agent 会阅读首轮摘要中的精准学术专名与靶点线索后再发起第 2 轮校正检索与缺口追索。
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

- **证据核对**。渲染脚本从原始检索记录回填题录，检查引用对应关系，筛查单篇卡片的明确人数和带年份的非劣效判断。程序只能发现部分矛盾，结论是否成立仍需逐句核对原始研究。
- **缺口与断网诚实降级**：某方向搜不到、部分引擎 429 或全部网络不可达（`status == "all_failed"`，退出码 `3`）时，绝不将“失败或未命中”伪装为“领域空白”，而是如实报错或标明检索缺口。

---

## 版本更新说明

DSH 插件和 Skills 单独编号。完整记录见 [CHANGELOG](CHANGELOG.md)。

### DSH 插件 0.6.2 和 Skills 1.5.2（2026 年 12 月 30 日）

DSH 0.4 用户可从 GitHub 安装 0.6.2。报告中心兼容两种工作区文件接口。追问保留统计比较符，并优先为原文摘要留出篇幅。报告检查新增人数与随访终点核对，明确区分原文摘要、AI 简述和报告解读。

### DSH 插件 0.6.1 和 Skills 1.5.1（2026 年 12 月 22 日）

- **检索链路与并发优化（`bear_search.py`）**：新增 `--q` 内联并发、`--queries-file` 严格 ID 校验、`--snowball` 引文扩展（OpenAlex / PubMed）、独立索引家族 RRF 共识排序、公网学术源安全 GET 磁盘缓存与流式 gzip 有界读取、Bohr 探测缓存与 `--interval 1s` 兼容，富化 `--digest` 摘要片段，修复 `_execute_single_query` 提前返回 4 元组与 `_show_items` 跨文件歧义检测，补充 `10.64898/` 预印本识别。
- **版本追踪与 Diff 修正（`bear_evolve.py`）**：修复 Crossref 参数透传并补齐 DOI 一致性与 `is_formal` 过滤（防止 `posted-content` 预印本误判正式发表），新增 OpenReview ID 直查与未命中缓存、TeX 压缩包安全上限与归一化结构 Diff、`--bib` 跳过已正式发表条目及子进程崩溃 `stderr` 上报。
- **渲染、文风修复与发布收敛（`bear_render.py`）**：新增 `--fix` 规范化叙事字段中的中文破折号、正文间隔点与常见错词，补齐全文 `[E*]` 引用闭合与四轴校验，防短别名覆盖精确 `item_id`，单次生成 Markdown 并压缩第 8 节 JSON；两阶段发布改为最后切换指针并自动清理已被取代的旧 `.releases/` 快照，校验和恢复补齐路径防穿越与 `.publish.lock`。
- **DSH 追问与报告中心**：`bear_lookup` 摘要截断上限提高至 3,500 字，追问草稿自动附带第 6 节已核验报告卡片与英文原文摘要节选（单篇最多 2,200 字，总计最多 5,500 字）；`cordis.patch.yml` 轻量补查上限提至 2,500 字、`tool-result-pruner` 放宽至 64 KiB；`returnToReport` 改为按目录直接回跳最新有效报告，并发切指针时增加单次 25ms 重试。

### DSH 插件 0.6.0 和 Skills 1.5.0（2026 年 12 月 18 日）

DSH 插件已在 [npm 的 insightpaper 组织](https://www.npmjs.com/package/@insightpaper/dsh-bear-research) 发布，支持直接按包名安装。原 GitHub 离线包继续保留。

正文引用改用普通数字编号，如 `[1, 2]`。每个数字都能跳到对应文献，段落下方不再重复显示引用色块。Markdown 使用相同编号。

论文版本追踪首次付费时确认一次，DSH 和独立 Skills 共用授权。可随时撤销，单次任务仍可指定仅用公开来源。旧版的单次确认不会自动转换为长期授权。

### DSH 插件 0.5.0 和 Skills 1.4.0（2026 年 12 月 18 日）

[DSH 0.5.0](https://github.com/fei0810/bear-research-skills/releases/tag/dsh-v0.5.0) 内置 Skills 1.4.0，新增「设置 → 检索资源与密钥」。模型密钥仍在「设置 → 模型」。同一账户、同一配置目录下的[独立 Skills 1.4.0](https://github.com/fei0810/bear-research-skills/releases/tag/v1.4.0) 可直接读取插件保存的检索配置。只读体检标明实际来源，不会自动创建模板。识别到字段不等于验证了服务可用。

在这个旧版本中，两种安装方式都默认关闭 Exa 和 Parallel。付费请求须在本机系统窗口逐次确认，拒绝后不会切换供应商继续付费。旧版用户请同时升级自己使用的插件和独立 Skills。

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
