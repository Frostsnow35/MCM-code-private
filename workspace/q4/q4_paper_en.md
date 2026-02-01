# Problem 4. Environmental Impact and Regulatory Feasibility of Lunar Delivery

## 4.1 Environmental Impact Quantification Model

### 4.1.1 System Boundary, Functional Unit, and Dimensions

We quantify environmental impact for the operational phase of the Earth to Moon delivery system, aligned with the decision variables used in Problems 1 and 2. The accounting boundary includes operating energy and routine emissions associated with yearly delivery operations. It excludes construction and manufacturing of the space elevator and launch infrastructure, as those life cycle stages are not parameterized in the given decision framework and would dominate results with highly uncertain inputs.

The functional unit is defined as the operational environmental intensity per delivered ton of lunar cargo. To preserve comparability across three delivery scenarios, elevator only, rocket only, and hybrid, we report global climate impact primarily as CO2e per delivered ton and per year, while local impacts are represented by site level proxy variables that match typical regulatory management patterns.

We separate environmental dimensions into three layers.

Global climate layer. CO2e captures upstream and direct greenhouse gas emissions. For rockets, we use a project scale environmental assessment (EA) emission magnitude as an auditable anchor. For the space elevator, direct local combustion emissions are negligible during operations, so we convert electricity use to upstream CO2 using grid emission factors.

Local compliance layer. We treat noise exposure and criteria air pollutants as independent compliance channels. Noise is represented by annual launch intensity per active site, and air quality is represented by annual NOx emissions per active site. These are proxy constraints intended to represent permitting and community compatibility requirements.

Upper atmosphere layer. Stratospheric ozone and aerosol perturbations from rocket emissions and spacecraft reentry remain uncertain and are difficult to monetize robustly with the given information. We therefore frame upper atmosphere impacts as a risk tier that escalates with launch frequency and sustained growth.

### 4.1.2 Climate Impact Model (Operational LCA Core)

We define annual delivered masses by the space elevator and rockets as q_SE and q_R, with total annual throughput q = q_SE + q_R. Define the rocket mass share as Rocket_share = q_R / q.

Rocket channel. We convert launch operations to CO2e using an EA anchored per launch emission rate. Let CO2e_launch be the average CO2e per launch under a specified EA scenario. With payload per launch m_payload, the operational CO2e intensity of the rocket channel is

$$
CO2e_{R,per\_ton} = CO2e_{launch} / m_{payload}.
$$

In our implementation, CO2e_launch is calibrated from the SpaceX Falcon Program Final EA and FONSI [S1], which reports total annual CO2e of 68,877 metric tons for a scenario including 60 Falcon 9 and 10 Falcon Heavy launches per year, yielding CO2e_launch about 983.96 metric tons per launch. With m_payload = 150 tons per launch inherited from the Problem 1 throughput model, CO2e_R,per_ton is about 6.56 metric tons CO2e per delivered ton under this calibration.

Space elevator channel. The minimum mechanical energy to lift 1 kg from Earth surface to GEO is approximately the gravitational potential energy difference, with a commonly cited magnitude near 53 MJ/kg [B1]. To capture transmission and conversion losses and any auxiliary loads, we apply a multiplicative loss factor k_loss. Let grid_factor be the CO2 emission factor for delivered electricity in metric tons per kWh. Then the space elevator CO2e intensity is

$$
CO2e_{SE,per\_ton} = (DeltaE_{GPE} * 1000 / 3.6) * k_{loss} * grid\_factor,
$$

where DeltaE_GPE is in MJ/kg and the factor 1000/3.6 converts MJ/kg to kWh/ton. Using DeltaE_GPE = 53 MJ/kg [B1], k_loss = 1.0 as a lower bound baseline, and the US national average 2022 electricity used factor grid_factor = 3.94e-4 metric tons CO2 per kWh from EPA eGRID2022 [G2], the baseline space elevator intensity is about 5.80 metric tons CO2 per delivered ton.

Total climate intensity. For any combined plan, annual CO2e is linear in yearly allocations:

$$
CO2e_{per\_ton} = Rocket\_share * CO2e_{R,per\_ton} + (1 - Rocket\_share) * CO2e_{SE,per\_ton}.
$$

This structure matches the planning layer allocation model used in Problems 1 and 2, enabling us to overlay climate intensity onto the existing Pareto solutions.

### 4.1.3 Local Proxies: Noise and NOx

We intentionally avoid a full site level noise propagation model because the problem statement does not supply receptor geometry, atmospheric conditions, or event level sound power histories. Instead, we interpret noise management through the lens of the FAA Day Night Average Sound Level policy context, where nighttime events are penalized and long term exposure is an energy average with a logarithmic form [N1]. This motivates regulating long run exposure by controlling annual event counts and temporal smoothing.

We use annual launches per site as a regulatory proxy:

$$
Launches\_{site} = Launches\_{year} / Sites\_{used}.
$$

In Problem 2, rocket operations are scheduled with an overbooking factor beta that increases the planned number of launch attempts relative to the baseline cadence implied by delivered rocket tonnage. Since local compliance is driven by activity intensity rather than only by successfully delivered mass, we evaluate launch and NOx proxies using planned launch attempts, so that beta enters the local compliance layer.

To remain consistent with the operational throughput model of Problem 1, we normalize the launch intensity by the maximum per site cadence implied by the model, one launch per three days per site:

$$
Launch\_Ratio\_Max = Launches\_{site} / (365/3).
$$

For air quality, we use annual NOx per site as a permitting proxy. EPA guidance on Title V permits identifies 100 tons per year as a default major source threshold, and lower major source thresholds such as 50, 25, and 10 tons per year are used in various non attainment classifications [A1]. We use the EA anchored NOx per launch magnitude from [S1] as a calibration and scale it linearly with launch counts:

$$
NOx\_{site,tpy} = (Launches\_{year} * NOx\_{launch}) / Sites\_{used}.
$$

To support scenario based policy strictness, we report ratio based constraints rather than relying on a single absolute threshold:

$$
NOx\_Ratio\_Max = NOx\_{site,tpy} / NOx\_{threshold,tpy}.
$$

### 4.1.4 Upper Atmosphere Impacts as Risk Tiers

Recent studies have constructed emission inventories of launches and reentries and assessed stratospheric ozone and radiative forcing impacts using chemistry transport models coupled with radiative transfer. Ryan et al. report that contemporary rocket activity produces a small global mean ozone reduction while regional and seasonal impacts can be larger under sustained growth scenarios, and that black carbon from routine launches can yield global mean radiative forcing on the order of mW m^-2 after a few years under a space tourism scenario [U1]. Murphy et al. identify metals from spacecraft reentry in stratospheric aerosol particles and highlight the potential for growth of this source with increasing orbital activity [U2]. These findings motivate a conservative risk tier logic where sustained high frequency operations elevate upper atmosphere concern even if local compliance is met.

We therefore assign an upper atmosphere risk tier as an auxiliary qualitative indicator driven by launch frequency and growth, and we treat high frequency rocket heavy scenarios as higher risk under uncertainty.

## 4.2 Integrated Optimization Model with Environmental Constraints

### 4.2.1 Integration Approach

We keep the original planning layer accounting boundary and decision variables, and we integrate environment in two roles.

Feasibility screening role. Local proxies, Launch_Ratio_Max and NOx_tpy_site, are used as hard constraints that restrict admissible solutions. This reflects real world permitting, where local compliance is a gate condition rather than a tradable objective.

Trade off interpretation role. Within the feasible set, CO2e_per_ton is reported as a third objective alongside NPV_cost and timeline T. We do not embed monetization directly into the optimization objective to avoid introducing a subjective scalarization that would dominate the Pareto structure.

### 4.2.2 Environmental Feasibility Constraints

For a candidate plan, we require:

$$
Launch\_Ratio\_Max <= 1,
$$

and

$$
NOx\_tpy\_site <= s * NOx\_threshold,tpy,
$$

where s is a policy strictness coefficient for sensitivity analysis. The baseline uses s = 1.0 with NOx_threshold,tpy = 100 as the default Title V major source reference [A1]. We also examine s = 0.5 and s = 0.1 to represent progressively stricter non attainment contexts.

### 4.2.3 Multi Objective Method

The primary Pareto set in Problems 1 and 2 is generated by a non dominated sorting method consistent with NSGA II logic. In this problem we reuse that Pareto set and augment each candidate with environmental metrics computed from the operational proxies. This preserves comparability of economic and timeline trade offs while making the environmental consequences transparent.

### 4.2.4 Sensitivity Design and Action Mapping

We test two groups of sensitivities.

Technology efficiency. We vary grid_factor and k_loss for the space elevator and u_rocket for the rocket cost efficiency. grid_factor captures the decarbonization trajectory and geographic sourcing of electricity, while k_loss captures transmission and conversion losses and auxiliary loads. Both parameters directly enter CO2e_SE,per_ton and shift the relative climate competitiveness of the elevator.

Policy strictness. We vary the NOx threshold coefficient s and interpret how feasibility shrinks and how the selected representative plan shifts.

To ensure recommendations are executable, we map the most influential modeling levers to operational actions. Rocket_share corresponds to mode allocation decisions and long term architecture balance. Sites_used and launch allocation correspond to multi site dispersion and scheduling policy. grid_factor corresponds to electricity procurement strategies such as renewable power purchase agreements and siting of ports in cleaner grid regions. u_rocket corresponds to payload utilization, mission bundling, and standardization that increase delivered tons per launch for a fixed cadence.
In addition, beta from Problem 2 is an operational lever that directly scales launch attempts and therefore shifts Launch_Ratio_Max and NOx_tpy_site for a fixed delivered rocket share.

## 4.3 Scenario Simulation and Results

### 4.3.1 Scenarios

We evaluate three delivery scenarios.

Elevator only. Rocket_share = 0. Annual throughput is bounded by the space elevator capacity. Environmental impacts are dominated by upstream electricity emissions and the grid decarbonization path.

Rocket only. Rocket_share = 1. Annual throughput is bounded by launch cadence and payload per launch. Environmental impacts are dominated by direct and upstream emissions from rocket operations and local proxy constraints.

Hybrid. 0 < Rocket_share < 1. The plan uses the space elevator as the primary throughput channel and rockets as a flexible supplement to shorten the timeline, subject to local proxy constraints.

### 4.3.2 Results on the Existing Pareto Set

We compute environmental metrics for each Pareto optimal candidate in q1_nsga2_pareto.csv and visualize the trade offs. Figure 1 overlays climate intensity as color and launch ratio as point size.

![Pareto solutions with environmental overlay](assets/q4_pareto_env.png)

*Figure 1: Economic timeline Pareto solutions augmented by environmental metrics. Color indicates CO2e intensity (metric tons per delivered ton). Marker size increases with Launch_Ratio_Max. File: assets/q4_pareto_env.png. Computation script: q4_env_pareto.py.*

Figure 2 presents a 3D lever map on the cost time plane. Each bar aggregates Pareto candidates within a cost time bin. Height is Delta CO2e in kg per delivered ton relative to the minimum CO2e intensity observed in the Pareto set. Color indicates Rocket_share to emphasize the controllable allocation lever. Bar transparency scales with the number of candidates in the bin, so sparsely populated bins appear lighter.

![Lever map on cost timeline plane](assets/q4_pareto_lever_map.png)

*Figure 2: 3D lever map on the cost timeline plane. Height is Delta CO2e in kg per delivered ton relative to the minimum CO2e intensity in the Pareto set. Color indicates Rocket_share. Bar transparency scales with bin sample count. File: assets/q4_pareto_lever_map.png. Computation script: q4_env_pareto.py.*

Figure 3 provides a sensitivity snapshot for the elevator channel. We compare three electricity CO2 factors derived from EPA eGRID2022 subregions, showing that the environmental advantage of elevator dominant solutions depends strongly on grid carbon intensity and improves monotonically with grid decarbonization.

![Grid factor sensitivity of CO2e intensity](assets/q4_grid_sensitivity.png)

*Figure 3: Sensitivity of CO2e intensity to grid_factor under varying Rocket_share. File: assets/q4_grid_sensitivity.png. Computation script: q4_env_pareto.py.*

Figure 4 quantifies how local air quality policy strictness shrinks feasibility. Using the EA calibrated NOx scaling, we count the number of Pareto candidates that satisfy a per site NOx threshold at 100, 50, 25, and 10 tons per year, consistent with the Title V default and non attainment lower thresholds context [A1].

![Feasibility shrink under stricter NOx thresholds](assets/q4_nox_feasible_counts.png)

*Figure 4: Count of feasible Pareto points under NOx per site thresholds. File: assets/q4_nox_feasible_counts.png. Computation script: q4_env_pareto.py.*

Figure 5 visualizes how the Problem 2 overbooking factor beta scales the local proxies for the representative plan. Since the proxy layer uses planned launch attempts, both Launch_Ratio_Max and NOx_tpy_site increase approximately in proportion to beta.

![Local proxy scaling under rocket overbooking](assets/q4_beta_local_proxy.png)

*Figure 5: Local proxy scaling under rocket overbooking for the representative hybrid plan. File: assets/q4_beta_local_proxy.png. Computation script: q4_env_pareto.py.*

We select a representative hybrid plan near the knee of the normalized (NPV_cost, T) trade off and then report its environmental implications. At the planning layer, the knee point solution from Problem 1 is characterized by T about 160.84 years, NPV_cost about 9,173 BUSD, and Rocket_share about 13.63 percent. Problem 2 then maps this planning layer cadence into a stochastic operational completion time Y. Under the Problem 2 robust adjustment and 2,000 Monte Carlo trials, Y concentrates near 180 years with mean about 180.00 years, P95 equal to 180 years, and CVaR_0.95 about 180.013 years [Q2]. We use this Y based description as the timeline statement and retain T only as the planning layer reference that generates annual cadence.

Under the EA calibrated proxies and baseline grid factor, the representative plan yields CO2e_per_ton about 5.90 metric tons CO2e per delivered ton. Under ten sites, the baseline implied launch intensity for delivered rocket tonnage is about 56.5 launches per year per site, corresponding to Launch_Ratio_Max about 0.46 relative to the one launch per three days envelope. The corresponding NOx intensity is about 55.1 tons per year per site, which is below the default 100 tpy major source reference while exceeding the 50 tpy level used in some non attainment contexts [A1]. Under the Problem 2 overbooking mechanism, if beta > 1 is used to reduce time tail risk, the planned launch attempts, and therefore Launch_Ratio_Max and NOx intensity, increase approximately in proportion to beta, which tightens the local compliance margin even when the delivered Rocket_share is unchanged.

Elevator only and rocket only provide useful extremes. Under the same calibration, the rocket channel has an approximately constant climate intensity about 6.56 metric tons CO2e per ton, while the space elevator channel has baseline intensity about 5.80 metric tons CO2e per ton and decreases linearly with grid decarbonization. Timeline feasibility is the limiting factor. A rocket only plan at the cadence limit delivers at most 182,500 tons per year, producing a completion time exceeding 500 years for the 100 million ton goal, whereas elevator only yields about 186 years under the given elevator capacity. The hybrid plan uses rockets to reduce timeline by about 25 years compared with elevator only while staying well within the modeled cadence envelope and within the default NOx threshold.

### 4.3.3 Interpretation

The hybrid strategy improves timeline while keeping local compliance manageable by distributing launches across multiple sites and operating below the cadence envelope. The launch ratio proxy directly supports an actionable recommendation: site dispersion and scheduling policies are a primary lever to remain within community compatibility constraints without requiring changes in the physical noise propagation model.

On the climate dimension, the space elevator is not automatically near zero emission under an operational boundary once upstream electricity is included. Under a typical grid, the CO2e intensity of lifting mass to GEO is comparable to the EA calibrated rocket intensity. This creates a central insight for decision makers: grid decarbonization and power transmission efficiency become first order environmental levers for the elevator channel. In the limit of low carbon electricity, the elevator dominates the climate objective and the optimal Rocket_share shrinks.

For NOx, the proxy indicates that the representative hybrid plan sits near a regulatory boundary where geographic context matters. In attainment areas the default 100 tpy reference suggests feasibility, while in stricter non attainment areas a lower threshold could make the same plan require either fewer launches, more sites, or a lower Rocket_share. This motivates our policy sensitivity design and supports reporting results under multiple threshold coefficients rather than a single point.

Upper atmosphere impacts introduce a risk premium on sustained high frequency rocket operations. Even when local compliance is satisfied, the literature suggests that growth scenarios can produce detectable stratospheric perturbations and non negligible radiative forcing from black carbon [U1], and reentry metals contribute to stratospheric aerosol composition [U2]. This supports an architecture recommendation that avoids pushing launch frequency into regimes that are both locally constrained and globally uncertain, and favors the elevator dominant hybrid as a robustness oriented environmental strategy.

## 4.4 Extensions, Recommendations, and Limitations

### 4.4.1 Limit Analysis

The minimum operational climate impact within this model occurs when the electricity supply approaches near zero carbon and k_loss approaches the mechanical lower bound, while Rocket_share approaches zero. Under these conditions, the elevator channel yields low CO2e intensity and local proxies become trivial. However, this limit can only be approached if the space elevator capacity suffices for the required throughput and reliability.

The upper risk boundary occurs in high frequency rocket heavy regimes where local compliance pressures and upper atmosphere uncertainties simultaneously intensify. The literature indicates that sustained growth in launch rates can magnify ozone perturbations and radiative forcing within a decade scale [U1], which justifies caution even without complete monetization.

### 4.4.2 Actionable Recommendations

We recommend a compliance first hybrid strategy. Treat local proxies as gate constraints, and operate well below the launch cadence envelope through multi site dispersion and scheduling. Use rockets primarily as a supplemental channel that reduces timeline without forcing high per site intensity.

We recommend an electricity strategy for the space elevator. Reduce grid_factor via clean electricity procurement and port siting in low emission grid regions, and invest in transmission and conversion efficiency improvements that reduce k_loss. Under this model these levers directly reduce CO2e_SE,per_ton and increase the environmental advantage of the elevator channel.

We recommend a risk aware cap on rocket frequency. Even if NOx and noise proxies are satisfied, avoid strategies that rely on sustained escalation of rocket cadence, given upper atmosphere uncertainty and the literature indicated sensitivity to growth [U1, U2].

### 4.4.3 Limitations and Future Work

The model is limited by the operational boundary and by the use of proxies. Manufacturing, infrastructure buildout, and end of life impacts are excluded. Noise is represented by a launch intensity proxy informed by the DNL policy context rather than a physical propagation model. NOx is calibrated from one EA scenario and scaled linearly with launches, which is suitable for scenario comparison but should be refined with detailed propellant and engine cycle inventories for the specific mission architecture. Upper atmosphere impacts are treated as risk tiers rather than full quantified damages.

Future work should integrate site specific noise propagation models and receptor distributions, build a detailed emission inventory for the rocket architecture used for lunar cargo delivery, and extend the upper atmosphere module toward a quantitative uncertainty aware cost of risk representation.

## References

[Q2] This work. “Problem 2: Robust adjustment under stochastic operations”. File: workspace/q2_paper_en.md.

[N1] Federal Aviation Administration (FAA). “FAA History of Noise”. https://www.faa.gov/regulations_policies/policy_guidance/noise/history (accessed 2026-02-01).

[A1] US Environmental Protection Agency (EPA). “Who Has to Obtain a Title V Permit?”. https://www.epa.gov/title-v-operating-permits/who-has-obtain-title-v-permit (accessed 2026-02-01, last updated 2025-08-07).

[S1] Federal Aviation Administration (FAA). SpaceX Falcon Program Final Environmental Assessment and Finding of No Significant Impact (Final EA and FONSI). File: workspace/literature/SpaceX_Falcon_Program_Final_EA_and_FONSI.pdf.

[U1] Ryan, R. G., Marais, E. A., Balhatchet, C. J., and Eastham, S. D. (2022). “Impact of Rocket Launch and Space Debris Air Pollutant Emissions on Stratospheric Ozone and Global Climate”. Earth’s Future, 10(6): e2021EF002612. https://pmc.ncbi.nlm.nih.gov/articles/PMC9287058/ (accessed 2026-02-01).

[U2] Murphy, D. M., et al. (2023). “Metals from spacecraft reentry in stratospheric aerosol particles”. Proceedings of the National Academy of Sciences (PNAS). https://pubmed.ncbi.nlm.nih.gov/37844220/ (accessed 2026-02-01).

[G2] US Environmental Protection Agency (EPA). “Greenhouse Gas Equivalencies Calculator: Calculations and References”. Table 1 “Subregion Output Emission Rates (eGRID2022)” and “Electricity used (kilowatt-hours)”. https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references (accessed 2026-02-01).

[B1] J. S. R. Musings on Space Elevators (2019). https://homepages.abdn.ac.uk/nph120/astro/SpaceElevators.pdf (accessed 2026-02-01).
