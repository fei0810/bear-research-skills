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
- 以宿主已加载的技能目录为准。玻尔项目安装通常位于当前工作空间的 `.bohrium/skills/`。不要为定位脚本扫描主目录或申请提权。

---

## 三级渐进式检索架构与 Step 0 探测及首次运行引导

### Step 0：前置探测（仅在用户问配置或排查环境时单独调用）

常规文献调研直接开始检索即可，无需先单独跑一次 `--check --digest`：`bear_search.py` 会在批次启动时自动探测可用通道并在响应顶层返回一次 `credential_tiers`。仅当用户明确询问配置或排查连接失败时，单独执行只读体检：

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" --check --digest
```

体检会查询玻尔检索额度，不执行论文检索，不写模板、缓存或登录状态。普通任务首次最多用一句说明当前通道，随即执行。不要重复转述、列出缺少的 Key、等用户配置或申请提权。预印本核查使用独立公开源，不要将玻尔就绪说成已经完成核查。优先使用可用的玻尔 CLI，其次兼容旧版 `sci`，也可用公开文献库。是否实际连通，以本次检索结果为准。

**用户主动问设置时**才运行 `--check --onboarding --digest`，根据 `credentials.config_file.status` 区分可读（`readable`）、不存在（`missing`）和不可读（`unavailable`）。无法读取不能推断为没有配置。已就绪时无需额外 Key，网络故障与额度不足不能靠反复登录解决。玻尔可在个人终端运行 `bohr auth login` 用浏览器登录。若需个人 Key，[玻尔账户与安全](https://www.bohrium.com/settings/account)里的 AccessKey 对应 `BOHR_ACCESS_KEY`，[OpenAlex 设置](https://openalex.org/settings/api)对应 `OPENALEX_API_KEY`，都不填在模型的「自有 API」里。

如果 `credentials.config_file.status` 为 `unavailable`，不提权，不建议换到工作空间或改名保存密钥。玻尔可继续用已就绪的通道或公开源。配置文件说明仅适用于可以读取它的个人终端。默认个人文件为 `~/.bear-research/.env`，仅用户明确要求时运行 `--init-env`，成功后告知实际目录，用户自行在本机纯文本编辑器中填写并保存。不查看文件内容，不发到聊天，不上传、不提交。

复查时只报告识别到的字段来源 `credentials.detected_sources` 与 `bohr.ready`。字段存在不能证明服务验证成功。按服务依次读取进程环境、用户指定的 `--env-file`、插件的 `retrieval-keys.json`、同目录的 `.env`、`~/.bear-research/.env`、`~/.env`。每项服务及其别名只采用最先有值的一层。不主动加载项目配置。指定私人文件时，复查、检索与追更使用同一参数。

用户问如何配置检索 Key 时，若安装了带「设置 → 检索资源与密钥」的 DSH 插件，优先引导在对应服务中「设置 → 获取密钥」，用户自行保存。模型密钥单独在 DSH「设置 → 模型」填写。新版脚本自动读取同一系统账户的 `~/.bear-research/retrieval-keys.json`，如指定 `BEAR_STATE_DIR` 则双方需使用同一绝对目录。`credentials.config_file.retrieval_status` 单独表示该文件是否可读，不能用 `.env` 缺失判断插件配置。只运行脚本体检，不直接读取密钥文件。

### 开源引擎学科路由建议（`--sources`）

- **生物医学 / 临床 / 生信**：`--sources pubmed,europepmc,openalex,crossref,biorxiv,medrxiv,s2`
- **计算机 / AI / 物理 / 数学**：`--sources openalex,crossref,arxiv,s2`
- **材料 / 化学 / 工程 / 交叉学科**：`--sources openalex,crossref,arxiv,europepmc,s2`
- **近两年抢发 / 预印本专线（`-r`）**：加 `--recent-years 2 --sort date`（`auto` 模式下会自动融合 `biorxiv,medrxiv,arxiv`；也可单独指定 `--backend open --sources biorxiv,medrxiv,arxiv --recent-years 2 --sort date`；`bear-scoop` 建议加 `--include-no-abstract`）

### 可选付费增强通道（`EXA_API_KEY` / `PARALLEL_API_KEY`）

普通检索、报告追问和首次使用不主动推荐付费服务。只有用户问配置或论文版本追踪确需补查时，说明 [Exa](https://dashboard.exa.ai/api-keys) 和 [Parallel](https://platform.parallel.ai/) 的用途、费用由对应服务商收取、可继续用公开库。没有插件时让用户自己在本机个人配置里填对应字段。追踪论文版本时，已配置 Exa 或 Parallel 且确需补查才使用付费通道。首次付费由脚本弹出本机窗口，请用户本人确认一次长期授权。已授权时不再询问。用户要求免费或仅公开来源时必须传 --no-paid，限定服务时传 --paid-provider exa 或 --paid-provider parallel。保留调用次数上限。禁止代点、模拟确认、写入授权记录或绕过脚本。取消、超时或无法确认后本轮只用公开来源。

- 供 `bear-paper-evolve`（`scripts/bear_evolve.py`）在免费开放学术源（arXiv / OpenAlex / S2 / Crossref / OpenReview / bioRxiv）遇盲区时**按需补充**：
  1. 穿透非 OpenReview 最新顶会日程页（如 `neurips.cc/virtual`、`openaccess.thecvf.com`、`aclanthology.org`）与官方 GitHub 录用声明；
  2. 提取公开 OpenReview 论坛同行评议意见与出版社 OA 网页正文 Markdown。
- **首次授权**。配置密钥后，论文版本追踪首次需要用 Exa 或 Parallel 补查时，由本机系统窗口请求一次长期授权。保存密钥不会自动授权。macOS 请填数字 `1`，再点「同意并记住」。授权覆盖两家服务的网页检索和正文提取，包括以后新增或更换的密钥，费用按服务商套餐计算。同一账户、同一配置目录下的 DSH 和独立 Skills 共用授权，以后不再询问。取消、超时或无法弹窗时，本轮停止付费。可在「设置 → 检索资源与密钥」点「撤销授权」，或运行 `python3 "$SKILL_DIR/scripts/bear_evolve.py" --revoke-paid`。撤销会保留密钥。指定 `--no-paid` 可仅对当前任务停用付费。`--allow-paid` 兼容旧命令，无法跳过首次授权。`--max-paid-searches` 和 `--max-paid-extracts` 的默认上限分别为 10 和 6，不用的设为 0。一次提取可能包含多个网页。依照 `paid_usage.confirmations` 报告是否获准，实际预留次数见 `searches_used` 与 `extracts_used`，不能据此推断服务商结算。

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
- **Round 2（术语雪球校准 ＋ 引文滚雪球 `--snowball`）**：细读 Round 1 返回的富化 `--digest`（含 `venue`、`first_author`、`publication_date`、`is_preprint`、`arxiv_id`、`pmid`、`abstract_truncated` 以及保留开头与 `Results/Findings/Conclusions` 尾段的关键摘要片段），通常可直接完成初筛并减少重复 `--show`。结合 Round 1 的高相关结果与精准学术术语构造 3–5 条精炼查询：
  - `bohr-cli` 语义召回默认每条约返回 5 篇（服务端行为，`--limit` 仅作本地截断），需要更广覆盖与多源共识时可搭配 `--backend open`（按索引家族做 RRF 共识排序，无 `S2_API_KEY` 时默认跳过易限流的 Semantic Scholar）。
  - 若需沿 Round 1 种子论文做共引与前向施引扩展，可传入 `--snowball`（优先 OpenAlex `referenced_works` 与 `cites:`，不足时回退 PubMed `elink`）。
  - 近两年抢发排查携带 `--recent-years 2`（自动融合 `biorxiv + medrxiv + arxiv`，bioRxiv/medRxiv 同源单次请求本地分区）。
- **Round 3（疑难攻坚与靶向补漏，按需触发）**：当核心主张仍缺强证据、正反存在关键未决争议焦点或时间轴仍有大片断层时：先看批次返回的 `credential_tiers` / `mode_calls` 余量，有余量时对最关键 1–2 个问题升级 **`--mode mid`**（深度评估重排；用户要求极致深度且额度充足时可用 `high`），或改用上位词做最终缺口确认。多轮补搜仍无命中，方才诚实标为“检索缺口 / 未见文献”。
3. **重点文献全文摘要核验**
   - 当 `--digest` 显示 `abstract_truncated: true` 且该条目拟标为 `primary: true` 或 `level: 3` 的支柱文献、最危险反证或直接撞车候选时，再用 `bear_search.py --show <item_id>` 读完整英文摘要后再做分级与中文提炼。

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

### 同轮多角度批量并发（支持 `--q` 内联或 `--queries-file` 文件）

同一轮的独立问题既可用可重复 `--q` 内联提交，也可写入 `queries_r1.json`、`queries_r2.json`（兼容 `[...]`、`{"queries": [...]}`、纯字符串数组及 `id` / `query_id`，`query_id` 须符合安全字符规范）。默认并发 3 条，上限 4 条；批处理响应顶层仅返回一次 `credential_tiers`，跨查询重复摘要条目自动以 `duplicate_of` 折叠。若某条要用 `recent_years` 补查预印本，且它与主问题同等重要，把它和两条核心查询排在前三位。脚本按文件顺序提交，较慢的请求可以和其他请求同时进行。不要启动多个进程抢跑下一轮，否则不能共享进程内的限速，也可能错过首轮识别出的新术语。

```bash
# 方式一：可重复 --q 内联并发（免写临时 JSON 文件）
python3 "$SKILL_DIR/scripts/bear_search.py" \
  --q "cfDNA methylation early colorectal cancer" \
  --q "circulating tumor DNA stage II colon cancer RCT" \
  --workers 3 --digest --out "./<slug>/.raw"

# 方式二：查询文件并发（可按需加 --snowball 与 --no-cache）
python3 "$SKILL_DIR/scripts/bear_search.py" \
  --queries-file "./<slug>/.raw/queries_r1.json" \
  --workers 3 --digest --out "./<slug>/.raw"
```

同一目录下的 360 秒累计上限仅覆盖 Bear 检索批次。宿主的其他搜索、模型阅读与写作、文档保存和最终回复均需另计。若有交付时限，按剩余时间决定是否追加可选检索，给写作、校验和回复留出时间。仅对 `abstract_truncated: true` 的核心候选批量调用一次 `--show`，能复用的题录不反复搜索。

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
