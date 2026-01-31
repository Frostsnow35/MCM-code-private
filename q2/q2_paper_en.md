# Problem 2. Stochastic Operations and Robust Adjustment of the Combined Strategy

## 2.1 Problem Restatement and Objective

Problem 1 derived the cost NPV versus timeline trade off frontier under perfect operations and recommended a combined strategy at the knee point, with baseline planned duration T_0 about 160.84 years and a rocket mass share about 13.63 percent. Problem 2 performs a robustness adjustment around this single baseline combined plan. We introduce annual operational uncertainty, propagate it to the distributions of completion time and discounted cost, and then revise the planned duration and the rocket overbooking level to control tail risk.

This task targets decision ready reporting under uncertainty. High confidence completion statements must be derived from distributions, not only from unconditional means. Meanwhile, the rocket side can hedge delivery shortfalls by increasing planned attempt counts, but this introduces additional attempted launch costs and scrub losses, making the upper tail of cost NPV heavier. Therefore, the response must explain which operational mechanisms create tail risk and how small planning layer adjustments reduce that tail risk while keeping the Problem 1 accounting boundary intact.

We separate planning from operations. The planning layer defines an executable yearly cadence for the combined modes. The operational layer injects weather dependent launch authorization decisions, conditional launch success, and space elevator availability, turning a single plan into a distribution of outcomes. The goal is to output a robustly adjusted (T, beta) near the Problem 1 knee point with interpretable tail risk benefits, without modifying the accounting boundary and baseline parameter system established in Problem 1.

## 2.2 Planning Baseline Consistent with Problem 1

We preserve the symbol system and the accounting boundary used in Problem 1. Let M be the total mass requirement and r be the annual discount rate. Let c_SE be the nominal annual capacity of the space elevator system and c_R be the nominal annual capacity of direct rockets under cadence constraints. Let u_SE and u_R be variable transportation costs per ton, and let O_SE be the annual space elevator O and M cost. These baseline magnitudes are inherited from Problem 1 and are anchored by engineering and cost references such as the NIAC space elevator report [B1].

For a planned timeline T, the baseline steady throughput requirement is Q(T) = M/T. Under the same minimal cost allocation rule as Problem 1, planned annual allocations are

$$
q_{SE}(T) = min(Q(T), c_{SE}), \qquad q_{R}(T) = max(0, Q(T) - q_{SE}(T)).
$$

Problem 2 prevents degeneration into a single mode, so we require both q_SE(T) and q_R(T) to remain positive during the search. The planned rocket flight count per year is derived from planned rocket throughput and payload per flight. To hedge against weather driven launch scrubs, we allow a rocket overbooking factor beta that scales the planned yearly flight count by beta. Increasing beta typically reduces schedule tail risk by adding attempts, while increasing cost tail risk through more attempted launches, which creates the core trade off of the robust adjustment.

## 2.3 Assumption Register and Traceability

We use assumption IDs to lock the modeling boundary and keep the narrative consistent with implementation.

A1 Accounting boundary consistency. We keep the same boundary as Problem 1, including O_SE and excluding space elevator construction CAPEX. Implementation hook: q2_monte_carlo_joint.py:calculate_npv and the cost terms in _simulate_one_trial.  
A2 Annual time step. The delivery process is simulated in yearly steps with end of year discounting. Implementation hook: year loop and discounting in q2_monte_carlo_joint.py:_simulate_one_trial.  
A3 Planned steady throughput. For a target T we plan constant yearly allocations q_SE(T) and a planned rocket cadence, then simulate realized deliveries under stochastic operations. Implementation hook: q2_monte_carlo_joint.py:_planned_annual_allocation and run_monte_carlo_joint.  
A4 Rocket operations uncertainty. Each planned rocket flight attempts with probability p_go and succeeds with conditional probability p_success. p_go aggregates weather and launch commit constraints informed by public launch commit criteria references [C1, C2, C3]. Implementation hook: two stage binomial draws in q2_monte_carlo_joint.py:_simulate_one_trial.  
A5 Space elevator availability uncertainty. Each year the delivered fraction of planned elevator throughput is an availability factor drawn from a truncated normal distribution with mean mu_SE and standard deviation sigma_SE, clamped to [0, 1]. Implementation hook: normal draw and clamp in q2_monte_carlo_joint.py:_simulate_one_trial.  
A6 Cable disturbance derating. A cable disturbance factor k multiplies yearly elevator availability with a_y_eff = a_y * k. The k value is computed by our cable disturbance assessment and used here as a scenario input, with k = 0.92 in this section. Implementation hook: Q2StochasticParams.cable_disturb_k and its use in q2_monte_carlo_joint.py:_simulate_one_trial.  
A7 Risk metric. We evaluate tail risk using CVaR at level alpha for both completion time and cost NPV [C4]. Implementation hook: CVaR summaries computed from Monte Carlo samples.  
A8 Strategy adjustment scope. We adjust only the combined strategy near the Problem 1 knee point baseline to avoid re solving Problem 1. Implementation hook: local search band around T_0 in q2_monte_carlo_joint.py.

## 2.4 Stochastic Operational Model

### 2.4.1 Space Elevator Channel

Let planned yearly space elevator throughput be q_SE. For year y, we draw an availability a_y from a truncated normal distribution with mean mu_SE and standard deviation sigma_SE, clamped to [0, 1]. We then apply any optional year specific derating multiplier and the cable disturbance factor k, yielding an effective availability a_y_eff in [0, 1]. Yearly delivered mass from the space elevator is

$$
m_{SE,y} = q_{SE} \cdot a_{y,eff}.
$$

#### 2.4.1.1 Estimating the Cable Disturbance Factor k

Problem 2 evaluates operational risk under a specified disturbance scenario and performs small planning layer adjustments around the Problem 1 baseline. To keep the modeling split consistent, we estimate k in a separate cable disturbance assessment module and treat its output as an exogenous input in the operations layer. Under the scenario considered here, this assessment yields k = 0.92, which uniformly derates yearly elevator availability from a_y to a_y_eff.

This reduction compresses complex disturbance mechanisms into a single annual availability modifier, which keeps the stochastic propagation and the robust adjustment comparable across strategies under the same scenario. If a year by year derating multiplier dataset is available, we estimate a k like summary as the mean multiplier and expose it via the command line option --estimate-k-csv in workspace/q2_monte_carlo_joint.py. Uncertainty about k itself is deferred to scenario comparison and sensitivity analysis rather than mixed into the robust search.

### 2.4.2 Rocket Channel

Let planned yearly rocket flights be F. For year y, the number of attempted flights is a binomial random variable A_y ~ Binomial(F, p_go). Given attempted flights, the number of successful flights is S_y ~ Binomial(A_y, p_success). With payload per flight m_R, yearly delivered mass from rockets is

$$
m_{R,y} = S_y \cdot m_R.
$$

### 2.4.3 Delivery Accumulation and Completion Time

Let R_y be the remaining mass requirement at the beginning of year y, with R_1 = M. After yearly deliveries, we update

$$
R_{y+1} = max(0, R_y - m_{SE,y} - m_{R,y}).
$$

We define the completion year Y as the smallest integer satisfying R_{Y+1} = 0. This definition forces completion time and cost to be generated from the same operational trajectory, keeping uncertainty strictly in the operations layer.

### 2.4.4 Cost NPV under Stochastic Realizations

In each year, variable costs accrue on realized delivered mass. Space elevator O and M cost O_SE accrues every year until completion. Rocket variable cost is charged on attempted flights, and scrubs can be penalized by a scrub cost factor if desired. Using end of year discounting consistent with Problem 1, the discounted cost accumulated through completion year Y is

$$
NPV_{cost} = sum_{y=1}^{Y} annual_cost_y / (1+r)^y.
$$

## 2.5 Risk Summary Metrics

For a candidate strategy (T, beta), we run N independent Monte Carlo trials, each simulating annual deliveries until total delivered mass reaches M. The outputs are empirical distributions of completion time and NPV_cost. We report percentiles and CVaR. Percentiles support probability guarantee statements. CVaR_alpha summarizes the mean loss in the upper tail beyond the alpha quantile, CVaR_alpha(X) = E[X | X >= VaR_alpha(X)], which makes it suitable as a robust selection objective under extreme scenarios [C4].

## 2.6 Bi Objective Robust Adjustment

We perform a local search around the Problem 1 knee point baseline. We sample candidate T values within a 15 percent band around T_0, enforce combined mode feasibility, and sample beta within a feasible range. For each candidate, we compute two objectives, CVaR_alpha of completion time and CVaR_alpha of NPV_cost.

We compute the Pareto frontier in this two dimensional risk space and select one executable solution using a knee point rule. The selected point maximizes the perpendicular distance to the line segment connecting the two extreme frontier endpoints, which produces a geometry based compromise without manually assigning subjective weights.

![Strategy Pareto frontier under CVaR risks](final_strategy_pareto.png)

*Figure 1: Pareto frontier of candidate strategies under (time CVaR, cost CVaR). The highlighted knee point is selected as the robust compromise. File: final_strategy_pareto.png.*

## 2.7 Results under k = 0.92

We use the Problem 1 knee point timeline as the baseline input, T_0 about 160.84 years. The cable disturbance assessment yields k = 0.92, which we use as a multiplicative adjustment on annual elevator availability. We evaluate stochastic operations with p_go = 0.85, p_success = 0.98, mu_SE = 0.95, sigma_SE = 0.02, and alpha = 0.95. In the robust search, candidate T values are sampled within a 15 percent band around T_0 and candidates are restricted to combined mode feasibility.

In this formulation, T is a planning layer commitment that determines yearly planned allocations and rocket cadence, while the realized completion year Y is an operational layer outcome. Due to stochastic availability and launch uncertainty, Y typically exceeds T. Robust adjustment does not target Y mean equal to T. It instead translates uncertainty into tail commitments, such as an upper bound at a specified confidence level and the cost trade off required to achieve that bound.

The knee point rule selects a robust compromise at T about 160.47 years with rocket overbooking factor beta about 1.222. Under 2000 Monte Carlo trials, the completion time mean is about 180.00 years, P95 is 180 years, and CVaR_0.95 is about 180.013 years. The cost NPV mean is about 8621.32 BUSD, P95 is about 8652.26 BUSD, and CVaR_0.95 is about 8659.81 BUSD, where BUSD denotes 10^9 USD. A bootstrap check with 600 resamples yields a 95 percent interval of about [8650.39, 8654.34] BUSD for cost P95, [8658.05, 8661.33] BUSD for cost CVaR_0.95, and [180.0086, 180.0187] years for time CVaR_0.95, supporting numerical stability at this trial count.

Completion time and cost NPV show negative dependence with correlation about minus 0.18. This pattern follows from the coupling between stochastic operations and the accounting structure. Longer completion typically corresponds to lower elevator effective availability and fewer rocket attempts in realized years, which reduces variable costs charged on delivered mass and attempted flights. At the same time, longer completion accumulates more annual O and M costs, while discounting reduces the present value of later payments. As a result, NPV versus completion time can show weak negative association across stochastic trajectories, motivating interpretation via the joint distribution.

![Joint risk map of completion time vs NPV cost](final_strategy_joint.png)

*Figure 2: Joint risk map of realized completion time and cost NPV under the robust knee point strategy. The negative dependence reflects the combined effect of recurring O and M, variable cost fluctuations, and discounting across stochastic trajectories. File: final_strategy_joint.png.*

The joint cloud concentrates near Y around 180 years and forms discrete vertical bands because completion time is recorded as an integer year under an annual time step. The spread along the cost axis is visibly larger than along the time axis, indicating that under this strategy schedule tail is tightly controlled while cost uncertainty remains non trivial and must be reported explicitly.

![Marginal distributions and tail percentiles](final_strategy_marginals.png)

*Figure 3: Marginal distributions of completion time and cost NPV, with tail percentiles used for risk reporting. File: final_strategy_marginals.png.*

The completion time ECDF shows a sharp jump near 180 years, so P95 and CVaR_0.95 are close and support a compact schedule guarantee statement. The cost ECDF exhibits a smoother upper tail with a visible gap between P95 and CVaR_0.95, so cost tail reporting should use both percentile and CVaR to avoid understating tail heaviness.

## 2.8 Interim Conclusion for Problem 2

Problem 2 converts the perfect operations combined strategy from Problem 1 into an annual stochastic operations model and quantifies uncertainty induced schedule and cost tail risks. Under k = 0.92, the robust adjustment makes a small planning layer revision and introduces rocket overbooking to hedge against weather driven launch scrubs and conditional failures, producing a knee point compromise in the two dimensional tail risk space. This yields an actionable revision rule while preserving the accounting boundary and baseline parameter system from Problem 1.

## References Used in Problem 2

[B1] Edwards, B. C. The Space Elevator: NIAC Phase II Final Report. NASA Institute for Advanced Concepts (NIAC), 2003.  
[C1] NASA Kennedy Space Center. Space Shuttle Weather Launch Commit Criteria and KSC Weather Operations (Weather-07R).  
[C2] Roeder, W. P., and T. M. McNamara. A Survey of the Lightning Launch Commit Criteria. AMS Annual Meeting, 2006.  
[C3] Gardner, S., White, E., Langhals, B., McNamara, T., Roeder, W., and Thal Jr, A. E. A Field Mill Proxy Climatology for the Lightning Launch Commit Criteria at Cape Canaveral Air Force Station and NASA Kennedy Space Center. arXiv:2403.07016, 2024.  
[C4] Rockafellar, R. T., and Uryasev, S. Optimization of Conditional Value at Risk. Journal of Risk, 2000.
