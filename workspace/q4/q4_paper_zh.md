# 问题四 环境影响与监管可行性

## 4.1 环境影响量化模型

### 4.1.1 系统边界，功能单位与影响维度

本题的环境评估以运行期为边界，并与前两题的决策变量保持一致。核算边界包含运行能耗与常规排放，不包含空间电梯与发射基础设施的建造制造环节，因为题面给定的决策体系与参数体系并未覆盖这些阶段，直接纳入会引入占主导且不可审计的不确定性。

功能单位定义为每交付 1 吨月球物资对应的运行期环境强度。为确保三种交付情景，电梯单独，火箭单独，混合方案，在同一口径下可比，我们用 CO2e_per_ton 与 CO2e_per_year 表示全球气候影响，并用站点级代理指标表示局地合规压力。

我们把环境影响划分为三层。

全球气候层。以 CO2e 表示温室气体影响。火箭侧使用可审计的项目级环境评估口径作为量纲锚点，电梯侧把运行用电通过电网排放因子折算为上游 CO2，避免将点源零排误解为系统零排。

局地合规层。把噪声暴露与大气污染作为相互独立的合规通道。噪声用站点年发射强度作为代理变量，空气质量用站点年 NOx 作为代理变量。这些代理变量用于表示许可证与社区兼容性管理的门槛约束。

上层大气层。火箭排放与航天器再入对平流层臭氧与气溶胶的影响存在显著不确定性，题面缺乏将其稳健货币化所需信息，因此本文把上层大气影响作为随发射强度与增长而上升的风险分档指标，并用于策略建议的稳健性约束。

### 4.1.2 气候影响模型（运行期 LCA 核心）

设空间电梯年交付量为 q_SE，火箭年交付量为 q_R，总年交付量 q = q_SE + q_R。定义火箭占比 Rocket_share = q_R / q。

火箭链路。用环境评估口径的年 CO2e 规模锚定单次发射排放强度。记 CO2e_launch 为单位发射的平均 CO2e，m_payload 为每次发射对应的交付载荷，则火箭链路的 CO2e 强度为

$$
CO2e_{R,per\_ton} = CO2e_{launch} / m_{payload}.
$$

本文以 SpaceX Falcon Program 的 Final EA and FONSI 为锚点 [S1]。其中给出的年 CO2e 为 68,877 metric tons，并包含每年 60 次 Falcon 9 与 10 次 Falcon Heavy 发射的场景，因此可得到 CO2e_launch 约为 983.96 metric tons per launch。结合问题一的运力模型中 m_payload = 150 tons per launch，则该校准下 CO2e_R,per_ton 约为 6.56 metric tons CO2e per delivered ton。

电梯链路。地表到 GEO 的重力势能变化量级可用约 53 MJ/kg 作为机械下界锚点 [B1]。为吸收功率传输与转换损耗以及辅助负载，采用乘性损耗系数 k_loss。记 grid_factor 为用电端的 CO2 排放因子，单位为 metric tons per kWh，则空间电梯 CO2e 强度为

$$
CO2e_{SE,per\_ton} = (DeltaE_{GPE} * 1000 / 3.6) * k_{loss} * grid\_factor,
$$

其中 DeltaE_GPE 以 MJ/kg 计，1000/3.6 完成到 kWh/ton 的单位换算。取 DeltaE_GPE = 53 MJ/kg [B1]，并以 k_loss = 1.0 作为下界基线。grid_factor 采用 EPA eGRID2022 在计入线损后给出的用电端全国平均 3.94e-4 metric tons CO2/kWh [G2]，则电梯链路基线 CO2e 强度约为 5.80 metric tons CO2 per delivered ton。

总气候强度。混合方案的 CO2e 强度按年交付量线性加权：

$$
CO2e_{per\_ton} = Rocket\_share * CO2e_{R,per\_ton} + (1 - Rocket\_share) * CO2e_{SE,per\_ton}.
$$

该结构与前两题的规划层分配模型一致，因此可将气候指标直接叠加到既有 Pareto 解集中进行透明对比。

### 4.1.3 局地代理指标：噪声与 NOx

题面未提供站点受体几何，气象条件与事件级噪声历程，难以建立可审计的站点级传播模型。本文借助 FAA DNL 的制度背景作为解释框架。DNL 将夜间事件加权惩罚并对能量进行对数平均 [N1]，对应的政策含义是长期暴露与事件次数之间存在对数关系，因此可以通过控制年事件强度与调度平滑来管理局地扰动。

因此我们采用站点年发射次数作为噪声代理变量：

$$
Launches\_{site} = Launches\_{year} / Sites\_{used}.
$$

问题二在运行层引入火箭超订系数 beta，用于把计划发射尝试次数相对于基准节拍放大，以对冲许可取消与尝试失败导致的年度交付缺口。由于局地合规压力与事件强度更相关而不只与成功交付质量相关，本文在局地代理层用“计划发射尝试次数”来评价 Launch 与 NOx，使得 beta 会直接进入 Launch_Ratio_Max 与 NOx_tpy_site。

为与问题一运力模型一致，并避免引入无法审计的绝对 DNL 数值传播，本题把发射强度归一化到模型内的单站最大节律上界，每三天一次发射：

$$
Launch\_Ratio\_Max = Launches\_{site} / (365/3).
$$

空气质量采用站点年 NOx 作为代理指标。EPA Title V 的默认 major source 阈值为 100 tons/year，并在 non attainment 区域存在 50，25，10 tons/year 等更严格阈值 [A1]。我们用 [S1] 的 EA 场景给出的年 NOx 量级锚点来校准 NOx_per_launch，并按发射次数线性缩放：

$$
NOx\_{site,tpy} = (Launches\_{year} * NOx\_{launch}) / Sites\_{used}.
$$

为支持政策严格度敏感性，本文主要报告比率化门槛而不依赖单一绝对阈值：

$$
NOx\_Ratio\_Max = NOx\_{site,tpy} / NOx\_{threshold,tpy}.
$$

### 4.1.4 上层大气影响的风险分档

已有研究构建发射与再入排放清单并评估其对平流层臭氧与辐射强迫的影响。Ryan 等指出在持续增长情景下，北极春季某些高度带的臭氧下降可达到可检出量级，并给出黑碳导致的辐射强迫可在几年尺度达到 mW m^-2 量级的结论 [U1]。Murphy 等在平流层气溶胶中识别到再入金属信号，并提示随着轨道活动增长该来源占比可能上升 [U2]。这些结论支持一种审慎的风险处理方式：当发射频率持续高位并增长时，即使局地合规满足，也应将上层大气不确定性视为风险溢价。

因此本文把上层大气影响作为随发射强度与增长上升的风险分档指标，并在策略建议中对高频火箭依赖方案保持保守。

## 4.2 集成环境约束的运输优化模型

### 4.2.1 集成思路

我们保持前两题的规划层核算边界与决策变量体系，并将环境指标引入两个角色。

其一，作为可行性筛选门槛。Launch_Ratio_Max 与 NOx_tpy_site 用作硬约束，反映现实监管中局地合规通常是先决条件。

其二，作为可行域内的权衡解释指标。在可行域内，将 CO2e_per_ton 与 NPV_cost，T_years 并列呈现，用于展示经济，工期与气候影响的连续权衡，而不把货币化外部成本强行并入目标函数以避免主观权重主导结论。

### 4.2.2 环境可行性约束

对任一候选方案要求：

$$
Launch\_Ratio\_Max <= 1,
$$

并要求：

$$
NOx\_tpy\_site <= s * NOx\_threshold,tpy,
$$

其中 s 为政策严格度系数。基线取 s = 1.0，并以 NOx_threshold,tpy = 100 作为 Title V 默认阈值锚点 [A1]。同时检验 s = 0.5 与 s = 0.1 表示更严格的非达标情景。

### 4.2.3 多目标处理方法

问题一与问题二已经用非支配排序逻辑生成成本与工期的 Pareto 解集。本题在不改变该解集的前提下，对每个 Pareto 解计算环境代理指标并叠加可视化，从而保留经济与工期可比性，同时透明呈现环境后果。

### 4.2.4 敏感性设计与行动映射

我们设计两类敏感性。

技术效率类。对 grid_factor 与 k_loss 做情景变化，它们直接进入 CO2e_SE,per_ton 并决定电梯链路的气候竞争力，对 u_rocket 的变化用于解释在同一工期下火箭占比的经济可行性边界。

政策严格度类。通过 NOx 阈值系数 s 的变化，观察可行域收缩与代表性方案的迁移。

为保证建议可执行，我们将模型杠杆映射为操作动作。Rocket_share 对应模式比例决策。Sites_used 与站点分配对应多站分散与发射调度。grid_factor 对应清洁电力采购与港口选址。u_rocket 对应任务编组与标准化流程带来的装载率提升。
此外，问题二的 beta 作为运行层杠杆会近似按比例放大发射尝试次数，从而在 Rocket_share 不变时直接推高 Launch_Ratio_Max 与 NOx_tpy_site，影响局地门槛裕度。

## 4.3 情景模拟与结果分析

### 4.3.1 情景设定

电梯单独情景取 Rocket_share = 0，年交付受电梯运力上限约束，环境影响主要由用电上游排放与电网去碳决定。

火箭单独情景取 Rocket_share = 1，年交付受发射节律与单次载荷约束，环境影响主要由火箭排放与局地门槛决定。

混合情景取 0 < Rocket_share < 1，以电梯提供主体吞吐，以火箭缩短工期，同时通过局地门槛保持可行。

### 4.3.2 既有 Pareto 解集上的环境叠加结果

我们对 q1_nsga2_pareto.csv 中的每个 Pareto 解计算 CO2e_per_ton，Launch_Ratio_Max 与 NOx_tpy_site，并叠加到成本工期前沿中。图 1 用颜色表示 CO2e 强度，用点大小表示 Launch_Ratio_Max。

![Pareto solutions with environmental overlay](assets/q4_pareto_env.png)

*图 1：成本工期 Pareto 解集叠加环境指标。颜色为 CO2e 强度（metric tons CO2e per delivered ton），点大小随 Launch_Ratio_Max 增大。文件：assets/q4_pareto_env.png。计算脚本：q4_env_pareto.py。*

图 2 给出成本工期平面上的三维决策杠杆地图。每个柱单元聚合落入该成本工期分箱的多个 Pareto 候选点。柱高为相对 CO2e 增量 Delta CO2e，以 kg per delivered ton 表示，基准取 Pareto 解集中观测到的最小 CO2e 强度。颜色为 Rocket_share，用于突出可控的运输比例杠杆。柱体透明度随该分箱内候选点数量增大而加深，样本稀疏的分箱更浅。

![Lever map on cost timeline plane](assets/q4_pareto_lever_map.png)

*图 2：成本工期平面上的三维决策杠杆地图。高度为 Delta CO2e，以 kg per delivered ton 表示，基准取 Pareto 解集中最小 CO2e 强度。颜色为 Rocket_share。柱体透明度随分箱样本数变化。文件：assets/q4_pareto_lever_map.png。计算脚本：q4_env_pareto.py。*

图 3 给出电梯链路对电网排放因子敏感性的直观快照。使用 EPA eGRID2022 子区域的三个电网碳强度代表值，可见电梯主导方案的气候优势对 grid_factor 高度敏感，并随电网去碳单调改善。

![Grid factor sensitivity of CO2e intensity](assets/q4_grid_sensitivity.png)

*图 3：在不同 Rocket_share 下，CO2e 强度对 grid_factor 的敏感性。文件：assets/q4_grid_sensitivity.png。计算脚本：q4_env_pareto.py。*

图 4 给出政策严格度导致的可行域收缩。基于 EA 校准的 NOx 缩放关系，我们统计在单站 NOx 阈值分别为 100, 50, 25, 10 tons/year 时满足约束的 Pareto 候选点数量，对应 Title V 默认阈值与非达标区更严格阈值的制度背景 [A1]。

![Feasibility shrink under stricter NOx thresholds](assets/q4_nox_feasible_counts.png)

*图 4：不同单站 NOx 阈值下可行 Pareto 点数量。文件：assets/q4_nox_feasible_counts.png。计算脚本：q4_env_pareto.py。*

图 5 展示问题二超订系数 beta 对局地代理变量的缩放作用。由于代理层使用计划发射尝试次数，Launch_Ratio_Max 与 NOx_tpy_site 会随 beta 近似成比例上升。

![Local proxy scaling under rocket overbooking](assets/q4_beta_local_proxy.png)

*图 5：代表性混合方案在火箭超订下的局地代理变量缩放。文件：assets/q4_beta_local_proxy.png。计算脚本：q4_env_pareto.py。*

我们在归一化的 (NPV_cost, T) 平面上采用膝点规则选择一个代表性混合方案，并报告其环境含义。计划层上，该方案由问题一的拐点解刻画，T 约 160.84 年，NPV_cost 约 9,173 BUSD，Rocket_share 约 13.63%。问题二进一步把该计划层节拍映射为运行层的随机完成年限 Y。在问题二的稳健折中策略与 2000 次蒙特卡洛评估下，Y 的结果集中在 180 年附近，均值约 180.00 年，P95 为 180 年，CVaR_0.95 约 180.013 年 [Q2]。本文用这一组 Y 的统计口径作为工期表述，并把 T 保留为生成年度节拍与运力分配的计划层参考量。

在 EA 校准代理与基线电网因子下，该代表方案的 CO2e_per_ton 约为 5.90 metric tons CO2e per ton。按 10 个站点均匀分配，按成功交付质量反推的基准单站年发射约 56.5 次，对应 Launch_Ratio_Max 约 0.46，相对于每三天一次的节律上界仍有裕度，对应的单站年 NOx 约 55.1 tons/year。若按问题二的超订机制使用 beta > 1 以压缩工期尾部风险，则计划发射尝试次数会近似按 beta 比例放大，从而使 Launch_Ratio_Max 与 NOx 强度同步上升，局地门槛裕度收紧，即使 Rocket_share 保持不变也会出现该环境代价。

电梯单独与火箭单独用于提供极值参考。按同一校准，火箭链路 CO2e 强度近似为常数约 6.56 metric tons CO2e per ton，电梯链路在基线 grid_factor 下约为 5.80，并随电网去碳线性下降。可行性限制主要来自运力与节律。火箭单独在节律上限下年交付最多约 182,500 tons，对应完成 100 million tons 目标的工期超过 500 年。电梯单独在给定运力上限下约 186 年。混合代表方案在保持局地门槛裕度的同时把工期从电梯单独的约 186 年缩短到约 161 年，体现了火箭作为补充通道的价值。

### 4.3.3 结果解读

混合策略以多站分散与低于节律上界的运行方式实现工期改善，同时把局地扰动控制在可管理范围内。Launch_Ratio_Max 作为代理变量可以直接对应可执行建议，增加可用站点数量并优化发射排程可以在不建立传播模型的前提下显著降低单站压力。

在气候维度上，电梯链路在运行期边界下并不天然趋近于零排放，一旦把上游电力纳入，提升轨道的 CO2e 强度可能与按 EA 校准的火箭强度同量级。这一结论直接把 grid_factor 与 k_loss 提升为电梯链路的一阶环境杠杆，电网去碳与传输效率提升会显著降低电梯 CO2e，进而推动最优 Rocket_share 下降。

NOx 代理指标显示代表性混合方案处在监管语境敏感的区域。对达标区，100 tpy 的默认阈值锚点支持可行性叙述。对更严格的非达标区情景，较低阈值可能要求减少发射次数，增加站点或降低 Rocket_share，因此需要在论文中报告政策严格度敏感性而不是给出单点结论。

上层大气风险提供了对高频火箭依赖策略的额外保守约束。文献提示在持续增长情景下臭氧扰动与黑碳辐射强迫可以在十年尺度达到可检出量级 [U1]，再入金属也在平流层气溶胶中被识别 [U2]，因此本文建议将火箭高频增长视为风险上升区，从而在稳健性意义上支持以电梯为主体的混合架构。

## 4.4 扩展，建议与局限

### 4.4.1 极限分析

在本模型下，最小运行期气候影响对应电力系统接近近零碳且 k_loss 接近机械下界，同时 Rocket_share 逼近 0。该极限能否实现受空间电梯运力与可靠性约束。

高风险边界对应火箭依赖度高且发射强度长期处于高位并增长的情景。文献给出的增长敏感性提示支持在缺乏完整货币化时仍对该类情景保持审慎 [U1]。

### 4.4.2 措施建议

建议采用合规优先的混合策略。把局地代理指标作为门槛，保持 Launch_Ratio_Max 远离节律上界，通过多站分散与调度实现低单站压力，并把火箭定位为缩短工期的补充通道。

建议配置电梯链路的电力策略。通过清洁电力采购与港口选址降低 grid_factor，并通过功率传输与转换效率提升降低 k_loss。在本模型中这两项直接决定 CO2e_SE,per_ton，并决定电梯链路的环境优势是否能够显现。

建议对火箭频率设置风险上限。即使局地门槛满足，也应避免依赖长期提高发射频率的策略，因为上层大气影响存在不确定性并对增长敏感 [U1, U2]。

### 4.4.3 局限与未来工作

模型局限来自运行期边界与代理变量。建造制造环节未纳入。噪声采用 DNL 制度背景解释并用发射次数代理，未做传播物理计算。NOx 采用单一 EA 场景校准并按发射次数线性缩放，适合情景对比但需要用更细致的推进剂与发动机循环排放清单进行升级。上层大气影响以风险分档处理而非量化损害。

未来工作可引入站点级传播模型与受体分布，建立面向月球货运架构的详细排放清单，并把上层大气模块升级为考虑不确定性的风险成本表达。

## 参考文献

[Q2] 本文问题二论文片段。“随机运行下的组合方案稳健调整”。文件：workspace/q2_paper_cn.md。

[N1] Federal Aviation Administration (FAA). “FAA History of Noise”. https://www.faa.gov/regulations_policies/policy_guidance/noise/history (accessed 2026-02-01).

[A1] US Environmental Protection Agency (EPA). “Who Has to Obtain a Title V Permit?”. https://www.epa.gov/title-v-operating-permits/who-has-obtain-title-v-permit (accessed 2026-02-01, last updated 2025-08-07).

[S1] Federal Aviation Administration (FAA). SpaceX Falcon Program Final Environmental Assessment and Finding of No Significant Impact (Final EA and FONSI). File: workspace/literature/SpaceX_Falcon_Program_Final_EA_and_FONSI.pdf.

[U1] Ryan, R. G., Marais, E. A., Balhatchet, C. J., and Eastham, S. D. (2022). “Impact of Rocket Launch and Space Debris Air Pollutant Emissions on Stratospheric Ozone and Global Climate”. Earth’s Future, 10(6): e2021EF002612. https://pmc.ncbi.nlm.nih.gov/articles/PMC9287058/ (accessed 2026-02-01).

[U2] Murphy, D. M., et al. (2023). “Metals from spacecraft reentry in stratospheric aerosol particles”. Proceedings of the National Academy of Sciences (PNAS). https://pubmed.ncbi.nlm.nih.gov/37844220/ (accessed 2026-02-01).

[G2] US Environmental Protection Agency (EPA). “Greenhouse Gas Equivalencies Calculator: Calculations and References”. https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references (accessed 2026-02-01).

[B1] J. S. R. Musings on Space Elevators (2019). https://homepages.abdn.ac.uk/nph120/astro/SpaceElevators.pdf (accessed 2026-02-01).
