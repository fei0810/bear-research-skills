# 学术检索后端与运行协议（所有 bear-* 技能共用）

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
- **产物目录**：为本次任务在当前研究目录下创建 `./<ascii-slug>/`（如存在同名目录可按需追加日期），原始检索产物统一写入 **`./<ascii-slug>/.raw`**，不要向用户项目根目录创建 `out/`。
- 若宿主的技能目录路径未知，可先用一行命令在 `~/.claude/skills`、`~/.agents/skills`、`~/.claude/plugins` 或当前工作区 `.agents/skills` / `.claude/skills` 定位 `bear_search.py`。

---

## 三级渐进式检索架构与 Step 0 探测

### Step 0：前置探测（每次运行必做）

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" --check
```

该命令会自动无覆写读取 `~/.bear-research/.env`、`~/.env` 与进程环境变量（**绝不打印任何明文密钥**），检查三级通道可用性：

1. **首选通道：`bohr-cli`（玻尔命令行工具）**
   - 详细介绍见 <https://www.bohrium.com/bohr-cli/intro>。当 `bohr.ready == true` 时优先使用，支持 `ultra_low` / `low` / `mid` / `high` 模式；若未配置可从 <https://www.bohrium.com/settings/account> 获取 AccessKey 后执行 `bohr auth login --ak "<AccessKey>"`。
2. **兼容通道：老版本 `sci` CLI（自动向后兼容）**
   - 若本机尚未迁移至 `bohr-cli`，但保留了旧版可运行的 `sci` CLI 登录态，脚本会自动作为第二顺位兼容承接；若旧版接口报错或不可达，则自动无缝滑落至第三顺位开源引擎，不中断检索。
3. **兜底与预印本专线通道：八大开源与免费额度英文引擎（零配置可用，有 Key 自动提速）**
   - 统一涵盖 `pubmed`、`europepmc`、`openalex`、`crossref`、`arxiv`、**`biorxiv`**、**`medrxiv`**、`s2`（Semantic Scholar）八个开源/公开学术引擎。
   - **近两年预印本融合机制**：在 `--backend auto` 主力走 `bohr-cli` 且携带 `--recent-years`（如 `-r` 近 2 年抢发排查）时，脚本会自动追加一轮 **`biorxiv + medrxiv + arxiv` 预印本并发扫库**并与主通道按 DOI/标题去重融合，避免遗漏刚上线尚未被常规索引收录的生物医学预印本。
   - **有 Key 提速，无 Key 走免费额度**：脚本主动探测 `~/.bear-research/.env`、`~/.env` 及环境变量中是否配置了 `OPENALEX_API_KEY`、`NCBI_API_KEY`、`S2_API_KEY`、`CROSSREF_MAILTO`；已配置则自动切换高配额/专属通道，未配置时默认走免 Key 免费额度（若 `bohr-cli` 未配置，用 1 句话轻量提示，绝不阻塞任务）。

### 开源引擎学科路由建议（`--sources`）

- **生物医学 / 临床 / 生信**：`--sources pubmed,europepmc,openalex,crossref,biorxiv,medrxiv,s2`
- **计算机 / AI / 物理 / 数学**：`--sources openalex,crossref,arxiv,s2`
- **材料 / 化学 / 工程 / 交叉学科**：`--sources openalex,crossref,arxiv,europepmc,s2`
- **近两年抢发 / 预印本专线（`-r`）**：加 `--recent-years 2 --sort date`（`auto` 模式下会自动融合 `biorxiv,medrxiv,arxiv`；也可单独指定 `--backend open --sources biorxiv,medrxiv,arxiv --recent-years 2 --sort date`；`bear-scoop` 建议加 `--include-no-abstract`）

---

## 检索词构造协议（英文学术检索硬约束）

1. **仅检索英文学术文献，必须使用英文检索词**：本技能套件专注国际英文学术文献检索，不支持中文论文库检索。无论用户输入中文还是英文，传给 `bear_search.py` 的 `<query>` 必须提炼为 **3–6 个标准英文学术关键词 / MeSH 术语 / 常见缩写**（如 `"cfDNA methylation early cancer detection"`），严禁直接发送中文自然语言段落。
2. 若用户以中文提问，请在检索透明度账本中同时记录 `query_original`（原始中文主题）与 `query`（实际英文检索式）。

---

## 标准调用方式

### 单条检索（配合 `--digest` 节省上下文）

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" "<english_query>" \
  --query-id q1 \
  --mode low \
  --limit 15 \
  --digest \
  --out "./<slug>/.raw" \
  --prefix q1
```

### 多角度批量检索（工作流与多轴技能强烈推荐 `--queries-file`）

将多条查询写入 `./<slug>/.raw/queries.json` 后单次执行，脚本会在单进程内按主机速率令牌桶统一调度并发（避免多进程并发击穿 PubMed/arXiv 限流），并仅向终端返回精简摘要：

```bash
python3 "$SKILL_DIR/scripts/bear_search.py" \
  --queries-file "./<slug>/.raw/queries.json" \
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
