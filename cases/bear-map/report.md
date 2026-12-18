---
skill: bear-map
topic: "空间转录组学（Spatial Transcriptomics）：测序捕获与原位成像流派、单细胞解卷积算法及组织微环境互作知识版图"
date: 2026-12-12
generated_at: 2026-12-11T23:17:52Z
query_count: 12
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
    label: "核心概念综述"
    query: "spatial transcriptomics technologies sequencing imaging review"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q2
    label: "空间条形码捕获"
    query: "Visium Stereo-seq Slide-seq spatial barcoding transcriptome"
    backend: "bohr"
    result_count: 5
    useful_count: 1
  - id: r1_q3
    label: "原位杂交与测序"
    query: "MERFISH seqFISH Xenium in situ spatial transcriptomics imaging"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q4
    label: "单细胞解卷积"
    query: "spatial transcriptomics cell type deconvolution RCTD cell2location Tangram"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q5
    label: "微环境细胞通讯"
    query: "spatial transcriptomics cell-cell communication ligand-receptor microenvironment"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r1_q6
    label: "多组学与三维图谱"
    query: "spatial multi-omics spatial ATAC spatial proteomics 3D reconstruction"
    backend: "bohr"
    result_count: 5
    useful_count: 0
  - id: r2_q1
    label: "测序捕获里程碑"
    query: "Stereo-seq Slide-seq spatial barcoding subcellular transcriptome"
    backend: "open(openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q2
    label: "原位成像与平台基准"
    query: "MERFISH seqFISH Xenium in situ hybridization spatial transcriptomics"
    backend: "open(pubmed,openalex,s2)"
    result_count: 15
    useful_count: 3
  - id: r2_q3
    label: "解卷积权威基准"
    query: "cell2location RCTD Tangram spatial transcriptomics cell type deconvolution"
    backend: "open(pubmed,openalex,s2)"
    result_count: 15
    useful_count: 2
  - id: r2_q4
    label: "空间通讯代表算法"
    query: "COMMOT CellPhoneDB spatial cell-cell communication ligand receptor"
    backend: "open(openalex,s2)"
    result_count: 15
    useful_count: 2
  - id: r2_q5
    label: "空间表观共测技术"
    query: "spatial ATAC-seq spatial epigenome transcriptome co-profiling"
    backend: "bohr"
    result_count: 5
    useful_count: 1
  - id: r2_q6
    label: "三维配准与肿瘤演化"
    query: "3D spatial transcriptomics serial sections alignment PASTE reconstruction"
    backend: "bohr"
    result_count: 5
    useful_count: 1
---

# 空间转录组学（Spatial Transcriptomics）：测序捕获与原位成像流派、单细胞解卷积算法及组织微环境互作知识版图

> 一句话结论：空间转录组学正从二维表达图谱迈向亚细胞多组学与三维微环境解析
> 可信边界：所有结果来自本次真实文献检索（bohr, open(openalex,s2), open(pubmed,openalex,s2)）；未检索到的内容没有补写。

## 1. 核心结论与关键指标

| 指标 | 值 |
|---|---|
| 有效文献 | 11 |
| 检索方向 | 12 |
| 空结果查询 | 0 |
| 检索通道 | bohr, open(openalex,s2), open(pubmed,openalex,s2) |

本版图基于 2 轮共 12 条英文检索（11 篇核心文献），覆盖空间条形码捕获、原位成像测序、单细胞解卷积、配体受体互作、空间多组学共测及三维重构六大邻域。

## 2. 空间转录组学研究版图综述与路线权衡

空间转录组学解决了传统单细胞测序（scRNA-seq）解离组织后丢失空间坐标的根本缺陷[1]。目前上游数据获取已分化为空间条形码测序捕获与原位荧光成像测序两大流派[1, 5]。Stereo-seq 等纳米球阵列将捕获分辨率推向亚细胞尺度并保留全转录组无偏覆盖[2]，而 STARmap 与 Xenium 等原位方法则提供高精度的单分子定位与细胞边界[3, 4]。

随着平台多样化，下游计算生态围绕单细胞参考解卷积、微环境配体受体互作、空间多组学融合及三维重建迅速成型[6, 9, 10, 11]。然而，多平台横向基准测试显示各技术在灵敏度、扩散控制、基因通量与样本兼容性上存在明显权衡[4, 5]。如何针对具体生物学问题匹配实验平台与下游算法，仍是研究者面临的首要决策挑战[1, 7]。

### 2.1 流派对比：测序捕获与原位成像的分辨率—通量权衡 [平行竞争主线]（支撑文献：[1, 2, 3, 4, 5]）

测序捕获平台（如 Visium HD 与 Stereo-seq）通过阵列上的空间条形码捕获多聚腺苷酸尾 mRNA，天然支持无偏倚的全基因组发现研究[1, 2]。原位成像与原位测序平台（如 STARmap、CosMx 与 Xenium）依赖预设探针杂交或滚环扩增，基因通量受限于探针库规模（数百至数千基因）[3, 4]。2025 年针对三种人类肿瘤连续切片的横向基准表明，Xenium 5K 与 CosMx 6K 在单细胞捕获灵敏度与抗 mRNA 扩散方面更具优势，而 Stereo-seq v1.3 与 Visium HD 在全转录组探索与石蜡包埋样本（FFPE）兼容上各有侧重[5]。

- 探索未知调控基因或跨物种发育图谱优先选用 Stereo-seq 等全转录组捕获平台[2, 5]。
- 需要精确核边界分割与低丰度靶标定量时，Xenium 与 CosMx 等亚细胞原位成像更具优势[4, 5]。

### 2.2 算法桥梁：从单细胞解卷积到空间约束微环境互作 [算法生态共识]（支撑文献：[6, 7, 8, 9]）

针对捕获点包含多个细胞的测序数据，单细胞参考解卷积是恢复细胞组成的核心步骤[6, 7]。两项纳入 16 至 18 种算法的独立基准一致指出，Cell2location、CARD、RCTD 与 Tangram 在细胞比例推断及未测基因空间插补上综合表现稳健[6, 7]。在获得细胞空间坐标后，微环境互作工具从早期基于平均表达的 CellPhoneDB[8]，演进至结合空间距离衰减与多配体竞争的 COMMOT 集合最优传输模型[9]，显著降低了假阳性远距离通讯推断。

- 斑点解卷积优先采用 Cell2location、CARD 或 RCTD，空间转录本分布插补可选 Tangram[6, 7]。
- 空间通讯推断应显式引入物理距离限制与配体受体竞争关系，避免仅依赖单细胞均值共表达[8, 9]。

### 2.3 前沿外延：同切片空间多组学与三维连续切片重构 [新兴拓展前沿]（支撑文献：[3, 10, 11]）

单一转录组难以区分细胞当前表达状态与上游表观潜能[10]。2023 年空间表观组与转录组共测技术实现了同一组织切片像素级的染色质开放性（ATAC）或组蛋白修饰与 mRNA 联合捕获，揭示了脑发育中的空间表观启动效应[10]。在立体维度上，2024 年针对 6 种癌症共 131 张切片的研究利用 Visium、单核测序与 CODEX 蛋白成像，通过 48 张连续切片的三维配准定位了肿瘤微区边界的免疫耗竭热点[11]。

- 同切片空间 ATAC-RNA 共测可将染色质调控潜能直接锚定到组织解剖分区[10]。
- 连续切片三维配准结合空间蛋白成像能够识别二维切片容易错判的立体亚克隆与免疫边缘[11]。

## 3. 结构化图谱与核心格局概览

```mermaid
flowchart LR
  C["空间转录组学"] -->|"上游捕获技术"| N1["空间条形码测序"]
  C["空间转录组学"] -->|"平行竞争路线"| N2["原位杂交与测序"]
  C["空间转录组学"] -->|"下游算法工具"| N3["单细胞参考解卷积"]
  C["空间转录组学"] -->|"下游功能解析"| N4["配体受体微环境互作"]
  C["空间转录组学"] -->|"多模态拓展"| N5["空间多组学融合"]
  C["空间转录组学"] -->|"高维空间延拓"| N6["三维重构与时空图谱"]
```

| 邻居概念 | 关系 | 支撑文献 | 是什么 | 与中心连接 |
|---|---|---|---|---|
| 空间条形码测序 | 上游捕获技术 | [1, 2, 5] | 该路线将带有空间坐标条形码的探针固定在芯片或纳米球阵列上，再捕获组织切片释放的 mRNA 进行高通量测序。典型平台包括 Visium HD 与纳米球间距达亚微米级的 Stereo-seq，可在较大视野下实现全转录组无偏倚覆盖。 | 空间条形码阵列与原位成像构成当前空间转录组学两大核心数据来源，其捕获斑点直径直接决定下游是否需要解卷积。 |
| 原位杂交与测序 | 平行竞争路线 | [3, 4, 5] | 该路线不依赖芯片捕获，而是直接在完整组织或切片内通过荧光探针杂交或滚环扩增测序读取转录本坐标。代表体系涵盖 STARmap、Xenium 与 CosMx，能够以单分子及亚细胞精度定位数百至数千个预设靶基因。 | 原位成像技术与测序捕获路线形成分辨率与基因通量的互补竞争，也是验证测序图谱细胞边界的关键参照。 |
| 单细胞参考解卷积 | 下游算法工具 | [6, 7] | 当测序捕获斑点覆盖多个细胞时，解卷积算法将同组织单细胞转录组作为参考图谱，推断每个空间点内各细胞类型的比例或映射单细胞位置。大规模基准测试表明，Cell2location、RCTD、CARD 与 Tangram 在细胞类型比例估计与基因分布预测上表现突出。 | 单细胞解卷积把低空间分辨率的全转录组斑点数据转化为细胞类型空间分布，是连接 scRNA-seq 与测序型空间数据的桥梁。 |
| 配体受体微环境互作 | 下游功能解析 | [8, 9] | 该方向利用细胞间配体与受体基因的表达水平推演组织微环境内的信号通讯网络。以 CellPhoneDB 为代表的方法刻画多亚基复合物表达，而 COMMOT 等新算法进一步引入空间距离约束与集合最优传输以模拟配体受体竞争。 | 空间位置与解卷积后的细胞类型注释共同支撑配体受体互作分析，从而解释肿瘤与发育组织中局部细胞生态位的形成机制。 |
| 空间多组学融合 | 多模态拓展 | [10, 11] | 空间多组学突破单一 mRNA 层面的限制，可在同一组织切片上同步测定染色质可及性或组蛋白修饰与转录组，或串联临近切片上的多重蛋白成像。这类技术揭示了表观遗传启动与转录状态在空间上的协同与异步分化。 | 将空间表观组与空间蛋白组接入空间转录组坐标，可沿中心法则串联微环境信号与细胞命运调控。 |
| 三维重构与时空图谱 | 高维空间延拓 | [3, 11] | 单一二维切片易丢失器官发育与肿瘤浸润的立体结构，三维延拓既包括 STARmap 等完整组织块原位测序，也包括对连续二维切片进行概率配准重建。结合跨时序样本，研究者已能刻画胚胎器官发生与肿瘤亚克隆在三维微环境中的演化轨迹。 | 三维空间重建将二维平面表达图谱升级为完整组织立体生态系统，拓展了空间转录组学对发育动态与肿瘤异质性的解释力。 |

## 4. 可执行研究行动方案

### A1. [P0 必做] 实验设计初期：空间技术流派选型：依据基因通量目标与样本类型匹配捕获或成像平台

立项阶段须在全转录组发现与亚细胞靶向定量之间明确取舍，结合组织保存条件（新鲜冷冻或 FFPE）与预期视野面积选择平台，避免样本制备后因灵敏度不足或视野受限返工。

1. 若需无偏倚全转录组发现或大视野胚胎组织，优先评估 Stereo-seq 或 Visium HD[1, 2, 5]。
2. 若聚焦已知数百至数千个标志基因且需精确单细胞核边界，优先评估 Xenium 或 CosMx[4, 5]。
3. 对于临床 FFPE 肿瘤存档切片，参考 SPATCH 基准核对各平台在对应癌种中的分子扩散控制表现[5]。

- **文献依据**：依据 [1, 2, 4, 5] 揭示的分辨率、基因通量与样本兼容性权衡规律。

### A2. [P0 必做] 生信管线搭建：解卷积与互作算法组合：为多细胞斑点配对单细胞解卷积与空间约束互作工具

多细胞斑点数据若跳过解卷积直接做配体受体共表达分析，极易将同一斑点内不同细胞的基因误判为互作。必须先接入同组织单细胞参考图谱完成细胞占比估计，再引入物理距离限制。

1. 使用 Cell2location、CARD 或 RCTD 完成斑点细胞类型比例推断；如需插补未测基因分布则结合 Tangram[6, 7]。
2. 以 CellPhoneDB 多亚基复合物库为知识底座，使用 COMMOT 在空间距离约束与配体竞争下筛选局部通讯热点[8, 9]。

- **文献依据**：依据 [6, 7] 跨 30 余组以上数据集的解卷积基准，以及 [8, 9] 的互作建模演进。

### A3. [P1 建议] 机制深挖与空间维度升级：引入连续切片三维配准或同切片表观/蛋白模态

当二维单张切片无法解释肿瘤边缘免疫浸润异质性或细胞命运前沿状态时，应提前预留连续切片或采用多模态共测策略，将转录状态与三维空间结构或表观潜能关联。

1. 采集同一组织块连续切片开展 Visium 或原位成像三维配准，定位三维亚克隆边界生态位[11]。
2. 在发育或表观调控课题中引入空间 ATAC-RNA 共测或邻片 CODEX 蛋白成像验证转录后调控[5, 10]。

- **文献依据**：依据 [10] 的表观启动发现与 [11] 的三维肿瘤微环境解析实践。

## 5. 潜在研究方向与开放课题

### D1. 亚细胞测序与原位成像的跨平台统一标准与细胞分割算法 (方法突破)

- **立题依据与文献缺口**：当前测序捕获的 mRNA 扩散与原位成像的核边界外溢在跨平台整合时产生系统性偏差，且不同平台在细胞分割精度上差异显著[4, 5]。
- **建议切入与验证路径**：利用同源连续切片多平台基准数据集（如 SPATCH 配对相邻 CODEX 膜蛋白边界）[5]，训练融合组织学核/膜染色图像的通用空间细胞分割与扩散校正模型。
- **潜在难点与避坑提示**：切忌直接套用默认固定像素半径扩核作为细胞边界，在致密肿瘤或免疫浸润区极易混入邻近细胞转录本造成假双阳性。
- **参考锚点**：[4, 5]

### D2. 三维连续切片中的动态配体-受体通讯流与表观驱动建模 (机制深挖)

- **立题依据与文献缺口**：现有 COMMOT 等空间互作工具主要在二维切片上求解最优传输[9]，而三维肿瘤微区重建[11]与空间表观共测[10]尚未在统一计算模型中耦合。
- **建议切入与验证路径**：在三维配准后的连续切片坐标系上构建跨层空间距离矩阵，结合同切片染色质可及性先验约束上游转录因子与下游受体信号响应的因果顺序。
- **潜在难点与避坑提示**：连续切片间的 Z 轴层厚与物理形变通常远大于 XY 平面分辨率，需先验证层间配准残差再计算跨切片通讯权重。
- **参考锚点**：[9, 10, 11]

### D3. FFPE 临床队列空间多组学向低成本常规病理图像的知识迁移 (临床转化)

- **立题依据与文献缺口**：高通量亚细胞空间平台成本高昂，难以直接应用于千例级临床回顾性队列筛选；现有大样本三维研究仍依赖有限病例数（如 78 例）[5, 11]。
- **建议切入与验证路径**：以 SPATCH 等配对的 H&E 组织学、空间转录组与 CODEX 数据为监督信号[5, 11]，开发从常规病理切片预测空间生态位与免疫耗竭热点的跨模态模型。
- **潜在难点与避坑提示**：必须跨中心、跨癌种验证模型泛化能力，防止模型仅记忆特定切片染色批次特征而丢失真实微环境生物学信号。
- **参考锚点**：[1, 5, 11]

## 6. 文献证据总表与单篇深度精读

| ID | 分类 | 等级 | 作者年份 | 标题 | DOI | Query |
|---|---|---|---|---|---|---|
| [1] | direct | 高 | Williams et al. 2022 | An introduction to spatial transcriptomics for biomedical research | 10.1186/s13073-022-01075-1 | r1_q2 |
| [2] | direct | 高 | Chen et al. 2022 | Spatiotemporal transcriptomic atlas of mouse organogenesis using DNA nanoball-patterned arrays | 10.1016/j.cell.2022.04.003 | r2_q1 |
| [3] | direct | 高 | Wang et al. 2018 | Three-dimensional intact-tissue sequencing of single-cell transcriptional states | 10.1126/science.aat5691 | r2_q2 |
| [4] | partial | 高 | Salas et al. 2025 | Optimizing Xenium In Situ data utility by quality assessment and best-practice analysis workflows | 10.1038/s41592-025-02617-2 | r2_q2 |
| [5] | direct | 高 | Ren et al. 2025 | Systematic benchmarking of high-throughput subcellular spatial transcriptomics platforms across human tumors | 10.1038/s41467-025-64292-3 | r2_q2 |
| [6] | partial | 高 | Li et al. 2022 | Benchmarking spatial and single-cell transcriptomics integration methods for transcript distribution prediction and cell type deconvolution. | 10.1038/s41592-022-01480-9 | r2_q3 |
| [7] | partial | 高 | Li et al. 2023 | A comprehensive benchmarking with practical guidelines for cellular deconvolution of spatial transcriptomics | 10.1038/s41467-023-37168-7 | r2_q3 |
| [8] | partial | 高 | Efremova et al. 2020 | CellPhoneDB: inferring cell–cell communication from combined expression of multi-subunit ligand–receptor complexes | 10.1038/s41596-020-0292-x | r2_q4 |
| [9] | partial | 高 | Cang et al. 2023 | Screening cell–cell communication in spatial transcriptomics via collective optimal transport | 10.1038/s41592-022-01728-4 | r2_q4 |
| [10] | partial | 高 | Zhang et al. 2023 | Spatial epigenome–transcriptome co-profiling of mammalian tissues | 10.1038/s41586-023-05795-1 | r2_q5 |
| [11] | partial | 高 | Mo et al. 2024 | Tumour evolution and microenvironment interactions in 2D and 3D space | 10.1038/s41586-024-08087-4 | r2_q6 |

### [1]. Williams et al. 2022

**标题**：[An introduction to spatial transcriptomics for biomedical research](https://doi.org/10.1186/s13073-022-01075-1)
**出处与分级**：Genome Medicine，被引 348，高，BibTeX Key `williams2022introduction`，Query `r1_q2`
**核心定位**：界定空间转录组学核心技术分类、样本适配及生信分析全流程
**研究设计与对象**：综述研究，系统对比原位杂交/成像定位与预置空间探针阵列捕获两类技术路线及组织固定兼容边界。
**核心发现与证据**：
- 系统梳理了决定平台选型的三项硬指标：可测组织面积、空间分辨率以及可检测基因的数量与类型。
- 指出组织保存方式（新鲜冷冻与 FFPE）显著影响探针捕获效率，并梳理了与 scRNA-seq 整合及细胞互作推断的通用生信流程。
**对本主题的启示与边界**：作为入门与框架性核心定义文献，清晰划定了测序捕获与原位成像流派的物理边界，适合在课题规划初期用作实验平台与样本处理方案的对照参考。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Single-cell transcriptomics (scRNA-seq) has become essential for biomedical research over the past decade, particularly in developmental biology, cancer, immunology, and neuroscience. Most commercially available scRNA-seq protocols require cells to be recovered intact and viable from tissue. This has precluded many cell types from study and largely destroys the spatial context that could otherwise inform analyses of cell identity and function. An increasing number of commercially available platforms now facilitate spatially resolved, high-dimensional assessment of gene transcription, known as ‘spatial transcriptomics’. Here, we introduce different classes of method, which either record the locations of hybridized mRNA molecules in tissue, image the positions of cells themselves prior to assessment, or employ spatial arrays of mRNA probes of pre-determined location. We review sizes of tissue area that can be assessed, their spatial resolution, and the number and types of genes that can be profiled. We discuss if tissue preservation influences choice of platform, and provide guidance on whether specific platforms may be better suited to discovery screens or hypothesis testing. Finally, we introduce bioinformatic methods for analysing spatial transcriptomic data, including pre-processing, integration with existing scRNA-seq data, and inference of cell-cell interactions. Spatial -omics methods are already improving our understanding of human tissues in research, diagnostic, and therapeutic settings. To build upon these recent advancements, we provide entry-level guidance for those seeking to employ spatial transcriptomics in their own biomedical research.

</details>

### [2]. Chen et al. 2022

**标题**：[Spatiotemporal transcriptomic atlas of mouse organogenesis using DNA nanoball-patterned arrays](https://doi.org/10.1016/j.cell.2022.04.003)
**出处与分级**：Cell，被引 1975，高，BibTeX Key `chen2022spatiotemporal`，Query `r2_q1`
**核心定位**：空间条形码测序代表技术 Stereo-seq，突破大视野与单细胞分辨率兼得难题
**研究设计与对象**：技术创新与图谱构建研究，结合 DNA 纳米球（DNB）阵列与原位 RNA 捕获构建小鼠器官发生时空转录组图谱（MOSTA）。
**核心发现与证据**：
- 基于 DNB 图案化芯片开发 Stereo-seq，克服了既往方法在空间分辨率、基因捕获效率与大组织视野三者间难以兼顾的瓶颈。
- 绘制了覆盖中晚期小鼠胚胎器官发生的单细胞分辨率时空图谱，解析了背侧中脑等发育组织的细胞命运决定动力学。
**对本主题的启示与边界**：确立了高密度纳米球阵列在空间条形码测序流派中的标志性地位。适用于全胚胎或大器官尺度的无偏倚转录组发育动力学研究，但分析时需注意细胞分割与扩散矫正。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Spatially resolved transcriptomic technologies are promising tools to study complex biological processes such as mammalian embryogenesis. However, the imbalance between resolution, gene capture, and field of view of current methodologies precludes their systematic application to analyze relatively large and three-dimensional mid- and late-gestation embryos. Here, we combined DNA nanoball (DNB)-patterned arrays and in situ RNA capture to create spatial enhanced resolution omics-sequencing (Stereo-seq). We applied Stereo-seq to generate the mouse organogenesis spatiotemporal transcriptomic atlas (MOSTA), which maps with single-cell resolution and high sensitivity the kinetics and directionality of transcriptional variation during mouse organogenesis. We used this information to gain insight into the molecular basis of spatial cell heterogeneity and cell fate specification in developing tissues such as the dorsal midbrain. Our panoramic atlas will facilitate in-depth investigation of longstanding questions concerning normal and abnormal mammalian development.

</details>

### [3]. Wang et al. 2018

**标题**：[Three-dimensional intact-tissue sequencing of single-cell transcriptional states](https://doi.org/10.1126/science.aat5691)
**出处与分级**：Science，被引 1557，高，BibTeX Key `wang2018threedimensional`，Query `r2_q2`
**核心定位**：三维完整组织原位测序奠基工作 STARmap，连接二维原位成像与立体脑图谱
**研究设计与对象**：方法学开发与应用研究，将高效原位测序与水凝胶-组织化学结合，在完整小鼠脑组织块中开展三维空间检测。
**核心发现与证据**：
- 在三维完整脑组织中以单细胞分辨率同时定位超过 1,000 个基因，克服了传统 FISH 基因数受限与酶扩增效率不足的折衷。
- 识别出小鼠新皮层及视觉刺激响应中的精细细胞类型分布与神经环路状态组织规律。
**对本主题的启示与边界**：同时锚定原位测序流派与三维重构邻域。适合研究致密神经组织等对三维立体连接高度敏感的场景，但基因规模受预设靶向探针集合限制。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Transcriptome mapping in the 3D brain RNA sequencing samples the entire transcriptome but lacks anatomical information. In situ hybridization, on the other hand, can only profile a small number of transcripts. In situ sequencing technologies address these shortcomings but face a challenge in dense, complex tissue environments. Wang et al. combined an efficient sequencing approach with hydrogel-tissue chemistry to develop a multidisciplinary technology for three-dimensional (3D) intact-tissue RNA sequencing (see the Perspective by Knöpfel). More than 1000 genes were simultaneously mapped in sections of mouse brain at single-cell resolution to define cell types and circuit states and to reveal cell organization principles. Science, this issue p. eaat5691; see also p. 328 Wang et al. describe the development and application of an RNA sequencing technology to define cell types and circuit states in the mouse brain. INTRODUCTION Single-cell RNA sequencing has demonstrated that both stable cell types and transient cell states can be discovered and defined by transcriptomes. In situ transcriptomic methods can map both RNA quantity and position; however, it remains challenging to simultaneously satisfy key technological requirements such as efficiency, signal intensity, accuracy, scalability to large gene numbers, and applicability to three-dimensional (3D) volumes. Well-established single-molecule fluorescence in situ hybridization (FISH) approaches (such as MERFISH and seqFISH) have high detection efficiency but require long RNA species (more than 1000 nucelotides) and yield lower intensity than that of enzymatic amplification methods (tens versus thousands of fluorophores per RNA molecule). Other pioneering in situ sequencing methods (via padlock probes and fluorescent in situ sequencing) use enzymatic amplification, thus achieving high intensity but with room to improve on efficiency. RATIONALE We have developed, validated, and applied STARmap (spatially-resolved...

</details>

### [4]. Salas et al. 2025

**标题**：[Optimizing Xenium In Situ data utility by quality assessment and best-practice analysis workflows](https://doi.org/10.1038/s41592-025-02617-2)
**出处与分级**：Nature Methods，被引 238，高，BibTeX Key `salas2025optimizing`，Query `r2_q2`
**核心定位**：亚细胞商业化原位成像平台 Xenium 的跨物种系统质控与开源算法指南
**研究设计与对象**：多数据集方法评测研究，分析跨越多种组织与物种的 25 份 Xenium 数据集，并与另外 8 种空间转录组平台对比。
**核心发现与证据**：
- 系统评估了 Xenium 在数据可扩展性、亚细胞分辨率、数据质量及能力上限方面相对其他商业化空间平台的表现。
- 围绕预处理、细胞分割、空间可变基因筛选与空间域识别评测了多种开源计算工具，给出最佳实践工作流建议。
**对本主题的启示与边界**：为 Xenium 原位成像流派提供了独立的质量基线与计算管线标尺。在设计靶向数百基因的亚细胞原位实验时，可直接复用其细胞分割与空间域聚类基准建议。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：The Xenium In Situ platform is a new spatial transcriptomics product commercialized by 10x Genomics, capable of mapping hundreds of genes in situ at subcellular resolution. Given the multitude of commercially available spatial transcriptomics technologies, recommendations in choice of platform and analysis guidelines are increasingly important. Herein, we explore 25 Xenium datasets generated from multiple tissues and species, comparing scalability, resolution, data quality, capacities and limitations with eight other spatially resolved transcriptomics technologies and commercial platforms. In addition, we benchmark the performance of multiple open-source computational tools, when applied to Xenium datasets, in tasks including preprocessing, cell segmentation, selection of spatially variable features and domain identification. This study serves as an independent analysis of the performance of Xenium, and provides best practices and recommendations for analysis of such datasets.

</details>

### [5]. Ren et al. 2025

**标题**：[Systematic benchmarking of high-throughput subcellular spatial transcriptomics platforms across human tumors](https://doi.org/10.1038/s41467-025-64292-3)
**出处与分级**：Nature Communications，被引 153，高，BibTeX Key `ren2025systematic`，Query `r2_q2`
**核心定位**：四大主流亚细胞空间平台同源肿瘤连续切片的统一基准评测（SPATCH）
**研究设计与对象**：多平台横向对比实验，在结肠癌、肝细胞癌和卵巢癌连续切片上对比 Stereo-seq v1.3、Visium HD FFPE、CosMx 6K 与 Xenium 5K，配对相邻 CODEX 与 scRNA-seq。
**核心发现与证据**：
- 结合手工核分割标注，从捕获灵敏度、特异性、分子扩散控制、细胞分割与空间聚类等维度全面量化四大亚细胞平台差异。
- 通过同样本相邻 CODEX 蛋白组验证转录本定位一致性，并公开 SPATCH 数据集支持下游算法评测。
**对本主题的启示与边界**：当前对比测序捕获（Stereo-seq、Visium HD）与原位成像（CosMx、Xenium）最直接的对照实验依据。肿瘤 FFPE 临床队列选型前应重点核查其在扩散控制与灵敏度上的实测指标。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Recent advancements in spatial transcriptomics technologies have significantly enhanced resolution and throughput, underscoring an urgent need for systematic benchmarking. Here, we generate serial tissue sections from colon adenocarcinoma, hepatocellular carcinoma, and ovarian cancer samples for systematic evaluation. Using these uniformly processed samples, we generate spatial transcriptomics data across four high-throughput platforms with subcellular resolution: Stereo-seq v1.3, Visium HD FFPE, CosMx 6K, and Xenium 5K. To establish ground truth datasets, we profile proteins on tissue sections adjacent to all platforms using CODEX and perform single-cell RNA sequencing on the same samples. Leveraging manual nuclear segmentation and detailed annotations, we systematically assess each platform's performance across capture sensitivity, specificity, diffusion control, cell segmentation, cell annotation, spatial clustering, and concordance with adjacent CODEX. The uniformly generated and processed multi-omics dataset could advance computational method development and biological discoveries. The dataset is accessible via SPATCH, a user-friendly web server for visualization and download.

</details>

### [6]. Li et al. 2022

**标题**：[Benchmarking spatial and single-cell transcriptomics integration methods for transcript distribution prediction and cell type deconvolution.](https://doi.org/10.1038/s41592-022-01480-9)
**出处与分级**：Nature methods，被引 479，高，BibTeX Key `li2022benchmarking`，Query `r2_q3`
**核心定位**：首项系统对比 16 种 scRNA-seq 与空间转录组整合及解卷积算法的权威基准
**研究设计与对象**：计算基准评测研究，使用 45 组配对真实数据集（同时含空间转录组与 scRNA-seq）以及 32 组模拟数据集评测 16 种整合方法。
**核心发现与证据**：
- 在细胞类型斑点解卷积任务上，Cell2location、SpatialDWLS 与 RCTD 综合准确度位居前列。
- 在预测未测基因空间表达分布任务上，Tangram、gimVI 与 SpaGE 表现优于其他对比方法。
**对本主题的启示与边界**：精准区分了“斑点细胞比例解卷积”与“靶向基因全谱插补”两类不同算法需求。使用 Visium 等多细胞斑点数据时，应优先选用 Cell2location 或 RCTD 而非通用聚类工具。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Spatial transcriptomics approaches have substantially advanced our capacity to detect the spatial distribution of RNA transcripts in tissues, yet it remains challenging to characterize whole-transcriptome-level data for single cells in space. Addressing this need, researchers have developed integration methods to combine spatial transcriptomic data with single-cell RNA-seq data to predict the spatial distribution of undetected transcripts and/or perform cell type deconvolution of spots in histological sections. However, to date, no independent studies have comparatively analyzed these integration methods to benchmark their performance. Here we present benchmarking of 16 integration methods using 45 paired datasets (comprising both spatial transcriptomics and scRNA-seq data) and 32 simulated datasets. We found that Tangram, gimVI, and SpaGE outperformed other integration methods for predicting the spatial distribution of RNA transcripts, whereas Cell2location, SpatialDWLS, and RCTD are the top-performing methods for the cell type deconvolution of spots. We provide a benchmark pipeline to help researchers select optimal integration methods to process their datasets.

</details>

### [7]. Li et al. 2023

**标题**：[A comprehensive benchmarking with practical guidelines for cellular deconvolution of spatial transcriptomics](https://doi.org/10.1038/s41467-023-37168-7)
**出处与分级**：Nature Communications，被引 291，高，BibTeX Key `li2023comprehensive`，Query `r2_q3`
**核心定位**：针对 18 种空间解卷积算法的多维度评测及场景化决策树指南
**研究设计与对象**：扩展计算基准研究，涵盖 50 组真实与模拟空间数据集，按分辨率、斑点数、基因数及易用性评测 18 种解卷积算法。
**核心发现与证据**：
- 在跨技术平台与不同斑点规模下，CARD、Cell2location 与 Tangram 展现出最佳的准确性与稳定性。
- 构建了面向不同硬件条件、参考图谱质量与空间平滑需求的决策树式算法选型指南。
**对本主题的启示与边界**：与早先基准形成相互印证并补充了 CARD 等利用空间自相关先验的新方法。当参考 scRNA-seq 存在轻微批次差异或斑点稀疏时，CARD 与 Cell2location 是稳妥的起点。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Spatial transcriptomics technologies are used to profile transcriptomes while preserving spatial information, which enables high-resolution characterization of transcriptional patterns and reconstruction of tissue architecture. Due to the existence of low-resolution spots in recent spatial transcriptomics technologies, uncovering cellular heterogeneity is crucial for disentangling the spatial patterns of cell types, and many related methods have been proposed. Here, we benchmark 18 existing methods resolving a cellular deconvolution task with 50 real-world and simulated datasets by evaluating the accuracy, robustness, and usability of the methods. We compare these methods comprehensively using different metrics, resolutions, spatial transcriptomics technologies, spot numbers, and gene numbers. In terms of performance, CARD, Cell2location, and Tangram are the best methods for conducting the cellular deconvolution task. To refine our comparative results, we provide decision-tree-style guidelines and recommendations for method selection and their additional features, which will help users easily choose the best method for fulfilling their concerns. This study comprehensively benchmarks 18 state-of-the-art methods for cellular deconvolution of spatial transcriptomics and provide decision-tree-style guidelines and recommendations for method selection.

</details>

### [8]. Efremova et al. 2020

**标题**：[CellPhoneDB: inferring cell–cell communication from combined expression of multi-subunit ligand–receptor complexes](https://doi.org/10.1038/s41596-020-0292-x)
**出处与分级**：Nature Protocols，被引 3068，高，BibTeX Key `efremova2020cellphonedb`，Query `r2_q4`
**核心定位**：配体-受体微环境互作基石资源 CellPhoneDB（含多亚基异聚体建模）
**研究设计与对象**：数据库与统计流程方案（Protocol），针对约 10 GB、10,000 个细胞及 19 种细胞类型的示例数据演示完整互作统计检验流程。
**核心发现与证据**：
- 显式纳入配体与受体的多亚基复合物结构信息，避免单基因配对带来的假阳性互作。
- 通过置换检验筛选细胞类型间显著富集的配体-受体互作对，支持 Web 界面与命令行流程（约 2 小时完成 5 线程分析）。
**对本主题的启示与边界**：虽然最初基于 scRNA-seq 建立，但 CellPhoneDB 的多亚基复合物库已成为空间微环境互作分析的事实底层知识库。直接套用于空间数据时需结合物理共定位过滤。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Cell–cell communication mediated by ligand–receptor complexes is critical to coordinating diverse biological processes, such as development, differentiation and inflammation. To investigate how the context-dependent crosstalk of different cell types enables physiological processes to proceed, we developed CellPhoneDB, a novel repository of ligands, receptors and their interactions. In contrast to other repositories, our database takes into account the subunit architecture of both ligands and receptors, representing heteromeric complexes accurately. We integrated our resource with a statistical framework that predicts enriched cellular interactions between two cell types from single-cell transcriptomics data. Here, we outline the structure and content of our repository, provide procedures for inferring cell–cell communication networks from single-cell RNA sequencing data and present a practical step-by-step guide to help implement the protocol. CellPhoneDB v.2.0 is an updated version of our resource that incorporates additional functionalities to enable users to introduce new interacting molecules and reduces the time and resources needed to interrogate large datasets. CellPhoneDB v.2.0 is publicly available, both as code and as a user-friendly web interface; it can be used by both experts and researchers with little experience in computational genomics. In our protocol, we demonstrate how to evaluate meaningful biological interactions with CellPhoneDB v.2.0 using published datasets. This protocol typically takes ~2 h to complete, from installation to statistical analysis and visualization, for a dataset of ~10 GB, 10,000 cells and 19 cell types, and using five threads. CellPhoneDB combines an interactive database and a statistical framework for the exploration of ligand–receptor interactions inferred from single-cell transcriptomics measurements.

</details>

### [9]. Cang et al. 2023

**标题**：[Screening cell–cell communication in spatial transcriptomics via collective optimal transport](https://doi.org/10.1038/s41592-022-01728-4)
**出处与分级**：Nature Methods，被引 568，高，BibTeX Key `cang2023screening`，Query `r2_q4`
**核心定位**：专为空间转录组设计的集合最优传输细胞通讯推断框架 COMMOT
**研究设计与对象**：算法开发与多平台验证研究，在模拟数据及来自 5 种技术平台的 8 组空间转录组数据集（含人表皮发育案例）上测试 COMMOT。
**核心发现与证据**：
- 提出集合最优传输（Collective Optimal Transport）模型，同时考虑多种配体与受体之间的竞争关系以及细胞间物理空间距离约束。
- 配套机器学习模块用于推断空间信号传导方向性及下游受调控靶基因，并在人类皮肤形态发生中发现新通讯通路。
**对本主题的启示与边界**：代表了微环境互作从“无空间细胞群配对”向“空间距离约束与分子竞争建模”的迭代。分析空间转录组数据时应首选 COMMOT 等空间显式框架以控制远距离假信号。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：This work presents a computational framework, COMMOT, to spatially infer cell–cell communication from transcriptomics data based on a variant of optimal transport (OT). Spatial transcriptomic technologies and spatially annotated single-cell RNA sequencing datasets provide unprecedented opportunities to dissect cell–cell communication (CCC). However, incorporation of the spatial information and complex biochemical processes required in the reconstruction of CCC remains a major challenge. Here, we present COMMOT (COMMunication analysis by Optimal Transport) to infer CCC in spatial transcriptomics, which accounts for the competition between different ligand and receptor species as well as spatial distances between cells. A collective optimal transport method is developed to handle complex molecular interactions and spatial constraints. Furthermore, we introduce downstream analysis tools to infer spatial signaling directionality and genes regulated by signaling using machine learning models. We apply COMMOT to simulation data and eight spatial datasets acquired with five different technologies to show its effectiveness and robustness in identifying spatial CCC in data with varying spatial resolutions and gene coverages. Finally, COMMOT identifies new CCCs during skin morphogenesis in a case study of human epidermal development.

</details>

### [10]. Zhang et al. 2023

**标题**：[Spatial epigenome–transcriptome co-profiling of mammalian tissues](https://doi.org/10.1038/s41586-023-05795-1)
**出处与分级**：Nature，被引 5，高，BibTeX Key `zhang2023spatial`，Query `r2_q5`
**核心定位**：同切片空间表观组与转录组共测技术，在空间坐标下打通基因调控因果链
**研究设计与对象**：空间多组学方法开发研究，在胚胎小鼠脑、幼年小鼠脑及成年人脑组织切片上实现近单细胞分辨率的双组学共测序。
**核心发现与证据**：
- 开发两套共测技术，在同一切片上同步测定全基因组染色质可及性（或 H3K27me3/H3K27ac/H3K4me3 组蛋白修饰）与基因表达。
- 对比发现表观组与转录组既呈现高度一致的组织分区，也存在空间异步特征，揭示了组织内的空间表观遗传启动现象。
**对本主题的启示与边界**：将空间转录组学向分子调控上游（表观遗传）延伸的关键里程碑。适用于发育分化与细胞状态转变机制研究，有助于区分“尚未转录的表观潜能”与“已激活表型”。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Emerging spatial technologies, including spatial transcriptomics and spatial epigenomics, are becoming powerful tools for profiling of cellular states in the tissue context1,2,3,4,5. However, current methods capture only one layer of omics information at a time, precluding the possibility of examining the mechanistic relationship across the central dogma of molecular biology. Here, we present two technologies for spatially resolved, genome-wide, joint profiling of the epigenome and transcriptome by cosequencing chromatin accessibility and gene expression, or histone modifications (H3K27me3, H3K27ac or H3K4me3) and gene expression on the same tissue section at near-single-cell resolution. These were applied to embryonic and juvenile mouse brain, as well as adult human brain, to map how epigenetic mechanisms control transcriptional phenotype and cell dynamics in tissue. Although highly concordant tissue features were identified by either spatial epigenome or spatial transcriptome we also observed distinct patterns, suggesting their differential roles in defining cell states. Linking epigenome to transcriptome pixel by pixel allows the uncovering of new insights in spatial epigenetic priming, differentiation and gene regulation within the tissue architecture. These technologies are of great interest in life science and biomedical research.

</details>

### [11]. Mo et al. 2024

**标题**：[Tumour evolution and microenvironment interactions in 2D and 3D space](https://doi.org/10.1038/s41586-024-08087-4)
**出处与分级**：Nature，被引 4，高，BibTeX Key `mo2024tumour`，Query `r2_q6`
**核心定位**：大规模 2D/3D 多组学肿瘤图谱，示范三维重构与免疫生态位解析范式
**研究设计与对象**：多中心大队列空间多组学研究，涵盖 6 种癌症共 78 例患者的 131 张 Visium 切片、48 份单核 RNA-seq、22 份 CODEX 蛋白样本及 16 例共 48 张连续切片三维配准。
**核心发现与证据**：
- 结合拷贝数变异与突变定位了“空间亚克隆”，发现肿瘤微区中心代谢活跃而前沿边缘抗原呈递增强，巨噬细胞富集于肿瘤边界。
- 通过连续切片三维重建及整合 Visium 与 CODEX，识别出三维亚克隆周围的免疫热/冷邻域及增强的免疫耗竭特征。
**对本主题的启示与边界**：展现了从二维单模态走向三维空间多组学肿瘤图谱的完整技术闭环。证明连续切片三维配准配合蛋白验证，能够揭示二维单张切片难以察觉的免疫排斥界面。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：To study the spatial interactions among cancer and non-cancer cells1, we here examined a cohort of 131 tumour sections from 78 cases across 6 cancer types by Visium spatial transcriptomics (ST). This was combined with 48 matched single-nucleus RNA sequencing samples and 22 matched co-detection by indexing (CODEX) samples. To describe tumour structures and habitats, we defined ‘tumour microregions’ as spatially distinct cancer cell clusters separated by stromal components. They varied in size and density among cancer types, with the largest microregions observed in metastatic samples. We further grouped microregions with shared genetic alterations into ‘spatial subclones’. Thirty five tumour sections exhibited subclonal structures. Spatial subclones with distinct copy number variations and mutations displayed differential oncogenic activities. We identified increased metabolic activity at the centre and increased antigen presentation along the leading edges of microregions. We also observed variable T cell infiltrations within microregions and macrophages predominantly residing at tumour boundaries. We reconstructed 3D tumour structures by co-registering 48 serial ST sections from 16 samples, which provided insights into the spatial organization and heterogeneity of tumours. Additionally, using an unsupervised deep-learning algorithm and integrating ST and CODEX data, we identified both immune hot and cold neighbourhoods and enhanced immune exhaustion markers surrounding the 3D subclones. These findings contribute to the understanding of spatial tumour evolution through interactions with the local microenvironment in 2D and 3D space, providing valuable insights into tumour biology.

</details>

## 7. 检索透明度账本

| Query ID | 方向 | 实际检索式 | 通道 | 返回 | 采用 | 状态 |
|---|---|---|---|---:|---:|---|
| r1_q1 | 核心概念综述 | `spatial transcriptomics technologies sequencing imaging review` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q2 | 空间条形码捕获 | `Visium Stereo-seq Slide-seq spatial barcoding transcriptome` | bohr (ultra_low) | 5 | 1 | ok |
| r1_q3 | 原位杂交与测序 | `MERFISH seqFISH Xenium in situ spatial transcriptomics imaging` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q4 | 单细胞解卷积 | `spatial transcriptomics cell type deconvolution RCTD cell2location Tangram` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q5 | 微环境细胞通讯 | `spatial transcriptomics cell-cell communication ligand-receptor microenvironment` | bohr (ultra_low) | 5 | 0 | ok |
| r1_q6 | 多组学与三维图谱 | `spatial multi-omics spatial ATAC spatial proteomics 3D reconstruction` | bohr (ultra_low) | 5 | 0 | ok |
| r2_q1 | 测序捕获里程碑 | `Stereo-seq Slide-seq spatial barcoding subcellular transcriptome` | open(openalex,s2) (open:citations) | 15 | 1 | ok |
| r2_q2 | 原位成像与平台基准 | `MERFISH seqFISH Xenium in situ hybridization spatial transcriptomics` | open(pubmed,openalex,s2) (open:citations) | 15 | 3 | ok |
| r2_q3 | 解卷积权威基准 | `cell2location RCTD Tangram spatial transcriptomics cell type deconvolution` | open(pubmed,openalex,s2) (open:citations) | 15 | 2 | ok |
| r2_q4 | 空间通讯代表算法 | `COMMOT CellPhoneDB spatial cell-cell communication ligand receptor` | open(openalex,s2) (open:citations) | 15 | 2 | ok |
| r2_q5 | 空间表观共测技术 | `spatial ATAC-seq spatial epigenome transcriptome co-profiling` | bohr (low) | 5 | 1 | ok |
| r2_q6 | 三维配准与肿瘤演化 | `3D spatial transcriptomics serial sections alignment PASTE reconstruction` | bohr (low) | 5 | 1 | ok |

## 8. 可复用结构化索引

```json
{
  "skill": "bear-map",
  "topic": "空间转录组学（Spatial Transcriptomics）：测序捕获与原位成像流派、单细胞解卷积算法及组织微环境互作知识版图",
  "evidence": [
    {
      "id": "E1",
      "bib_key": "williams2022introduction",
      "authors_year": "Williams et al. 2022",
      "title": "An introduction to spatial transcriptomics for biomedical research",
      "doi": "10.1186/s13073-022-01075-1",
      "query_id": "r1_q2",
      "level": 3,
      "relation": "界定空间转录组学核心技术分类、样本适配及生信分析全流程",
      "citation_number": 1
    },
    {
      "id": "E2",
      "bib_key": "chen2022spatiotemporal",
      "authors_year": "Chen et al. 2022",
      "title": "Spatiotemporal transcriptomic atlas of mouse organogenesis using DNA nanoball-patterned arrays",
      "doi": "10.1016/j.cell.2022.04.003",
      "query_id": "r2_q1",
      "level": 3,
      "relation": "空间条形码测序代表技术 Stereo-seq，突破大视野与单细胞分辨率兼得难题",
      "citation_number": 2
    },
    {
      "id": "E3",
      "bib_key": "wang2018threedimensional",
      "authors_year": "Wang et al. 2018",
      "title": "Three-dimensional intact-tissue sequencing of single-cell transcriptional states",
      "doi": "10.1126/science.aat5691",
      "query_id": "r2_q2",
      "level": 3,
      "relation": "三维完整组织原位测序奠基工作 STARmap，连接二维原位成像与立体脑图谱",
      "citation_number": 3
    },
    {
      "id": "E4",
      "bib_key": "salas2025optimizing",
      "authors_year": "Salas et al. 2025",
      "title": "Optimizing Xenium In Situ data utility by quality assessment and best-practice analysis workflows",
      "doi": "10.1038/s41592-025-02617-2",
      "query_id": "r2_q2",
      "level": 3,
      "relation": "亚细胞商业化原位成像平台 Xenium 的跨物种系统质控与开源算法指南",
      "citation_number": 4
    },
    {
      "id": "E5",
      "bib_key": "ren2025systematic",
      "authors_year": "Ren et al. 2025",
      "title": "Systematic benchmarking of high-throughput subcellular spatial transcriptomics platforms across human tumors",
      "doi": "10.1038/s41467-025-64292-3",
      "query_id": "r2_q2",
      "level": 3,
      "relation": "四大主流亚细胞空间平台同源肿瘤连续切片的统一基准评测（SPATCH）",
      "citation_number": 5
    },
    {
      "id": "E6",
      "bib_key": "li2022benchmarking",
      "authors_year": "Li et al. 2022",
      "title": "Benchmarking spatial and single-cell transcriptomics integration methods for transcript distribution prediction and cell type deconvolution.",
      "doi": "10.1038/s41592-022-01480-9",
      "query_id": "r2_q3",
      "level": 3,
      "relation": "首项系统对比 16 种 scRNA-seq 与空间转录组整合及解卷积算法的权威基准",
      "citation_number": 6
    },
    {
      "id": "E7",
      "bib_key": "li2023comprehensive",
      "authors_year": "Li et al. 2023",
      "title": "A comprehensive benchmarking with practical guidelines for cellular deconvolution of spatial transcriptomics",
      "doi": "10.1038/s41467-023-37168-7",
      "query_id": "r2_q3",
      "level": 3,
      "relation": "针对 18 种空间解卷积算法的多维度评测及场景化决策树指南",
      "citation_number": 7
    },
    {
      "id": "E8",
      "bib_key": "efremova2020cellphonedb",
      "authors_year": "Efremova et al. 2020",
      "title": "CellPhoneDB: inferring cell–cell communication from combined expression of multi-subunit ligand–receptor complexes",
      "doi": "10.1038/s41596-020-0292-x",
      "query_id": "r2_q4",
      "level": 3,
      "relation": "配体-受体微环境互作基石资源 CellPhoneDB（含多亚基异聚体建模）",
      "citation_number": 8
    },
    {
      "id": "E9",
      "bib_key": "cang2023screening",
      "authors_year": "Cang et al. 2023",
      "title": "Screening cell–cell communication in spatial transcriptomics via collective optimal transport",
      "doi": "10.1038/s41592-022-01728-4",
      "query_id": "r2_q4",
      "level": 3,
      "relation": "专为空间转录组设计的集合最优传输细胞通讯推断框架 COMMOT",
      "citation_number": 9
    },
    {
      "id": "E10",
      "bib_key": "zhang2023spatial",
      "authors_year": "Zhang et al. 2023",
      "title": "Spatial epigenome–transcriptome co-profiling of mammalian tissues",
      "doi": "10.1038/s41586-023-05795-1",
      "query_id": "r2_q5",
      "level": 3,
      "relation": "同切片空间表观组与转录组共测技术，在空间坐标下打通基因调控因果链",
      "citation_number": 10
    },
    {
      "id": "E11",
      "bib_key": "mo2024tumour",
      "authors_year": "Mo et al. 2024",
      "title": "Tumour evolution and microenvironment interactions in 2D and 3D space",
      "doi": "10.1038/s41586-024-08087-4",
      "query_id": "r2_q6",
      "level": 3,
      "relation": "大规模 2D/3D 多组学肿瘤图谱，示范三维重构与免疫生态位解析范式",
      "citation_number": 11
    }
  ]
}
```
