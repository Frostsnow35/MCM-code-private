
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import minimize_scalar

# ==========================================
# 1. Constants & Parameters (Data Source: q1_data_sources.md)
# ==========================================

# Demand
TOTAL_MASS_GOAL = 100e6  # 100 million tons

# Time Value
DISCOUNT_RATE = 0.052  # 5.2% annual discount rate

# Space Elevator (SE) Parameters
SE_CAPEX = 0.0
SE_OM_COST_YEARLY = 1.6e9
SE_VARIABLE_COST = 570000 # $/ton (Earth->Apex + Apex->Moon)

SE_CAPACITY_TOTAL = 537000 # tons/year (Total for 3 harbours)

# Rocket Parameters
ROCKET_CAPACITY_PER_FLIGHT = 150 # tons
ROCKET_FLIGHTS_MAX_YEARLY = 10 * (365/3) # 10 sites, 3 days/launch
ROCKET_CAPACITY_YEARLY = ROCKET_FLIGHTS_MAX_YEARLY * ROCKET_CAPACITY_PER_FLIGHT # ~182,500 tons/year
ROCKET_VARIABLE_COST = 2000000 # $/ton

# ==========================================
# 2. NPV Model Function
# ==========================================

def calculate_npv(T_years):
    """
    Calculate the Net Present Value (NPV) of the total cost for a given project duration T.
    
    Logic:
    1. Determine annual throughput required: m_dot = Total / T
    2. Allocate mass to SE first (cheaper), then Rocket.
    3. Calculate annual costs (O&M + Variable SE + Variable Rocket).
    4. Discount annual costs to present value.
    5. Exclude initial SE CAPEX from cost accounting.
    """
    
    if T_years <= 0:
        return np.inf
        
    required_throughput = TOTAL_MASS_GOAL / T_years
    
    # Capacity Check
    max_throughput = SE_CAPACITY_TOTAL + ROCKET_CAPACITY_YEARLY
    if required_throughput > max_throughput:
        return np.inf # Infeasible
        
    # Mass Allocation
    mass_se_yearly = min(required_throughput, SE_CAPACITY_TOTAL)
    mass_rocket_yearly = max(0, required_throughput - mass_se_yearly)
    
    # Annual Cost Calculation
    # SE Costs
    cost_se_var_yearly = mass_se_yearly * SE_VARIABLE_COST
    cost_se_om_yearly = SE_OM_COST_YEARLY # Fixed annual cost
    
    # Rocket Costs
    cost_rocket_var_yearly = mass_rocket_yearly * ROCKET_VARIABLE_COST
    cost_rocket_om_yearly = 0.0
    
    total_annual_cost = (cost_se_var_yearly + cost_se_om_yearly + 
                         cost_rocket_var_yearly + cost_rocket_om_yearly)
    
    # NPV Calculation
    # NPV = CAPEX + Sum( Annual_Cost / (1+r)^t ) for t = 1 to T
    # Approximating continuous flow or end-of-year payments? Let's use end-of-year sum.
    
    # Handling fractional years? 
    # Let's use a discrete sum for full years and a partial for the last year, 
    # OR better: use the annuity formula for the integer part and simple discount for the remainder.
    # For simplicity in optimization, we can treat it as a continuous stream or sum over ceiling(T).
    # Let's use summation loop for clarity.
    
    npv_cost = 0.0
    
    # We can approximate the stream of costs.
    # Present Value of Annuity = P * [(1 - (1+r)^-n) / r]
    # Here n = T_years.
    
    pv_factor = (1 - (1 + DISCOUNT_RATE)**(-T_years)) / DISCOUNT_RATE
    npv_cost += total_annual_cost * pv_factor
    
    return npv_cost

# ==========================================
# 3. Optimization
# ==========================================

def optimize_timeline():
    # Bounds: 
    # Min time = Total Mass / Max Capacity
    min_time = TOTAL_MASS_GOAL / (SE_CAPACITY_TOTAL + ROCKET_CAPACITY_YEARLY)
    max_time = TOTAL_MASS_GOAL / SE_CAPACITY_TOTAL
    
    print(f"Searching for optimal T between {min_time:.2f} and {max_time:.2f} years...")
    
    res = minimize_scalar(calculate_npv, bounds=(min_time, max_time), method='bounded')
    
    if res.success:
        t_opt = res.x
        npv_min = res.fun
        
        # Breakdown of optimal solution
        req_throughput = TOTAL_MASS_GOAL / t_opt
        se_mass = min(req_throughput, SE_CAPACITY_TOTAL)
        rocket_mass = max(0, req_throughput - se_mass)
        
        se_share = se_mass / req_throughput
        rocket_share = rocket_mass / req_throughput
        
        print("-" * 30)
        print(f"OPTIMAL RESULTS (Discount Rate r={DISCOUNT_RATE*100}%)")
        print("-" * 30)
        print(f"Optimal Timeline (T): {t_opt:.2f} Years")
        print(f"Minimum NPV Cost:     ${npv_min/1e9:.2f} Billion")
        print(f"Throughput Rate:      {req_throughput/1e3:.2f} k-tons/year")
        print(f"  - Space Elevator:   {se_mass/1e3:.2f} k-tons/year ({se_share*100:.1f}%)")
        print(f"  - Rockets:          {rocket_mass/1e3:.2f} k-tons/year ({rocket_share*100:.1f}%)")
        print("-" * 30)
        
        return t_opt, npv_min
    else:
        print("Optimization failed.")
        return None

# ==========================================
# 4. NSGA-II Helpers
# ==========================================

def _fast_nondominated_sort(objs):
    n = len(objs)
    dominates = [[] for _ in range(n)]
    dominated_count = np.zeros(n, dtype=int)
    fronts = [[]]
    for p in range(n):
        for q in range(n):
            if p == q:
                continue
            p1, p2 = objs[p]
            q1, q2 = objs[q]
            p_dom_q = (p1 <= q1 and p2 <= q2) and (p1 < q1 or p2 < q2)
            q_dom_p = (q1 <= p1 and q2 <= p2) and (q1 < p1 or q2 < p2)
            if p_dom_q:
                dominates[p].append(q)
            elif q_dom_p:
                dominated_count[p] += 1
        if dominated_count[p] == 0:
            fronts[0].append(p)
    i = 0
    while fronts[i]:
        next_front = []
        for p in fronts[i]:
            for q in dominates[p]:
                dominated_count[q] -= 1
                if dominated_count[q] == 0:
                    next_front.append(q)
        i += 1
        fronts.append(next_front)
    return fronts[:-1]


def _crowding_distance(front_indices, objs):
    if not front_indices:
        return {}
    m = len(objs[0])
    distances = {idx: 0.0 for idx in front_indices}
    for k in range(m):
        sorted_idx = sorted(front_indices, key=lambda i: objs[i][k])
        distances[sorted_idx[0]] = float("inf")
        distances[sorted_idx[-1]] = float("inf")
        min_v = objs[sorted_idx[0]][k]
        max_v = objs[sorted_idx[-1]][k]
        denom = max_v - min_v
        if denom <= 0:
            continue
        for j in range(1, len(sorted_idx) - 1):
            prev_v = objs[sorted_idx[j - 1]][k]
            next_v = objs[sorted_idx[j + 1]][k]
            distances[sorted_idx[j]] += (next_v - prev_v) / denom
    return distances


def _tournament_select(rng, population, ranks, crowding, k=2):
    best = None
    for _ in range(k):
        idx = int(rng.integers(0, len(population)))
        if best is None:
            best = idx
            continue
        if ranks[idx] < ranks[best]:
            best = idx
        elif ranks[idx] == ranks[best]:
            if crowding.get(idx, 0.0) > crowding.get(best, 0.0):
                best = idx
    return population[best]


def _sbx_crossover(rng, x1, x2, eta=15.0):
    if x1 == x2:
        return x1, x2
    u = float(rng.random())
    if u <= 0.5:
        beta = (2.0 * u) ** (1.0 / (eta + 1.0))
    else:
        beta = (1.0 / (2.0 * (1.0 - u))) ** (1.0 / (eta + 1.0))
    c1 = 0.5 * ((1.0 + beta) * x1 + (1.0 - beta) * x2)
    c2 = 0.5 * ((1.0 - beta) * x1 + (1.0 + beta) * x2)
    return c1, c2


def _poly_mutation(rng, x, low, high, eta=20.0, p=0.1):
    if float(rng.random()) > p:
        return x
    if high <= low:
        return x
    delta1 = (x - low) / (high - low)
    delta2 = (high - x) / (high - low)
    u = float(rng.random())
    mut_pow = 1.0 / (eta + 1.0)
    if u < 0.5:
        xy = 1.0 - delta1
        val = 2.0 * u + (1.0 - 2.0 * u) * (xy ** (eta + 1.0))
        deltaq = (val ** mut_pow) - 1.0
    else:
        xy = 1.0 - delta2
        val = 2.0 * (1.0 - u) + 2.0 * (u - 0.5) * (xy ** (eta + 1.0))
        deltaq = 1.0 - (val ** mut_pow)
    x_new = x + deltaq * (high - low)
    return float(min(high, max(low, x_new)))


def nsga2_optimize_cost_time(
    seed=42,
    pop_size=120,
    generations=120,
    crossover_prob=0.9,
    mutation_prob=0.2,
):
    rng = np.random.default_rng(int(seed))
    t_min = TOTAL_MASS_GOAL / (SE_CAPACITY_TOTAL + ROCKET_CAPACITY_YEARLY)
    t_max = TOTAL_MASS_GOAL / SE_CAPACITY_TOTAL

    population = rng.uniform(t_min, t_max, size=int(pop_size)).astype(float).tolist()

    def evaluate(t):
        cost = float(calculate_npv(t))
        if not np.isfinite(cost):
            return float("inf"), float("inf")
        return cost, float(t)

    for _ in range(int(generations)):
        objs = [evaluate(x) for x in population]
        fronts = _fast_nondominated_sort(objs)
        ranks = np.zeros(len(population), dtype=int)
        crowding = {}
        for r, front in enumerate(fronts):
            for idx in front:
                ranks[idx] = r
            crowding.update(_crowding_distance(front, objs))

        offspring = []
        while len(offspring) < len(population):
            p1 = _tournament_select(rng, population, ranks, crowding)
            p2 = _tournament_select(rng, population, ranks, crowding)
            if float(rng.random()) < float(crossover_prob):
                c1, c2 = _sbx_crossover(rng, p1, p2, eta=15.0)
            else:
                c1, c2 = float(p1), float(p2)
            c1 = _poly_mutation(rng, float(c1), t_min, t_max, eta=20.0, p=float(mutation_prob))
            c2 = _poly_mutation(rng, float(c2), t_min, t_max, eta=20.0, p=float(mutation_prob))
            offspring.append(float(min(t_max, max(t_min, c1))))
            if len(offspring) < len(population):
                offspring.append(float(min(t_max, max(t_min, c2))))

        combined = population + offspring
        combined_objs = [evaluate(x) for x in combined]
        combined_fronts = _fast_nondominated_sort(combined_objs)

        next_population = []
        for front in combined_fronts:
            if len(next_population) + len(front) <= pop_size:
                next_population.extend([combined[i] for i in front])
            else:
                cd = _crowding_distance(front, combined_objs)
                sorted_front = sorted(front, key=lambda i: cd.get(i, 0.0), reverse=True)
                remaining = int(pop_size - len(next_population))
                next_population.extend([combined[i] for i in sorted_front[:remaining]])
                break
        population = next_population

    final_objs = [evaluate(x) for x in population]
    fronts = _fast_nondominated_sort(final_objs)
    pareto_idx = fronts[0] if fronts else list(range(len(population)))

    rows = []
    for i in pareto_idx:
        t = float(population[i])
        req = TOTAL_MASS_GOAL / t
        se_mass = min(req, SE_CAPACITY_TOTAL)
        rocket_mass = max(0.0, req - se_mass)
        rocket_share = 0.0 if req <= 0 else rocket_mass / req
        rows.append(
            {
                "T_years": t,
                "NPV_cost_usd": float(final_objs[i][0]),
                "Throughput_tpy": float(req),
                "SE_tpy": float(se_mass),
                "Rocket_tpy": float(rocket_mass),
                "Rocket_share": float(rocket_share),
            }
        )

    rows = sorted(rows, key=lambda r: r["T_years"])
    uniq = {}
    for r in rows:
        key = round(float(r["T_years"]), 6)
        if key not in uniq or float(r["NPV_cost_usd"]) < float(uniq[key]["NPV_cost_usd"]):
            uniq[key] = r
    return sorted(uniq.values(), key=lambda r: r["T_years"])


def pick_knee_point(pareto_rows):
    if not pareto_rows:
        return None
    ts = np.array([r["T_years"] for r in pareto_rows], dtype=float)
    cs = np.array([r["NPV_cost_usd"] for r in pareto_rows], dtype=float)
    t_min, t_max = float(ts.min()), float(ts.max())
    c_min, c_max = float(cs.min()), float(cs.max())
    if t_max <= t_min or c_max <= c_min:
        return pareto_rows[len(pareto_rows) // 2]
    x = (ts - t_min) / (t_max - t_min)
    y = (cs - c_min) / (c_max - c_min)
    ax, ay = x[0], y[0]
    bx, by = x[-1], y[-1]
    denom = np.hypot(bx - ax, by - ay)
    if denom <= 0:
        return pareto_rows[len(pareto_rows) // 2]
    dist = np.abs((by - ay) * x - (bx - ax) * y + bx * ay - by * ax) / denom
    k = int(dist.argmax())
    return pareto_rows[k]


def run_nsga2_and_export(
    out_csv_path="workspace/q1_nsga2_pareto.csv",
    out_png_path="workspace/q1_nsga2_pareto.png",
    seed=42,
    pop_size=120,
    generations=120,
):
    pareto = nsga2_optimize_cost_time(seed=seed, pop_size=pop_size, generations=generations)
    knee = pick_knee_point(pareto)

    saved_csv = False
    try:
        import pandas as pd

        pd.DataFrame(pareto).to_csv(out_csv_path, index=False)
        saved_csv = True
    except Exception:
        saved_csv = False

    if not saved_csv:
        import csv

        if pareto:
            with open(out_csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(pareto[0].keys()))
                writer.writeheader()
                writer.writerows(pareto)
            saved_csv = True

    if saved_csv:
        print(f"Saved {out_csv_path}")

    ts = np.array([r["T_years"] for r in pareto], dtype=float)
    cs = np.array([r["NPV_cost_usd"] for r in pareto], dtype=float) / 1e9
    rs = np.array([r["Rocket_share"] for r in pareto], dtype=float)

    plt.figure(figsize=(10, 6))
    sc = plt.scatter(ts, cs, c=rs, cmap="viridis", s=22, alpha=0.9)
    plt.xlabel("Project Duration (Years)")
    plt.ylabel("NPV Cost (Billion USD)")
    plt.title(f"NSGA-II Pareto Front: Min NPV Cost vs Min Time (r={DISCOUNT_RATE*100}%)")
    plt.grid(True, alpha=0.3)
    cbar = plt.colorbar(sc)
    cbar.set_label("Rocket Share")
    if knee is not None:
        plt.scatter([knee['T_years']], [knee['NPV_cost_usd'] / 1e9], color="red", s=70, zorder=5)
        plt.annotate(
            f"Knee: T={knee['T_years']:.1f}y",
            xy=(knee["T_years"], knee["NPV_cost_usd"] / 1e9),
            xytext=(knee["T_years"] + 5, knee["NPV_cost_usd"] / 1e9),
        )
    plt.savefig(out_png_path)
    print(f"Saved {out_png_path}")
    return pareto, knee


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--run-nsga2", action="store_true")
    parser.add_argument("--nsga2-seed", type=int, default=42)
    parser.add_argument("--nsga2-pop", type=int, default=120)
    parser.add_argument("--nsga2-gen", type=int, default=120)
    args = parser.parse_args()

    optimize_timeline()
    if args.run_nsga2:
        run_nsga2_and_export(seed=args.nsga2_seed, pop_size=args.nsga2_pop, generations=args.nsga2_gen)
