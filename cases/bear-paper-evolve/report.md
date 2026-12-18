---
skill: bear-paper-evolve
topic: "跨学科双向演化实测：大模型高效注意力（NeurIPS 2026 / ICLR 2024）与单细胞基础模型（bioRxiv → Nature Methods）"
date: 2026-12-12
generated_at: 2026-12-11T23:17:52Z
query_count: 2
result_count: 3
empty_result_count: 0
output_files:
  markdown: "report.md"
  html: "report.html"
  bibtex: "references.bib"
search_backends:
  - "evolve(arxiv+openalex+s2+crossref+openreview+paid)"
source_policy: "All papers, authors, and claims come strictly from verified raw search records."
queries:
  - id: bio_evolve
    label: "bio_evolve"
    query: "10.1101/2023.04.30.538439"
    backend: "evolve(arxiv+openalex+s2+crossref+openreview+paid)"
    result_count: 1
    useful_count: 1
  - id: evolve
    label: "evolve"
    query: "Exact Flow Linear Attention: Exact Solution from C | 2309.17453"
    backend: "evolve(arxiv+openalex+s2+crossref+openreview+paid)"
    result_count: 2
    useful_count: 2
---

# 跨学科双向演化实测：大模型高效注意力（NeurIPS 2026 / ICLR 2024）与单细胞基础模型（bioRxiv → Nature Methods）

> 一句话结论：大模型顶会论文以去夸大重写与扩充长程附录过审，生信预印本亦完成向正刊定版升级 [1, 2, 3]
> 可信边界：所有结果来自本次真实文献检索（evolve(arxiv+openalex+s2+crossref+openreview+paid)）；未检索到的内容没有补写。

## 1. 核心结论与关键指标

| 指标 | 值 |
|---|---|
| 有效文献 | 3 |
| 检索方向 | 2 |
| 空结果查询 | 0 |
| 检索通道 | evolve(arxiv+openalex+s2+crossref+openreview+paid) |

E1 与 E2 基于 arXiv HTML 多版本全文 Diff（无 OpenReview 原文）；E3 来自 bioRxiv 向前追踪 Nature Methods 正式刊出（全文受订阅库限制，仅核实题录与发表跨度）。

## 2. 跨学科预印本向顶会及正刊演化的共性与方法差异

本案例演示三种典型追踪路径：反向从 NeurIPS 2026 Spotlight 回溯 arXiv 初版 [1]、正向从早期 arXiv 编号追至 ICLR 2024 正式版 [2]，以及从 bioRxiv 预印本追踪至 Nature Methods 期刊发表 [3]。其中两篇 arXiv 论文均获取了全文本差异，真实记录了定稿前后的写法转变。

三篇成果的出版周期与修订方式分化清晰。两篇系统工程向论文在正文定型后走不同道路：[1] 收敛标题夸张承诺并缩减背景章节；[2] 不改主旨与摘要，集中扩充 12 个新增章节（含附录）与 37 条图表题注（含子图题注）回应长程质疑；[3] 在 62 天内微调预印本并于 301 天正式登刊，体现期刊流程对元数据规范与开放全文权限的约束差异。

### 2.1 做法对比一：标题和正文收敛至精确机制，删减泛化宣传与冗余背景 [结构重构]（支撑文献：[1]）

[1] 初版标题包含 `Error-Free` 与 `is a Free Lunch` 等绝对化宣传词。终版改成基于连续时间动力学精确流的平实命名，并删掉基础教程章节。这把版面集中留给了训练吞吐、学习率曲线与高噪声输入边界 [1]。

- 标题应点明具体误差来源与适用条件，删去无条件成立的绝对表述 [1]
- 压缩常识性背景铺垫，为定量消融和失效分析腾出正文空间 [1]

### 2.2 做法对比二：面对近似架构质疑，在附录补齐长程基准与同期工作对照 [实验扩充]（支撑文献：[2]）

[2] 初版主要依赖困惑度指标论证滑窗机制的有效性，终版新增 12 个小节（含附录）与 37 条图表题注（含子图题注），专门补全 StreamEval 远距问答精度与 LongBench 对比。同时加入 70B 大模型扩展验证并补引 LM-Infinite 等同年同期方法 [2]。

- 流式或近似方法不能只报告困惑度，需要远距离检索任务验证真实记忆 [2]
- 补充同期平行工作引用可清晰界定方法边界并回应新颖性质疑 [2]

### 2.3 跨库边界：arXiv 开放 HTML 全文 Diff vs. 生物医学期刊付费墙诚实分档 [开源能力边界]（支撑文献：[1, 3]）

当论文托管于开放的 arXiv HTML 时，脚本可精准抽出章节增删、图表增量与新增参考文献列表 [1, 2]。当预印本从 bioRxiv 进入传统订阅制期刊时，程序如实停留在元数据比对与正式 DOI 升级层面，绝不臆测未获取正文中的审稿细节 [3]。

- 可开放解析全文时才推导改动轴向与审稿关注点 [1, 2]
- 遇到订阅制正刊缺失全文 XML 时，诚实展示题目格式修订与正式 BibTeX 升级即可 [3]

## 3. 结构化图谱与核心格局概览

| 文献 ID | 生命周期状态 | 版本跃迁 | 跨度 (测量锚点) | 对比深度 | 审稿证据等级 | 正式出处 / DOI |
|---|---|---|---|---|---|---|
| [1] | 已录用先行 | v1→v5 (+3 无日期) | 288d，v1→v5 | 全文 HTML/TeX/XML 结构化 Diff | Diff 推演 | NeurIPS 2026 (Spotlight) (arXiv:2512.12602 (无会议DOI)) |
| [2] | 已正式发表 | v1→v4 (+2 无日期) | 245d，v1→出版 | 全文 HTML/TeX/XML 结构化 Diff | Diff 推演 | ICLR 2024 (Poster) (arXiv:2309.17453 (无会议DOI)) |
| [3] | 已正式发表 | v1→v2 | 301d，v1→出版 | 摘要与参考文献差集 Diff | Diff 推演 | Nature Methods (10.1038/s41592-024-02201-0) |

## 4. 可执行研究行动方案

### A1. [P0 必做] 论文引言与拟题阶段：先做标题和摘要声明自检，删掉无法全域证明的绝对化用词

参照 [1] 从 v1 到 v5 的改名方式，避免在题目或首段使用无误差、免费午餐或通用最优等表述，直接写出方法消除的具体误差来源和计算代价。

1. 逐句核对标题、摘要与贡献清单中的所有全称修饰词。
2. 将全称主张替换为明确的数学前提与模型规模范围。

- **文献依据**：依据 [1] 在 NeurIPS 2026 定稿前删除绝对表述的真实修改轨迹。

### A2. [P0 必做] 高效架构实验与消融设计：在常规困惑度之外补充远距检索与大参数规模验证

只测困惑度难以说明近似机制没有丢失中间上下文；可借鉴 [2] 的附录结构，同步测试随距离衰减的检索精度、主流长文本综合基准及大参数扩展曲线。

1. 加入按查询距离分段的准确率评估表（类似 StreamEval 表 7）。
2. 纳入同期近邻方法同台对比吞吐与稳定性。

- **文献依据**：结合 [1] 的吞吐稳定性图表与 [2] 新增的 37 条图表题注（含子图题注）设计对照清单。

### A3. [P1 建议] 手稿参考文献定稿自查：投稿前统一执行预印本升级检查，优先引用正式会议与期刊版

如 [2] 和 [3] 所示，高关注 arXiv 与 bioRxiv 工作往往在 8 到 10 个月内完成正式刊发，定稿前用 bear_evolve.py 扫描 .bib 可在不改 CiteKey 的前提下自动替换为正式卷期或会议录。

1. 传入文稿 references.bib 执行一次全量正式出处回溯。
2. 确认保留原有 Citation Key，确保正文中 \cite{} 零报错。

- **文献依据**：依据 [2] ICLR 2024 录用升级与 [3] Nature Methods 正式卷期页码回填能力。

## 5. 潜在研究方向与开放课题

### D1. 兼顾连续时间精确性与远距信息保留的混合流式注意力 (方法融合)

- **立题依据与文献缺口**：[1] 通过精确流降低了状态更新的离散误差，而 [2] 的 StreamEval 结果说明固定容量窗口仍受限于有限历史保留距离，两者的失效瓶颈互补。
- **建议切入与验证路径**：在 Attention Sink 常驻首部状态的流式窗口中，用精确流压缩矩阵管理中远距离被逐出的 KV 摘要，并在 LongBench 与 MAD 任务上评测检索衰减。
- **潜在难点与避坑提示**：需要实测压缩状态更新引入的核函数额外延迟，确保长上下文吞吐仍显著快于分块全注意力。
- **参考锚点**：[1, 2]

### D2. 跨学科开放论文版本 Diff 与公开审稿意见对齐语料构建 (评估基准)

- **立题依据与文献缺口**：本次 [1, 2] 能从 arXiv HTML 抽出细粒度改稿记录，而 [3] 类生信正刊往往受限于订阅墙缺乏开放全文 XML，目前尚缺跨会议与期刊的统一对比基准。
- **建议切入与验证路径**：收集已公开 OpenReview 评审与 PMC / eLife 开放审稿 XML 论文，建立审稿问题条目与章节及表格改动的句级对齐样本库。
- **潜在难点与避坑提示**：需严格过滤作者自身润色与排版拆图导致的伪变动，避免将正常定稿修改误标为审稿意见驱动。
- **参考锚点**：[1, 2, 3]

## 6. 文献证据总表与单篇深度精读

| ID | 分类 | 等级 | 作者年份 | 标题 | DOI | Query |
|---|---|---|---|---|---|---|
| [1] | accepted_signal | 高（全文Diff） | Lei et al. 2026 | Exact Flow Linear Attention: Exact Solution from Continuous-Time Dynamics | 10.48550/arxiv.2512.12602 | evolve |
| [2] | published_confirmed | 高（全文Diff） | Xiao et al. 2024 | Efficient Streaming Language Models with Attention Sinks | 10.48550/arxiv.2309.17453 | evolve |
| [3] | published_confirmed | 中（元数据配对） | Cui et al. 2024 | scGPT: toward building a foundation model for single-cell multi-omics using generative AI | 10.1038/s41592-024-02201-0 | bio_evolve |

### [1]. Lei et al. 2026

**标题**：[Exact Flow Linear Attention: Exact Solution from Continuous-Time Dynamics](https://openreview.net/forum?id=GOjRwLmiSD)
**出处与分级**：NeurIPS 2026 (Spotlight)，被引 6，高（全文Diff），BibTeX Key `lei2026exact`，Query `evolve`
**核心定位**：反向从 NeurIPS 2026 Spotlight 追回 `arXiv:2512.12602` 五版历史，呈现从宣传式标题到严格边界的重写。
**研究设计与对象**：在语言建模（SlimPajama 340M / 1.3B）、sMNIST 抗噪、MAD 合成任务与 DeltaNet 吞吐对比中评测精确流更新。
**核心发现与证据**：
- 标题将初版 `Error-Free Linear Attention is a Free Lunch` 收敛为 `Exact Flow Linear Attention`，摘要删去绝对无误差提法。
- 章节从 35 节重组为 24 节，图表题注由 3 条增至 7 条（含子图题注），集中补充学习率稳定性、坏损输入鲁棒边界与训练吞吐图。
- 参考文献由 50 篇调为 46 篇，补充了 `FlashAttention`、`Mamba`、`Transformers are SSMs` 等主流线性时间基线。
**对本主题的启示与边界**：该文展示了顶会论文在理论与工程写作上的典型改稿方式。作者去掉免费午餐类口号，把主要版面交给不同学习率、噪声条件和语言建模数据验证。由于 NeurIPS 2026 尚未公布确切出版日且无 OpenReview 公开评审原文，审稿关注点由全文差异推演得出。
**版本溯源**：`arXiv:2512.12602` (2025-12-14) → `v5` → **NeurIPS 2026 (Spotlight)** (2026)
**实测客观改动 [全文 HTML/TeX/XML 结构化 Diff]**：
- 标题演变："Error-Free Linear Attention is a Free Lunch: Exact Solution from Continuous-Time Dynamics" → "Exact Flow Linear Attention: Exact Solution from Continuous-Time Dynamics"
- 摘要变动："Linear-time attention and State Space Models (SSMs) promise to solve the quadratic cost bottleneck…" -> "In this paper, we introduce Exact Flow Linear Attention~(EFLA), an exact-flow formulation of delta-rule…"
- 摘要变动："introduce Error-Free Linear Attention (EFLA), a numerically stable, fully parallelism and generalized formulation…" -> "show that the delta-rule update can be interpreted as an explicit Euler discretization…"
- 摘要变动：+新增: "an underlying continuous-time system. EFLA replaces this first-order update with…"
- 新增章节：Preliminary、Method、Exact Flow of Delta-rule Linear Attention、Efficient Exact Flow via the Rank-1 Structure、Discussion、Experiments、Main Language Modeling Results、Robustness under Corrupted and High-energy Inputs
- 图表变化：v1 3 → 终版 7（新增：Table 1: Main language modeling results. The 340M models are trained for 8B tokens, whereas the 1.3B models are trained for 50B tokens on the same subset of the SlimPajama dataset (Soboleva et al., 2023) with the Mistral；(a) Training loss.；(b) Accuracy.）
- 新增引用 (15)：Bischof and Van Loan (1987) C. Bischof and C. Van Loan The wy representation for products of householder matrices. SIAM Journal on Scientific and Statistical Computing 8 (1), pp. s2–s13.；Bisk et al. (2020) Y. Bisk, R. Zellers, J. Gao, Y. Choi, et al. Piqa: reasoning about physical commonsense in natural language. In Proceedings of the AAAI conference on artificial intelligence, Vol. 34, pp. 7432–7439.；Choromanski et al. (2020) K. Choromanski, V. Likhosherstov, D. Dohan, X. Song, A. Gane, T. Sarlos, P. Hawkins, J. Davis, A. Mohiuddin, L. Kaiser, et al. Rethinking attention with performers. arXiv preprint arXiv:2009.147；Clark et al. (2019) C. Clark, K. Lee, M. Chang, T. Kwiatkowski, M. Collins, and K. Toutanova Boolq: exploring the surprising difficulty of natural yes/no questions. arXiv preprint arXiv:1905.10044.；Clark et al. (2018) P. Clark, I. Cowhey, O. Etzioni, T. Khot, A. Sabharwal, C. Schoenick, and O. Tafjord Think you have solved question answering? try arc, the ai2 reasoning challenge. arXiv preprint arXiv:1803.05457.
- 演化综述：从 2025-12-14 v1 到 2026-09-28 v5（历时 288 天），作者删除标题与摘要中的无误差和免费午餐表述，缩减教程背景至 24 节，并将实验图表题注增至 7 条。
**审稿反馈推演（基于实测改动，非审稿原文）**：
- 标题与摘要去掉 Error-Free 与 Free Lunch，可能是回应审稿人对离散之外其他误差来源的质疑。
- 新增 340M/1.3B 规模训练、坏损输入稳定性和 DeltaNet 吞吐对照，符合审稿人要求补足扩展性与实际耗时的意见。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**中文要点补充**：论文将 Delta-rule 线性注意力视为连续时间动力系统的显式 Euler 离散，提出用闭式精确流更新代替一阶近似。借助秩一矩阵结构，更新在不增加参数、不破坏分块并行的前提下消除了 Euler 离散误差。

**Original Abstract**：In this paper, we introduce Exact Flow Linear Attention~(EFLA), an exact-flow formulation of delta-rule linear attention. We show that the delta-rule update can be interpreted as an explicit Euler discretization of an underlying continuous-time system. EFLA replaces this first-order update with the exact closed-form flow. By exploiting the rank-1 structure of the dynamics matrix, both the matrix exponential and the input integral collapse to a simple update that preserves delta-rule linear attention's algebraic structure, parameter count, linear-time complexity, and chunkwise parallelism. This attention mechanism removes the Euler discretization error of the delta-rule dynamics without introducing additional parameters. Experiments on robustness tests, language modeling benchmarks, and the MAD synthetic benchmark show that EFLA improves stability under corrupted and high-energy inputs, reduces perplexity, and achieves stronger downstream performance compared to SSM and Euler-style baselines. These results establish exact-flow integration as a principled and scalable update mechanism for delta-rule linear attention.

</details>

### [2]. Xiao et al. 2024

**标题**：[Efficient Streaming Language Models with Attention Sinks](https://proceedings.iclr.cc/paper_files/paper/2024/hash/5e5fd18f863cbe6d8ae392a93fd271c9-Abstract-Conference.html)
**出处与分级**：ICLR 2024 (Poster)，被引 3162，高（全文Diff），BibTeX Key `xiao2024efficient`，Query `evolve`
**核心定位**：正向从 `arXiv:2309.17453` 初版追到 ICLR 2024 Poster 正式刊出，展示主文定型后用附录补齐长程实证的路径。
**研究设计与对象**：在 Llama-2（7B/70B）、MPT、Falcon 与 Pythia 模型上检验 Attention Sink 滑窗推理在 4M 序列与长程问答下的表现。
**核心发现与证据**：
- 标题与摘要零改动，但正文章节从 22 节扩到 34 节，图表题注从 12 条增至 49 条（含子图题注）。
- 新增 Appendix C/D 与表 7/8，正面测评 StreamEval 远距检索随距离上升的准确率及 LongBench 对比效果。
- 参考文献从 47 篇增至 63 篇（+17/-1），补齐了同期工作 LM-Infinite、多篇长文本基准以及 ViT Registers 等跨域观察。
**对本主题的启示与边界**：该条演进揭示了近似注意力工作在顶会的审查重点。仅靠困惑度平稳不足以证明滑窗未丢失中间长距语义。作者通过 12 个新增章节（含附录）与 StreamEval 压力测试补全了适用边界，正式 BibTeX 也自动升级为会议录格式。
**版本溯源**：`arXiv:2309.17453` (2023-09-29) → `v4` → **ICLR 2024 (Poster)** (2024)
**实测客观改动 [全文 HTML/TeX/XML 结构化 Diff]**：
- 新增章节：Reproducibility Statement、Impact Statement、Acknowledgements、Appendix A Discussions、Appendix B Additional Related Works、Appendix C Accuracy on StreamEval with Increasing Query-Answer Line Distance、Appendix D Long-Range Benchmark Evaluation、Appendix E Llama-2-7B Attention Visualization on Longer Sequences
- 图表变化：v1 12 → 终版 49（新增：Table 1: Window attention has poor performance on long text. The perplexity is restored when we reintroduce the initial four tokens alongside the recent 1020 tokens (4+1020). Substituting the original four initial tokens；Table 2: Effects of reintroduced initial token numbers on StreamingLLM. (1) Window attention (0+y) has a drastic increase in perplexity. (2) Introducing one or two initial tokens doesn’t fully restore model perplexity, s；Table 7: Accuracy (in %) on StreamEval with increasing query-answer distance. Each line in StreamEval contains 23 tokens. Accuracies are averaged over 100 samples, and each sample contains 100 queries.）
- 新增引用 (15)：Ainslie et al. (2020) Joshua Ainslie, Santiago Ontanon, Chris Alberti, Vaclav Cvicek, Zachary Fisher, Philip Pham, Anirudh Ravula, Sumit Sanghai, Qifan Wang, and Li Yang. Etc: Encoding long and structured inputs in trans；Bai et al. (2023) Yushi Bai, Xin Lv, Jiajie Zhang, Hongchang Lyu, Jiankai Tang, Zhidian Huang, Zhengxiao Du, Xiao Liu, Aohan Zeng, Lei Hou, Yuxiao Dong, Jie Tang, and Juanzi Li. Longbench: A bilingual, multitask benchmar；Child et al. (2019) Rewon Child, Scott Gray, Alec Radford, and Ilya Sutskever. Generating long sequences with sparse transformers. 2019.；Darcet et al. (2023) Timothée Darcet, Maxime Oquab, Julien Mairal, and Piotr Bojanowski. Vision transformers need registers, 2023.；Dasigi et al. (2021) Pradeep Dasigi, Kyle Lo, Iz Beltagy, Arman Cohan, Noah A. Smith, and Matt Gardner. A dataset of information-seeking questions and answers anchored in research papers, 2021.
- 演化综述：从 2023-09-29 v1 到 2024-04-07 v4（191 天），并于 2024-05-31 正式发表于 ICLR 2024（累计跨度 245 天）。主标题和摘要保持原样，正文与附录净增 12 节、37 条图表题注（含子图题注）和 17 篇文献。
**审稿反馈推演（基于实测改动，非审稿原文）**：
- 补充 StreamEval 随距离变化的精度曲线与 LongBench 对比，指向审稿人质疑滑窗丢弃中间键值后无真实长距记忆。
- 新增 Llama-2-70B 与预训练阶段多 Sink 测试，通常回应规模扩展性与预训练可改进性的追问。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**中文要点补充**：论文发现大语言模型会把强注意力分数集中到序列起始若干 token（即便这些 token 语义不重要），从而提出保留起始若干个 Attention Sink 状态的流式窗口框架 StreamingLLM，在无需微调的情况下实现百万级 token 稳定推理，并比滑窗重算最高提速 22.2 倍。

**Original Abstract**：Deploying Large Language Models (LLMs) in streaming applications such as multi-round dialogue, where long interactions are expected, is urgently needed but poses two major challenges. Firstly, during the decoding stage, caching previous tokens' Key and Value states (KV) consumes extensive memory. Secondly, popular LLMs cannot generalize to longer texts than the training sequence length. Window attention, where only the most recent KVs are cached, is a natural approach -- but we show that it fails when the text length surpasses the cache size. We observe an interesting phenomenon, namely attention sink, that keeping the KV of initial tokens will largely recover the performance of window attention. In this paper, we first demonstrate that the emergence of attention sink is due to the strong attention scores towards initial tokens as a "sink" even if they are not semantically important. Based on the above analysis, we introduce StreamingLLM, an efficient framework that enables LLMs trained with a finite length attention window to generalize to infinite sequence lengths without any fine-tuning. We show that StreamingLLM can enable Llama-2, MPT, Falcon, and Pythia to perform stable and efficient language modeling with up to 4 million tokens and more. In addition, we discover that adding a placeholder token as a dedicated attention sink during pre-training can further improve streaming deployment. In streaming settings, StreamingLLM outperforms the sliding window recomputation baseline by up to 22.2x speedup. Code and datasets are provided at https://github.com/mit-han-lab/streaming-llm.

</details>

### [3]. Cui et al. 2024

**标题**：[scGPT: toward building a foundation model for single-cell multi-omics using generative AI](https://doi.org/10.1038/s41592-024-02201-0)
**出处与分级**：Nature Methods，被引 2252，中（元数据配对），BibTeX Key `cui2024scgpt`，Query `bio_evolve`
**核心定位**：正向从 `bioRxiv:10.1101/2023.04.30.538439` 追到 Nature Methods 正式发表，演示生命科学预印本的正刊配对与 BibTeX 自动升级。
**研究设计与对象**：基于超过 3300 万个细胞的单细胞测序数据构建生成式预训练模型 scGPT，并在细胞注释、多批次整合、多组学融合及基因调控网络推断任务上迁移评估。
**核心发现与证据**：
- preprint 自 2023-05-01 v1 更新至 2023-07-02 v2（历时 62 天），随后于 2024-02-26 正式刊于 Nature Methods（累计发表滞后 301 天）。
- 正刊相比 bioRxiv 预印本保留了主摘要框架并按期刊体例统一了标题大小写，已获 2252 次引用与正式卷期页码（21 卷 8 期 1470-1480 页）。
**对本主题的启示与边界**：本条目验证了技能对生物医学 preprints 的正规期刊追踪与引文清洗能力。由于 Nature Methods 终版全文非 PMC 开放获取，系统未抓取到正刊 XML 章节差异，报告如实仅依据元数据记录题录升级并跳过结构轴推演，确保不越界推测审稿意见。
**版本溯源**：`10.1101/2023.04.30.538439` (2023-05-01) → `v2` → **Nature Methods** (2024)
**实测客观改动 [摘要与参考文献差集 Diff]**：
- 标题演变："scGPT: Towards Building a Foundation Model for Single-Cell Multi-omics Using Generative AI" → "scGPT: toward building a foundation model for single-cell multi-omics using generative AI"
- 演化综述：自 2023-05-01 bioRxiv v1 经 62 天迭代至 v2，并于 2024-02-26 正式刊出在 Nature Methods（跨度 301 天），正式 BibTeX 剔除 10.1101 预印本 DOI 并升级为标准期刊条目。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**中文要点补充**：研究将细胞与基因类比为文本与词项，基于超 3300 万个单细胞测序数据训练了生成式预训练模型 scGPT。通过迁移学习适配，scGPT 在细胞类型注释、多批次及多组学整合、遗传扰动预测和基因网络推断等任务上取得良好表现。

**Original Abstract**：Generative pre-trained models have achieved remarkable success in various domains such as natural language processing and computer vision. Specifically, the combination of large-scale diverse datasets and pre-trained transformers has emerged as a promising approach for developing foundation models. Drawing parallels between linguistic constructs and cellular biology -- where texts comprise words, similarly, cells are defined by genes -- our study probes the applicability of foundation models to advance cellular biology and genetics research. Utilizing the burgeoning single-cell sequencing data, we have pioneered the construction of a foundation model for single-cell biology, scGPT, which is based on generative pre-trained transformer across a repository of over 33 million cells. Our findings illustrate that scGPT, a generative pre-trained transformer, effectively distills critical biological insights concerning genes and cells. Through the further adaptation of transfer learning, scGPT can be optimized to achieve superior performance across diverse downstream applications. This includes tasks such as cell-type annotation, multi-batch integration, multi-omic integration, genetic perturbation prediction, and gene network inference. The scGPT codebase is publicly available at https://github.com/bowang-lab/scGPT.

</details>

## 7. 检索透明度账本

| Query ID | 方向 | 实际检索式 | 通道 | 返回 | 采用 | 状态 |
|---|---|---|---|---:|---:|---|
| bio_evolve | bio_evolve | `10.1101/2023.04.30.538439` | evolve(arxiv+openalex+s2+crossref+openreview+paid) (evolve) | 1 | 1 | ok |
| evolve | evolve | `Exact Flow Linear Attention: Exact Solution from C | 2309.17453` | evolve(arxiv+openalex+s2+crossref+openreview+paid) (evolve) | 2 | 2 | ok |

## 8. 可复用结构化索引

```json
{
  "skill": "bear-paper-evolve",
  "topic": "跨学科双向演化实测：大模型高效注意力（NeurIPS 2026 / ICLR 2024）与单细胞基础模型（bioRxiv → Nature Methods）",
  "evidence": [
    {
      "id": "E1",
      "bib_key": "lei2026exact",
      "authors_year": "Lei et al. 2026",
      "title": "Exact Flow Linear Attention: Exact Solution from Continuous-Time Dynamics",
      "doi": "10.48550/arxiv.2512.12602",
      "query_id": "evolve",
      "level": 3,
      "relation": "反向从 NeurIPS 2026 Spotlight 追回 `arXiv:2512.12602` 五版历史，呈现从宣传式标题到严格边界的重写。",
      "citation_number": 1
    },
    {
      "id": "E2",
      "bib_key": "xiao2024efficient",
      "authors_year": "Xiao et al. 2024",
      "title": "Efficient Streaming Language Models with Attention Sinks",
      "doi": "10.48550/arxiv.2309.17453",
      "query_id": "evolve",
      "level": 3,
      "relation": "正向从 `arXiv:2309.17453` 初版追到 ICLR 2024 Poster 正式刊出，展示主文定型后用附录补齐长程实证的路径。",
      "citation_number": 2
    },
    {
      "id": "E3",
      "bib_key": "cui2024scgpt",
      "authors_year": "Cui et al. 2024",
      "title": "scGPT: toward building a foundation model for single-cell multi-omics using generative AI",
      "doi": "10.1038/s41592-024-02201-0",
      "query_id": "bio_evolve",
      "level": 2,
      "relation": "正向从 `bioRxiv:10.1101/2023.04.30.538439` 追到 Nature Methods 正式发表，演示生命科学预印本的正刊配对与 BibTeX 自动升级。",
      "citation_number": 3
    }
  ]
}
```
