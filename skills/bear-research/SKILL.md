---
name: bear-research
description: >
  Interactive triage router and multi-stage workflow planner for the bear-research-skills suite.
  Use strictly for broad or ambiguous literature research requests, explicit invocations
  ("bear-research", "帮我做文献调研", "不知道用哪个 bear 技能", "规划调研路径"), suite-wide
  environment diagnostics ("首次使用", "Bear 的 API Key 在哪里填", "检查文献检索配置"), or multi-skill plans. Do not use when intent unambiguously matches a
  single specialized skill—defer directly to bear-support, bear-counter, bear-scoop, bear-map,
  bear-trace, bear-review, bear-onboard, bear-propose, or bear-paper-evolve.
license: MIT AND CC-BY-NC-SA-4.0
compatibility: "Requires Python 3.9+ (standard library only) and internet access when dispatching to execution skills. Optional: bohr-cli (@dptech-corp/bohr-cli) for deeper semantic retrieval."
metadata:
  author: 熊言熊语
  version: "1.5.1"
---

# bear-research — 文献调研分诊路由与路径规划入口

面向宽泛、多阶段或暂不确定选用哪个工具的学术调研需求，提供意图分诊、多技能串联规划与环境体检引导，随后将具体任务交接给目标 `bear-*` 技能执行。

## 定位与铁律

- **轻量路由身份**：本目录仅保留 `SKILL.md`，不内置 `scripts/` 与 `references/`。所有检索、版本比对与报告生成均由 9 个执行技能各自承担。
- **未读禁止拼命令**：**严禁**在未完整读取目标 `bear-*/SKILL.md` 及配套规范的情况下，自行拼装 `bear_search.py`、`bear_evolve.py` 或 `bear_render.py` 命令。
- **明确需求直转专项技能**：若用户请求已清晰命中单一专业技能（如防撞车查重选 `bear-scoop`、找反证选 `bear-counter`、预印本追更或 `.bib` 升级选 `bear-paper-evolve`），不绕路，直接按交接协议转入对应技能。
- **检索语种与真实性底线**：全套执行技能均检索国际英文学术库。中文提问会先提炼为 3–6 个标准英文学术词；报告只引用真实返回题录，绝不编造论文、作者或 DOI。

## 二维路由矩阵（覆盖全部 9 个执行技能）

先按用户面向的**研究对象**与**核心诉求**定位目标技能：

| 研究对象 | 核心诉求与适用条件 | 目标技能 | 核心产出与适用边界 |
| :--- | :--- | :--- | :--- |
| **领域 / 概念** | 梳理核心概念周边邻居、上下游依赖与平行竞争路线 | **`bear-map`** | 椭圆胶囊防重叠 SVG 星图 + 合规 Mermaid 版图 |
| **领域 / 概念** | 按时间轴还原研究问题的早期奠基、范式转折与开放前沿 | **`bear-trace`** | 贯通时间脊线图 + 空白年代诚实断层标示 |
| **领域 / 概念** | 跨方向冷启动入门，同时掌握空间版图、演进脉络与精读顺序 | **`bear-onboard`** | 组合工作流：先版图锁枢纽，再沿枢纽溯源，附 3 周课表 |
| **科学主张 / 假设** | 寻找正面支撑文献，并按直接、部分或间接三档分级 | **`bear-support`** | 拆解原子主张 + 三档证据强度阶梯图与引证编排 |
| **科学主张 / 假设** | 专查矛盾结果、失效边界、替代解释、方法缺陷与复现失败 | **`bear-counter`** | 五维攻击面压测 + 5×3 威胁矩阵与审稿回应预案 |
| **科学主张 / 假设** | 客观评估有争议的科学假设，交叉比较正反双方证据权重 | **`bear-review`** | 组合工作流：正面支撑 + 反面压测 + 焦点对冲三栏裁决 |
| **新想法 / 开题方向** | 仅排查是否已有直接撞车、同法异题或同题异法（支持 `-r` 近 2 年抢发） | **`bear-scoop`** | 四轴打分 + 极坐标防重叠雷达图与安静区初筛 |
| **新想法 / 开题方向** | 系统论证开题可行性：先查重找出安静区，再深挖前提支撑与反证风险 | **`bear-propose`** | 组合工作流：查重 → 前提支撑 → 反证压测三阶评估 |
| **具体论文 / 预印本 / `.bib`** | 预印本 ⇄ 正式会议/期刊双向溯源、开放全文 Diff、审稿剖析、`.bib` 保 Key 升级、`watchlist.json` 追更 | **`bear-paper-evolve`** | 生命周期泳道与结构偏移哑铃图；不探测闭源在审状态 |

> **6 个基础/专题技能 vs 3 个组合工作流**：单一维度深挖选基础技能（`bear-support`、`bear-counter`、`bear-scoop`、`bear-map`、`bear-trace`、`bear-paper-evolve`）；天然串联两个以上维度且需同一文献池交叉裁决时，直接选组合工作流（`bear-review`、`bear-onboard`、`bear-propose`）。

### 常见模糊提问速查

遇到以下口语表达时，优先按下表收窄候选范围：
- “帮我调研一下某个新领域 / 刚接手一个方向” → 候选 `bear-onboard`（全貌+路线）或 `bear-map`（只要技术版图）
- “写论文引言需要文献支持 / 这句话站得住脚吗” → 确认只要正面支撑（`bear-support`）还是正反评估（`bear-review`）
- “审稿人可能会怎么质疑 / 帮我挑挑毛病” → 明确对应 `bear-counter`
- “我有个想法想做开题，看看值不值得做” → 确认只查撞车（`bear-scoop`）还是完整三阶评估（`bear-propose`）
- “这个方向近两年是不是做的人已经很多 / 有没有抢发” → 明确对应 `bear-scoop`（提示可加 `-r` 查近 2 年预印本）
- “这篇 arXiv 后来发哪了 / 审稿后改了什么 / 更新参考文献” → 明确对应 `bear-paper-evolve`

## 交互分诊流程（最多 1 轮澄清）

收到用户请求后，按以下四种情形择一处理：

### 1. 高置信度唯一命中
用户诉求明确落入路由表某一行时，用 1–2 句说明选型依据（覆盖哪类研究对象、将产出什么报告），随后立即按交接协议进入目标技能执行，不额外反问。

### 2. 存在边界歧义（最多追问 1 轮）
当用户提问过于宽泛（如仅说“帮我查一下这个方向”），或落在相邻技能重叠区时，**最多追问 1 轮**，列出 2–3 个候选技能的侧重与检索深度差异，请用户拍板后立即交接：
- **`bear-scoop` vs `bear-propose`**：仅需判断想法是否撞车及近 2 年有无预印本抢发（`-r`），选 `bear-scoop`；还需沿着避开撞车的安静切入角继续论证前提支撑与审稿漏洞，选 `bear-propose`。
- **`bear-map` vs `bear-trace` vs `bear-onboard`**：只看当前横向流派对照选 `bear-map`；只看纵向历史演进选 `bear-trace`；新方向快速入门需要双维导图与精读路径，选 `bear-onboard`。
- **`bear-support` vs `bear-counter` vs `bear-review`**：单向找论文支撑论点选 `bear-support`；专门排查缺陷做审稿防线选 `bear-counter`；需要客观判断正反哪一方占优，选 `bear-review`。

### 3. 多阶段复合诉求
当需求跨越多个独立任务（例如“先冷启动某领域再找开题切入点”，或“先评估选题再单独做文献追踪”）时，给出分步串联路线与各自独立的输出目录（`./<ascii-slug>/`），经用户确认后先启动第 1 步：
- **冷启动到立项**：`bear-onboard`（先建全景框架并锁定枢纽术语）→ `bear-propose`（带着枢纽切入点完成三阶开题评估）。
- **脉络到查重**：`bear-trace`（梳理技术拐点与演进断层）→ `bear-scoop`（针对断层处的新点子排查撞车风险）。
- **争议定稿到引文升级**：`bear-review`（理清争议焦点与表述边界）→ `bear-paper-evolve`（升级手稿 `.bib` 并核对关键代表作录用改版）。

### 4. 环境与密钥体检引导
用户只问配置时不检索论文。把当前已加载的 `bear-research` 目录的父目录作为绝对路径 `SKILL_ROOT`，直接执行下方命令，勿先搜索文件。仅在脚本不存在时才改用同级其他已安装执行技能的同名脚本。若只装了路由，说明需补装至少一个执行技能，不扫描主目录。

```bash
python3 "$SKILL_ROOT/bear-support/scripts/bear_search.py" --check --onboarding --digest
```

用两三句短话回答，先说当前是否可查。不要贴 JSON、版本、配额表或未询问的服务。不索要、查看或复述密钥，不申请提权。普通任务直接检索，无需用户先配置。

玻尔就绪时无需再填 Key。「自有 API」用于模型。只有用户询问设置时才给对应入口。若 `credentials.config_file.status` 为 `unavailable`，说明这里无法读取个人文件，不要推断用户未配置，也不要让用户把 Key 放进工作空间、样例文件或聊天。桌面端优先用已有登录或公开源。用户可以说「复查 Bear 检索配置」。`bohr.ready` 是额度查询结果，`credentials.detected_sources` 只说明识别到哪些字段及其来源，不证明其他服务已认证。

用户问检索 Key 时，使用新版 DSH 插件可到「设置 → 检索资源与密钥」，在对应服务点「设置」后通过「获取密钥」前往服务商，由用户自行填写并保存。对话模型另在「设置 → 模型」配置。新版独立技能自动复用同账户、同配置目录的 `retrieval-keys.json`，环境变量、显式 `--env-file` 优先，旧的个人 `.env` 作后备。看 `credentials.config_file.retrieval_status` 单独判断共享文件可读性。旧插件无该菜单时给个人终端方案。

仅在用户询问付费配置或论文版本追踪确需补查时，说明 [Exa](https://dashboard.exa.ai/api-keys) 和 [Parallel](https://platform.parallel.ai/) 分别对应 `EXA_API_KEY` 和 `PARALLEL_API_KEY`，用于补查会议录用或公开正文。按服务商规则计费，缺少密钥可继续用公开来源。追踪论文版本时，已配置 Exa 或 Parallel 且确需补查才使用付费通道。首次付费由脚本弹出本机窗口，请用户本人确认一次长期授权。已授权时不再询问。用户要求免费或仅公开来源时必须传 --no-paid，限定服务时传 --paid-provider exa 或 --paid-provider parallel。保留调用次数上限。禁止代点、模拟确认、写入授权记录或绕过脚本。取消、超时或无法确认后本轮只用公开来源。

在个人终端使用时，玻尔可运行 `bohr auth login` 通过浏览器登录。若确需个人 Key，[玻尔账户与安全](https://www.bohrium.com/settings/account)中 AccessKey → 创建对应 `BOHR_ACCESS_KEY`，[OpenAlex API 设置](https://openalex.org/settings/api)对应 `OPENALEX_API_KEY`。仅在用户要求且目录可用时用 `--init-env` 生成空模板，按成功回执给出真实位置。默认文件 `~/.bear-research/.env` 用本地纯文本编辑器打开，在等号右侧填写并保存。Mac 访达按 ⇧⌘G 输入目录，⇧⌘. 显示隐藏文件。复查需与检索在同一环境运行，个人终端识别成功不表示桌面能读到。

> 默认执行预算上限：常规技能每轮不超过 8 条查询 / 180 秒，跨轮累计不超过 10 条查询 / 360 秒（`bear_search.py` 自动维护 `.raw/run_ledger.json` 防超支）；报告默认简体中文产出，支持 `bear_render.py --init-spec` / `--merge-spec` 分阶段装配与 `--partial` 部分结果标注。

## 跨宿主兼容交接协议

确定目标技能 `bear-<target>` 后，严格按当前宿主能力完成交接：
1. **支持原生 Skill 调用的宿主**：优先直接调用或加载目标技能 `bear-<target>`，并将用户的原始主题、时间限定（如 `-r` 近 2 年）及已确认范围一并传递。
2. **仅支持文件读取或同级目录跳转的宿主**：从当前 `bear-research/SKILL.md` 所在技能根目录定位同级文件 `../bear-<target>/SKILL.md`（常见安装路径包括 `~/.agents/skills/bear-<target>/SKILL.md`、`~/.claude/skills/bear-<target>/SKILL.md`，或工作区 `.agents/skills/bear-<target>/SKILL.md`、`.claude/skills/bear-<target>/SKILL.md`）。
3. **切换目录基准并严格执行**：完整读取目标 `SKILL.md` 后，先按其指引读取目标目录自身的 `references/search-backends.md` 与 `references/output-system.md`，再调用目标目录 `scripts/` 下的脚本执行检索、校对与渲染，最终在当前研究目录下生成 `./<ascii-slug>/report.md`、`report.html` 与 `references.bib`。
4. **交接核验清单**：
   - 目标 `bear-<target>/SKILL.md` 已完整读取，未凭记忆拼装 `bear_search.py`、`bear_evolve.py` 或 `bear_render.py` 参数；
   - 复合路线中每一步各自维护独立的 `./<ascii-slug>/` 与 `.raw/` 目录，避免不同技能的检索原始 JSON 混写；
   - 向用户汇报结果时，保持简体中文直白表述，明确给出产出的路径与真实检索边界。
