import csv
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import cm
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle


@dataclass(frozen=True)
class EnvParams:
    rocket_payload_ton_per_launch: float
    rocket_sites_used: int
    launches_per_site_limit_per_year: float
    rocket_overbooking_beta: float
    ea_launches_per_year: float
    ea_nox_tons_per_year: float
    ea_co2e_metric_tons_per_year: float
    se_gpe_mj_per_kg: float
    grid_factor_metric_tons_per_kwh: float
    k_loss: float


def _read_pareto_csv(path: Path) -> List[Dict[str, float]]:
    rows: List[Dict[str, float]] = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({k: float(v) for k, v in r.items()})
    return rows


def _compute_metrics(row: Dict[str, float], p: EnvParams) -> Dict[str, float]:
    rocket_tpy = row["Rocket_tpy"]
    se_tpy = row["SE_tpy"]
    total_tpy = row["Throughput_tpy"]

    rocket_launches_per_year = 0.0 if rocket_tpy <= 0 else rocket_tpy / p.rocket_payload_ton_per_launch
    rocket_launch_attempts_per_year = rocket_launches_per_year * p.rocket_overbooking_beta
    launches_per_site_delivered = rocket_launches_per_year / float(p.rocket_sites_used)
    launches_per_site_attempt = rocket_launch_attempts_per_year / float(p.rocket_sites_used)
    launch_ratio = launches_per_site_attempt / p.launches_per_site_limit_per_year

    nox_tons_per_launch = p.ea_nox_tons_per_year / p.ea_launches_per_year
    nox_tons_per_year_total = rocket_launch_attempts_per_year * nox_tons_per_launch
    nox_tons_per_year_site = nox_tons_per_year_total / float(p.rocket_sites_used)

    co2e_metric_tons_per_launch = p.ea_co2e_metric_tons_per_year / p.ea_launches_per_year
    co2e_rocket_metric_tons_per_year = rocket_launches_per_year * co2e_metric_tons_per_launch
    co2e_rocket_metric_tons_per_ton = 0.0 if rocket_tpy <= 0 else co2e_rocket_metric_tons_per_year / rocket_tpy

    se_energy_kwh_per_ton = (p.se_gpe_mj_per_kg * 1_000.0 / 3.6) * p.k_loss
    co2e_se_metric_tons_per_ton = se_energy_kwh_per_ton * p.grid_factor_metric_tons_per_kwh
    co2e_se_metric_tons_per_year = se_tpy * co2e_se_metric_tons_per_ton

    co2e_total_metric_tons_per_year = co2e_rocket_metric_tons_per_year + co2e_se_metric_tons_per_year
    co2e_total_metric_tons_per_ton = 0.0 if total_tpy <= 0 else co2e_total_metric_tons_per_year / total_tpy

    out = dict(row)
    out.update(
        {
            "Rocket_launches_per_year": rocket_launches_per_year,
            "Rocket_launch_attempts_per_year": rocket_launch_attempts_per_year,
            "Launches_per_year_site": launches_per_site_attempt,
            "Launches_per_year_site_delivered": launches_per_site_delivered,
            "Launch_Ratio_Max": launch_ratio,
            "NOx_tpy_total": nox_tons_per_year_total,
            "NOx_tpy_site": nox_tons_per_year_site,
            "CO2e_rocket_t_per_ton": co2e_rocket_metric_tons_per_ton,
            "CO2e_se_t_per_ton": co2e_se_metric_tons_per_ton,
            "CO2e_total_t_per_year": co2e_total_metric_tons_per_year,
            "CO2e_total_t_per_ton": co2e_total_metric_tons_per_ton,
        }
    )
    return out


def _select_knee_point(points: List[Dict[str, float]]) -> Tuple[int, Dict[str, float]]:
    xs = [p["NPV_cost_usd"] for p in points]
    ys = [p["T_years"] for p in points]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)

    def norm(v: float, v_min: float, v_max: float) -> float:
        if v_max <= v_min:
            return 0.0
        return (v - v_min) / (v_max - v_min)

    best_idx = 0
    best_score = float("inf")
    for i, p in enumerate(points):
        s = norm(p["NPV_cost_usd"], x_min, x_max) + norm(p["T_years"], y_min, y_max)
        if s < best_score:
            best_score = s
            best_idx = i
    return best_idx, points[best_idx]


def _write_enriched_csv(path: Path, rows: List[Dict[str, float]]) -> None:
    if not rows:
        raise ValueError("No rows to write")
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _plot_tradeoff(rows: List[Dict[str, float]], out_path: Path) -> None:
    x = [r["NPV_cost_usd"] / 1e9 for r in rows]
    y = [r["T_years"] for r in rows]
    c = [r["CO2e_total_t_per_ton"] for r in rows]
    s = [60.0 + 240.0 * max(0.0, min(1.0, r["Launch_Ratio_Max"])) for r in rows]

    fig = plt.figure(figsize=(7.6, 5.2), dpi=200)
    ax = fig.add_subplot(111)
    sc = ax.scatter(x, y, c=c, s=s, cmap="viridis", alpha=0.9, edgecolors="none")
    cb = fig.colorbar(sc, ax=ax)
    cb.set_label("CO2e intensity (metric tons per delivered ton)")
    ax.set_xlabel("Cost NPV (BUSD)")
    ax.set_ylabel("Timeline T (years)")
    ax.set_title("Pareto solutions with environmental intensity and local proxy")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _lb_per_mwh_to_metric_tons_per_kwh_delivered(rate_lb_per_mwh: float, td_loss: float = 0.051) -> float:
    return (rate_lb_per_mwh / 2204.6) * (1.0 / (1.0 - td_loss)) / 1000.0


def _plot_grid_sensitivity(params: EnvParams, out_path: Path) -> None:
    ef_rocket_t_per_ton = (params.ea_co2e_metric_tons_per_year / params.ea_launches_per_year) / params.rocket_payload_ton_per_launch
    se_energy_kwh_per_ton = (params.se_gpe_mj_per_kg * 1_000.0 / 3.6) * params.k_loss

    grid_cases = [
        ("Low grid (NYUP 274.6 lb/MWh)", _lb_per_mwh_to_metric_tons_per_kwh_delivered(274.6)),
        ("US average (823.1 lb/MWh)", _lb_per_mwh_to_metric_tons_per_kwh_delivered(823.1)),
        ("High grid (HIOA 1575.4 lb/MWh)", _lb_per_mwh_to_metric_tons_per_kwh_delivered(1575.4)),
    ]

    shares = [i / 100.0 for i in range(0, 31)]

    fig = plt.figure(figsize=(8.8, 4.8), dpi=220)
    ax = fig.add_subplot(111)
    for label, gf in grid_cases:
        ef_se = se_energy_kwh_per_ton * gf
        y = [s * ef_rocket_t_per_ton + (1.0 - s) * ef_se for s in shares]
        ax.plot(shares, y, linewidth=2.0, label=label)

    ax.set_xlabel("Rocket mass share (Rocket_share)")
    ax.set_ylabel("CO2e intensity (metric tons per delivered ton)")
    ax.set_title("Grid factor sensitivity of CO2e intensity")
    ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), borderaxespad=0.0, fontsize=8, frameon=True, framealpha=0.92)
    fig.tight_layout(rect=(0.0, 0.0, 0.80, 1.0))
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_nox_feasible_counts(rows: List[Dict[str, float]], out_path: Path) -> None:
    thresholds = [100.0, 50.0, 25.0, 10.0]
    counts = [sum(1 for r in rows if r["NOx_tpy_site"] <= th) for th in thresholds]

    fig = plt.figure(figsize=(7.2, 4.2), dpi=200)
    ax = fig.add_subplot(111)
    xs = list(range(len(thresholds)))
    ax.bar(xs, counts, color="#4C72B0", alpha=0.9)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(int(t)) for t in thresholds])
    ax.set_xlabel("NOx threshold (tons per year per site)")
    ax.set_ylabel("Feasible Pareto points (count)")
    ax.set_title("Feasibility shrink under stricter NOx thresholds")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)

def _plot_beta_local_proxy(
    knee_row: Dict[str, float],
    params: EnvParams,
    out_path: Path,
) -> None:
    betas = np.linspace(1.0, 1.5, 26, dtype=float)
    launch_ratio = []
    nox_site = []
    for b in betas:
        p = replace(params, rocket_overbooking_beta=float(b))
        m = _compute_metrics(knee_row, p)
        launch_ratio.append(float(m["Launch_Ratio_Max"]))
        nox_site.append(float(m["NOx_tpy_site"]))

    fig = plt.figure(figsize=(7.6, 4.2), dpi=220)
    ax = fig.add_subplot(111)
    ax2 = ax.twinx()

    ax.plot(betas, launch_ratio, color="#4C72B0", linewidth=2.0, label="Launch_Ratio_Max")
    ax2.plot(betas, nox_site, color="#C44E52", linewidth=2.0, label="NOx_tpy_site")

    ax.set_xlabel("Rocket overbooking factor (beta)")
    ax.set_ylabel("Launch_Ratio_Max (proxy)")
    ax2.set_ylabel("NOx per site (tons/year)")
    ax.set_title("Local proxy scaling under rocket overbooking (representative plan)")
    ax.grid(True, alpha=0.25)

    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles1 + handles2, labels1 + labels2, loc="upper left", fontsize=8, frameon=True, framealpha=0.92)

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _quantile_edges(values: List[float], n_bins: int) -> List[float]:
    if n_bins < 2:
        raise ValueError("n_bins must be >= 2")
    vs = sorted(values)
    if not vs:
        raise ValueError("values cannot be empty")
    n = len(vs)
    edges: List[float] = []
    for i in range(n_bins + 1):
        if i == 0:
            edges.append(vs[0])
            continue
        if i == n_bins:
            edges.append(vs[-1])
            continue
        pos = int(round(i * (n - 1) / n_bins))
        pos = max(0, min(n - 1, pos))
        edges.append(vs[pos])
    dedup: List[float] = []
    for e in edges:
        if not dedup or e > dedup[-1]:
            dedup.append(e)
    if len(dedup) < 3:
        lo, hi = vs[0], vs[-1]
        if hi <= lo:
            hi = lo + 1.0
        dedup = [lo, (lo + hi) / 2.0, hi]
    if dedup[-1] <= dedup[0]:
        dedup[-1] = dedup[0] + 1.0
    return dedup


def _bin_index(v: float, edges: List[float]) -> int:
    if v <= edges[0]:
        return 0
    last = len(edges) - 2
    if v >= edges[-1]:
        return last
    lo = 0
    hi = len(edges) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if v < edges[mid]:
            hi = mid
        else:
            lo = mid
    return min(max(lo, 0), last)


def _aggregate_grid(
    rows: List[Dict[str, float]],
    x_bins: int = 12,
    y_bins: int = 10,
) -> Tuple[List[float], List[float], List[List[float]], List[List[float]], List[List[float]], List[List[int]]]:
    xs = [r["NPV_cost_usd"] / 1e9 for r in rows]
    ys = [r["T_years"] for r in rows]
    zs = [r["CO2e_total_t_per_ton"] for r in rows]
    if not xs or not ys or not zs:
        raise ValueError("Empty input rows")

    z_min_all = min(zs)
    edges_x = _quantile_edges(xs, x_bins)
    edges_y = _quantile_edges(ys, y_bins)

    sum_z = [[0.0 for _ in range(x_bins)] for _ in range(y_bins)]
    sum_share = [[0.0 for _ in range(x_bins)] for _ in range(y_bins)]
    sum_lr = [[0.0 for _ in range(x_bins)] for _ in range(y_bins)]
    cnt = [[0 for _ in range(x_bins)] for _ in range(y_bins)]

    for r in rows:
        x = r["NPV_cost_usd"] / 1e9
        y = r["T_years"]
        ix = _bin_index(x, edges_x)
        iy = _bin_index(y, edges_y)
        sum_z[iy][ix] += r["CO2e_total_t_per_ton"]
        sum_share[iy][ix] += r["Rocket_share"]
        sum_lr[iy][ix] += r["Launch_Ratio_Max"]
        cnt[iy][ix] += 1

    mean_share = [[float("nan") for _ in range(x_bins)] for _ in range(y_bins)]
    mean_lr = [[float("nan") for _ in range(x_bins)] for _ in range(y_bins)]
    delta_kg = [[float("nan") for _ in range(x_bins)] for _ in range(y_bins)]
    for iy in range(y_bins):
        for ix in range(x_bins):
            c = cnt[iy][ix]
            if c <= 0:
                continue
            z = sum_z[iy][ix] / float(c)
            mean_share[iy][ix] = sum_share[iy][ix] / float(c)
            mean_lr[iy][ix] = sum_lr[iy][ix] / float(c)
            delta_kg[iy][ix] = max(0.0, (z - z_min_all) * 1000.0)

    return edges_x, edges_y, mean_share, mean_lr, delta_kg, cnt


def _plot_tradeoff_lever_map_2d(rows: List[Dict[str, float]], out_path: Path) -> None:
    edges_x, edges_y, g_share, g_lr, g_delta, g_cnt = _aggregate_grid(rows)
    x_bins = len(edges_x) - 1
    y_bins = len(edges_y) - 1

    deltas: List[float] = []
    counts: List[int] = []
    for iy in range(y_bins):
        for ix in range(x_bins):
            v = g_delta[iy][ix]
            if v == v:
                deltas.append(v)
                counts.append(g_cnt[iy][ix])

    if not deltas:
        return

    max_delta = max(deltas)
    if max_delta <= 0.0:
        max_delta = 1.0
    max_count = max(counts) if counts else 1
    if max_count <= 0:
        max_count = 1

    def alpha_from(delta: float, count: int) -> float:
        r = max(0.0, min(1.0, delta / max_delta))
        a = 0.18 + 0.82 * (r**0.55)
        q = max(0.0, min(1.0, float(count) / float(max_count)))
        return max(0.10, min(1.0, a * (0.55 + 0.45 * (q**0.6))))

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.2), dpi=240, sharex=True, sharey=True)

    def _panel(
        ax: plt.Axes,
        grid: List[List[float]],
        title: str,
        cmap_name: str,
        cbar_label: str,
    ) -> None:
        vals: List[float] = []
        for iy in range(y_bins):
            for ix in range(x_bins):
                v = grid[iy][ix]
                if v == v:
                    vals.append(v)
        vmin = min(vals) if vals else 0.0
        vmax = max(vals) if vals else 1.0
        if vmax <= vmin:
            vmax = vmin + 1.0
        norm = Normalize(vmin=vmin, vmax=vmax)
        cmap = plt.get_cmap(cmap_name)

        rgba = [[[0.0, 0.0, 0.0, 0.0] for _ in range(x_bins)] for _ in range(y_bins)]
        for iy in range(y_bins):
            for ix in range(x_bins):
                v = grid[iy][ix]
                if v != v:
                    continue
                r, g, b, _ = cmap(norm(v))
                a = alpha_from(g_delta[iy][ix], g_cnt[iy][ix])
                rgba[iy][ix] = [float(r), float(g), float(b), float(a)]

        rgba_flat = [rgba[iy][ix] for iy in range(y_bins) for ix in range(x_bins)]
        mesh = ax.pcolormesh(
            edges_x,
            edges_y,
            [[0.0 for _ in range(x_bins)] for _ in range(y_bins)],
            shading="flat",
            facecolors=rgba_flat,
            edgecolors=(0.0, 0.0, 0.0, 0.22),
            linewidth=0.35,
        )

        mappable = cm.ScalarMappable(norm=norm, cmap=cmap)
        mappable.set_array([])
        cb = fig.colorbar(mappable, ax=ax, fraction=0.046, pad=0.04)
        cb.set_label(cbar_label)

        ax.set_title(title)
        ax.set_xlabel("Cost NPV (BUSD)")
        ax.grid(False)

        mesh.set_rasterized(True)

    _panel(
        axes[0],
        grid=g_share,
        title="(a) Color by Rocket_share, opacity by Delta CO2e",
        cmap_name="viridis",
        cbar_label="Rocket_share",
    )
    _panel(
        axes[1],
        grid=g_lr,
        title="(b) Color by local proxy, opacity by Delta CO2e",
        cmap_name="plasma",
        cbar_label="Launch_Ratio_Max (proxy for site noise pressure)",
    )

    axes[0].set_ylabel("Timeline T (years)")

    ds = sorted(deltas)
    n = len(ds)
    if n >= 3:
        p25 = ds[int(round(0.25 * (n - 1)))]
        p50 = ds[int(round(0.50 * (n - 1)))]
        p90 = ds[int(round(0.90 * (n - 1)))]
        ref = [p25, p50, p90]
    else:
        ref = [min(ds), max(ds)]

    handles = []
    labels = []
    for v in ref:
        handles.append(Rectangle((0, 0), 1, 1, facecolor="black", alpha=alpha_from(v, max_count), edgecolor="black"))
        labels.append(f"Delta CO2e {v:.0f} kg/ton")
    axes[0].legend(handles, labels, loc="upper left", fontsize=8, frameon=True, title="Opacity guide")

    top_k = min(6, len(deltas))
    flat: List[Tuple[float, int, int]] = []
    for iy in range(y_bins):
        for ix in range(x_bins):
            v = g_delta[iy][ix]
            if v == v:
                flat.append((v, iy, ix))
    flat.sort(reverse=True, key=lambda t: t[0])
    for v, iy, ix in flat[:top_k]:
        x_center = (edges_x[ix] + edges_x[ix + 1]) / 2.0
        y_center = (edges_y[iy] + edges_y[iy + 1]) / 2.0
        axes[0].text(
            x_center,
            y_center,
            f"{v:.0f}",
            ha="center",
            va="center",
            fontsize=8,
            color="black",
            bbox={"facecolor": "white", "alpha": 0.75, "edgecolor": "none", "pad": 1.0},
        )

    fig.suptitle("Pareto lever map on cost timeline plane")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _plot_tradeoff_lever_map(rows: List[Dict[str, float]], out_path: Path) -> None:
    edges_x, edges_y, g_share, g_lr, g_delta, g_cnt = _aggregate_grid(rows)
    _ = g_lr
    x_bins = len(edges_x) - 1
    y_bins = len(edges_y) - 1

    x_centers = [(edges_x[ix] + edges_x[ix + 1]) / 2.0 for ix in range(x_bins)]
    y_centers = [(edges_y[iy] + edges_y[iy + 1]) / 2.0 for iy in range(y_bins)]
    X, Y = np.meshgrid(np.asarray(x_centers, dtype=float), np.asarray(y_centers, dtype=float))
    Z = np.asarray(g_delta, dtype=float)

    z_vals = Z[np.isfinite(Z)]
    if z_vals.size == 0:
        return
    z_max = float(np.max(z_vals))
    if z_max <= 0.0:
        z_max = 1.0

    cnt_arr = np.asarray(g_cnt, dtype=float)
    cnt_max = float(np.max(cnt_arr)) if cnt_arr.size else 1.0
    if cnt_max <= 0.0:
        cnt_max = 1.0

    fig = plt.figure(figsize=(7.6, 6.2), dpi=320)
    ax1 = fig.add_subplot(1, 1, 1, projection="3d")

    def _bar_panel(
        ax: plt.Axes,
        grid: List[List[float]],
        cmap_name: str,
        cbar_label: str,
        title: str,
    ) -> None:
        V = np.asarray(grid, dtype=float)
        mask = ~np.isfinite(V) | ~np.isfinite(Z)

        vals = V[np.isfinite(V)]
        vmin = float(np.min(vals)) if vals.size else 0.0
        vmax = float(np.max(vals)) if vals.size else 1.0
        if vmax <= vmin:
            vmax = vmin + 1.0

        norm = Normalize(vmin=vmin, vmax=vmax)
        cmap = plt.get_cmap(cmap_name)

        x0: List[float] = []
        y0: List[float] = []
        z0: List[float] = []
        dx: List[float] = []
        dy: List[float] = []
        dz: List[float] = []
        colors: List[Tuple[float, float, float, float]] = []
        width_scale = 0.62
        for iy in range(y_bins):
            for ix in range(x_bins):
                if mask[iy, ix]:
                    continue
                r, g, b, _ = cmap(norm(float(V[iy, ix])))
                alpha = 0.25 + 0.75 * float((min(1.0, max(0.0, cnt_arr[iy, ix] / cnt_max))) ** 0.6)
                w_x = float(edges_x[ix + 1] - edges_x[ix])
                w_y = float(edges_y[iy + 1] - edges_y[iy])
                x0.append(float(edges_x[ix]) + 0.5 * (1.0 - width_scale) * w_x)
                y0.append(float(edges_y[iy]) + 0.5 * (1.0 - width_scale) * w_y)
                z0.append(0.0)
                dx.append(width_scale * w_x)
                dy.append(width_scale * w_y)
                dz.append(float(Z[iy, ix]))
                colors.append((float(r), float(g), float(b), float(alpha)))

        ax.bar3d(
            np.asarray(x0, dtype=float),
            np.asarray(y0, dtype=float),
            np.asarray(z0, dtype=float),
            np.asarray(dx, dtype=float),
            np.asarray(dy, dtype=float),
            np.asarray(dz, dtype=float),
            color=colors,
            zsort="average",
            shade=True,
            linewidth=0.25,
            edgecolor=(0.0, 0.0, 0.0, 0.25),
        )

        ax.contourf(
            X,
            Y,
            np.nan_to_num(Z, nan=0.0),
            zdir="z",
            offset=0.0,
            levels=12,
            cmap="Greys",
            alpha=0.22,
        )

        mappable = cm.ScalarMappable(norm=norm, cmap=cmap)
        mappable.set_array([])
        cb = fig.colorbar(mappable, ax=ax, fraction=0.046, pad=0.04)
        cb.set_label(cbar_label)

        ax.set_xlabel("Cost NPV (BUSD)")
        ax.set_ylabel("Timeline T (years)")
        ax.set_zlabel("Delta CO2e (kg per delivered ton)")
        ax.set_title(title)
        ax.set_zlim(0.0, z_max * 1.12)
        ax.set_proj_type("ortho")
        ax.set_box_aspect((1.30, 1.0, 0.85))
        ax.view_init(elev=26, azim=-132)
        ax.tick_params(labelsize=8)

    _bar_panel(
        ax1,
        grid=g_share,
        cmap_name="viridis",
        cbar_label="Rocket_share",
        title="3D lever map colored by Rocket_share",
    )

    flat: List[Tuple[float, int, int]] = []
    for iy in range(y_bins):
        for ix in range(x_bins):
            v = g_delta[iy][ix]
            if v == v:
                flat.append((v, iy, ix))
    flat.sort(reverse=True, key=lambda t: t[0])
    for v, iy, ix in flat[:6]:
        x_t = float(X[iy, ix])
        y_t = float(Y[iy, ix])
        z_t = float(Z[iy, ix]) + 0.03 * z_max
        ax1.text(
            x_t,
            y_t,
            z_t,
            f"{v:.0f}",
            fontsize=8,
            ha="center",
            va="center",
            color="black",
            bbox={"facecolor": "white", "alpha": 0.72, "edgecolor": "none", "pad": 1.0},
        )

    fig.suptitle("Pareto 3D lever map on cost timeline plane")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    base = Path(__file__).resolve().parent
    in_csv = base / "q1_nsga2_pareto.csv"
    out_csv = base / "q4_pareto_env.csv"
    out_png = base / "q4_pareto_env.png"
    out_grid_png = base / "q4_grid_sensitivity.png"
    out_nox_png = base / "q4_nox_feasible_counts.png"
    out_lever_png = base / "q4_pareto_lever_map.png"
    out_beta_png = base / "q4_beta_local_proxy.png"

    params = EnvParams(
        rocket_payload_ton_per_launch=150.0,
        rocket_sites_used=10,
        launches_per_site_limit_per_year=365.0 / 3.0,
        rocket_overbooking_beta=1.0,
        ea_launches_per_year=70.0,
        ea_nox_tons_per_year=68.3,
        ea_co2e_metric_tons_per_year=68877.0,
        se_gpe_mj_per_kg=53.0,
        grid_factor_metric_tons_per_kwh=3.94e-4,
        k_loss=1.0,
    )

    raw = _read_pareto_csv(in_csv)
    enriched = [_compute_metrics(r, params) for r in raw]
    _write_enriched_csv(out_csv, enriched)
    _plot_tradeoff(enriched, out_png)
    _plot_grid_sensitivity(params, out_grid_png)
    _plot_nox_feasible_counts(enriched, out_nox_png)
    _plot_tradeoff_lever_map(enriched, out_lever_png)

    knee_idx, knee = _select_knee_point(enriched)
    _plot_beta_local_proxy(knee, params, out_beta_png)
    print(f"knee_index={knee_idx}")
    for k in [
        "T_years",
        "NPV_cost_usd",
        "Throughput_tpy",
        "Rocket_share",
        "Launches_per_year_site",
        "Launches_per_year_site_delivered",
        "NOx_tpy_site",
        "CO2e_total_t_per_ton",
    ]:
        print(f"{k}={knee[k]}")


if __name__ == "__main__":
    main()
