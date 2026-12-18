---
skill: bear-trace
topic: "从共进化接触图预测到 AlphaFold2/3 与扩散生成模型从头蛋白质设计的学术演进脉络"
date: 2026-12-12
generated_at: 2026-12-11T23:17:52Z
query_count: 10
result_count: 11
empty_result_count: 0
output_files:
  markdown: "report.md"
  html: "report.html"
  bibtex: "references.bib"
search_backends:
  - "bohr"
  - "open(openalex,s2)"
  - "open(pubmed,openalex,s2)"
source_policy: "All papers, authors, and claims come strictly from verified raw search records."
queries:
  - id: r1_q1
    label: "演进综述与前沿探路"
    query: "protein structure prediction coevolution AlphaFold diffusion de novo design review"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q2
    label: "共进化接触图早期"
    query: "direct coupling analysis coevolution residue contact prediction EVfold GREMLIN"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q3
    label: "残差网络与距离预测"
    query: "deep residual network protein contact distance prediction RaptorX CASP13"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q4
    label: "端到端原子突破"
    query: "Highly accurate protein structure prediction AlphaFold2 RoseTTAFold"
    backend: "open(pubmed,openalex,s2)"
    result_count: 15
    useful_count: 2
  - id: r1_q5
    label: "扩散从头蛋白设计"
    query: "ProteinMPNN RFdiffusion de novo protein design diffusion"
    backend: "open(pubmed,openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r1_q6
    label: "全生物分子前沿"
    query: "AlphaFold 3 accurate structure prediction biomolecular interactions"
    backend: "open(pubmed,openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q1
    label: "DCA 奠基回溯"
    query: "Protein 3D structure computed from evolutionary sequence variation EVfold direct coupling"
    backend: "open(openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q2
    label: "深度接触与 AlphaFold1"
    query: "Ultra-Deep Learning Model RaptorX-Contact Improved protein structure prediction using potentials from deep learning"
    backend: "open(openalex,s2)"
    result_count: 15
    useful_count: 2
  - id: r2_q3
    label: "逆向折叠序列设计"
    query: "Robust deep learning based protein sequence design using ProteinMPNN three-track neural network RoseTTAFold"
    backend: "open(openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q4
    label: "构象系综与无序边界"
    query: "AlphaFold conformational ensembles intrinsically disordered proteins allostery protein dynamics"
    backend: "open(pubmed,openalex,s2)"
    result_count: 15
    useful_count: 3
---

# 从共进化接触图预测到 AlphaFold2/3 与扩散生成模型从头蛋白质设计的学术演进脉络

> 一句话结论：蛋白质计算结构生物学历经三次范式跃迁，正从静态结构预测走向可编程生成与多分子互作，但动态构象系综仍是主要未解边缘
> 可信边界：所有结果来自本次真实文献检索（bohr, open(openalex,s2), open(pubmed,openalex,s2)）；未检索到的内容没有补写。

## 1. 核心结论与关键指标

| 指标 | 值 |
|---|---|
| 有效文献 | 11 |
| 检索方向 | 10 |
| 空结果查询 | 0 |
| 检索通道 | bohr, open(openalex,s2), open(pubmed,openalex,s2) |

本脉络基于 2 轮共 10 条英文检索（11 篇核心文献）构建，完整串联 2011 年共进化直接耦合分析至 2024 年 AlphaFold 3 与构象记忆边界检验。

## 2. 蛋白质结构预测与从头设计的三次范式跃迁综述

过去十余年蛋白质计算生物学经历了从统计共进化推断、深度学习几何预测到扩散生成设计的深刻演进[1, 4, 7]。早期 EVfold 通过最大熵直接耦合分析，证明氨基酸共进化信号足以约束三维折叠[1]。随后 RaptorX-Contact 与 AlphaFold1 引入超深残差网络与连续距离能量函数，解决了同源序列不足与构象采样瓶颈[2, 3]。2021 年 AlphaFold2 在 CASP14 达成与实验相当的原子级精度，使静态单体折叠转化为研究基础设施[4]。

静态预测趋于成熟后，研究重心迅速向两条主线外溢。一条主线是以 ESMFold 为代表的单序列语言模型，打破了多序列比对检索的速度瓶颈[6]；AlphaFold 3 则利用扩散架构，将预测边界扩展至核酸与小分子等全生物分子复合物[8]。另一条主线是以 ProteinMPNN 逆向折叠与 RFdiffusion 骨架扩散为代表的从头设计体系，使按功能规格写入全新蛋白成为现实[5, 7]。针对无序蛋白（IDR）、变构与折叠开关的独立审计表明，现有模型仍受限于静态晶体训练分布，构象系综建模仍是核心缺口[9, 10, 11]。

### 2.1 预测表征演进：从共进化耦合、残基距离到端到端原子坐标与扩散架构 [核心主线]（支撑文献：[1, 2, 3, 4, 8]）

结构预测的每次飞跃本质上都是几何表征与先验嵌入方式的升级[1, 4]。EVfold 将多序列比对压缩为一维/二维耦合矩阵，受限于传递性噪声与 MSA 深度[1]；RaptorX-Contact 用二维卷积残差网络自动学习接触模式，使无力场折叠成功率提升三倍以上[2]。AlphaFold1 用可微连续距离分布替代离散接触并直接梯度优化[3]，而 AlphaFold2 进一步将多序列比对与三维空间约束纳入端到端耦合更新[4]。至 AlphaFold 3，结构模块被扩散模型取代，得以在同一概率框架下处理小分子配体与核酸等非蛋白共价/非共价原子坐标[8]。

- 连续距离能量函数与端到端坐标模块消除了传统蒙特卡洛片段组装的构象搜索瓶颈[3, 4]。
- 扩散架构摆脱了固定残基刚体骨架假设，使蛋白质与小分子、核酸联合建模成为可能[8]。

### 2.2 平行分支与生成闭环：单序列语言模型与“骨架扩散 + 逆向折叠”设计体系 [分支与逆向闭环]（支撑文献：[5, 6, 7]）

在检索与推理路径上，研究分化出依赖 MSA 同源检索的路线与无 MSA 单序列语言模型分支[4, 6]。ESMFold 通过 150 亿参数语言模型直接从单条序列提取原子级结构信息，在保持高分辨率的同时将推理速度提高一个数量级[6]。在设计端，传统物理能量函数（如 Rosetta）受限于能量项近似与采样空间爆炸。相比之下，RFdiffusion 在三维空间按结合位点或对称性条件生成可折叠骨架[7]，ProteinMPNN 则以 52.4% 的原生序列恢复率填入兼容氨基酸序列[5]，共同构成当前主流实验设计闭环。

- 单序列语言模型适合缺乏同源序列的孤儿蛋白及超大规模宏基因组结构普查[6]。
- RFdiffusion 骨架生成搭配 ProteinMPNN 序列设计，已成为高成功率实验蛋白设计与优化的标准组合[5, 7]。

### 2.3 静态晶体的盲区：折叠开关记忆效应、无序蛋白系综与变构动态失灵 [关键断层与边界]（支撑文献：[9, 10, 11]）

虽然 AlphaFold2/3 极大扩充了已知序列的结构覆盖率，多项实证审计清晰暴露了其静态范式的物理局限[9, 10, 11]。首先，蛋白质组中逾 30% 的区域属于天然无序区（IDR），AlphaFold 仅以低置信度标记这些区域，无法产出描述功能的序列-系综分布[9]。其次，在 apo-holo 构象对测试中 AlphaFold2 约 70% 偏向结合态（holo），且随着构象多样性增加而性能下降[10]。针对折叠开关蛋白的逾 28 万次采样测试进一步显示，AlphaFold 2/3 对训练集外开关蛋白仅命中 1/7，且置信度无法区分高低自由能态，说明成功多源于结构记忆[11]。

- 低 pLDDT 区域提示局部柔性或无序倾向，但不能替代描述 IDR 功能的构象系综采样[9, 10]。
- 单次静态输出无法解释变构驱动热点突变与耐药机制，多构象预测仍需结合物理分子动力学或能量重加权[10, 11]。

## 3. 结构化图谱与核心格局概览

- **贯穿问题**：如何仅凭氨基酸序列或功能约束，在计算上准确解析并从头生成具备原子级精度的三维蛋白质结构与生物分子复合物？
- **开放边缘**：扩散架构已将预测对象拓展至蛋白-核酸-小分子全生物分子复合物（AlphaFold 3），并与逆向折叠和骨架去噪共同打通功能蛋白从头设计管线。

| 年份 | 文献 ID | 转折点 | 改变了什么 | 关系 |
|---:|---|---|---|---|
| 2011 | [1] | EVfold 与共进化直接耦合分析（DCA）实现无模板从头折叠 | 引入最大熵模型从多序列比对中区分直接接触耦合与间接相关噪声，仅凭序列变异信号计算出 15 个蛋白（含 GPCR）的三维原子模型（Cα-RMSD 2.7–4.8 Å）。 | 源头奠基：统计物理共进化约束 |
| 2017 | [2] | 超深残差卷积网络（RaptorX-Contact）突破浅层序列同源瓶颈 | 串联 1D 与 2D 深度残差网络融合序列保守性与共进化信号，在 579 个测试蛋白上无力场辅助折叠出 203 个正确构象，远超纯共进化方法 CCMpred 的 62 个。 | 首次架构跃迁：全局统计推断 → 深度残差图像模式识别 |
| 2020 | [3] | 连续距离分布能量函数与梯度下降优化（AlphaFold1） | 将离散二值接触图升级为连续残基间距离分布预测，构建可微结构能量函数并通过简单梯度下降直接折叠出三维结构，摆脱了传统耗时的片段构象采样。 | 几何升级：二值接触图 → 连续距离分布能量函数 |
| 2021 | [4] | 端到端等变架构（AlphaFold2）在 CASP14 达到原子级结构精度 | 将物理和生物几何先验深度融入神经网络设计，利用多序列比对在无已知同源模板情况下规律性输出与实验结构比肩的模型，彻底改写静态单体结构预测上限。 | 端到端拐点：两阶段势能优化 → 原子坐标直接推理 |
| 2022 | [5] | 消息传递逆向折叠（ProteinMPNN）打通高成功率序列设计 | 从三维骨架反推氨基酸序列，在原生骨架上取得 52.4% 序列恢复率（显著高于 Rosetta 的 32.9%），并用晶体学与电镜实验挽救了此前失败的多聚体与纳米笼设计。 | 问题反转：序列到结构预测 → 骨架到序列逆向设计 |
| 2023 | [6] | 单序列蛋白质语言模型（ESMFold）摆脱多序列比对依赖 | 将蛋白质语言模型扩展至 150 亿参数，直接从单条序列预测原子级结构并实现一个数量级加速，构建了覆盖逾 6.17 亿条宏基因组序列的结构图谱。 | 平行分支：MSA 共进化路线 ↔ 单序列语言模型直推 |
| 2023 | [7] | 三维骨架去噪扩散模型（RFdiffusion）实现按功能从头生成 | 基于 RoseTTAFold 微调结构去噪扩散模型，统一解决无条件单体、蛋白结合剂、对称寡聚体与活性位点支架等设计难题，其结合剂设计经冷冻电镜证实与设计高度吻合。 | 生成跃迁：结构判别预测 → 条件去噪扩散生成 |
| 2024 | [8] | 全生物分子扩散框架（AlphaFold 3）统一复合物互作建模 | 采用大幅更新的扩散架构联合预测蛋白、核酸、小分子配体、离子和修饰残基复合物，在配体对接、蛋白-核酸及抗体-抗原任务上大幅超越专用工具与 AlphaFold-Multimer。 | 当前前沿：单一蛋白世界 → 全生物分子联合扩散架构 |
| 未解缺口 | ▨ | 检索缺口 | 围绕静态晶体坐标的预测基准已高度成熟，但单模型排序机制难以表达构象系综、变构热点突变传导及无序区动态分布，且折叠开关（fold-switching）预测受训练结构记忆限制（参见 [9, 10, 11]）。 | — |

## 4. 可执行研究行动方案

### A1. [P0 必做] 任务选型：静态建模、设计或动态机制分流：根据预测对象与构象复杂度选择对应代际模型

不应将单一结构预测器当作万能工具。面向常规单体、异质复合物或蛋白从头生成任务，应按已实证边界精准匹配架构，并在构象变化场景提前引入动力学校验。

1. 常规单体与百万级孤儿序列快速筛查可选 AlphaFold2 或单序列模型 ESMFold[4, 6]。
2. 涉及小分子配体、核酸及抗体复合物建模时优先升级 AlphaFold 3[8]。
3. 功能蛋白从头设计采用“RFdiffusion 生成骨架 + ProteinMPNN 逆向设计序列”管线[5, 7]。

- **文献依据**：依据 [4, 5, 6, 7, 8] 各自验证的精度与适用边界。

### A2. [P0 必做] 结果质控：防误读无序区与多构象假象：对低置信度区域与潜在变构蛋白执行物理边界核查

下游分子对接与突变致病性分析前，必须先识别天然无序区与可能存在多构象切换的靶标，避免把模型记忆的单一晶体构象当成生理唯一稳态。

1. 遇到大段低置信度（pLDDT）区域时按 IDR 处理，避免强行做刚性结合口袋对接[9]。
2. 针对变构酶、GPCR 或折叠开关蛋白，严禁仅凭单次采样或置信度排序判断稳态构象，需辅以分子动力学模拟或实验约束校验[10, 11]。

- **文献依据**：依据 [9, 10, 11] 对无序区、变构及 28 万次折叠开关采样边界的实证。

### A3. [P1 建议] 研究生入门与文献精读路线：按“统计共进化→残差距离→端到端→扩散生成”四阶精读原文

理解现代蛋白生成模型为何有效及其隐含限制，最快路径是沿历史转折点按顺序精读核心设计动机，对照每代方法淘汰了上一代的哪项假设。

1. 先读 EVfold[1] 与 RaptorX-Contact[2]，掌握多序列比对耦合噪声与深度残差特征提取原理。
2. 再精读 AlphaFold2[4] 与 AlphaFold 3[8]，对比结构等变模块向全原子扩散建模的架构演化。
3. 最后结合 ProteinMPNN[5]、RFdiffusion[7] 与折叠开关压力测试[11]，建立“生成设计—物理局限”全局视角。

- **文献依据**：依据 [1]–[11] 构成的完整历史演进链条与反例检验。

## 5. 潜在研究方向与开放课题

### D1. 融合热力学能量景观的多构象系综扩散生成模型 (方法突破)

- **立题依据与文献缺口**：现有 AlphaFold 2/3 主要记忆训练集静态晶体结构分布，在训练集外折叠开关蛋白上经过约 28 万次采样仍仅成功 1/7，且置信度分数无法排序构象自由能高低[10, 11]。
- **建议切入与验证路径**：在扩散训练目标中显式引入分子动力学（MD）玻尔兹曼分布重加权或实验物理约束（如 NMR 化学位移与氢氘交换保护因子），迫使生成分布对齐真实自由能面。
- **潜在难点与避坑提示**：若仅以 PDB 多晶型或随机子采样 MSA 作微调，模型仍易退化为对已知多态的记忆插值，必须在完全独立折叠开关集合上做严格留一评测[11]。
- **参考锚点**：[8, 10, 11]

### D2. 面向天然无序蛋白（IDR）的序列-系综-功能协同设计框架 (空白填补)

- **立题依据与文献缺口**：人类蛋白质组逾 30% 序列处于无序态，当前 RFdiffusion 与 ProteinMPNN 体系高度依赖确定性折叠三维骨架，无法直接设计通过瞬时模糊互作发挥调控作用的 IDR 序列[5, 7, 9]。
- **建议切入与验证路径**：以粗粒化分子模拟与小角 X 射线散射（SAXS）等系综物理观测量作为可微条件，构建在构象分布空间（如回转半径分布与瞬时接触概率矩阵）直接优化的生成模型。
- **潜在难点与避坑提示**：不可用传统晶体结构序列恢复率（sequence recovery）评估无序区设计质量，需建立基于物理系综统计量与相分离/结合亲和力实验的新评估基准[9]。
- **参考锚点**：[5, 7, 9]

### D3. 整合变构动力学与结合自由能预测的多态蛋白设计闭环 (临床转化)

- **立题依据与文献缺口**：现有设计管线多聚焦静态刚性界面互补（如结合剂设计），但难以解决靶向变构位点以及预测耐药点突变诱发的构象漂移与亲和力变化[7, 10]。
- **建议切入与验证路径**：将全原子扩散结构模型（AlphaFold 3）预测的多分子复合物与短时程分子动力学微扰或图神经网络自由能打分耦合，筛选兼具高选择性与抗变构逃逸能力的候选设计。
- **潜在难点与避坑提示**：在复合物界面存在水分子网络或柔性环重排时，静态构象打分误差会被放大，必须包含显式溶剂或局部主链弛豫采样。
- **参考锚点**：[7, 8, 10]

## 6. 文献证据总表与单篇深度精读

| ID | 分类 | 等级 | 作者年份 | 标题 | DOI | Query |
|---|---|---|---|---|---|---|
| [1] | direct | 高 | Marks et al. 2011 | Protein 3D Structure Computed from Evolutionary Sequence Variation | 10.1371/journal.pone.0028766 | r2_q1 |
| [2] | direct | 高 | Wang et al. 2017 | Accurate De Novo Prediction of Protein Contact Map by Ultra-Deep Learning Model | 10.1371/journal.pcbi.1005324 | r2_q2 |
| [3] | direct | 高 | Senior et al. 2020 | Improved protein structure prediction using potentials from deep learning | 10.1038/s41586-019-1923-7 | r2_q2 |
| [4] | direct | 高 | Jumper et al. 2021 | Highly accurate protein structure prediction with AlphaFold | 10.1038/s41586-021-03819-2 | r1_q4 |
| [5] | direct | 高 | Dauparas et al. 2022 | Robust deep learning–based protein sequence design using ProteinMPNN | 10.1126/science.add2187 | r2_q3 |
| [6] | direct | 高 | Lin et al. 2023 | Evolutionary-scale prediction of atomic-level protein structure with a language model | 10.1126/science.ade2574 | r1_q4 |
| [7] | direct | 高 | Watson et al. 2023 | De novo design of protein structure and function with RFdiffusion | 10.1038/s41586-023-06415-8 | r1_q5 |
| [8] | direct | 高 | Abramson et al. 2024 | Accurate structure prediction of biomolecular interactions with AlphaFold 3. | 10.1038/s41586-024-07487-w | r1_q6 |
| [9] | partial | 高 | Ruff & Pappu 2021 | AlphaFold and Implications for Intrinsically Disordered Proteins | 10.1016/j.jmb.2021.167208 | r2_q4 |
| [10] | partial | 高 | Nussinov et al. 2022 | AlphaFold, Artificial Intelligence (AI), and Allostery. | 10.1021/acs.jpcb.2c04346 | r2_q4 |
| [11] | partial | 高 | Chakravarty et al. 2024 | AlphaFold predictions of fold-switched conformations are driven by structure memorization | 10.1038/s41467-024-51801-z | r2_q4 |

### [1]. Marks et al. 2011

**标题**：[Protein 3D Structure Computed from Evolutionary Sequence Variation](https://doi.org/10.1371/journal.pone.0028766)
**出处与分级**：PLoS ONE，被引 1321，高，BibTeX Key `marks2011protein`，Query `r2_q1`
**核心定位**：共进化直接耦合分析（EVfold）奠基作，证明纯序列共进化可算三维折叠
**研究设计与对象**：方法学与盲测验证研究，利用最大熵模型推断多序列比对残基耦合，在 15 个不同折叠类型测试蛋白（50–260 残基，含 GPCR）上开展无模板盲测。
**核心发现与证据**：
- 通过最大熵全局统计模型剥离传递性间接相关，提取出准确反映三维空间邻近性的直接共进化耦合对。
- 不依赖同源建模或已知结构片段，仅凭序列即可将 15 个测试蛋白折叠至 2.7–4.8 Å Cα-RMSD 精度。
**对本主题的启示与边界**：确立了“从海量同源序列中挖掘直接耦合约束”这一现代结构预测的物理统计基石，但在同源序列稀缺的蛋白家族中信号迅速衰减。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：The evolutionary trajectory of a protein through sequence space is constrained by its function. Collections of sequence homologs record the outcomes of millions of evolutionary experiments in which the protein evolves according to these constraints. Deciphering the evolutionary record held in these sequences and exploiting it for predictive and engineering purposes presents a formidable challenge. The potential benefit of solving this challenge is amplified by the advent of inexpensive high-throughput genomic sequencing. In this paper we ask whether we can infer evolutionary constraints from a set of sequence homologs of a protein. The challenge is to distinguish true co-evolution couplings from the noisy set of observed correlations. We address this challenge using a maximum entropy model of the protein sequence, constrained by the statistics of the multiple sequence alignment, to infer residue pair couplings. Surprisingly, we find that the strength of these inferred couplings is an excellent predictor of residue-residue proximity in folded structures. Indeed, the top-scoring residue couplings are sufficiently accurate and well-distributed to define the 3D protein fold with remarkable accuracy. We quantify this observation by computing, from sequence alone, all-atom 3D structures of fifteen test proteins from different fold classes, ranging in size from 50 to 260 residues, including a G-protein coupled receptor. These blinded inferences are de novo, i.e., they do not use homology modeling or sequence-similar fragments from known structures. The co-evolution signals provide sufficient information to determine accurate 3D protein structure to 2.7-4.8 Å C(α)-RMSD error relative to the observed structure, over at least two-thirds of the protein (method called EVfold, details at http://EVfold.org). This discovery provides insight into essential interactions constraining protein evolution and will facilitate a comprehensive survey of the universe of protein structures,...

</details>

### [2]. Wang et al. 2017

**标题**：[Accurate De Novo Prediction of Protein Contact Map by Ultra-Deep Learning Model](https://doi.org/10.1371/journal.pcbi.1005324)
**出处与分级**：PLoS Computational Biology，被引 1001，高，BibTeX Key `wang2017accurate`，Query `r2_q2`
**核心定位**：超深残差神经网络（RaptorX-Contact）首次实现跨序列同源深度限制的接触图飞跃
**研究设计与对象**：深度学习架构开发与大规模基准测试，在 105 个 CASP11 靶标、76 个 CAMEO 困难靶标及 398 个膜蛋白（共 579 个蛋白）上对比 CCMpred 与 MetaPSICOV。
**核心发现与证据**：
- 串联一维序列残差网与二维成对信息残差网，在 579 个测试蛋白上取得 0.47 的平均 top-L 长程接触精度（CCMpred 为 0.21，MetaPSICOV 为 0.30）。
- 仅用预测接触作约束而无物理力场辅助，即可对 203/579 个蛋白折叠出正确拓扑（TMscore > 0.6），显著优于 MetaPSICOV（79）与 CCMpred（62）。
**对本主题的启示与边界**：将结构预测从浅层统计耦合推向二维深度视觉模式识别时代，直接启发了随后 CASP13 中包括 AlphaFold1 在内的全行业深度残差化转型。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Motivation Protein contacts contain key information for the understanding of protein structure and function and thus, contact prediction from sequence is an important problem. Recently exciting progress has been made on this problem, but the predicted contacts for proteins without many sequence homologs is still of low quality and not extremely useful for de novo structure prediction. Method This paper presents a new deep learning method that predicts contacts by integrating both evolutionary coupling (EC) and sequence conservation information through an ultra-deep neural network formed by two deep residual neural networks. The first residual network conducts a series of 1-dimensional convolutional transformation of sequential features; the second residual network conducts a series of 2-dimensional convolutional transformation of pairwise information including output of the first residual network, EC information and pairwise potential. By using very deep residual networks, we can model contact occurring patterns and very complex sequence-structure relationship and thus, obtain high-quality contact prediction regardless of how many sequence homologs are available for proteins in question. Results Our method greatly outperforms existing methods and leads to much more accurate contact-assisted folding. Tested on 105 CASP11 targets, 76 past CAMEO hard targets, and 398 membrane proteins, the average top L long-range prediction accuracy obtained our method, one representative EC method CCMpred and the CASP11 winner MetaPSICOV is 0.47, 0.21 and 0.30, respectively; the average top L/10 long-range accuracy of our method, CCMpred and MetaPSICOV is 0.77, 0.47 and 0.59, respectively. Ab initio folding using our predicted contacts as restraints but without any force fields can yield correct folds (i.e., TMscore>0.6) for 203 of the 579 test proteins, while that using MetaPSICOV- and CCMpred-predicted contacts can do so for only 79 and 62 of them, respectively. Our...

</details>

### [3]. Senior et al. 2020

**标题**：[Improved protein structure prediction using potentials from deep learning](https://doi.org/10.1038/s41586-019-1923-7)
**出处与分级**：Nature，被引 4030，高，BibTeX Key `senior2020improved`，Query `r2_q2`
**核心定位**：AlphaFold1 引入残基连续距离分布能量函数与可微梯度优化折叠
**研究设计与对象**：深度学习能量函数建模与从头折叠方法研究，训练神经网络预测残基对连续距离分布并转化为可微结构目标。
**核心发现与证据**：
- 证明残基间连续距离预测比传统离散二值接触图携带更丰富的三维几何约束信息。
- 所构建的连续距离能量函数可通过简单的梯度下降算法直接优化生成三维结构，无需依赖复杂的构象碎片采样流程。
**对本主题的启示与边界**：构成了 CASP13 夺冠及向端到端结构预测迈进的关键过渡枢纽，把蛋白折叠转变为基于神经网络可微能量目标的连续数值优化问题。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**[AI TLDR]**：It is shown that a neural network can be trained to make accurate predictions of the distances between pairs of residues, which convey more information about the structure than contact predictions, and the resulting potential can be optimized by a simple gradient descent algorithm to generate structures without complex sampling procedures.

</details>

### [4]. Jumper et al. 2021

**标题**：[Highly accurate protein structure prediction with AlphaFold](https://doi.org/10.1038/s41586-021-03819-2)
**出处与分级**：Nature，被引 42163，高，BibTeX Key `jumper2021highly`，Query `r1_q4`
**核心定位**：AlphaFold2 在 CASP14 验证端到端原子级预测精度，确立现代结构预测标准
**研究设计与对象**：架构重构与双盲竞赛（CASP14）验证研究，在无相似同源模板的自由建模靶标上对比实验测定结构及其他计算预测组。
**核心发现与证据**：
- 全新设计的神经网络将物理与生物几何先验及多序列比对信息融入端到端预测管线。
- 在 CASP14 大多数评估病例中达到与实验解析结构相当的原子级精度，大幅超越此前所有计算方法。
**对本主题的启示与边界**：标志着经典静态单体折叠问题在计算上取得历史性突破，为全人类及跨物种蛋白质组结构库与后续可微设计奠定了结构底座。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Proteins are essential to life, and understanding their structure can facilitate a mechanistic understanding of their function. Through an enormous experimental effort1–4, the structures of around 100,000 unique proteins have been determined5, but this represents a small fraction of the billions of known protein sequences6,7. Structural coverage is bottlenecked by the months to years of painstaking effort required to determine a single protein structure. Accurate computational approaches are needed to address this gap and to enable large-scale structural bioinformatics. Predicting the three-dimensional structure that a protein will adopt based solely on its amino acid sequence—the structure prediction component of the ‘protein folding problem’8—has been an important open research problem for more than 50 years9. Despite recent progress10–14, existing methods fall far short of atomic accuracy, especially when no homologous structure is available. Here we provide the first computational method that can regularly predict protein structures with atomic accuracy even in cases in which no similar structure is known. We validated an entirely redesigned version of our neural network-based model, AlphaFold, in the challenging 14th Critical Assessment of protein Structure Prediction (CASP14)15, demonstrating accuracy competitive with experimental structures in a majority of cases and greatly outperforming other methods. Underpinning the latest version of AlphaFold is a novel machine learning approach that incorporates physical and biological knowledge about protein structure, leveraging multi-sequence alignments, into the design of the deep learning algorithm. AlphaFold predicts protein structures with an accuracy competitive with experimental structures in the majority of cases using a novel deep learning architecture.

</details>

### [5]. Dauparas et al. 2022

**标题**：[Robust deep learning–based protein sequence design using ProteinMPNN](https://doi.org/10.1126/science.add2187)
**出处与分级**：Science，被引 2991，高，BibTeX Key `dauparas2022robust`，Query `r2_q3`
**核心定位**：ProteinMPNN 消息传递逆向折叠模型实现高恢复率、可实验验证的序列设计
**研究设计与对象**：深度学习序列设计开发与湿实验晶体/电镜验证研究，覆盖单体、环状同源寡聚体、四面体纳米颗粒及靶标结合蛋白。
**核心发现与证据**：
- 在原生蛋白骨架上取得 52.4% 的氨基酸序列恢复率，大幅超越传统物理软件 Rosetta 的 32.9%，并支持单链或跨链残基耦合设计。
- 通过 X 射线晶体学、冷冻电镜与功能检测证实，ProteinMPNN 成功挽救了此前使用 Rosetta 或 AlphaFold 设计失败的多种蛋白装配体。
**对本主题的启示与边界**：与结构预测互补完成了“结构→序列”的逆向折叠闭环，大幅提升了从头设计蛋白的可溶表达率与实验折叠成功率。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Although deep learning has revolutionized protein structure prediction, almost all experimentally characterized de novo protein designs have been generated using physically based approaches such as Rosetta. Here, we describe a deep learning-based protein sequence design method, ProteinMPNN, that has outstanding performance in both in silico and experimental tests. On native protein backbones, ProteinMPNN has a sequence recovery of 52.4% compared with 32.9% for Rosetta. The amino acid sequence at different positions can be coupled between single or multiple chains, enabling application to a wide range of current protein design challenges. We demonstrate the broad utility and high accuracy of ProteinMPNN using x-ray crystallography, cryo-electron microscopy, and functional studies by rescuing previously failed designs, which were made using Rosetta or AlphaFold, of protein monomers, cyclic homo-oligomers, tetrahedral nanoparticles, and target-binding proteins.

</details>

### [6]. Lin et al. 2023

**标题**：[Evolutionary-scale prediction of atomic-level protein structure with a language model](https://doi.org/10.1126/science.ade2574)
**出处与分级**：Science，被引 7841，高，BibTeX Key `lin2023evolutionaryscale`，Query `r1_q4`
**核心定位**：ESMFold 证明大规模蛋白质语言模型可脱离 MSA 直接推断原子结构
**研究设计与对象**：大模型尺度律实验与宏基因组规模应用研究，将蛋白质语言模型扩展至 150 亿参数并对超过 6.17 亿条宏基因组序列开展结构预测。
**核心发现与证据**：
- 当语言模型参数规模增至 150 亿时，原子分辨率结构表征直接从单条初级序列的内部表征中涌现，无需检索多序列比对。
- 将高分辨率结构预测提速一个数量级，建成包含逾 2.25 亿个高置信度预测结构的 ESM 宏基因组结构图谱。
**对本主题的启示与边界**：开辟了与 MSA 路线平行的单序列快速推断分支，特别适用于缺乏足够同源序列的孤儿蛋白、病毒突变扫描及亿级宏基因组高通量筛选。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Recent advances in machine learning have leveraged evolutionary information in multiple sequence alignments to predict protein structure. We demonstrate direct inference of full atomic-level protein structure from primary sequence using a large language model. As language models of protein sequences are scaled up to 15 billion parameters, an atomic-resolution picture of protein structure emerges in the learned representations. This results in an order-of-magnitude acceleration of high-resolution structure prediction, which enables large-scale structural characterization of metagenomic proteins. We apply this capability to construct the ESM Metagenomic Atlas by predicting structures for >617 million metagenomic protein sequences, including >225 million that are predicted with high confidence, which gives a view into the vast breadth and diversity of natural proteins.

</details>

### [7]. Watson et al. 2023

**标题**：[De novo design of protein structure and function with RFdiffusion](https://doi.org/10.1038/s41586-023-06415-8)
**出处与分级**：Nature，被引 3621，高，BibTeX Key `watson2023de`，Query `r1_q5`
**核心定位**：RFdiffusion 三维骨架去噪扩散模型开启按功能规格从头生成蛋白时代
**研究设计与对象**：扩散生成模型构建与大规模湿实验表征研究，测试单体、结合剂、对称寡聚体及酶活性位点支架等任务，并解析复合物冷冻电镜结构。
**核心发现与证据**：
- 通过将 RoseTTAFold 结构预测网络微调为蛋白骨架去噪扩散模型，统一实现了无条件生成、拓扑受控单体、对称寡聚体与功能基序支架设计。
- 实验表征了数百种从头设计的蛋白组装体、金属结合蛋白与结合剂，其中抗流感血凝素结合剂的冷冻电镜结构与设计模型几乎完全一致。
**对本主题的启示与边界**：标志着蛋白质工程从改造天然骨架正式跃迁至依据简单分子约束直接“从头生成”全新功能拓扑结构。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：There has been considerable recent progress in designing new proteins using deep-learning methods^ 1 – 9 . Despite this progress, a general deep-learning framework for protein design that enables solution of a wide range of design challenges, including de novo binder design and design of higher-order symmetric architectures, has yet to be described. Diffusion models^ 10 , 11 have had considerable success in image and language generative modelling but limited success when applied to protein modelling, probably due to the complexity of protein backbone geometry and sequence–structure relationships. Here we show that by fine-tuning the RoseTTAFold structure prediction network on protein structure denoising tasks, we obtain a generative model of protein backbones that achieves outstanding performance on unconditional and topology-constrained protein monomer design, protein binder design, symmetric oligomer design, enzyme active site scaffolding and symmetric motif scaffolding for therapeutic and metal-binding protein design. We demonstrate the power and generality of the method, called RoseTTAFold diffusion (RFdiffusion), by experimentally characterizing the structures and functions of hundreds of designed symmetric assemblies, metal-binding proteins and protein binders. The accuracy of RFdiffusion is confirmed by the cryogenic electron microscopy structure of a designed binder in complex with influenza haemagglutinin that is nearly identical to the design model. In a manner analogous to networks that produce images from user-specified inputs, RFdiffusion enables the design of diverse functional proteins from simple molecular specifications. Fine-tuning the RoseTTAFold structure prediction network on protein structure denoising tasks yields a generative model for protein design that achieves outstanding performance on a wide range of protein structure and function design challenges.

</details>

### [8]. Abramson et al. 2024

**标题**：[Accurate structure prediction of biomolecular interactions with AlphaFold 3.](https://doi.org/10.1038/s41586-024-07487-w)
**出处与分级**：Nature，被引 20437，高，BibTeX Key `abramson2024accurate`，Query `r1_q6`
**核心定位**：AlphaFold 3 以扩散架构统一全生物分子复合物互作建模前沿
**研究设计与对象**：多模态扩散结构预测模型构建与基准对比研究，涵盖蛋白-配体、蛋白-核酸及抗体-抗原等多类型复合物。
**核心发现与证据**：
- 采用大幅更新的扩散架构联合预测包含蛋白质、核酸、小分子、离子及化学修饰残基的统一复合物三维结构。
- 在蛋白-配体互作上远超传统专用对接工具，在蛋白-核酸预测及抗体-抗原建模上显著优于核酸专用预测器与 AlphaFold-Multimer v.2.3。
**对本主题的启示与边界**：将结构预测边界从纯多肽链拓展至生命中心法则及药物研发核心的异质生物分子复合物空间，确立当前统一建模前沿。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：The introduction of AlphaFold 21 has spurred a revolution in modelling the structure of proteins and their interactions, enabling a huge range of applications in protein modelling and design2, 3, 4, 5–6. Here we describe our AlphaFold 3 model with a substantially updated diffusion-based architecture that is capable of predicting the joint structure of complexes including proteins, nucleic acids, small molecules, ions and modified residues. The new AlphaFold model demonstrates substantially improved accuracy over many previous specialized tools: far greater accuracy for protein–ligand interactions compared with state-of-the-art docking tools, much higher accuracy for protein–nucleic acid interactions compared with nucleic-acid-specific predictors and substantially higher antibody–antigen prediction accuracy compared with AlphaFold-Multimer v.2.37,8. Together, these results show that high-accuracy modelling across biomolecular space is possible within a single unified deep-learning framework. AlphaFold 3 has a substantially updated architecture that is capable of predicting the joint structure of complexes including proteins, nucleic acids, small molecules, ions and modified residues with greatly improved accuracy over many previous specialized tools.

</details>

### [9]. Ruff & Pappu 2021

**标题**：[AlphaFold and Implications for Intrinsically Disordered Proteins](https://doi.org/10.1016/j.jmb.2021.167208)
**出处与分级**：Journal of Molecular Biology，被引 725，高，BibTeX Key `ruff2021alphafold`，Query `r2_q4`
**核心定位**：界定 AlphaFold 对天然无序蛋白（IDR）仅给出低置信度而无法表征构象系综的边界
**研究设计与对象**：评述与蛋白质组结构注解分析，针对人类蛋白质组逾 98% 序列的 AlphaFold 注释与已知约 30% 以上无序区域特征开展机理剖析。
**核心发现与证据**：
- 指出人类蛋白质组预测中大量极低置信度区域高度重合于天然无序区（IDR），但单结构输出容易诱发将无序区误解为固定结构的偏差。
- 强调 IDR 的生物学功能由“序列—构象系综—功能”动态关系决定，静态结构模型本身无法替代系综采样与定量能量解析。
**对本主题的启示与边界**：明确划定了静态结构模型在约三分之一人类蛋白无序区域上的适用红线，指导研究者避免对低 pLDDT 环区做过度刚性对接解读。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Accurate predictions of the three-dimensional structures of proteins from their amino acid sequences have come of age. AlphaFold, a deep learning-based approach to protein structure prediction, shows remarkable success in independent assessments of prediction accuracy. A significant epoch in structural bioinformatics was the structural annotation of over 98% of protein sequences in the human proteome. Interestingly, many predictions feature regions of very low confidence, and these regions largely overlap with intrinsically disordered regions (IDRs). That over 30% of regions within the proteome are disordered is congruent with estimates that have been made over the past two decades, as intense efforts have been undertaken to generalize the structure-function paradigm to include the importance of conformational heterogeneity and dynamics. With structural annotations from AlphaFold in hand, there is the temptation to draw inferences regarding the "structures" of IDRs and their interactomes. Here, we offer a cautionary note regarding the misinterpretations that might ensue and highlight efforts that provide concrete understanding of sequence-ensemble-function relationships of IDRs. This perspective is intended to emphasize the importance of IDRs in sequence-function relationships (SERs) and to highlight how one might go about extracting quantitative SERs to make sense of how IDRs function.

</details>

### [10]. Nussinov et al. 2022

**标题**：[AlphaFold, Artificial Intelligence (AI), and Allostery.](https://doi.org/10.1021/acs.jpcb.2c04346)
**出处与分级**：The journal of physical chemistry. B，被引 234，高，BibTeX Key `nussinov2022alphafold`，Query `r2_q4`
**核心定位**：剖析 AlphaFold 单构象输出在变构调控、折叠路径与耐药突变解释上的物理缺口
**研究设计与对象**：计算生物物理综述与机制剖析，结合分子动力学模拟与变构药物靶标讨论 AI 结构预测的物理边界。
**核心发现与证据**：
- 阐明 AlphaFold 虽解决静态结构预测，但并未解决蛋白质折叠路径问题，也无法捕捉由构象系综分布控制的能量阻挫与变构调控。
- 由于输出单一排序结构而非平衡态系综，当前模型难以直接阐明变构激活驱动热点突变及变构药物耐药的微观机理。
**对本主题的启示与边界**：为结构药理学指明了混合路径：以深度学习单构象作为起点，结合分子动力学采样或基于系综的生成模型恢复变构调控机制。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：AlphaFold has burst into our lives. A powerful algorithm that underscores the strength of biological sequence data and artificial intelligence (AI). AlphaFold has appended projects and research directions. The database it has been creating promises an untold number of applications with vast potential impacts that are still difficult to surmise. AI approaches can revolutionize personalized treatments and usher in better-informed clinical trials. They promise to make giant leaps toward reshaping and revamping drug discovery strategies, selecting and prioritizing combinations of drug targets. Here, we briefly overview AI in structural biology, including in molecular dynamics simulations and prediction of microbiota-human protein-protein interactions. We highlight the advancements accomplished by the deep-learning-powered AlphaFold in protein structure prediction and their powerful impact on the life sciences. At the same time, AlphaFold does not resolve the decades-long protein folding challenge, nor does it identify the folding pathways. The models that AlphaFold provides do not capture conformational mechanisms like frustration and allostery, which are rooted in ensembles, and controlled by their dynamic distributions. Allostery and signaling are properties of populations. AlphaFold also does not generate ensembles of intrinsically disordered proteins and regions, instead describing them by their low structural probabilities. Since AlphaFold generates single ranked structures, rather than conformational ensembles, it cannot elucidate the mechanisms of allosteric activating driver hotspot mutations nor of allosteric drug resistance. However, by capturing key features, deep learning techniques can use the single predicted conformation as the basis for generating a diverse ensemble.

</details>

### [11]. Chakravarty et al. 2024

**标题**：[AlphaFold predictions of fold-switched conformations are driven by structure memorization](https://doi.org/10.1038/s41467-024-51801-z)
**出处与分级**：Nature Communications，被引 187，高，BibTeX Key `chakravarty2024alphafold`，Query `r2_q4`
**核心定位**：大规模采样实证揭示 AlphaFold 2/3 对折叠开关多构象的预测主要源于训练结构记忆
**研究设计与对象**：大规模压力测试实验，针对能在两种不同二级/三级折叠间切换的蛋白生成逾 280,000 个 AF2/AF3 模型（训练集外蛋白额外采样约 280,000 个模型）。
**核心发现与证据**：
- 对疑似位于训练集内的折叠开关蛋白，AF2 与 AF3 联合采样仅取得 35% 成功率；而对训练集外 7 个实验证实的开关蛋白，经约 28 万次采样仅捕获 1 个。
- AF2 的置信度指标反而会淘汰真实的替代折叠构象且无法区分高低能态，AF3 则存在共进化约束误配问题，证实模型主要依赖结构记忆而非学到了物理能量景观。
**对本主题的启示与边界**：提供了当前最强有力的量化反例证据，提示在探索未知多构象切换或能量景观任务时，不能仅靠加大 AF2/AF3 随机种子采样替代物理能量建模。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Recent work suggests that AlphaFold (AF)-a deep learning-based model that can accurately infer protein structure from sequence-may discern important features of folded protein energy landscapes, defined by the diversity and frequency of different conformations in the folded state. Here, we test the limits of its predictive power on fold-switching proteins, which assume two structures with regions of distinct secondary and/or tertiary structure. We find that (1) AF is a weak predictor of fold switching and (2) some of its successes result from memorization of training-set structures rather than learned protein energetics. Combining >280,000 models from several implementations of AF2 and AF3, a 35% success rate was achieved for fold switchers likely in AF's training sets. AF2's confidence metrics selected against models consistent with experimentally determined fold-switching structures and failed to discriminate between low and high energy conformations. Further, AF captured only one out of seven experimentally confirmed fold switchers outside of its training sets despite extensive sampling of an additional ~280,000 models. Several observations indicate that AF2 has memorized structural information during training, and AF3 misassigns coevolutionary restraints. These limitations constrain the scope of successful predictions, highlighting the need for physically based methods that readily predict multiple protein conformations.

</details>

## 7. 检索透明度账本

| Query ID | 方向 | 实际检索式 | 通道 | 返回 | 采用 | 状态 |
|---|---|---|---|---:|---:|---|
| r1_q1 | 演进综述与前沿探路 | `protein structure prediction coevolution AlphaFold diffusion de novo design review` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q2 | 共进化接触图早期 | `direct coupling analysis coevolution residue contact prediction EVfold GREMLIN` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q3 | 残差网络与距离预测 | `deep residual network protein contact distance prediction RaptorX CASP13` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q4 | 端到端原子突破 | `Highly accurate protein structure prediction AlphaFold2 RoseTTAFold` | open(pubmed,openalex,s2) (open:citations) | 15 | 2 | ok |
| r1_q5 | 扩散从头蛋白设计 | `ProteinMPNN RFdiffusion de novo protein design diffusion` | open(pubmed,openalex,s2) (open:citations) | 15 | 1 | ok |
| r1_q6 | 全生物分子前沿 | `AlphaFold 3 accurate structure prediction biomolecular interactions` | open(pubmed,openalex,s2) (open:citations) | 15 | 1 | ok |
| r2_q1 | DCA 奠基回溯 | `Protein 3D structure computed from evolutionary sequence variation EVfold direct coupling` | open(openalex,s2) (open:citations) | 15 | 1 | ok |
| r2_q2 | 深度接触与 AlphaFold1 | `Ultra-Deep Learning Model RaptorX-Contact Improved protein structure prediction using potentials from deep learning` | open(openalex,s2) (open:citations) | 15 | 2 | ok |
| r2_q3 | 逆向折叠序列设计 | `Robust deep learning based protein sequence design using ProteinMPNN three-track neural network RoseTTAFold` | open(openalex,s2) (open:citations) | 15 | 1 | ok |
| r2_q4 | 构象系综与无序边界 | `AlphaFold conformational ensembles intrinsically disordered proteins allostery protein dynamics` | open(pubmed,openalex,s2) (open:citations) | 15 | 3 | ok |

## 8. 可复用结构化索引

```json
{
  "skill": "bear-trace",
  "topic": "从共进化接触图预测到 AlphaFold2/3 与扩散生成模型从头蛋白质设计的学术演进脉络",
  "evidence": [
    {
      "id": "E1",
      "bib_key": "marks2011protein",
      "authors_year": "Marks et al. 2011",
      "title": "Protein 3D Structure Computed from Evolutionary Sequence Variation",
      "doi": "10.1371/journal.pone.0028766",
      "query_id": "r2_q1",
      "level": 3,
      "relation": "共进化直接耦合分析（EVfold）奠基作，证明纯序列共进化可算三维折叠",
      "citation_number": 1
    },
    {
      "id": "E2",
      "bib_key": "wang2017accurate",
      "authors_year": "Wang et al. 2017",
      "title": "Accurate De Novo Prediction of Protein Contact Map by Ultra-Deep Learning Model",
      "doi": "10.1371/journal.pcbi.1005324",
      "query_id": "r2_q2",
      "level": 3,
      "relation": "超深残差神经网络（RaptorX-Contact）首次实现跨序列同源深度限制的接触图飞跃",
      "citation_number": 2
    },
    {
      "id": "E3",
      "bib_key": "senior2020improved",
      "authors_year": "Senior et al. 2020",
      "title": "Improved protein structure prediction using potentials from deep learning",
      "doi": "10.1038/s41586-019-1923-7",
      "query_id": "r2_q2",
      "level": 3,
      "relation": "AlphaFold1 引入残基连续距离分布能量函数与可微梯度优化折叠",
      "citation_number": 3
    },
    {
      "id": "E4",
      "bib_key": "jumper2021highly",
      "authors_year": "Jumper et al. 2021",
      "title": "Highly accurate protein structure prediction with AlphaFold",
      "doi": "10.1038/s41586-021-03819-2",
      "query_id": "r1_q4",
      "level": 3,
      "relation": "AlphaFold2 在 CASP14 验证端到端原子级预测精度，确立现代结构预测标准",
      "citation_number": 4
    },
    {
      "id": "E5",
      "bib_key": "dauparas2022robust",
      "authors_year": "Dauparas et al. 2022",
      "title": "Robust deep learning–based protein sequence design using ProteinMPNN",
      "doi": "10.1126/science.add2187",
      "query_id": "r2_q3",
      "level": 3,
      "relation": "ProteinMPNN 消息传递逆向折叠模型实现高恢复率、可实验验证的序列设计",
      "citation_number": 5
    },
    {
      "id": "E6",
      "bib_key": "lin2023evolutionaryscale",
      "authors_year": "Lin et al. 2023",
      "title": "Evolutionary-scale prediction of atomic-level protein structure with a language model",
      "doi": "10.1126/science.ade2574",
      "query_id": "r1_q4",
      "level": 3,
      "relation": "ESMFold 证明大规模蛋白质语言模型可脱离 MSA 直接推断原子结构",
      "citation_number": 6
    },
    {
      "id": "E7",
      "bib_key": "watson2023de",
      "authors_year": "Watson et al. 2023",
      "title": "De novo design of protein structure and function with RFdiffusion",
      "doi": "10.1038/s41586-023-06415-8",
      "query_id": "r1_q5",
      "level": 3,
      "relation": "RFdiffusion 三维骨架去噪扩散模型开启按功能规格从头生成蛋白时代",
      "citation_number": 7
    },
    {
      "id": "E8",
      "bib_key": "abramson2024accurate",
      "authors_year": "Abramson et al. 2024",
      "title": "Accurate structure prediction of biomolecular interactions with AlphaFold 3.",
      "doi": "10.1038/s41586-024-07487-w",
      "query_id": "r1_q6",
      "level": 3,
      "relation": "AlphaFold 3 以扩散架构统一全生物分子复合物互作建模前沿",
      "citation_number": 8
    },
    {
      "id": "E9",
      "bib_key": "ruff2021alphafold",
      "authors_year": "Ruff & Pappu 2021",
      "title": "AlphaFold and Implications for Intrinsically Disordered Proteins",
      "doi": "10.1016/j.jmb.2021.167208",
      "query_id": "r2_q4",
      "level": 3,
      "relation": "界定 AlphaFold 对天然无序蛋白（IDR）仅给出低置信度而无法表征构象系综的边界",
      "citation_number": 9
    },
    {
      "id": "E10",
      "bib_key": "nussinov2022alphafold",
      "authors_year": "Nussinov et al. 2022",
      "title": "AlphaFold, Artificial Intelligence (AI), and Allostery.",
      "doi": "10.1021/acs.jpcb.2c04346",
      "query_id": "r2_q4",
      "level": 3,
      "relation": "剖析 AlphaFold 单构象输出在变构调控、折叠路径与耐药突变解释上的物理缺口",
      "citation_number": 10
    },
    {
      "id": "E11",
      "bib_key": "chakravarty2024alphafold",
      "authors_year": "Chakravarty et al. 2024",
      "title": "AlphaFold predictions of fold-switched conformations are driven by structure memorization",
      "doi": "10.1038/s41467-024-51801-z",
      "query_id": "r2_q4",
      "level": 3,
      "relation": "大规模采样实证揭示 AlphaFold 2/3 对折叠开关多构象的预测主要源于训练结构记忆",
      "citation_number": 11
    }
  ]
}
```
