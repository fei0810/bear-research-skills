# 学术检索后端与运行协议（所有 bear-* 技能共用）

## 目录

1. [执行原则（跨宿主通用）](#执行原则跨宿主通用)
2. [运行路径与目录铁律](#运行路径与目录铁律严禁相对当前工作目录寻址)
3. [三级渐进式检索架构与 Step 0 首次引导](#三级渐进式检索架构与-step-0-探测及首次运行引导)
4. [检索词构造协议（英文学术检索硬约束）](#检索词构造协议英文学术检索硬约束)
5. [渐进式多轮深挖协议](#渐进式多轮深挖协议广度覆盖--跨轮迭代)
6. [标准调用方式](#标准调用方式)
7. [错误处理与零编造铁律](#错误处理与状态语义铁律)

所有 bear-* 技能均基于真实学术检索结果生成报告。**没有检索到的论文、作者、DOI、年份与结论，一律不出现在输出里。**

---

## 执行原则（跨宿主通用）

- 除非输入本身存在明显歧义，否则直接开始检索，不要求用户逐步确认。
- 告知进展用一句话（例如“正在检索 q1…”），不输出冗长过程汇报。
- 仅在输入歧义、或全部通道均不可达（`status == "all_failed"`）时暂停向用户说明。

---

## 运行路径与目录铁律（严禁相对当前工作目录寻址）

- **`SKILL_DIR`**：当前已加载 `SKILL.md` 所在目录的绝对路径（Claude Code 亦可使用 `${CLAUDE_SKILL_DIR}`）。**严禁**执行相对路径 `python3 scripts/bear_search.py`，必须以绝对路径调用：
  ```bash
  python3 "$SKILL_DIR/scripts/bear_search.py" ...
  # Windows PowerShell 若无 python3，可依次改用 py -3 或 python
  ```
- **产物目录优先级**：原始检索输出 `*.json` 与运行账本 `run_ledger.json` 按 `--out` > `BEAR_OUTPUT_DIR` > `BEAR_RUN_DIR` > 临时目录 `<tmp>/bear-research-runs/<run_id>/.raw` 解析；常规技能运行建议显式传 `--out "./<ascii-slug>/.raw"`，不要向项目根目录创建 `out/`。
- **原始结果 Schema 与隔离**：`bear_search.py` 与 `bear_evolve.py` 写出的原始 JSON 均带 `record_type`（`bear_search_result` / `bear_evolve_result`）与唯一 `attempt_id`（如 `q1#1`），彻底与 `report_spec.json`、`run_ledger.json`、`evolve_checkpoint.json` 隔离。
- 若宿主的技能目录路径未知，可先用一行命令在 `~/.claude/skills`、`~/.agents/skills`、`~/.claude/plugins` 或当前工作区 `.agents/skills` / `.claude/skills` 定位 `bear_search.py`。

---

## 三级渐进式检索架构与 Step 0 探测及首次运行引导

### Step 0：前置探测（严格只读，零副作用）

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" --check
```

该命令为**严格只读探测**（不写入 `~/.bear-research/.env`、不写缓存、不自动触发登录或网络刷新，仅输出脱敏后的环境变量与工具状态），探测本地 `~/.bear-research/.env`、`~/.env`、进程环境变量及 `bohr-cli` / `sci` / 开源引擎 Key（**绝不打印明文密钥**）。如需首次安全生成或补齐 `~/.bear-research/.env` 空配置模板（不覆盖已有 Key），单独显式执行 `--init-env`（禁止与 `--check` 混用）：

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" --init-env
```

- **首次运行环境引导（`first_run == true` 或返回 `onboarding_notice`）**：若 `--check` 返回 `onboarding_notice` 非空（例如未检测到 `bohr-cli` 或未登录），Agent **应在汇报进展时一次性完整透出该提示**（含 `bohr-cli` 介绍 <https://www.bohrium.com/bohr-cli/intro>、安装命令 `npm install -g @dptech-corp/bohr-cli`、AccessKey 获取 <https://www.bohrium.com/settings/account>、`--init-env` 配置说明、公开引擎可选提速 Key 清单，以及**“若暂不配置将自动采用公开免费引擎检索，但深度与重排质量会有折扣”**的说明）。
- **零阻塞继续**：给出该提示后**立即继续执行 Round 1 检索，严禁停步等待用户安装完才开工**。
- 非首次运行可通过 `python3 "$SKILL_DIR/scripts/bear_search.py" --check --onboarding` 重看完整配置指引。

1. **首选通道：`bohr-cli`（玻尔命令行工具）**
   - 详细介绍见 <https://www.bohrium.com/bohr-cli/intro>。当 `bohr.ready == true` 时优先使用，支持 `ultra_low` / `low` / `mid` / `high` 模式；若未配置可从 <https://www.bohrium.com/settings/account> 获取 AccessKey 后执行 `bohr auth login --ak "<AccessKey>"`。
2. **兼容通道：老版本 `sci` CLI（自动向后兼容）**
   - 若本机尚未迁移至 `bohr-cli`，但保留了旧版可运行的 `sci` CLI 登录态，脚本会自动作为第二顺位兼容承接；若旧版接口报错或不可达，则自动无缝滑落至第三顺位开源引擎，不中断检索。
3. **开源与预印本备选通道：八大开源与免费额度英文引擎（零配置可用，有 Key 自动提速）**
   - 统一涵盖 `pubmed`、`europepmc`、`openalex`、`crossref`、`arxiv`、**`biorxiv`**、**`medrxiv`**、`s2`（Semantic Scholar）八个开源/公开学术引擎。
   - **近两年预印本融合机制**：在 `--backend auto` 主力走 `bohr-cli` 且携带 `--recent-years`（如 `-r` 近 2 年抢发排查）时，脚本会自动追加一轮 **`biorxiv + medrxiv + arxiv` 预印本并发扫库**并与主通道按 DOI/标题去重融合，避免遗漏刚上线尚未被常规索引收录的生物医学预印本。
   - **有 Key 提速，无 Key 走免费额度**：脚本主动探测 `~/.bear-research/.env`、`~/.env` 及环境变量中是否配置了 `OPENALEX_API_KEY`、`NCBI_API_KEY`、`S2_API_KEY`、`CROSSREF_MAILTO`；已配置则自动切换高配额/专属通道，未配置时默认走免 Key 免费额度（若 `bohr-cli` 未配置，用 1 句话轻量提示，绝不阻塞任务）。

### 开源引擎学科路由建议（`--sources`）

- **生物医学 / 临床 / 生信**：`--sources pubmed,europepmc,openalex,crossref,biorxiv,medrxiv,s2`
- **计算机 / AI / 物理 / 数学**：`--sources openalex,crossref,arxiv,s2`
- **材料 / 化学 / 工程 / 交叉学科**：`--sources openalex,crossref,arxiv,europepmc,s2`
- **近两年抢发 / 预印本专线（`-r`）**：加 `--recent-years 2 --sort date`（`auto` 模式下会自动融合 `biorxiv,medrxiv,arxiv`；也可单独指定 `--backend open --sources biorxiv,medrxiv,arxiv --recent-years 2 --sort date`；`bear-scoop` 建议加 `--include-no-abstract`）

### 可选付费增强通道（`EXA_API_KEY` / `PARALLEL_API_KEY`）

- 供 `bear-paper-evolve`（`scripts/bear_evolve.py`）在免费开放学术源（arXiv / OpenAlex / S2 / Crossref / OpenReview / bioRxiv）遇盲区时**按需补充**：
  1. 穿透非 OpenReview 最新顶会日程页（如 `neurips.cc/virtual`、`openaccess.thecvf.com`、`aclanthology.org`）与官方 GitHub 录用声明；
  2. 提取公开 OpenReview 论坛同行评议意见与出版社 OA 网页正文 Markdown。
- **零阻塞与硬预算上限**：未配置 `EXA_API_KEY` / `PARALLEL_API_KEY`（或传入 `--no-paid`）时，自动降级为纯免费公开学术源完成溯源与结构化 Diff；单次调用默认硬封顶 `--max-paid-searches 10`、`--max-paid-extracts 6`，且仅在免费强 ID 未能闭环时触发。

---

## 检索词构造协议（英文学术检索硬约束）

1. **仅检索英文学术文献，必须使用英文检索词（前置硬拦截）**：本技能套件专注国际英文学术文献检索，不支持中文论文库检索。无论用户输入中文还是英文，传给 `bear_search.py` 的 `<query>` 必须提炼为 **3–6 个标准英文学术关键词 / MeSH 术语 / 常见缩写**（如 `"cfDNA methylation early cancer detection"`）；传入含中文字符的检索词会在探测/联网前立即报错（退出码 `2`），仅在专名验证等极端场景才允许显式附加 `--allow-cjk`。
2. **近期预印本统一时间窗口**：启用 `-r` / `--recent-years` 时，所有通道（`bohr`、旧版 `sci`、`open`、bioRxiv DOI 直查与预印本融合）统一执行严格日期过滤，剔除无有效发表日期且无合法 `arXiv YYMM.xxxxx` ID 的条目，避免远古未标日期文献混入近两年列表。
3. 若用户以中文提问，请在检索透明度账本中同时记录 `query_original`（原始中文主题）与 `query`（实际英文检索式）。

---

## 渐进式多轮深挖协议（广度覆盖 × 跨轮迭代）

> **核心理念：同轮靠 `queries_rN.json` 批量并发提速，跨轮靠看懂首轮结果后的「术语雪球校准＋`bohr-cli` 阶梯升档」提质，同时受单轮与跨轮硬预算护栏约束。**  
> 除非用户只是随口核对一个极窄的单一事实且首轮已获多篇强直接证据，否则**严禁只靠 1–2 条粗粒度查询一轮收尾**；常规技能建议 **≤ 2 轮**、默认单批上限 `--max-queries 8 --time-budget 180 --workers 3`，跨轮通过 `.raw/run_ledger.json` 强制累计封顶 `--max-total-queries 10 --max-total-time 360`（`bear-propose` 按 `R1=5 / R2=4 / R3=1`，`bear-review` 首轮 `≤ 8`）。超出单批预算的未执行查询如实标为 `status: "budget_exceeded"` / `"skipped_max_queries"` 与 `count: null`。

1. **分轮保存、自动跨轮聚合**
   - 第 1 轮写入 `./<slug>/.raw/queries_r1.json`（查询 ID 标 `r1_q1`, `r1_q2`…），第 2 轮写入 `queries_r2.json`（`r2_q1`…），第 3 轮写入 `queries_r3.json`（`r3_q1`…），**所有轮次均传入同一个 `--out "./<slug>/.raw"`**。
   - `bear_render.py` 会自动扫描 `.raw/*.json` 进行跨轮关联、全球 DOI/PMID/标题去重并在检索透明度账本保留每轮真实查询与 `mode` 记录。
2. **三轮递进标准动作**
   - **Round 1（正交广度探路）**：拆解 4–6 个正交英文角度宽扫（`bohr-cli` 下优先用免费快速的 `--mode ultra_low` 或常规 `low`，`--limit 15–20`；开源引擎下多源并发）。
   - **Round 2（术语雪球校准 ＋ 升档深挖）**：细读 Round 1 返回的 `--digest`，从中提炼真实高相关文献使用的**精准学术术语、核心分子/通路/算法专名、代表性队列名或综述线索**，针对“最核心高价值方向”与“首轮薄弱/零命中缺口”构造 3–5 条精炼查询：
     - `bohr-cli` 下升档至 **`--mode low`**（带语义重排，`--limit 20`）；若涉及近两年抢发排查，携带 `--recent-years 2`（自动融合 `biorxiv + medrxiv + arxiv` 预印本扫库）。
     - 开源引擎下换用校准后的 MeSH / 专有术语或定向细分引擎（如 `--sources biorxiv,medrxiv,arxiv` / `pubmed,s2`）二次深挖。
   - **Round 3（疑难攻坚与靶向补漏，按需触发）**：当核心主张仍缺强证据、正反存在关键未决争议焦点或时间轴仍有大片断层时：先看 `--check` 返回的 `mode_calls` 余量，有余量时对最关键 1–2 个问题升级 **`--mode mid`**（深度评估重排；用户要求极致深度且额度充足时可用 `high`），或改用上位词做最终缺口确认。多轮补搜仍无命中，方才诚实标为“检索缺口 / 未见文献”。
3. **重点文献全文摘要核验**
   - 对拟标为 `primary: true` 或 `level: 3` 的支柱文献、最危险反证与直接撞车候选，优先运行 `bear_search.py --show <item_id>` 读完整英文摘要后再做分级与中文提炼，避免仅凭短 `snippet` 误判。

---

## 标准调用方式

### 单条检索（配合 `--digest` 节省上下文）

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" "<english_query>" \
  --query-id r1_q1 \
  --mode low \
  --limit 15 \
  --digest \
  --out "./<slug>/.raw" \
  --prefix r1_q1
```

### 同轮多角度批量并发（推荐每轮拆为 `queries_r1.json`、`queries_r2.json`…）

将本轮多条查询写入 `./<slug>/.raw/queries_r1.json` 后单次调度执行，脚本会在单进程内按主机速率令牌桶统一调度并发（避免击穿 PubMed/arXiv 限流），并仅返回精简摘要供模型审阅决策下一轮：

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" \
  --queries-file "./<slug>/.raw/queries_r1.json" \
  --out "./<slug>/.raw"
```

查看候选条目全文摘要与元数据：

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" --show q1:1 q2:3 --out "./<slug>/.raw"
```

---

## 错误处理与状态语义铁律

- **`status == "ok"`**：所有查询源正常返回。
- **`status == "partial"`**：部分引擎失败或触发 429，保留已取得的真实结果，并在检索透明度标注缺失覆盖范围；空结果的表述必须同步降级，不得宣称“全库无结果”。
- **`status == "all_failed"`（退出码 `3`）**：所有引擎均调用失败（断网、代理阻断或沙箱禁网）。**立即停止后续推理与报告生成**，如实报告网络/环境不可达，**严禁将 `count == 0` 解释为“未检索到文献”**。
- **使用 `bohr-cli` 的 `mid` / `high` 模式前**：先看 `--check` 返回的 `mode_calls`，确认有余量再调用。

---

## 零编造铁律与能力边界

> 输出中的每一篇论文、每一个作者、每一个年份、每一个 DOI 与每一条结论，都必须通过 `bear_render.py` 严格绑定到 `./<slug>/.raw/*.json` 中的真实检索条目（`item_id` 如 `q1:2`）。搜不到就如实留空，**绝不从模型记忆或训练数据里补写任何文献**。

本技能集专注于真实文献检索与结构化证据整理；长篇综述代写与全文逐句核验超出当前技能范围。
