import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")  # 强制使用非交互式后端，确保在无显示器服务器上不报错
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize_scalar

TOTAL_MASS_GOAL = 100e6
DISCOUNT_RATE = 0.052

SE_CAPEX = 0.0
SE_OM_COST_YEARLY = 1.6e9
SE_VARIABLE_COST = 570000
SE_CAPACITY_TOTAL = 537000

ROCKET_CAPACITY_PER_FLIGHT = 150
ROCKET_FLIGHTS_MAX_YEARLY = 10 * (365 / 3)
ROCKET_CAPACITY_YEARLY = ROCKET_FLIGHTS_MAX_YEARLY * ROCKET_CAPACITY_PER_FLIGHT
ROCKET_VARIABLE_COST = 2000000


def calculate_npv(t_years: float) -> float:
    if t_years <= 0:
        return float("inf")

    required_throughput = float(TOTAL_MASS_GOAL) / float(t_years)
    max_throughput = float(SE_CAPACITY_TOTAL) + float(ROCKET_CAPACITY_YEARLY)
    if required_throughput > max_throughput:
        return float("inf")

    mass_se_yearly = float(min(required_throughput, float(SE_CAPACITY_TOTAL)))
    mass_rocket_yearly = float(max(0.0, required_throughput - mass_se_yearly))

    cost_se_var_yearly = float(mass_se_yearly) * float(SE_VARIABLE_COST)
    cost_se_om_yearly = float(SE_OM_COST_YEARLY)

    cost_rocket_var_yearly = float(mass_rocket_yearly) * float(ROCKET_VARIABLE_COST)

    total_annual_cost = float(cost_se_var_yearly + cost_se_om_yearly + cost_rocket_var_yearly)
    pv_factor = (1.0 - float((1.0 + float(DISCOUNT_RATE)) ** (-float(t_years)))) / float(DISCOUNT_RATE)
    return float(total_annual_cost * pv_factor)


@dataclass(frozen=True)
class Q2StochasticParams:
    p_go: float
    p_success: float
    se_availability_mean: float
    se_availability_sigma: float
    scrub_cost_factor: float
    cable_disturb_k: float


@dataclass(frozen=True)
class Q2Strategy:
    target_t_years: float
    rocket_overbook_factor: float


def _clamp(x: float, low: float, high: float) -> float:
    return float(min(high, max(low, x)))


def _compute_q1_optimal_t() -> float:
    t_min = TOTAL_MASS_GOAL / (SE_CAPACITY_TOTAL + ROCKET_CAPACITY_YEARLY)
    t_max = TOTAL_MASS_GOAL / SE_CAPACITY_TOTAL
    res = minimize_scalar(calculate_npv, bounds=(t_min, t_max), method="bounded")
    if not bool(res.success) or not np.isfinite(float(res.x)):
        raise RuntimeError("Failed to compute Q1 optimal timeline.")
    return float(res.x)


def _planned_annual_allocation(target_t_years: float, rocket_overbook_factor: float) -> Tuple[float, float, int]:
    if target_t_years <= 0:
        raise ValueError("target_t_years must be > 0.")
    if rocket_overbook_factor <= 0:
        raise ValueError("rocket_overbook_factor must be > 0.")
    required_throughput = TOTAL_MASS_GOAL / float(target_t_years)
    max_throughput = SE_CAPACITY_TOTAL + ROCKET_CAPACITY_YEARLY
    if required_throughput > max_throughput:
        raise ValueError("Target T is infeasible under nominal capacities.")

    planned_se_tpy = float(min(required_throughput, SE_CAPACITY_TOTAL))
    planned_rocket_tpy = float(max(0.0, required_throughput - planned_se_tpy))
    planned_flights_base = int(math.ceil(planned_rocket_tpy / float(ROCKET_CAPACITY_PER_FLIGHT))) if planned_rocket_tpy > 0 else 0
    planned_flights = int(math.ceil(float(planned_flights_base) * float(rocket_overbook_factor)))
    planned_flights = int(min(planned_flights, int(round(float(ROCKET_FLIGHTS_MAX_YEARLY)))))
    return planned_se_tpy, planned_rocket_tpy, planned_flights


def load_yearly_multiplier_csv(csv_path: Optional[str]) -> Optional[Dict[int, float]]:
    if csv_path is None:
        return None
    p = Path(csv_path)
    if not p.exists():
        print(f"Warning: CSV not found at {p}, skipping derate logic.")
        return None

    out: Dict[int, float] = {}
    with p.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header.")
        if "year" not in reader.fieldnames or "multiplier" not in reader.fieldnames:
            raise ValueError("CSV must contain headers: year,multiplier")
        for row in reader:
            y = int(float(row["year"]))
            m = float(row["multiplier"])
            out[int(y)] = float(m)
    return out if out else None


def _simulate_one_trial(
    planned_se_tpy: float,
    planned_flights: int,
    params: Q2StochasticParams,
    rng: np.random.Generator,
    max_years: int,
    se_derate_by_year: Optional[Dict[int, float]] = None,
) -> Tuple[int, float]:
    delivered = 0.0
    npv_cost = 0.0

    for year in range(1, int(max_years) + 1):
        remaining = float(TOTAL_MASS_GOAL - delivered)
        if remaining <= 0.0:
            return year - 1, float(npv_cost)

        se_avail = float(rng.normal(params.se_availability_mean, params.se_availability_sigma))
        se_avail = _clamp(se_avail, 0.0, 1.0)
        if se_derate_by_year is not None:
            extra = float(se_derate_by_year.get(int(year), 1.0))
            se_avail = _clamp(se_avail * extra, 0.0, 1.0)
        se_avail = _clamp(se_avail * float(params.cable_disturb_k), 0.0, 1.0)
        se_delivered = float(planned_se_tpy * se_avail)

        attempted = int(rng.binomial(int(planned_flights), float(params.p_go))) if planned_flights > 0 else 0
        successes = int(rng.binomial(int(attempted), float(params.p_success))) if attempted > 0 else 0
        rocket_delivered = float(successes) * float(ROCKET_CAPACITY_PER_FLIGHT)

        year_delivered = float(min(remaining, se_delivered + rocket_delivered))
        delivered += year_delivered

        se_var_cost = float(se_delivered * SE_VARIABLE_COST)
        se_om_cost = float(SE_OM_COST_YEARLY)

        rocket_attempted_mass = float(attempted) * float(ROCKET_CAPACITY_PER_FLIGHT)
        rocket_var_cost = float(rocket_attempted_mass * ROCKET_VARIABLE_COST)
        rocket_scrub_mass = float(max(0, planned_flights - attempted)) * float(ROCKET_CAPACITY_PER_FLIGHT)
        rocket_scrub_cost = float(rocket_scrub_mass * ROCKET_VARIABLE_COST * params.scrub_cost_factor)

        annual_cost = float(se_var_cost + se_om_cost + rocket_var_cost + rocket_scrub_cost)
        npv_cost += annual_cost / float((1.0 + DISCOUNT_RATE) ** year)

        if delivered >= TOTAL_MASS_GOAL:
            return year, float(npv_cost)

    raise RuntimeError("Simulation exceeded max_years without completing delivery.")


def run_monte_carlo_joint(
    target_t_years: float,
    rocket_overbook_factor: float,
    trials: int,
    seed: int,
    params: Q2StochasticParams,
    max_years: int,
    se_derate_by_year: Optional[Dict[int, float]] = None,
) -> dict:
    planned_se_tpy, _, planned_flights = _planned_annual_allocation(float(target_t_years), float(rocket_overbook_factor))
    rng = np.random.default_rng(int(seed))

    years = np.zeros(int(trials), dtype=int)
    npv = np.zeros(int(trials), dtype=float)

    for i in range(int(trials)):
        y, c = _simulate_one_trial(planned_se_tpy, planned_flights, params, rng, int(max_years), se_derate_by_year=se_derate_by_year)
        years[i] = int(y)
        npv[i] = float(c)

    return {
        "target_t_years": float(target_t_years),
        "rocket_overbook_factor": float(rocket_overbook_factor),
        "planned_se_tpy": float(planned_se_tpy),
        "planned_flights_per_year": int(planned_flights),
        "years": years,
        "npv": npv,
    }


def _risk_summary(x: np.ndarray, percentiles: Tuple[int, ...] = (50, 90, 95, 99)) -> dict:
    x = np.asarray(x)
    out = {
        "mean": float(np.mean(x)),
        "std": float(np.std(x)),
        "min": float(np.min(x)),
        "max": float(np.max(x)),
    }
    for p in percentiles:
        out[f"p{int(p)}"] = float(np.percentile(x, float(p)))
    return out


def _set_plot_style() -> None:
    # 优先尝试新版样式名，失败则尝试旧版，最后保底
    for style in ["seaborn-v0_8-whitegrid", "seaborn-whitegrid", "ggplot", "bmh"]:
        try:
            plt.style.use(style)
            return
        except Exception:
            continue


def _density_contour_levels_from_hist(hist: np.ndarray, probs: Tuple[float, ...]) -> List[float]:
    h = np.asarray(hist, dtype=float)
    total = float(np.sum(h))
    if total <= 0:
        return []
    flat = h.ravel()
    order = np.argsort(flat)[::-1]
    sorted_vals = flat[order]
    cum = np.cumsum(sorted_vals) / total
    levels: List[float] = []
    for p in probs:
        idx = int(np.searchsorted(cum, float(p), side="left"))
        idx = min(max(idx, 0), len(sorted_vals) - 1)
        levels.append(float(sorted_vals[idx]))
    levels = sorted(set([lv for lv in levels if lv > 0.0]))
    return levels


def save_joint_plot(
    years: np.ndarray,
    npv: np.ndarray,
    target_t_years: float,
    target_npv: float,
    out_png_path: str,
) -> None:
    from matplotlib.colors import LogNorm
    from mpl_toolkits.axes_grid1.inset_locator import inset_axes

    _set_plot_style()

    y = np.asarray(years, dtype=float)
    c = np.asarray(npv, dtype=float) / 1e9

    y_p50 = float(np.percentile(y, 50))
    y_p90 = float(np.percentile(y, 90))
    y_p95 = float(np.percentile(y, 95))
    c_p50 = float(np.percentile(c, 50))
    c_p90 = float(np.percentile(c, 90))
    c_p95 = float(np.percentile(c, 95))

    y_mean = float(np.mean(y))
    c_mean = float(np.mean(c))
    corr = float(np.corrcoef(y, c)[0, 1]) if len(y) > 1 else float("nan")

    fig, ax = plt.subplots(figsize=(11.5, 7.2), constrained_layout=True)

    hb = ax.hexbin(
        y,
        c,
        gridsize=55,
        cmap="magma",
        mincnt=1,
        norm=LogNorm(),
    )
    cb = fig.colorbar(hb, ax=ax)
    cb.set_label("Log Frequency")

    y_bins = int(min(60, max(25, round(math.sqrt(len(y)) * 1.3))))
    c_bins = int(min(60, max(25, round(math.sqrt(len(c)) * 1.3))))
    hist2d, y_edges, c_edges = np.histogram2d(y, c, bins=(y_bins, c_bins))
    y_centers = (y_edges[:-1] + y_edges[1:]) / 2.0
    c_centers = (c_edges[:-1] + c_edges[1:]) / 2.0
    Yc, Cc = np.meshgrid(y_centers, c_centers, indexing="ij")
    levels = _density_contour_levels_from_hist(hist2d, probs=(0.5, 0.8, 0.95))
    if levels:
        ax.contour(
            Yc,
            Cc,
            hist2d,
            levels=levels,
            colors=["#00D5FF", "#A7FF83", "#FFD700"][: len(levels)],
            linewidths=1.2,
            alpha=0.95,
        )

    ax.axvline(y_p90, color="#00D5FF", linewidth=1.2, alpha=0.85)
    ax.axvline(y_p95, color="#FFD700", linewidth=1.2, alpha=0.95)
    ax.axhline(c_p90, color="#00D5FF", linewidth=1.2, alpha=0.85)
    ax.axhline(c_p95, color="#FFD700", linewidth=1.2, alpha=0.95)

    y_min, y_max = float(np.min(y)), float(np.max(y))
    c_min, c_max = float(np.min(c)), float(np.max(c))
    ax.fill_betweenx([c_p95, c_max], y_p95, y_max, color="#FFD700", alpha=0.12)

    ax.scatter([float(target_t_years)], [float(target_npv) / 1e9], color="#00E5FF", marker="*", s=240, edgecolors="black", linewidths=0.6, zorder=10)
    ax.scatter([y_mean], [c_mean], color="white", marker="o", s=55, edgecolors="black", linewidths=0.6, zorder=10)
    ax.scatter([y_p50], [c_p50], color="none", marker="s", s=70, edgecolors="white", linewidths=1.0, zorder=10)

    ax.set_xlabel("Project Duration (Years)")
    ax.set_ylabel("NPV Cost (Billion USD)")
    ax.set_title("Q2 Monte Carlo: Joint Risk Map (Timeline vs NPV)")
    ax.set_xlim(y_min, y_max)
    ax.set_ylim(c_min, c_max)

    annotation = (
        f"Deterministic T={target_t_years:.1f}y\n"
        f"Mean(T,NPV)=({y_mean:.1f}y, {c_mean:.1f}B)\n"
        f"P95(T,NPV)=({y_p95:.1f}y, {c_p95:.1f}B)\n"
        f"Corr(T,NPV)={corr:.2f}"
    )
    ax.text(
        0.02,
        0.98,
        annotation,
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=10,
        bbox={"boxstyle": "round", "facecolor": "black", "alpha": 0.35, "edgecolor": "none"},
        color="white",
    )

    axins = inset_axes(ax, width="34%", height="34%", loc="lower right", borderpad=1.0)
    mask_tail = (y >= y_p95) & (c >= c_p95)
    if np.any(mask_tail):
        axins.scatter(y[mask_tail], c[mask_tail], s=10, c="#FFD700", alpha=0.8, edgecolors="none")
        axins.set_title("P95 Tail (Both)", fontsize=9)
        axins.grid(True, alpha=0.2)
        x0 = float(np.min(y[mask_tail]))
        x1 = float(np.max(y[mask_tail]))
        y0 = float(np.min(c[mask_tail]))
        y1 = float(np.max(c[mask_tail]))
        if x1 <= x0:
            x0 -= 0.5
            x1 += 0.5
        if y1 <= y0:
            y0 -= 0.5
            y1 += 0.5
        axins.set_xlim(x0, x1)
        axins.set_ylim(y0, y1)
    else:
        axins.text(0.5, 0.5, "No samples\nin P95 tail", ha="center", va="center", transform=axins.transAxes, fontsize=9)
        axins.set_xticks([])
        axins.set_yticks([])

    # 确保输出目录存在
    out_path = Path(out_png_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=200)
    plt.close(fig)


def save_marginals(
    years: np.ndarray,
    npv: np.ndarray,
    out_png_path: str,
) -> None:
    _set_plot_style()

    y = np.asarray(years, dtype=float)
    c = np.asarray(npv, dtype=float) / 1e9

    y_p50 = float(np.percentile(y, 50))
    y_p90 = float(np.percentile(y, 90))
    y_p95 = float(np.percentile(y, 95))
    c_p50 = float(np.percentile(c, 50))
    c_p90 = float(np.percentile(c, 90))
    c_p95 = float(np.percentile(c, 95))

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 7.2), gridspec_kw={"height_ratios": [2.0, 1.35]})

    ax_y_hist = axes[0, 0]
    ax_c_hist = axes[0, 1]
    ax_y_ecdf = axes[1, 0]
    ax_c_ecdf = axes[1, 1]

    ax_y_hist.hist(y, bins=35, color="#4C78A8", alpha=0.9)
    ax_y_hist.axvline(y_p50, color="white", linewidth=1.4)
    ax_y_hist.axvline(y_p90, color="#00D5FF", linewidth=1.4)
    ax_y_hist.axvline(y_p95, color="#FFD700", linewidth=1.6)
    ax_y_hist.set_title("Timeline (Histogram)")
    ax_y_hist.set_xlabel("Years")
    ax_y_hist.set_ylabel("Count")

    ax_c_hist.hist(c, bins=35, color="#F58518", alpha=0.9)
    ax_c_hist.axvline(c_p50, color="white", linewidth=1.4)
    ax_c_hist.axvline(c_p90, color="#00D5FF", linewidth=1.4)
    ax_c_hist.axvline(c_p95, color="#FFD700", linewidth=1.6)
    ax_c_hist.set_title("NPV (Histogram)")
    ax_c_hist.set_xlabel("Billion USD")
    ax_c_hist.set_ylabel("Count")

    y_sorted = np.sort(y)
    c_sorted = np.sort(c)
    p = (np.arange(1, len(y_sorted) + 1) / float(len(y_sorted))) if len(y_sorted) > 0 else np.array([])

    ax_y_ecdf.plot(y_sorted, p, color="#4C78A8", linewidth=2.0)
    ax_y_ecdf.axvline(y_p50, color="white", linewidth=1.4)
    ax_y_ecdf.axvline(y_p90, color="#00D5FF", linewidth=1.4)
    ax_y_ecdf.axvline(y_p95, color="#FFD700", linewidth=1.6)
    ax_y_ecdf.set_title("Timeline (ECDF)")
    ax_y_ecdf.set_xlabel("Years")
    ax_y_ecdf.set_ylabel("Probability")
    ax_y_ecdf.set_ylim(0.0, 1.0)

    ax_c_ecdf.plot(c_sorted, p, color="#F58518", linewidth=2.0)
    ax_c_ecdf.axvline(c_p50, color="white", linewidth=1.4)
    ax_c_ecdf.axvline(c_p90, color="#00D5FF", linewidth=1.4)
    ax_c_ecdf.axvline(c_p95, color="#FFD700", linewidth=1.6)
    ax_c_ecdf.set_title("NPV (ECDF)")
    ax_c_ecdf.set_xlabel("Billion USD")
    ax_c_ecdf.set_ylabel("Probability")
    ax_c_ecdf.set_ylim(0.0, 1.0)

    fig.suptitle("Q2 Monte Carlo: Marginals and Tail Risk (P50/P90/P95)")
    fig.tight_layout()
    # 确保输出目录存在
    out_path = Path(out_png_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=200)
    plt.close(fig)


def save_samples_csv(years: np.ndarray, npv: np.ndarray, out_csv_path: str) -> None:
    y = np.asarray(years, dtype=int)
    c = np.asarray(npv, dtype=float)

    out_path = Path(out_csv_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["trial", "years", "npv_cost_usd"])
        for i in range(len(y)):
            writer.writerow([int(i), int(y[i]), float(c[i])])


def save_tail_scatter_plot(years: np.ndarray, npv: np.ndarray, alpha: float, out_png_path: str) -> None:
    _set_plot_style()
    y = np.asarray(years, dtype=float)
    c = np.asarray(npv, dtype=float) / 1e9
    if y.size == 0 or c.size == 0:
        raise ValueError("years/npv must be non-empty.")

    p = float(alpha) * 100.0
    y_p = float(np.percentile(y, p))
    c_p = float(np.percentile(c, p))
    tail = (y >= y_p) | (c >= c_p)

    fig, ax = plt.subplots(figsize=(11.2, 7.0), constrained_layout=True)
    ax.scatter(y[~tail], c[~tail], s=10, alpha=0.22, color="#A0A0A0", edgecolors="none")
    ax.scatter(y[tail], c[tail], s=18, alpha=0.85, color="#E45756", edgecolors="none")
    ax.axvline(y_p, color="#00D5FF", linewidth=1.4)
    ax.axhline(c_p, color="#00D5FF", linewidth=1.4)
    ax.set_xlabel("Project Duration (Years)")
    ax.set_ylabel("NPV Cost (Billion USD)")
    ax.set_title(f"Q2 Tail Scatter (alpha={float(alpha):.2f})")
    ax.grid(True, alpha=0.25)

    out_path = Path(out_png_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=200)
    plt.close(fig)


def save_conditional_cost_plot(years: np.ndarray, npv: np.ndarray, out_png_path: str) -> None:
    _set_plot_style()
    y = np.asarray(years, dtype=int)
    c = np.asarray(npv, dtype=float) / 1e9
    if y.size == 0 or c.size == 0:
        raise ValueError("years/npv must be non-empty.")

    unique_years = np.unique(y)
    means = np.zeros(unique_years.size, dtype=float)
    medians = np.zeros(unique_years.size, dtype=float)
    p25 = np.zeros(unique_years.size, dtype=float)
    p75 = np.zeros(unique_years.size, dtype=float)
    counts = np.zeros(unique_years.size, dtype=int)

    for i, yr in enumerate(unique_years):
        mask = y == int(yr)
        vals = c[mask]
        counts[i] = int(np.sum(mask))
        means[i] = float(np.mean(vals))
        medians[i] = float(np.median(vals))
        p25[i] = float(np.percentile(vals, 25.0))
        p75[i] = float(np.percentile(vals, 75.0))

    fig, ax = plt.subplots(figsize=(11.2, 7.0), constrained_layout=True)
    ax.fill_between(unique_years.astype(float), p25, p75, color="#4C78A8", alpha=0.20, linewidth=0.0)
    ax.plot(unique_years, means, color="#4C78A8", linewidth=2.0, label="Mean cost")
    ax.plot(unique_years, medians, color="#F58518", linewidth=2.0, label="Median cost")
    ax.set_xlabel("Project Duration (Years)")
    ax.set_ylabel("NPV Cost (Billion USD)")
    ax.set_title("Q2 Conditional Cost by Duration (IQR band)")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="best")

    ax2 = ax.twinx()
    ax2.plot(unique_years, counts, color="#54A24B", linewidth=1.6, alpha=0.9)
    ax2.set_ylabel("Count (trials per duration)")

    out_path = Path(out_png_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=200)
    plt.close(fig)


def cvar(x: np.ndarray, alpha: float) -> float:
    if not (0.0 < float(alpha) < 1.0):
        raise ValueError("alpha must be in (0, 1).")
    arr = np.asarray(x, dtype=float)
    if arr.size == 0:
        return float("nan")
    q = float(np.quantile(arr, float(alpha)))
    tail = arr[arr >= q]
    if tail.size == 0:
        return float(q)
    return float(np.mean(tail))


def pareto_front_indices(points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 2:
        raise ValueError("points must be (n,2)")
    n = int(pts.shape[0])
    keep = np.ones(n, dtype=bool)
    for i in range(n):
        if not keep[i]:
            continue
        dominated_by_i = np.all(pts <= pts[i], axis=1) & np.any(pts < pts[i], axis=1)
        keep[dominated_by_i] = False
        keep[i] = True
    idx = np.where(keep)[0]
    return idx


def pick_knee_point(points: np.ndarray) -> int:
    pts = np.asarray(points, dtype=float)
    if pts.shape[0] < 3:
        return int(0)
    order = np.argsort(pts[:, 0])
    pts_s = pts[order]
    a = pts_s[0]
    b = pts_s[-1]
    v = b - a
    denom = float(np.hypot(v[0], v[1]))
    if denom <= 0:
        return int(order[len(order) // 2])
    d = np.abs((v[1]) * pts_s[:, 0] - (v[0]) * pts_s[:, 1] + b[0] * a[1] - b[1] * a[0]) / denom
    k_local = int(np.argmax(d))
    return int(order[k_local])


def save_strategy_pareto_plot(
    time_risk: np.ndarray,
    cost_risk: np.ndarray,
    strategies: List[Q2Strategy],
    pareto_mask: np.ndarray,
    knee_idx: int,
    out_png_path: str,
) -> None:
    _set_plot_style()

    tr = np.asarray(time_risk, dtype=float)
    cr = np.asarray(cost_risk, dtype=float) / 1e9
    ob = np.array([float(s.rocket_overbook_factor) for s in strategies], dtype=float)

    fig, ax = plt.subplots(figsize=(11.2, 7.0), constrained_layout=True)
    sc = ax.scatter(tr, cr, c=ob, cmap="viridis", s=26, alpha=0.85, edgecolors="none")
    cb = fig.colorbar(sc, ax=ax)
    cb.set_label("Rocket Overbook Factor")

    ax.scatter(tr[pareto_mask], cr[pareto_mask], s=55, facecolors="none", edgecolors="white", linewidths=1.2)
    ax.scatter([tr[knee_idx]], [cr[knee_idx]], s=180, marker="*", color="#FFD700", edgecolors="black", linewidths=0.7, zorder=10)

    ax.set_xlabel("Time Tail Risk (CVaR)")
    ax.set_ylabel("Cost Tail Risk (CVaR, Billion USD)")
    ax.set_title("Q2 Robust Strategy Search: Pareto Front on Tail Risks")
    ax.grid(True, alpha=0.25)
    
    # 确保输出目录存在
    out_path = Path(out_png_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=200)
    plt.close(fig)


def evaluate_strategy_tail_risks(
    strategy: Q2Strategy,
    trials: int,
    seed: int,
    params: Q2StochasticParams,
    max_years: int,
    alpha: float,
    se_derate_by_year: Optional[Dict[int, float]] = None,
) -> dict:
    res = run_monte_carlo_joint(
        target_t_years=float(strategy.target_t_years),
        rocket_overbook_factor=float(strategy.rocket_overbook_factor),
        trials=int(trials),
        seed=int(seed),
        params=params,
        max_years=int(max_years),
        se_derate_by_year=se_derate_by_year,
    )
    years = np.asarray(res["years"], dtype=float)
    costs = np.asarray(res["npv"], dtype=float)
    return {
        "time_cvar": float(cvar(years, float(alpha))),
        "cost_cvar": float(cvar(costs, float(alpha))),
        "time_p95": float(np.percentile(years, 95.0)),
        "cost_p95": float(np.percentile(costs, 95.0)),
        "time_mean": float(np.mean(years)),
        "cost_mean": float(np.mean(costs)),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trials", type=int, default=5000)
    parser.add_argument("--max-years", type=int, default=300)

    parser.add_argument("--target-t", type=float, default=None)
    parser.add_argument("--use-q1-opt", action="store_true")
    parser.add_argument("--rocket-overbook-factor", type=float, default=1.0)

    parser.add_argument("--p-go", type=float, default=0.85)
    parser.add_argument("--p-success", type=float, default=0.98)
    parser.add_argument("--se-availability", type=float, default=0.95)
    parser.add_argument("--se-availability-sigma", type=float, default=0.02)
    parser.add_argument("--scrub-cost-factor", type=float, default=0.0)
    parser.add_argument("--cable-k", type=float, default=0.92)

    parser.add_argument("--se-derate-csv", type=str, default=None)

    parser.add_argument("--run-strategy-search", action="store_true")
    parser.add_argument("--strategy-count", type=int, default=48)
    parser.add_argument("--trials-per-strategy", type=int, default=400)
    parser.add_argument("--alpha", type=float, default=0.95)
    parser.add_argument("--rocket-overbook-min", type=float, default=1.0)
    parser.add_argument("--rocket-overbook-max", type=float, default=1.6)
    parser.add_argument("--knee-trials", type=int, default=2000)

    parser.add_argument("--out-prefix", type=str, default="workspace/q2_mc")
    args = parser.parse_args()

    se_derate_by_year = load_yearly_multiplier_csv(args.se_derate_csv)

    if bool(args.use_q1_opt):
        target_t = _compute_q1_optimal_t()
    else:
        if args.target_t is None:
            raise ValueError("Provide --target-t or use --use-q1-opt.")
        target_t = float(args.target_t)

    params = Q2StochasticParams(
        p_go=_clamp(float(args.p_go), 0.0, 1.0),
        p_success=_clamp(float(args.p_success), 0.0, 1.0),
        se_availability_mean=_clamp(float(args.se_availability), 0.0, 1.0),
        se_availability_sigma=float(max(0.0, float(args.se_availability_sigma))),
        scrub_cost_factor=float(max(0.0, float(args.scrub_cost_factor))),
        cable_disturb_k=_clamp(float(args.cable_k), 0.0, 1.0),
    )

    deterministic_npv = float(calculate_npv(float(target_t)))
    if not np.isfinite(deterministic_npv):
        raise RuntimeError("Deterministic NPV is not finite under given target_t.")

    if bool(args.run_strategy_search):
        rng = np.random.default_rng(int(args.seed))
        t_min = TOTAL_MASS_GOAL / (SE_CAPACITY_TOTAL + ROCKET_CAPACITY_YEARLY)
        t_max = TOTAL_MASS_GOAL / SE_CAPACITY_TOTAL

        strategies: List[Q2Strategy] = []
        strategies.append(Q2Strategy(target_t_years=float(target_t), rocket_overbook_factor=_clamp(float(args.rocket_overbook_factor), 0.1, 10.0)))

        for _ in range(int(args.strategy_count)):
            t = float(rng.uniform(float(t_min), float(t_max)))
            ob = float(rng.uniform(float(args.rocket_overbook_min), float(args.rocket_overbook_max)))
            strategies.append(Q2Strategy(target_t_years=float(t), rocket_overbook_factor=float(ob)))

        time_risk = np.zeros(len(strategies), dtype=float)
        cost_risk = np.zeros(len(strategies), dtype=float)

        for i, s in enumerate(strategies):
            metrics = evaluate_strategy_tail_risks(
                strategy=s,
                trials=int(args.trials_per_strategy),
                seed=int(args.seed) + 1000 + i,
                params=params,
                max_years=int(args.max_years),
                alpha=float(args.alpha),
                se_derate_by_year=se_derate_by_year,
            )
            time_risk[i] = float(metrics["time_cvar"])
            cost_risk[i] = float(metrics["cost_cvar"])

        points = np.column_stack([time_risk, cost_risk])
        pareto_idx = pareto_front_indices(points)
        pareto_mask = np.zeros(len(strategies), dtype=bool)
        pareto_mask[pareto_idx] = True

        knee_idx = pick_knee_point(points[pareto_idx])
        knee_global = int(pareto_idx[knee_idx])
        knee_strategy = strategies[knee_global]

        out_pareto = f"{args.out_prefix}_strategy_pareto.png"
        save_strategy_pareto_plot(time_risk, cost_risk, strategies, pareto_mask, knee_global, out_pareto)

        knee_res = run_monte_carlo_joint(
            target_t_years=float(knee_strategy.target_t_years),
            rocket_overbook_factor=float(knee_strategy.rocket_overbook_factor),
            trials=int(args.knee_trials),
            seed=int(args.seed) + 9999,
            params=params,
            max_years=int(args.max_years),
            se_derate_by_year=se_derate_by_year,
        )

        knee_years = knee_res["years"]
        knee_npv = knee_res["npv"]

        out_joint = f"{args.out_prefix}_knee_joint.png"
        out_marg = f"{args.out_prefix}_knee_marginals.png"
        out_csv = f"{args.out_prefix}_knee_samples.csv"
        out_tail = f"{args.out_prefix}_knee_tail_scatter.png"
        out_cond = f"{args.out_prefix}_knee_conditional_cost.png"

        save_joint_plot(knee_years, knee_npv, float(knee_strategy.target_t_years), float(calculate_npv(float(knee_strategy.target_t_years))), out_joint)
        save_marginals(knee_years, knee_npv, out_marg)
        save_samples_csv(knee_years, knee_npv, out_csv)
        save_tail_scatter_plot(knee_years, knee_npv, float(args.alpha), out_tail)
        save_conditional_cost_plot(knee_years, knee_npv, out_cond)

        years_summary = _risk_summary(knee_years.astype(float))
        npv_summary = _risk_summary(knee_npv)
        corr = float(np.corrcoef(knee_years.astype(float), knee_npv.astype(float))[0, 1]) if len(knee_years) > 1 else float("nan")

        print("Q2 Robust Strategy Search completed.")
        print(f"Baseline (from Q1-opt or given): T={float(target_t):.6f}y  overbook={float(args.rocket_overbook_factor):.3f}")
        print(f"Knee Strategy: T={float(knee_strategy.target_t_years):.6f}y  overbook={float(knee_strategy.rocket_overbook_factor):.3f}")
        print(f"Tail alpha: {float(args.alpha):.3f}  Trials per strategy: {int(args.trials_per_strategy)}  Knee trials: {int(args.knee_trials)}")
        print(f"p_go: {params.p_go}  p_success: {params.p_success}  se_availability_mean: {params.se_availability_mean}  se_availability_sigma: {params.se_availability_sigma}  cable_k: {params.cable_disturb_k}")
        print(f"Timeline summary: {years_summary}")
        print(f"NPV summary (USD): {npv_summary}")
        print(f"Corr(years, npv): {corr:.6f}")
        print(f"Saved: {out_pareto}")
        print(f"Saved: {out_joint}")
        print(f"Saved: {out_marg}")
        print(f"Saved: {out_csv}")
        print(f"Saved: {out_tail}")
        print(f"Saved: {out_cond}")
        return 0

    result = run_monte_carlo_joint(
        target_t_years=float(target_t),
        rocket_overbook_factor=_clamp(float(args.rocket_overbook_factor), 0.1, 10.0),
        trials=int(args.trials),
        seed=int(args.seed),
        params=params,
        max_years=int(args.max_years),
        se_derate_by_year=se_derate_by_year,
    )

    years = result["years"]
    npv = result["npv"]

    years_summary = _risk_summary(years.astype(float))
    npv_summary = _risk_summary(npv)
    corr = float(np.corrcoef(years.astype(float), npv.astype(float))[0, 1]) if len(years) > 1 else float("nan")

    out_joint = f"{args.out_prefix}_joint.png"
    out_marg = f"{args.out_prefix}_marginals.png"
    out_csv = f"{args.out_prefix}_samples.csv"
    out_tail = f"{args.out_prefix}_tail_scatter.png"
    out_cond = f"{args.out_prefix}_conditional_cost.png"

    save_joint_plot(years, npv, float(target_t), deterministic_npv, out_joint)
    save_marginals(years, npv, out_marg)
    save_samples_csv(years, npv, out_csv)
    save_tail_scatter_plot(years, npv, float(args.alpha) if hasattr(args, "alpha") else 0.95, out_tail)
    save_conditional_cost_plot(years, npv, out_cond)

    print("Q2 Monte Carlo completed.")
    print(f"Target T (years): {float(target_t):.6f}")
    print(f"Rocket overbook factor: {float(args.rocket_overbook_factor):.3f}")
    print(f"Deterministic NPV (B USD): {float(deterministic_npv) / 1e9:.6f}")
    print(f"Trials: {int(args.trials)}  Seed: {int(args.seed)}")
    print(f"p_go: {params.p_go}  p_success: {params.p_success}  se_availability_mean: {params.se_availability_mean}  se_availability_sigma: {params.se_availability_sigma}  cable_k: {params.cable_disturb_k}")
    print(f"Timeline summary: {years_summary}")
    print(f"NPV summary (USD): {npv_summary}")
    print(f"Corr(years, npv): {corr:.6f}")
    print(f"Saved: {out_joint}")
    print(f"Saved: {out_marg}")
    print(f"Saved: {out_csv}")
    print(f"Saved: {out_tail}")
    print(f"Saved: {out_cond}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
