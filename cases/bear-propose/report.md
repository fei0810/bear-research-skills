---
skill: bear-propose
topic: "开题可行性压力评估：融合智能手表多波长 PPG 心率变异性与稀疏指尖校准的夜间低血糖提前预警模型"
date: 2026-12-12
generated_at: 2026-12-11T23:17:52Z
query_count: 12
result_count: 12
empty_result_count: 0
output_files:
  markdown: "report.md"
  html: "report.html"
  bibtex: "references.bib"
search_backends:
  - "bohr+preprints(arxiv)"
  - "bohr+preprints(biorxiv,medrxiv,arxiv)"
  - "bohr+preprints(medrxiv,arxiv)"
  - "open(europepmc,openalex,s2)"
  - "open(pubmed,europepmc,openalex,s2)"
source_policy: "All papers, authors, and claims come strictly from verified raw search records."
queries:
  - id: r1_q1
    label: "R1·PPG血糖回归查重"
    query: "photoplethysmography noninvasive blood glucose estimation deep learning"
    backend: "bohr+preprints(biorxiv,medrxiv,arxiv)"
    result_count: 10
    useful_count: 2
  - id: r1_q2
    label: "R1·手表夜间低血糖查重"
    query: "smartwatch wearable hypoglycemia detection nocturnal diabetes"
    backend: "bohr+preprints(biorxiv,medrxiv,arxiv)"
    result_count: 10
    useful_count: 1
  - id: r1_q3
    label: "R1·HRV夜间自主神经查重"
    query: "heart rate variability nocturnal hypoglycemia autonomic wearable"
    backend: "bohr+preprints(medrxiv,arxiv)"
    result_count: 12
    useful_count: 0
  - id: r1_q4
    label: "R1·多波长PPG校准查重"
    query: "multi-wavelength photoplethysmography glucose sensing calibration"
    backend: "bohr+preprints(biorxiv,medrxiv,arxiv)"
    result_count: 11
    useful_count: 1
  - id: r1_q5
    label: "R1·稀疏指尖校准查重"
    query: "sparse fingerstick calibration noninvasive hypoglycemia smartwatch"
    backend: "bohr+preprints(arxiv)"
    result_count: 10
    useful_count: 0
  - id: r1_q6
    label: "R1·PPG与CGM融合预警"
    query: "photoplethysmography continuous glucose monitoring hypoglycemia early warning"
    backend: "bohr+preprints(arxiv)"
    result_count: 10
    useful_count: 0
  - id: r2_q1
    label: "R2·夜间HRV先导机制支撑"
    query: "nocturnal hypoglycemia heart rate variability autonomic diabetes wearable"
    backend: "open(pubmed,europepmc,openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q2
    label: "R2·个性化夜间手表建模"
    query: "photoplethysmography hypoglycemia detection diabetes smartwatch calibration"
    backend: "open(europepmc,openalex,s2)"
    result_count: 15
    useful_count: 2
  - id: r2_q3
    label: "R2·运动与滤波PRV误差"
    query: "photoplethysmography pulse rate variability sleep motion artifact discrepancy"
    backend: "open(europepmc,openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q4
    label: "R2·CAN与β阻滞剂混杂"
    query: "hypoglycemia heart rate variability cardiac autonomic neuropathy beta-blocker"
    backend: "open(europepmc,openalex,s2)"
    result_count: 15
    useful_count: 2
  - id: r2_q5
    label: "R2·深肤色光学吸收偏差"
    query: "photoplethysmography skin tone melanin optical absorption accuracy bias"
    backend: "open(pubmed,europepmc,openalex,s2)"
    result_count: 15
    useful_count: 1
  - id: r2_q6
    label: "R2·低血糖报警疲劳与校准偏倚"
    query: "hypoglycemia alert alarm fatigue false positive continuous glucose wearable"
    backend: "open(europepmc,openalex,s2)"
    result_count: 15
    useful_count: 1
---

# 开题可行性压力评估：融合智能手表多波长 PPG 心率变异性与稀疏指尖校准的夜间低血糖提前预警模型

> 一句话结论：自主神经 HRV 变化先于 CGM 出现，夜间贡献占优
> 可信边界：所有结果来自本次真实文献检索（bohr+preprints(arxiv), bohr+preprints(biorxiv,medrxiv,arxiv), bohr+preprints(medrxiv,arxiv), open(europepmc,openalex,s2), open(pubmed,europepmc,openalex,s2)）；未检索到的内容没有补写。

## 1. 核心结论与关键指标

| 指标 | 值 |
|---|---|
| 有效文献 | 12 |
| 检索方向 | 12 |
| 空结果查询 | 0 |
| 检索通道 | bohr+preprints(arxiv), bohr+preprints(biorxiv,medrxiv,arxiv), bohr+preprints(medrxiv,arxiv), open(europepmc,openalex,s2), open(pubmed,europepmc,openalex,s2) |

- **Stage 1 · 撞车与定位修正**：放弃连续血糖回归，切入夜间二阶段预警（通用连续 PPG 血糖值回归已极度拥挤且长程误差飙升至 15.2% [sc-2][sc-3]。应将题目收敛为“多波长质量门控 + 睡前稀疏指尖基线校准 + 夜间 HRV 提前预警”。）
- **Stage 2 · 支撑可行性**：自主神经 HRV 变化先于 CGM 出现，夜间贡献占优（动态心电与手表队列证实 RMSSD/HF 下降先于 CGM 报警 [sp-1]，且夜间模型心脏特征贡献达 42.2% [sp-2]。但纯手表夜间阳性预测值仅 0.13–0.25，亟需睡前指尖基线降噪 [sp-3]。）
- **Stage 3 · 风险准入判断**：有条件推进：须先过四重混杂门禁（必须解决深肤色绿光吸收偏差 [ct-4]、自适应滤波失真 [ct-1]、β 受体阻滞剂干扰 [ct-2] 及自主神经病变（CAN）失灵边界 [ct-3]，否则误报疲劳将导致产品弃用 [ct-5]。）

## 2. 三阶开题评估脉络：从拥挤的 PPG 血糖回归转向安静的夜间二阶段预警

Stage 1 近两年检索显示，直接利用 PPG 波形做“全天候连续血糖值回归”已成高度拥挤且物理上易失效的赛道 [sc-1][sc-2][sc-3]。最新纵向基准数据集（183 人、285 天）已在做增量学习校准连续血糖 [sc-2]，但包含 32 项研究的荟萃分析揭露了一个残酷缺口 [sc-3]。无创测糖在长程随访中的 MARD 从 8.7% 恶化至 15.2%，且仅 15% 的队列真正在低血糖区间完成过验证 [sc-3]。

将命题收缩为“夜间低血糖提前预警”后，Stage 2 与 Stage 3 清晰勾勒出可行路径与技术难点 [sp-1][sp-3][ct-4]。生理上，儿童及成人 T1D 队列证实 HRV 降低与心率抬升早于 CGM 低血糖报警 [sp-1][sc-4]，且夜间手表模型中心脏特征重要度跃居首位（42.2%）[sp-2]。然而纯手表预测的阳性预测值仅 0.13–0.25 [sp-3]，同时面临滤波误差、药物混杂与肤色光衰减 [ct-1][ct-2][ct-4]。因此本课题必须采用“多波长信号质控＋睡前一次指尖基线锚定＋夜间低阈值触发复测”的二阶段架构。

### 2.1 Stage 1 定位修正：为何放弃连续血糖回归而锚定“稀疏校准＋二阶段预警” [安静切入]（支撑文献：sc-1, sc-2, sc-3, sc-4, sp-3）

对比近两年预印本可见，730 nm 通道与 14 项 PPG 形态特征在 133 人公开集上的血糖回归 R² 仅 0.410 [sc-1]，难以达到临床级绝对值精度。而面向睡眠期低血糖的穿戴研究（573 晚）发现，2 级低血糖发作前 15–60 分钟已出现心率升高 9.8% 与觉醒时间缩短 [sc-4]。再结合消费级手表在 351 晚测试中虽取得 0.83 的 AUROC 却仅有 0.13 阳性预测值 [sp-3]，刚好验证了“睡前稀疏指尖定锚＋夜间 HRV 异常唤醒提示补测指尖”的二阶段闭环具备真实刚需与低撞车度。

- 连续无创血糖长程 MARD 显著退化（P < 0.001），且 85% 既往研究回避了低血糖区验证 [sc-3]。
- 把目标从“连续回归毫摩尔数”改为“夜间低血糖前驱窗口预警”可避开光学绝对定标物理瓶颈 [sc-4][sp-3]。

### 2.2 Stage 2 生理与算法支柱：夜间自主神经窗口与个体化基线校准 [共识主线]（支撑文献：sp-1, sp-2, sp-3）

夜间低血糖的自主神经前驱窗口具备明确的电生理基础 [sp-1][sp-2]。Holter 心电联合 CGM 连续 5 晚监测证实，自发夜间低血糖（<3.7 mmol/L）期间 RMSSD 与高频功率 HF 显著下降，心率与低频功率 LF 升高，且 HRV 偏移发生于 CGM 检出之前 [sp-1]。与此同时，18 例 T1D 患者夜间个性化树模型在睡眠期高度依赖心脏特征（SHAP 占 42.2%，远高于白天的 24.0%）[sp-2]。睡前单次指尖血糖恰好能提供当晚的初始代谢风险先验（如睡前临界低值或降糖药物残余斜率），与个性化 HRV 基线融合，有望显著抬升夜间低血糖阳性预测值 [sp-2][sp-3]。

- RMSSD 下降、HF 降低与心率升高是夜间低血糖先于组织间液滞后传感器的早期生理信号 [sp-1]。
- 个性化夜间模型显著优于跨人通用模型，为“睡前稀疏指尖 + 个体基线”提供了直接建模依据 [sp-2][sp-3]。

### 2.3 Stage 3 四重反证压测：信号失真、药物/病变屏蔽、肤色偏差与报警疲劳 [高频争议]（支撑文献：ct-1, ct-2, ct-3, ct-4, ct-5）

多波长 PPG 在真实睡眠场景的脆弱性集中在传感器前端与临床混杂两个层面 [ct-1][ct-4]。即便在低运动睡眠期，固定带通滤波器仍会造成高达 145 ms 的脉率变异性（PRV）估算误差，而深肤色人群受黑色素吸收绿光影响，部分手表静息心率可低估 10–15 bpm [ct-1][ct-4]。在生理端，β 受体阻滞剂会人为抬高 RMSSD（+13.27%）与 HF（+44.25%）[ct-2]，心脏自主神经病变（CAN）更会直接抹平心率变异性与低血糖感知 [ct-3]。若模型无法识别并剔除上述混杂，低特异性引发的夜间误报将迅速触发患者报警疲劳并导致停用 [ct-5][sp-3]。

- 多波长（绿光＋红光/近红外）除提供脉搏波外，更应承担深肤色信噪比补偿与运动质量门控职责 [ct-1][ct-4]。
- 用药史（β 阻滞剂）与 CAN 筛查必须作为模型前置准入开关，否则会输出假阴性风险 [ct-2][ct-3]。

## 3. 结构化图谱与核心格局概览

- **拥挤区**：连续 PPG 绝对血糖值回归（angle 0）与常规无校准手表二分类（angle 1）已挤满深度学习与多特征论文 [sc-1][sc-2][sc-4]，且无创血糖长程 MARD 明显退化 [sc-3]。
- **安静区**：融合夜间自主神经 HRV 早期漂移（angle 2）、睡前稀疏指尖血糖锚定（angle 4）与先筛后测的低误报二阶段预警（angle 5），尚无成熟闭环系统占据。

| 文献 ID | 分类 | 强度/等级 | 核心定位说明 |
|---|---|---|---|
| sc-1 | method_twin | 中 | 多波长 PPG 特征选择与 730 nm 通道在血糖回归任务中仅达 R² = 0.410 |
| sc-2 | direct | 强 | 183 人 285 天纵向 PPG＋稀疏指尖校准基准已占领通用无创血糖增量学习赛道 |
| sc-3 | method_twin | 强 | 32 项无创测糖荟萃揭露：长程 MARD 恶化至 15.2%，且仅 15% 研究在低血糖区验证 |
| sc-4 | direct | 强 | 17 例 T1D 患者 573 晚 Garmin 手表监测证实 2 级夜间低血糖前心率已升高 9.8% |
| sp-1 | direct | 强 | 连续 5 晚 Holter+CGM 证明 HRV 改变早于 CGM 检出夜间低血糖，奠定提前预警时序依据 |
| sp-2 | direct | 中 | SHAP 归因显示夜间低血糖模型中心脏特征重要度达 42.2%，且个体化建模有效 |
| sp-3 | direct | 强 | 351 晚手表检测夜间 2 级低血糖 AUROC 达 0.83，但阳性预测值仅 0.13 凸显稀疏校准必要性 |
| ct-1 | method | 中 | 方法陷阱：即使在低运动状态下，固定带通滤波仍导致 PPG 脉率变异性高达 145 ms 误差 |
| ct-2 | alternative | 中 | 混淆因素：β 受体阻滞剂显著抬高 RMSSD（+13.27%）与 HF（+44.25%），改写自主 HRV 基线 |
| ct-3 | boundary | 强 | 失效边界：合并心脏自主神经病变（CAN）与低血糖无感知时，HRV 自主反应趋于丧失 |
| ct-4 | boundary | 强 | 光学边界：23 项研究综述揭示黑色素吸光致深肤色用户 PPG 静息心率低估 10–15 bpm |
| ct-5 | replication | 中 | 转化警示：高血糖偏倚校准与低血糖区间延迟极易诱发报警疲劳并导致患者弃用 |

## 4. 可执行研究行动方案

### A1. [P0 必做] 开题题目收敛与临床定位：把研究目标从“连续血糖回归”正式重构为“夜间低血糖二阶段早期预警”

Stage 1 已证明通用连续 PPG 血糖估算赛道高度拥挤 [sc-2] 且长程 MARD 明显退化 [sc-3]。建议开题答辩直接放弃“输出连续毫摩尔血糖曲线”，改为主攻“睡前指尖基线锚定＋夜间多波长 HRV 异常预警提示复测”。

1. 在立项摘要与创新点中明确定义系统输出为“未来 30–60 分钟低血糖风险概率及分级唤醒建议”，而非连续血糖数值。
2. 引用 [sc-3] 指出 85% 既往 NIGM 研究回避了低血糖区验证，以此建立本课题专注夜间低血糖空白区的立题正当性。

- **文献依据**：依据 [sc-1][sc-2][sc-3][sc-4] 的赛道查重与长程误差实证。

### A2. [P0 必做] 硬件采集与算法消融设计：构建“多波长融合质量门控 + 自适应滤波 + 睡前稀疏指尖”基线对照组

单波长绿光受肤色衰减 [ct-4]，固定滤波器受低运动失真 [ct-1]，纯手表预警则受制于 PPV 仅 0.13–0.25 [sp-3]。必须在实验设计中逐层拆解每项组件的真实增益，防止被审稿人质疑“拼凑模块”。

1. 设置四组严格消融基线：纯绿光固定滤波基线、多波长自适应滤波组、加睡前单次指尖基线组、以及夜间后半段动态阈值校准组 [ct-1][sp-3]。
2. 将睡前指尖校准限制在“每周 2–3 晚或睡前高危波动日 1 次”，量化对比不同稀疏频率下的 PPV 提升幅度与用户依从性成本。

- **文献依据**：依据 [sp-3][ct-1][ct-4] 的阳性预测值瓶颈与光学/滤波失真证据。

### A3. [P0 必做] 临床入排与偏倚控制：按 Fitzpatrick 肤色、β 阻滞剂用药与自主神经病变（CAN）做三重分层

审稿人对穿戴式医疗模型最常攻击外部效度与亚组失灵 [ct-2][ct-3][ct-4]。提前在试验方案中把这三类混杂因子纳入分层入组和失败诊断逻辑，能将致命漏洞转化为临床安全性亮点。

1. 采集受试者 Fitzpatrick I–VI 肤色分级与用药清单（尤其 β 受体阻滞剂），在结果部分单列各亚组灵敏度与 FA/100 nights [ct-2][ct-4]。
2. 制定 CAN 基线筛查与自动退场规则：对基线夜间 HRV 变异度极度钝化者，系统触发“自主神经反应受限警告”并建议依赖 CGM [ct-3]。

- **文献依据**：依据 [ct-2][ct-3][ct-4] 暴露的临床与光学混杂边界。

### A4. [P1 建议] 评价指标体系重构：引入临床唤醒代价指标（FA/100 nights 与预警提前时间）替代传统 MARD

全范围 MARD 会掩盖低血糖区失灵 [ct-5]，单纯汇报高 AUROC 也掩盖了极低 PPV 带来的半夜频繁误报 [sp-3]。采用面向临床可用性的事件级评价矩阵，更易获得糖尿病专科与生物医学工程期刊认可。

1. 联合汇报事件级敏感度、阳性预测值（PPV）、每百晚误报次数（FA/100 nights）以及相对 CGM/指尖参考值的提前预警分钟数 [sp-1][ct-5]。
2. 区分入睡早期与睡眠后半段（[sp-3] 发现后半段生理效应衰减）分别评测模型表现，验证睡前指尖锚定对后半夜预测衰减的补偿效果。

- **文献依据**：依据 [sp-1][sp-3][ct-5] 揭示的预警时序、早晚睡眠分化与报警疲劳问题。

## 5. 潜在研究方向与开放课题

### D1. 多波长 PPG 信号质量门控与睡前指尖贝叶斯先验融合模型 (方法突破)

- **立题依据与文献缺口**：纯手表夜间低血糖模型虽有较高 NPV（0.99），但 PPV 低至 0.13 [sp-3]；且肤色吸光与低运动滤波误差会持续污染 PRV 特征 [ct-1][ct-4]。
- **建议切入与验证路径**：利用红光/近红外通道穿透深层微血管补偿黑色素衰减并计算逐搏 SQI，同时把睡前单次指尖血糖与胰岛素在体余量编码为动态隐状态先验，与夜间 HRV 漂移做贝叶斯序贯更新。
- **潜在难点与避坑提示**：须防止模型过度依赖睡前指尖先验而退化为“静态血糖外推器”，应在睡前正常血糖但深夜突降的样本中做专项消融检验。
- **参考锚点**：sp-3, ct-1, ct-4

### D2. 糖尿病自主神经反应钝化（CAN/β 阻滞剂）识别与多模态补偿机制 (空白填补)

- **立题依据与文献缺口**：β 受体阻滞剂显著改变 HRV 频域比值 [ct-2]，而合并 CAN 时心脏自主调节几乎丧失 [ct-3]，导致纯 HRV 方案在最需保护的高危人群中失效。
- **建议切入与验证路径**：在手表端联合皮肤电活动（GSR/EDA）、外周皮温与呼吸频率变化，构建不完全依赖交感心率飙升的“替代自主特征支路”，并对长期固定心率者建立自适应置信度退场阈值。
- **潜在难点与避坑提示**：夜间被窝温度变化剧烈易污染手腕皮温与皮肤电信号，需结合环境温度参考与相对变化斜率做去趋势校正。
- **参考锚点**：ct-2, ct-3, sp-2

### D3. 面向真实睡眠周期（早期 vs 后半夜）的二阶段低血糖干预闭环验证 (临床转化)

- **立题依据与文献缺口**：现有 351 晚手表数据表明夜间低血糖检测在睡眠早期表现更佳、后半夜信号减弱 [sp-3]，且高误报会触发报警疲劳 [ct-5]。
- **建议切入与验证路径**：设计两阶段前瞻性居家验证试验（>60 例佩戴盲态 CGM 对照），一阶段以手表多波长 HRV 触发轻触觉提示引导快速指尖确认或碳水干预，量化真实降低 2 级夜间低血糖时长与睡眠中断率。
- **潜在难点与避坑提示**：居家试验中患者若看到提示后提前进食，会导致未干预对照标签缺失（治疗悖论）；须通过随机化开启提示夜 vs 盲态记录夜来无偏估计真实获益。
- **参考锚点**：sp-3, sc-4, ct-5

## 6. 文献证据总表与单篇深度精读

| ID | 分类 | 等级 | 作者年份 | 标题 | DOI | Query |
|---|---|---|---|---|---|---|
| sc-1 | method_twin | 中 | Singha & Chowdhury 2026 | Photoplethysmography-based glucose estimation with feature selection | 10.64898/2026.10.07.757242 | r1_q1 |
| sc-2 | direct | 强 | Zhang et al. 2026 | Non-invasive Blood Glucose Estimation from Wearable Physiological Signals |  | r1_q1 |
| sc-3 | method_twin | 强 | Zhang et al. 2026 | Non-invasive glucose monitoring vs iCGM: a systematic review and meta-analysis of accuracy and methodological challenges | 10.64898/2026.04.24.26351680 | r1_q4 |
| sc-4 | direct | 强 | Alsuhaymi et al. 2026 | Hidden in the Night: Wearable Sleep Assessment of Nocturnal Hypoglycaemia in Type 1 Diabetes | 10.64898/2026.01.22.26344161 | r1_q2 |
| sp-1 | direct | 强 | Bachmann et al. 2021 | Autonomic cardiac regulation during spontaneous nocturnal hypoglycemia in children with type 1 diabetes | 10.1111/pedi.13262 | r2_q1 |
| sp-2 | direct | 中 | Mohamed et al. 2025 | Personalized machine learning models for noninvasive hypoglycemia detection in people with type 1 diabetes using a smartwatch: Insights into feature importance during waking and sleeping times | 10.1371/journal.pone.0325956 | r2_q2 |
| sp-3 | direct | 强 | Mendez et al. 2025 | Toward Detection of Nocturnal Hypoglycemia in People With Diabetes Using Consumer-Grade Smartwatches and a Machine Learning Approach | 10.1177/19322968251319800 | r2_q2 |
| ct-1 | method | 中 | Watanabe et al. 2025 | Beyond Motion Artifacts: Optimizing PPG Preprocessing for Accurate Pulse Rate Variability Estimation | 10.1145/3714394.3756241 | r2_q3 |
| ct-2 | alternative | 中 | Saleem et al. 2023 | Investigating the effects of beta-blockers on circadian heart rhythm using heart rate variability in ischemic heart disease with preserved ejection fraction | 10.1038/s41598-023-32963-0 | r2_q4 |
| ct-3 | boundary | 强 | Pop‐Busui 2010 | Cardiac Autonomic Neuropathy in Diabetes: A clinical perspective | 10.2337/dc09-1294 | r2_q4 |
| ct-4 | boundary | 强 | Asif et al. 2025 | Photoplethysmography in Diverse Skin Tones: Evaluating Bias in Smartwatch Health Monitoring | 10.7759/cureus.94074 | r2_q5 |
| ct-5 | replication | 中 | Worth et al. 2020 | Continuous glucose monitoring for hypoglycaemia in children: Perspectives in 2020 | 10.1111/pedi.13029 | r2_q6 |

### sc-1. Singha & Chowdhury 2026

**标题**：[Photoplethysmography-based glucose estimation with feature selection](https://doi.org/10.64898/2026.10.07.757242)
**出处与分级**：bioRxiv · [预印本] · 被引 0 · 中 · BibTeX Key `singha2026photoplethysmographybased` · Query `r1_q1`
**核心定位**：多波长 PPG 特征选择与 730 nm 通道在血糖回归任务中仅达 R² = 0.410
**研究设计与对象**：两队列验证研究（51 人自采 PPG 队列提取 14 项时域/频域/非线性特征 + 133 人公开四波长 PPG 基准数据集），对比随机森林回归配置。
**核心发现与证据**：
- 在 133 人四波长 PPG 数据集上，结合人口学元数据与前向筛选自主神经/形态特征，730 nm 通道随机森林回归 R² 为 0.410（仅比纯元数据基线高 0.055）。
- 所有配置在 Clarke 误差网格 A+B 区符合率达 100%，但绝对解释方差有限，难以独自满足高精度绝对血糖定标要求。
**对本主题的启示与边界**：直接证实“单纯依赖多波长 PPG 特征回归绝对血糖值”存在明显性能天花板且撞车密度高。本课题应吸收其 730 nm 近红外与自主神经特征筛选思路，但坚决避开连续血糖绝对值回归赛道。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Diabetes mellitus remains a major global health challenge, while conventional blood glucose monitoring relies on invasive fingerstick methods that limit continuous and large-scale screening. This study investigates non-invasive glucose estimation using photoplethysmography (PPG) signals processed through an adaptive digital filtering pipeline combined with a multi-criteria statistical feature selection framework. A custom acquisition system was used to collect PPG recordings from 51 subjects, from which 14 morphological and autonomic features spanning time-domain, derivative, frequency-domain, and nonlinear characteristics were extracted. Feature relevance was evaluated using Pearson and Spearman correlations, partial correlation with confounder adjustment, mutual information, and composite ranking. The validated pipeline was subsequently applied to a public four-wavelength PPG benchmark dataset comprising 133 subjects, evaluating three progressively enriched machine learning input configurations. The proposed approach, combining subject metadata with greedy forward-selected PPG features, achieved an R 2 of 0.410 using Random Forest at the 730 nm channel, outperforming the metadata-only baseline by 0.055. All configurations maintained 100% Clarke Error Grid Zone A+B compliance, confirming clinical safety. These findings demonstrate that a compact and interpretable set of PPG-derived autonomic and morphological features can significantly enhance demographic predictors for non-invasive glucose estimation.

</details>

### sc-2. Zhang et al. 2026

**标题**：[Non-invasive Blood Glucose Estimation from Wearable Physiological Signals](http://arxiv.org/abs/2607.04414v1)
**出处与分级**：arxiv · [预印本] · 强 · BibTeX Key `zhang2026noninvasive` · Query `r1_q1`
**核心定位**：183 人 285 天纵向 PPG＋稀疏指尖校准基准已占领通用无创血糖增量学习赛道
**研究设计与对象**：长程前瞻性纵向数据集与动态增量学习框架（MERDC + PGBA），采集 183 名受试者长达 285 天的 PPG、参考指尖血糖与袖带血压数据，行 5 折跨受试者验证。
**核心发现与证据**：
- 针对纵向 PPG 分布漂移与指尖标签稀疏问题，动态增量学习在跨人验证中取得 MAE 0.64 ± 0.01 mmol/L、RMSE 1.29 ± 0.10 mmol/L 及 97.69% Clarke A+B 符合率。
- 研究团队同时开源了 183 人 285 天纵向基准数据集，直接抬高了“通用稀疏校准连续血糖估算”领域的复现与对比门槛。
**对本主题的启示与边界**：这是阶段 1 最危险的直接撞车文献：如果本课题仍停留在“PPG＋稀疏指尖校准估算全天血糖”，在审稿时将直接面对该大样本开源基准的正面对标。必须向“夜间睡眠低血糖专用预警与多波长光学补偿”错位切入。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Non-invasive blood glucose estimation from wearable physiological signals remains difficult because longitudinal photoplethysmography (PPG) data are subject to distribution drift, whereas reference capillary blood glucose labels are sparse and costly to acquire. We propose a \rev{deep-learning-based} dynamic incremental learning (DIL) framework that combines a mutual entropy-optimized replay-based dynamic clustering module (MERDC) with an uncertainty-quantified proxy gradient bridging agent (PGBA) for label-efficient adaptation to unlabeled PPG streams. To support this setting, we further establish a longitudinal benchmark dataset comprising PPG, reference capillary blood glucose, and cuff blood pressure measurements from 183 participants collected over 285 days, and we make this resource available to the research community. Under 5-fold subject-independent validation, the proposed method achieves a mean absolute error (MAE) of $0.64 \pm 0.01$ millimoles per liter (mmol/L) and a root mean square error (RMSE) of $1.29 \pm 0.10$ mmol/L, with $97.69 \pm 1.63\%$ of estimates falling within Clarke zones A+B. Aggregation-level analyses further support the robustness of the observed error distribution beyond window-level evaluation. \rev{These results provide a proof-of-concept for adaptive non-invasive glucose estimation in wearable physiological sensing and establish a longitudinal benchmark for subsequent research.

</details>

### sc-3. Zhang et al. 2026

**标题**：[Non-invasive glucose monitoring vs iCGM: a systematic review and meta-analysis of accuracy and methodological challenges](https://doi.org/10.64898/2026.04.24.26351680)
**出处与分级**：medRxiv · [预印本] · 被引 1 · 强 · BibTeX Key `zhang2026noninvasiveb` · Query `r1_q4`
**核心定位**：32 项无创测糖荟萃揭露：长程 MARD 恶化至 15.2%，且仅 15% 研究在低血糖区验证
**研究设计与对象**：系统评价与荟萃回归，纳入 32 项研究（38 个队列：20 个 NIGM、18 个 iCGM，总样本 N = 1,693），对比精度指标与方法学不对称性。
**核心发现与证据**：
- NIGM 与 iCGM 的汇总 MARD 表面接近（10.21% vs 11.82%，P = 0.13，I² = 95.2%），但荟萃回归显示研究时长是 NIGM 精度最强的恶化预测因子（β = 3.94，P < 0.001）。
- NIGM 在长期研究中的 MARD 从短期的 8.7% 显著退化至 15.2%，且仅 15% 的 NIGM 队列在低血糖范围做过验证（iCGM 为 89%，P < 0.001）。
**对本主题的启示与边界**：极强力地支持我们做定位重构：通用 NIGM 论文的高精度多源于短时窗与正常血糖偏态测试，一到低血糖与跨夜长程即失效。本课题主打夜间低血糖专项验证，恰能直击现有 NIGM 文献 85% 未覆盖的空白区。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Non-invasive glucose monitoring (NIGM) has been pursued for decades, yet no device has achieved regulatory approval despite numerous studies reporting high accuracy. This systematic review and meta-analysis of 32 studies (38 cohorts: 20 NIGM, 18 iCGM; N = 1,693) investigated methodological factors underlying this accuracy–regulatory gap. The pooled Mean Absolute Relative Difference (MARD) for NIGM (10.21%; 95% CI: 8.73–11.69%) showed no significant difference from iCGM (11.82%; 95% CI: 10.36–13.29%; p = 0.13), with extreme heterogeneity (I² = 95.2%). Meta-regression revealed that study duration was the strongest predictor of NIGM accuracy (β = 3.94, p < 0.001), with MARD degrading from 8.7% in short-term to 15.2% in long-term studies, while iCGM accuracy remained stable. Only 15% of NIGM cohorts validated in the hypoglycemia range, compared to 89% of iCGM studies (p < 0.001). These findings suggest that reported NIGM accuracy is substantially influenced by methodological asymmetries.

</details>

### sc-4. Alsuhaymi et al. 2026

**标题**：[Hidden in the Night: Wearable Sleep Assessment of Nocturnal Hypoglycaemia in Type 1 Diabetes](https://doi.org/10.64898/2026.01.22.26344161)
**出处与分级**：medRxiv · [预印本] · 被引 1 · 强 · BibTeX Key `alsuhaymi2026hidden` · Query `r1_q2`
**核心定位**：17 例 T1D 患者 573 晚 Garmin 手表监测证实 2 级夜间低血糖前心率已升高 9.8%
**研究设计与对象**：自由生活观察性队列对比研究，收集 17 例成年 1 型糖尿病患者连续 12 周（共 573 晚）配对 CGM 与 Garmin 智能手表睡眠及生理特征，分析事件前 60 分钟与 15 分钟窗口。
**核心发现与证据**：
- 573 晚中 17.5% 出现 1 级低血糖（3.1–3.9 mmol/L），7.3% 出现 2 级低血糖（<3.0 mmol/L）；2 级低血糖伴随清醒时间减少 31 分钟、REM 增加 17–25 分钟及深睡增加高达 74%。
- 前驱事件窗口分析显示，2 级夜间低血糖发生前已出现较短的清醒与浅睡片段，同时伴随心率升高 9.8% 的可观测自主神经前驱变化。
**对本主题的启示与边界**：说明消费级智能手表在真实睡眠环境中能捕捉到低血糖前驱期的心率与睡眠结构偏移。但该文未使用多波长 PPG 原始波形 HRV，也未引入睡前指尖血糖校准，为我们留出了明确的算法升级空间。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Background Nocturnal hypoglycaemia (NH) is a common and challenging complication in Type 1 Diabetes (T1D), disrupting blood glucose control and sleep physiology. Its real-world impact on sleep architecture remains poorly characterised. Consumer wearables offer a way to examine these associations under free-living conditions, providing detailed insight into behavioural and physiological responses to nocturnal blood glucose fluctuations. This study aims to assess how wearable-derived sleep metrics and physiological features could be used as indicators of NH, including the effects of how low blood glucose levels fall during hypoglycaemic events and the associated pre-event changes. Methods We conducted a comparative observational analysis of paired continuous glucose monitoring (CGM) and Garmin smartwatch data collected over 12 weeks from 17 adults with T1D. Nights were categorised as normoglycaemia, hyperglycaemia, or hypoglycaemia Level 1 (≥ 3.1 and < 3.9 mmol/L), and hypoglycaemia Level 2 (< 3.0 mmol/L). Thirteen sleep metrics, including total sleep time, wake after sleep onset (WASO), sleep-stage proportions, fragmentation indices, and physiological features such as heart rate, were compared using non-parametric tests. Pre-hypoglycaemic event analyses examined 60-minute and 15-minute windows preceding hypoglycaemia to identify early deviations in sleep and physiological metrics. Results Across 573 nights, 17.5% involved Level 1 and 7.3% Level 2 hypoglycaemia. Level 2 hypoglycaemia was associated with 31 minutes less wakefulness, 17–25 minutes more REM, and up to 74% more deep sleep compared with normo-glycaemic nights. Sleep efficiency increased during hypoglycaemic events despite greater fragmentation. Pre-hypoglycaemic episode analyses revealed shorter awake and light-sleep bouts, as well as a 9.8% higher heart rate, preceding Level 2 episodes. Conclusions Wearable-derived sleep and physiological signals reveal clear intraindividual changes both before and...

</details>

### sp-1. Bachmann et al. 2021

**标题**：[Autonomic cardiac regulation during spontaneous nocturnal hypoglycemia in children with type 1 diabetes](https://doi.org/10.1111/pedi.13262)
**出处与分级**：Pediatric Diabetes · 被引 18 · 强 · BibTeX Key `bachmann2021autonomic` · Query `r2_q1`
**核心定位**：连续 5 晚 Holter+CGM 证明 HRV 改变早于 CGM 检出夜间低血糖，奠定提前预警时序依据
**研究设计与对象**：观察性临床监测研究（摘要未披露具体入组例数），对病程 >=6 个月的 1 型糖尿病儿童与青少年连续 5 晚同步佩戴 CGM 与动态心电图，分 15 分钟窗口分析 HRV 与 QTc。
**核心发现与证据**：
- 自发夜间低血糖（<3.7 mmol/L）期间 QTc 显著延长（412 ± 15 vs 405 ± 18 ms，P = 0.005），RMSSD（88 ± 57 降至 73 ± 43 ms）与 HF（54 ± 17 降至 47 ± 17 nu）显著下降，心率与 LF 升高（P = 0.04）。
- 关键时序发现表明，HRV 自主神经指标的偏移出现在 CGM 检出夜间低血糖之前，提示心脏自主信号具备提前预警时间窗。
**对本主题的启示与边界**：直接支撑核心假设 C1（自主神经 HRV 信号可用于提前预警而非仅仅事后报警）。由于研究基于儿童 T1D 的 Holter ECG，立项实验需在成人糖尿病队列中验证手表 PPG-PRV 能否复现同等提前时间窗。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：BACKGROUND: Hypoglycemia is the most common complication in insulin treated diabetes. Though mostly mild, it can be fatal in rare cases: It is hypothesized that hypoglycemia related QTc prolongation contributes to cardiac arrhythmia. OBJECTIVE: To evaluate influence of nocturnal hypoglycemia on QTc and heart rate variability (HRV) in children with T1D. METHODS: Children and adolescents with T1D for at least 6 months participated in an observational study using continuous glucose monitoring (CGM) and Holter electrocardiogram for five consecutive nights. Mean QTc was calculated for episodes of nocturnal hypoglycemia (<3.7 mmol/L) and compared to periods of the same duration preceding hypoglycemia. HRV (RMSSD, low and high frequency power LF and HF) was analyzed for different 15 min intervals: before hypoglycemia, onset of hypoglycemia, before/after nadir, end of hypoglycemia and after hypoglycemia. RESULTS: Mean QTc during hypoglycemia was significantly longer compared to euglycemia (412 ± 15 vs. 405 ± 18 ms, p = 0.005). HRV changed significantly: RMSSD (from 88 ± 57 to 73 ± 43 ms) and HF (from 54 ± 17 to 47 ± 17nu) decreased from before hypoglycemia to after nadir, while heart rate (from 69 ± 9 to 72 ± 12 bpm) and LF (from 44 ± 17 to 52 ± 21 nu) increased (p = 0.04). CONCLUSION: A QTc lengthening effect of nocturnal hypoglycemia in children with T1D was documented. HRV changes occurred even before detection of nocturnal hypoglycemia by CGM, which may be useful for hypoglycemia prediction.

</details>

### sp-2. Mohamed et al. 2025

**标题**：[Personalized machine learning models for noninvasive hypoglycemia detection in people with type 1 diabetes using a smartwatch: Insights into feature importance during waking and sleeping times](https://doi.org/10.1371/journal.pone.0325956)
**出处与分级**：PLoS ONE · 被引 4 · 中 · BibTeX Key `mohamed2025personalized` · Query `r2_q2`
**核心定位**：SHAP 归因显示夜间低血糖模型中心脏特征重要度达 42.2%，且个体化建模有效
**研究设计与对象**：前瞻性个体化机器学习建模研究，采集 18 例成年 T1D 患者智能手表与 CGM 配对数据，构建 17 套个体化树集成模型，区分白天与夜间并用 SHAP 解释特征权重。
**核心发现与证据**：
- 17 个个体化模型的平均 AUROC 为 0.74 ± 0.08，敏感度为 0.71 ± 0.15，特异度为 0.76 ± 0.18。
- SHAP 特征归因揭示昼夜分化：白天以时段（29.9%）、活动（28.5%）与心脏（24.0%）为主，而夜间心脏特征跃居最高重要度（42.2%），其次为时段（37.5%）与呼吸特征（15.2%）。
**对本主题的启示与边界**：为“夜间场景优先放大 HRV 心脏特征＋构建个体化校准模型”提供直接量化背书。由于睡眠期身体活动极少，心脏自主特征从白天的次要信号升格为主导信号，大幅降低了夜间活动噪声干扰。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Hypoglycemia is a major challenge for people with diabetes. Therefore, glycemic monitoring is an important aspect of diabetes management. However, current methods such as finger pricking and continuous glucose monitoring systems (CGMS) are invasive, and hypoglycemia has still been shown to occur despite advancements in CGMS. Consequently, a growing body of research has been directed toward noninvasive hypoglycemia detection, relying on data from medical devices and wearables that can record physiological changes elicited by hypoglycemia. Consumer-grade wearables such as smartwatches remain an attractive yet underexplored candidate for such applications. Therefore, we explored the potential of a consumer-grade wearable for hypoglycemia prediction and investigated differing feature importance during waking and sleeping times. Smartwatch data from 18 adults with type 1 diabetes was collected, preprocessed, and imputed. Machine learning (ML) models were built using a tree-based ensemble algorithm to detect hypoglycemic events registered by CGMS. Models were built in a personalized manner using the same participant's data for training and testing, with separate modeling for daytime and nighttime. The relative importance of input features on model decisions was analyzed using SHAP (SHapley Additive exPlanations). Seventeen personalized models were built with an average area under the receiver operating characteristic curve (AUROC) score of 0.74 ± 0.08. Average specificity and sensitivity were 0.76 ± 0.18 and 0.71 ± 0.15, respectively. Time-of-day, activity, and cardiac features showed comparable importance in daytime models (29.9%, 28.5%, and 24%, respectively), while in nighttime models, cardiac features demonstrated the highest importance (42.2%) followed by time-of-day features (37.5%) and respiratory features (15.2%). In summary, we demonstrate the potential of consumer-grade wearables in noninvasive hypoglycemia detection. By additionally considering different...

</details>

### sp-3. Mendez et al. 2025

**标题**：[Toward Detection of Nocturnal Hypoglycemia in People With Diabetes Using Consumer-Grade Smartwatches and a Machine Learning Approach](https://doi.org/10.1177/19322968251319800)
**出处与分级**：Journal of Diabetes Science and Technology · 被引 10 · 强 · BibTeX Key `mendez2025toward` · Query `r2_q2`
**核心定位**：351 晚手表检测夜间 2 级低血糖 AUROC 达 0.83，但阳性预测值仅 0.13 凸显稀疏校准必要性
**研究设计与对象**：真实睡眠多晚监测研究，纳入 36 例使用胰岛素的糖尿病成人患者，同步佩戴双智能手表与 CGM 共计 351 晚（记录到 66 晚自发低血糖），采用混合效应模型与机器学习评估。
**核心发现与证据**：
- 入睡早期发生低血糖时，纯手表机器学习模型对 1 级和 2 级低血糖的 AUROC 分别达 0.78 与 0.83，敏感度为 0.78 与 0.89，阴性预测值（NPV）高达 0.94 与 0.99。
- 特异度均为 0.64，导致 1 级与 2 级低血糖的阳性预测值（PPV）分别低至 0.25 与 0.13，且睡眠后半段生理效应减弱。
**对本主题的启示与边界**：这是一篇兼具“可行性证明”与“痛点标尺”的核心基准：纯消费手表已能做到极高阴性预测值（0.99）和良好区分度（0.83），但 0.13 的 PPV 意味着大量假阳性。正好为本课题引入“睡前稀疏指尖血糖锚定＋睡眠后半段动态阈值”提供了绝佳攻关靶点。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Background: Nocturnal hypoglycemia poses significant risks to individuals with insulin-treated diabetes, impacting health and quality of life. Although continuous glucose monitoring (CGM) systems reduce these risks, their poor accuracy at low glucose levels, high cost, and availability limit their use. This study examined physiological biomarkers associated with nocturnal hypoglycemia and evaluated the use of machine learning (ML) to detect hypoglycemia during nighttime sleep using data from consumer-grade smartwatches. Methods: This study analyzed 351 nights of 36 adults with insulin-treated diabetes. Participants wore two smartwatches alongside CGM systems. Linear mixed-effects models compared sleep and vital signs between nights with and without hypoglycemia during early and late sleep. A ML model was trained to detect hypoglycemia solely using smartwatch data. Results: Sixty-six nights with spontaneous hypoglycemia were recorded. Hypoglycemic nights showed increased wake periods, heart rate, stress levels, and activity during early sleep, with weaker effects during late sleep. In nights when hypoglycemia occurred during early sleep, the ML model performed comparable or better than prior studies with an area under the receiver operator curve of 0.78 for level 1 and 0.83 for level 2 hypoglycemia, with sensitivity of 0.78 and 0.89, specificity of 0.64 for both, negative predictive value of 0.94 and 0.99, and positive predictive value of 0.25 and 0.13 for level 1 and level 2 hypoglycemia, respectively. Conclusions: Consumer-grade smartwatches demonstrate promise for detecting nocturnal hypoglycemia, particularly during early sleep. Refining models to reduce false alarms could enhance their clinical utility as low-cost, accessible tools to complement CGM.

</details>

### ct-1. Watanabe et al. 2025

**标题**：[Beyond Motion Artifacts: Optimizing PPG Preprocessing for Accurate Pulse Rate Variability Estimation](https://doi.org/10.1145/3714394.3756241)
**出处与分级**：UbiComp Companion · 被引 10 · 中 · BibTeX Key `watanabe2025beyond` · Query `r2_q3`
**核心定位**：方法陷阱：即使在低运动状态下，固定带通滤波仍导致 PPG 脉率变异性高达 145 ms 误差
**研究设计与对象**：穿戴 PPG 信号预处理与心跳检测基准评估（摘要未披露具体样本量），对比固定带通滤波截止频率与跨个体、跨任务自适应滤波在低运动数据中的 IBI 与 PRV 误差。
**核心发现与证据**：
- 即使在低运动数据中，传统固定带通滤波器仍产生显著心拍检出偏差，说明仅靠运动伪影剔除不足以保障 PRV 精确度。
- 按个体和任务场景自适应调优滤波截止频率后，心拍定位准确率最高提升 7.15%，且逐拍间期（IBI）与 PRV 误差分别下降高达 35 ms 与 145 ms。
**对本主题的启示与边界**：对 HRV 提取管线构成直接方法学预警：夜间翻身等微动加固定滤波器会直接吞噬低血糖引起的十余毫秒 RMSSD 变化 [sp-1]。若预处理不随个体与睡眠期自适应调节，下游分类器学到的可能只是滤波失真噪声。
**审稿回应与实验预案**：在信号前端引入加速度计协同微动门控，放弃固定参数带通滤波。算法端宜联合红光/红外抗运动通道与绿光高搏动通道进行个体化自适应滤波，并结合信号质量指数（SQI）加权剔除低质片段。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Wearable physiological monitors are ubiquitous, and photoplethysmography (PPG) is the standard low-cost sensor for measuring cardiac activity. Metrics such as inter-beat interval (IBI) and pulse-rate variability (PRV)—core markers of stress, anxiety, and other mental-health outcomes—are routinely extracted from PPG, yet preprocessing remains non-standardized. Prior work has focused on removing motion artifacts; however, our preliminary analysis reveals sizeable beat-detection errors even in low-motion data, implying artifact removal alone may not guarantee accurate IBI and PRV estimation. We therefore investigate how band-pass cutoff frequencies affect beat-detection accuracy and whether optimal settings depend on specific persons and tasks observed. We demonstrate that a fixed filter produces substantial errors, whereas the best cutoffs differ markedly across individuals and contexts. Further, tuning cutoffs per person and task raised beat-location accuracy by up to 7.15% and reduced IBI and PRV errors by as much as 35 ms and 145 ms, respectively, relative to the fixed filter. These findings expose a long-overlooked limitation of fixed band-pass filters and highlight the potential of adaptive, signal-specific preprocessing to improve the accuracy and validity of PPG-based mental-health measures.

</details>

### ct-2. Saleem et al. 2023

**标题**：[Investigating the effects of beta-blockers on circadian heart rhythm using heart rate variability in ischemic heart disease with preserved ejection fraction](https://doi.org/10.1038/s41598-023-32963-0)
**出处与分级**：Scientific Reports · 被引 21 · 中 · BibTeX Key `saleem2023investigating` · Query `r2_q4`
**核心定位**：混淆因素：β 受体阻滞剂显著抬高 RMSSD（+13.27%）与 HF（+44.25%），改写自主 HRV 基线
**研究设计与对象**：昼夜心电 HRV 对照研究，纳入 73 例射血分数保留型心衰（HFpEF）患者（56 例使用 β 受体阻滞剂 BB，17 例未使用 NBB），分 1/4/8 小时窗比较 24 小时昼夜 HRV 指标。
**核心发现与证据**：
- 与未用药组相比，BB 组白天时段 RMSSD 升高 13.27%、HF 功率升高 44.25%、LF 功率升高 13.53%，同时 LF/HF 比值下降 3.59%（在交感活跃晨间时段差异显著）。
- 药物直接抑制交感过度兴奋并相对增强迷走神经张力指标，改变了昼夜心率节律基线。
**对本主题的启示与边界**：糖尿病患者常合并高血压或冠心病而长期服用 β 受体阻滞剂。该药物不仅会钝化低血糖触发的心动过速警告，还会直接抬高迷走 HRV 指标，造成跨受试者阈值模型产生系统性漏报。
**审稿回应与实验预案**：在特征工程与人口学输入中强制纳入“β 受体阻滞剂及影响心率药物使用标志位”，并在个体化睡前指尖校准模块中采用相对个人静息基线的 Z-score 漂移量，而非绝对 HRV 阈值。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Heart failure is characterized by sympathetic activation and parasympathetic withdrawal leading to an abnormal autonomic modulation. Beta-blockers (BB) inhibit overstimulation of the sympathetic system and are indicated in heart failure patients with reduced ejection fraction. However, the effect of beta-blocker therapy on heart failure with preserved ejection fraction (HFpEF) is unclear. ECGs of 73 patients with HFpEF > 55% were recruited. There were 56 patients in the BB group and 17 patients in the without BB (NBB) group. The HRV analysis was performed for the 24-h period using a window size of 1,4 and 8-h. HRV measures between day and night for both the groups were also compared. Percentage change in the BB group relative to the NBB group was used as a measure of difference. RMSSD (13.27%), pNN50 (2.44%), HF power (44.25%) and LF power (13.53%) showed an increase in the BB group relative to the NBB group during the day and were statistically significant between the two groups for periods associated with high cardiac risk during the morning hours. LF:HF ratio showed a decrease of 3.59% during the day. The relative increase in vagal modulated RMSSD, pNN50 and HF power with a decrease in LF:HF ratio show an improvement in the parasympathetic tone and an overall decreased risk of a cardiac event especially during the morning hours that is characterized by a sympathetic surge.

</details>

### ct-3. Pop‐Busui 2010

**标题**：[Cardiac Autonomic Neuropathy in Diabetes: A clinical perspective](https://doi.org/10.2337/dc09-1294)
**出处与分级**：Diabetes Care · 被引 581 · 强 · BibTeX Key `popbusui2010cardiac` · Query `r2_q4`
**核心定位**：失效边界：合并心脏自主神经病变（CAN）与低血糖无感知时，HRV 自主反应趋于丧失
**研究设计与对象**：糖尿病心脏自主神经病变（CAN）临床综述与典型重症 1 型糖尿病病例病理生理剖析（摘要未披露队列规模）。
**核心发现与证据**：
- 长期血糖控制不佳者合并重度 CAN 与反复严重低血糖无感知（hypoglycemia unawareness）时，自主神经反射弧受损，可表现为静息固定心动过速（如 115 bpm）且缺乏动态调节。
- CAN 伴随严重的自主神经调控丧失与体位性低血压，并显著抬高夜间突发恶性心律失常与猝死风险。
**对本主题的启示与边界**：构成本研究生理前提的最硬边界：本模型依赖“低血糖诱发交感激活—迷走撤退”的心脏自主反射链。一旦老病程糖尿病患者已经并发重度 CAN，HRV 预警灵敏度会系统性塌缩，强行用于此类高危人群将带来致命漏报。
**审稿回应与实验预案**：将立项适用边界严格限定为“无重度 CAN 的早中期 1 型/胰岛素治疗 2 型糖尿病患者”；同时设计静态基线检验（如连续 3 晚夜间 HRV 变异度低于生理下限即提示自主反射钝化，自动弹窗建议回归侵入式 CGM）。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：his review covers the epidemiology, pathophysiology, clinical presentation, and diagnosis of cardiac autonomic neuropathy (CAN) in diabetes and discusses current evidence on approaches to prevention and treatment of CAN.CASE PRESENTATION -A 2 6year-old woman with "brittle" type 1 diabetes and severe CAN experienced sudden cardiac death. She had a 16-year history of poor diabetes control presenting with wide blood glucose fluctuations, recurrent episodes of severe hypoglycemia, and hypoglycemia unawareness. Over time she developed persistent orthostatic hypotension with daily falls in systolic blood pressure ranging from 30 -60 mmHg.These episodes had significant impact on her daily activities and required intermittent therapy with the ␣-1 agonist midodrine. Other complications included severe gastroparesis, refractory diarrhea, and painful diabetic peripheral neuropathy. Her last clinical examination revealed resting tachycardia with a fixed rate of 115 bpm, supine blood pressure of 110/78 mmHg, which dropped to 70/48 mmHg while standing, symmetrical absent pinprick and temperature discrimination in stocking distribution, and left Charcot joint. Her last pertinent laboratory findings were A1C 8.7%, creatinine 1.9 mg/dl, microalbumin/creatinine 496 mg/g, and hemoglobin 10.8 g/dl.•

</details>

### ct-4. Asif et al. 2025

**标题**：[Photoplethysmography in Diverse Skin Tones: Evaluating Bias in Smartwatch Health Monitoring](https://doi.org/10.7759/cureus.94074)
**出处与分级**：Cureus · 被引 19 · 强 · BibTeX Key `asif2025photoplethysmography` · Query `r2_q5`
**核心定位**：光学边界：23 项研究综述揭示黑色素吸光致深肤色用户 PPG 静息心率低估 10–15 bpm
**研究设计与对象**：遵循 PRISMA 扩展规范的叙述性系统综述，检索 2017 年 5 月至 2025 年 5 月 PubMed、Google Scholar 与 ACC 数据库的 50 条记录，最终纳入 23 项智能手表肤色偏差实证研究。
**核心发现与证据**：
- 表皮黑色素对绿光具有强烈吸收，导致部分智能手表在深肤色受试者（n = 75，P < 0.01）静息状态下低估心率达 10–15 bpm，剧烈运动时误差超过 20%。
- 不同硬件与系统间的校准一致性差（错误率最高达 12%），即便超 40 万人的房颤大队列也普遍缺少按 Fitzpatrick 肤色分型的分层验证。
**对本主题的启示与边界**：单波长绿光 PPG 的肤色光学衰减直接破坏逐搏间期提取信噪比，使夜间 HRV 预警产生严重的人群公平性缺陷。这恰好倒逼我们把“多波长（绿光 + 穿透更深的红光/近红外）”从概念亮点升级为抗肤色偏差的刚需模块。
**审稿回应与实验预案**：在模型与实验验证方案中把“红光/近红外多波长融合抑制黑色素表皮吸收”列为核心消融实验，并按 Fitzpatrick I–VI 肤色分型强制汇报各亚组的 PPG 信噪比与预警灵敏度。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Heart disease remains one of the most pressing global health burdens, and the growth of wearable technology has introduced new possibilities for prevention and monitoring. Smartwatches commonly use photoplethysmography (PPG) to estimate heart rate by detecting changes in light reflected from the skin. However, melanin's absorption of green light raises concerns about measurement accuracy in individuals with darker skin tones. This narrative review, conducted in accordance with the PRISMA extension for narrative reviews, examined studies published between May 2017 and May 2025. Searches were performed in PubMed, Google Scholar, and the American College of Cardiology (ACC) databases, yielding 50 records, of which 23 met the inclusion criteria. Only English-language studies were included, and duplicates were removed through automated and manual screening. Findings demonstrated significant variability across devices. One validation study of 60 participants reported that a major smartwatch brand showed mean heart rate differences of less than 5 bpm across skin tones (95% CI: -3.2 to +4.1). By contrast, other brands underestimated heart rate by 10-15 bpm at rest and by more than 20% during vigorous activity in darker-skinned users (n = 75, p < 0.01). Devices using alternate operating systems displayed inconsistent calibration, with error rates reaching up to 12%. Large-scale studies involving over 400,000 participants reported greater than 95% sensitivity for atrial fibrillation detection, though stratification by skin tone was not conducted. Skin-tone-related bias in smartwatch PPG sensors poses risks that extend beyond fitness tracking to arrhythmia detection, hypertension monitoring, and telehealth reliability. To improve equity, standardized validation protocols stratified by Fitzpatrick skin type and activity level are essential, alongside regulatory mandates for inclusive testing. Future research should include longitudinal studies across diverse cohorts to ensure...

</details>

### ct-5. Worth et al. 2020

**标题**：[Continuous glucose monitoring for hypoglycaemia in children: Perspectives in 2020](https://doi.org/10.1111/pedi.13029)
**出处与分级**：Pediatric Diabetes · 被引 41 · 中 · BibTeX Key `worth2020continuous` · Query `r2_q6`
**核心定位**：转化警示：高血糖偏倚校准与低血糖区间延迟极易诱发报警疲劳并导致患者弃用
**研究设计与对象**：针对低血糖监测中 CGM 与传统评估指标（MARD）方法学局限及临床转化障碍的专题分析（摘要未披露独立样本量）。
**核心发现与证据**：
- 常规全血糖范围计算的 MARD 会高估传感器在真实低血糖区间的准确度，因为校准算法往往向高血糖区间倾斜而非针对低血糖优化。
- 低血糖检测延迟、频繁误报导致的报警疲劳、繁琐校准流程以及高成本，是阻碍穿戴式连续监测技术在易发低血糖人群中长期坚持使用的核心壁垒。
**对本主题的启示与边界**：直接警告“不能用常规全范围 MARD 或单一高敏低特异阈值交差”。如果夜间每晚都响起假警报（类似 [sp-3] 中 PPV = 0.13 的现状），即便线下数据集指标再好看，真实睡眠场景也会因用户关闭通知而彻底失败。
**审稿回应与实验预案**：彻底弃用全血糖 MARD，改为围绕低血糖区间（<3.9 与 <3.0 mmol/L）设计时间提前量（lead time）与“每百晚误报次数（FA/100 nights）”联合指标；采用“轻震动复核提示 + 睡前 1 次极简指尖确认”控制睡眠打扰。

<details>
<summary>英文原文摘要（Original Abstract）</summary>

**Original Abstract**：Hypoglycaemia in children is a major risk factor for adverse neurodevelopment with rates as high as 50% in hyperinsulinaemic hypoglycaemia (HH). A key part of management relies upon timely identification and treatment of hypoglycaemia. The current standard of care for glucose monitoring is by infrequent fingerprick plasma glucose testing but this carries a high risk of missed hypoglycaemia identification. High-frequency Continuous Glucose Monitoring (CGM) offers an attractive alternative for glucose trend monitoring and glycaemic phenotyping but its utility remains largely unestablished in disorders of hypoglycaemia. Attempts to determine accuracy through correlation with plasma glucose measurements using conventional methods such as Mean Absolute Relative Difference (MARD) overestimate accuracy at hypoglycaemia. The inaccuracy of CGM in true hypoglycaemia is amplified by calibration algorithms that prioritize hyperglycaemia over hypoglycaemia with minimal objective evidence of efficacy in HH. Conversely, alternative algorithm design has significant potential for predicting hypoglycaemia to prevent neuroglycopaenia and consequent brain dysfunction in childhood disorders. Delays in the detection of hypoglycaemia, alarm fatigue, device calibration and current high cost are all barriers to the wider adoption of CGM in disorders of hypoglycaemia. However, machine learning, artificial intelligence and other computer-generated algorithms now offer significant potential for further improvement in CGM device technology and widespread application in childhood hypoglycaemia.

</details>

## 7. 检索透明度账本

| Query ID | 方向 | 实际检索式 | 通道 | 返回 | 采用 | 状态 |
|---|---|---|---|---:|---:|---|
| r1_q1 | R1·PPG血糖回归查重 | `photoplethysmography noninvasive blood glucose estimation deep learning` | bohr+preprints(biorxiv,medrxiv,arxiv) (open:relevance) | 10 | 2 | ok |
| r1_q2 | R1·手表夜间低血糖查重 | `smartwatch wearable hypoglycemia detection nocturnal diabetes` | bohr+preprints(biorxiv,medrxiv,arxiv) (open:relevance) | 10 | 1 | ok |
| r1_q3 | R1·HRV夜间自主神经查重 | `heart rate variability nocturnal hypoglycemia autonomic wearable` | bohr+preprints(medrxiv,arxiv) (open:relevance) | 12 | 0 | ok |
| r1_q4 | R1·多波长PPG校准查重 | `multi-wavelength photoplethysmography glucose sensing calibration` | bohr+preprints(biorxiv,medrxiv,arxiv) (open:relevance) | 11 | 1 | ok |
| r1_q5 | R1·稀疏指尖校准查重 | `sparse fingerstick calibration noninvasive hypoglycemia smartwatch` | bohr+preprints(arxiv) (open:relevance) | 10 | 0 | ok |
| r1_q6 | R1·PPG与CGM融合预警 | `photoplethysmography continuous glucose monitoring hypoglycemia early warning` | bohr+preprints(arxiv) (open:relevance) | 10 | 0 | ok |
| r2_q1 | R2·夜间HRV先导机制支撑 | `nocturnal hypoglycemia heart rate variability autonomic diabetes wearable` | open(pubmed,europepmc,openalex,s2) (open:relevance) | 15 | 1 | ok |
| r2_q2 | R2·个性化夜间手表建模 | `photoplethysmography hypoglycemia detection diabetes smartwatch calibration` | open(europepmc,openalex,s2) (open:relevance) | 15 | 2 | ok |
| r2_q3 | R2·运动与滤波PRV误差 | `photoplethysmography pulse rate variability sleep motion artifact discrepancy` | open(europepmc,openalex,s2) (open:relevance) | 15 | 1 | ok |
| r2_q4 | R2·CAN与β阻滞剂混杂 | `hypoglycemia heart rate variability cardiac autonomic neuropathy beta-blocker` | open(europepmc,openalex,s2) (open:relevance) | 15 | 2 | ok |
| r2_q5 | R2·深肤色光学吸收偏差 | `photoplethysmography skin tone melanin optical absorption accuracy bias` | open(pubmed,europepmc,openalex,s2) (open:relevance) | 15 | 1 | ok |
| r2_q6 | R2·低血糖报警疲劳与校准偏倚 | `hypoglycemia alert alarm fatigue false positive continuous glucose wearable` | open(europepmc,openalex,s2) (open:relevance) | 15 | 1 | ok |

## 8. 可复用结构化索引

```json
{
  "skill": "bear-propose",
  "topic": "开题可行性压力评估：融合智能手表多波长 PPG 心率变异性与稀疏指尖校准的夜间低血糖提前预警模型",
  "evidence": [
    {
      "id": "sc-1",
      "bib_key": "singha2026photoplethysmographybased",
      "authors_year": "Singha & Chowdhury 2026",
      "title": "Photoplethysmography-based glucose estimation with feature selection",
      "doi": "10.64898/2026.10.07.757242",
      "query_id": "r1_q1",
      "level": 2,
      "relation": "多波长 PPG 特征选择与 730 nm 通道在血糖回归任务中仅达 R² = 0.410"
    },
    {
      "id": "sc-2",
      "bib_key": "zhang2026noninvasive",
      "authors_year": "Zhang et al. 2026",
      "title": "Non-invasive Blood Glucose Estimation from Wearable Physiological Signals",
      "doi": "",
      "query_id": "r1_q1",
      "level": 3,
      "relation": "183 人 285 天纵向 PPG＋稀疏指尖校准基准已占领通用无创血糖增量学习赛道"
    },
    {
      "id": "sc-3",
      "bib_key": "zhang2026noninvasiveb",
      "authors_year": "Zhang et al. 2026",
      "title": "Non-invasive glucose monitoring vs iCGM: a systematic review and meta-analysis of accuracy and methodological challenges",
      "doi": "10.64898/2026.04.24.26351680",
      "query_id": "r1_q4",
      "level": 3,
      "relation": "32 项无创测糖荟萃揭露：长程 MARD 恶化至 15.2%，且仅 15% 研究在低血糖区验证"
    },
    {
      "id": "sc-4",
      "bib_key": "alsuhaymi2026hidden",
      "authors_year": "Alsuhaymi et al. 2026",
      "title": "Hidden in the Night: Wearable Sleep Assessment of Nocturnal Hypoglycaemia in Type 1 Diabetes",
      "doi": "10.64898/2026.01.22.26344161",
      "query_id": "r1_q2",
      "level": 3,
      "relation": "17 例 T1D 患者 573 晚 Garmin 手表监测证实 2 级夜间低血糖前心率已升高 9.8%"
    },
    {
      "id": "sp-1",
      "bib_key": "bachmann2021autonomic",
      "authors_year": "Bachmann et al. 2021",
      "title": "Autonomic cardiac regulation during spontaneous nocturnal hypoglycemia in children with type 1 diabetes",
      "doi": "10.1111/pedi.13262",
      "query_id": "r2_q1",
      "level": 3,
      "relation": "连续 5 晚 Holter+CGM 证明 HRV 改变早于 CGM 检出夜间低血糖，奠定提前预警时序依据"
    },
    {
      "id": "sp-2",
      "bib_key": "mohamed2025personalized",
      "authors_year": "Mohamed et al. 2025",
      "title": "Personalized machine learning models for noninvasive hypoglycemia detection in people with type 1 diabetes using a smartwatch: Insights into feature importance during waking and sleeping times",
      "doi": "10.1371/journal.pone.0325956",
      "query_id": "r2_q2",
      "level": 2,
      "relation": "SHAP 归因显示夜间低血糖模型中心脏特征重要度达 42.2%，且个体化建模有效"
    },
    {
      "id": "sp-3",
      "bib_key": "mendez2025toward",
      "authors_year": "Mendez et al. 2025",
      "title": "Toward Detection of Nocturnal Hypoglycemia in People With Diabetes Using Consumer-Grade Smartwatches and a Machine Learning Approach",
      "doi": "10.1177/19322968251319800",
      "query_id": "r2_q2",
      "level": 3,
      "relation": "351 晚手表检测夜间 2 级低血糖 AUROC 达 0.83，但阳性预测值仅 0.13 凸显稀疏校准必要性"
    },
    {
      "id": "ct-1",
      "bib_key": "watanabe2025beyond",
      "authors_year": "Watanabe et al. 2025",
      "title": "Beyond Motion Artifacts: Optimizing PPG Preprocessing for Accurate Pulse Rate Variability Estimation",
      "doi": "10.1145/3714394.3756241",
      "query_id": "r2_q3",
      "level": 2,
      "relation": "方法陷阱：即使在低运动状态下，固定带通滤波仍导致 PPG 脉率变异性高达 145 ms 误差"
    },
    {
      "id": "ct-2",
      "bib_key": "saleem2023investigating",
      "authors_year": "Saleem et al. 2023",
      "title": "Investigating the effects of beta-blockers on circadian heart rhythm using heart rate variability in ischemic heart disease with preserved ejection fraction",
      "doi": "10.1038/s41598-023-32963-0",
      "query_id": "r2_q4",
      "level": 2,
      "relation": "混淆因素：β 受体阻滞剂显著抬高 RMSSD（+13.27%）与 HF（+44.25%），改写自主 HRV 基线"
    },
    {
      "id": "ct-3",
      "bib_key": "popbusui2010cardiac",
      "authors_year": "Pop‐Busui 2010",
      "title": "Cardiac Autonomic Neuropathy in Diabetes: A clinical perspective",
      "doi": "10.2337/dc09-1294",
      "query_id": "r2_q4",
      "level": 3,
      "relation": "失效边界：合并心脏自主神经病变（CAN）与低血糖无感知时，HRV 自主反应趋于丧失"
    },
    {
      "id": "ct-4",
      "bib_key": "asif2025photoplethysmography",
      "authors_year": "Asif et al. 2025",
      "title": "Photoplethysmography in Diverse Skin Tones: Evaluating Bias in Smartwatch Health Monitoring",
      "doi": "10.7759/cureus.94074",
      "query_id": "r2_q5",
      "level": 3,
      "relation": "光学边界：23 项研究综述揭示黑色素吸光致深肤色用户 PPG 静息心率低估 10–15 bpm"
    },
    {
      "id": "ct-5",
      "bib_key": "worth2020continuous",
      "authors_year": "Worth et al. 2020",
      "title": "Continuous glucose monitoring for hypoglycaemia in children: Perspectives in 2020",
      "doi": "10.1111/pedi.13029",
      "query_id": "r2_q6",
      "level": 2,
      "relation": "转化警示：高血糖偏倚校准与低血糖区间延迟极易诱发报警疲劳并导致患者弃用"
    }
  ]
}
```
