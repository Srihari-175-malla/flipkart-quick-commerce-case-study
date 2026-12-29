"""Stage 3: Last-Mile Delivery Routing (CVRP: Nearest Neighbor + 2-opt Heuristic).

Takes 25 customer delivery orders anchored to the busiest opened dark store from Stage 2
(3.0 km SLA optimal solution), respecting a rider bag capacity limit (14 kg).

Compares:
  1) Baseline (Naive Random-FIFO Batched Dispatch) : Dispatches orders sequentially by arrival
     order up to rider bag capacity, with zero spatial clustering or route optimization.
  2) Reference (Unbatched Point-to-Point Dispatch) : 1 order per rider round-trip (reported
     in tables for full transparency).
  3) Optimized (Nearest Neighbor + 2-opt CVRP)     : Spatially greedy capacity-feasible routes
     refined with exhaustive intra-route 2-opt edge swaps.

Cost assumptions (Indian hyperlocal EV/2W fleet benchmark):
  - Fixed dispatch / trip cost : INR 45.0 per rider trip
  - Variable travel cost       : INR 12.0 per km (rider payout + fuel/EV + wear)

Outputs:
  - outputs/results/stage3_cvrp_routes.csv
  - outputs/results/stage3_summary.json
  - outputs/charts/04_cvrp_routes_comparison.png
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = PROJECT_ROOT / "outputs" / "results"
CHARTS_DIR = PROJECT_ROOT / "outputs" / "charts"

RIDER_CAPACITY_KG = 14
FIXED_COST_PER_TRIP_INR = 45.0
VAR_COST_PER_KM_INR = 12.0

FK_BLUE = "#2874F0"
FK_DARK = "#0F172A"
FK_SLATE = "#475569"
FK_GREEN = "#059669"
FK_RED = "#DC2626"

ROUTE_COLORS = [
    "#2874F0",
    "#059669",
    "#D97706",
    "#7C3AED",
    "#DC2626",
    "#0891B2",
    "#DB2777",
    "#65A30D",
    "#EA580C",
    "#4F46E5",
    "#0D9488",
    "#9333EA",
]


def set_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11.8,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.facecolor": "white",
            "figure.facecolor": "white",
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.65,
        }
    )


def dist(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def route_distance(route: list[int], coords: dict[int, tuple[float, float]], depot: tuple[float, float]) -> float:
    if not route:
        return 0.0
    total = dist(depot, coords[route[0]])
    for a, b in zip(route[:-1], route[1:]):
        total += dist(coords[a], coords[b])
    total += dist(coords[route[-1]], depot)
    return total


def naive_random_fifo_routes(orders_df: pd.DataFrame, capacity_kg: int) -> list[list[int]]:
    """Baseline: pack orders strictly in arrival (dispatch_sequence) order until capacity is full."""
    routes: list[list[int]] = []
    current_route: list[int] = []
    current_load = 0

    for idx, row in orders_df.sort_values("dispatch_sequence").iterrows():
        w = int(row["basket_weight_kg"])
        if current_route and current_load + w > capacity_kg:
            routes.append(current_route)
            current_route = [int(idx)]
            current_load = w
        else:
            current_route.append(int(idx))
            current_load += w

    if current_route:
        routes.append(current_route)
    return routes


def unbatched_single_order_routes(orders_df: pd.DataFrame) -> list[list[int]]:
    """Reference: 1 order per rider round-trip."""
    return [[int(idx)] for idx in orders_df.index]


def two_opt(route: list[int], coords: dict[int, tuple[float, float]], depot: tuple[float, float]) -> list[int]:
    """Intra-route 2-opt local search until local optimality."""
    if len(route) <= 2:
        return route[:]
    best = route[:]
    best_dist = route_distance(best, coords, depot)
    improved = True
    while improved:
        improved = False
        n = len(best)
        for i in range(n - 1):
            for j in range(i + 1, n):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                cand_dist = route_distance(candidate, coords, depot)
                if cand_dist < best_dist - 1e-9:
                    best = candidate
                    best_dist = cand_dist
                    improved = True
    return best


def nearest_neighbor_two_opt_cvrp(
    orders_df: pd.DataFrame,
    coords: dict[int, tuple[float, float]],
    weights: dict[int, int],
    depot: tuple[float, float],
    capacity_kg: int,
) -> list[list[int]]:
    """Nearest Neighbor route construction with bag capacity constraint + 2-opt refinement."""
    unvisited = set(orders_df.index.astype(int).tolist())
    routes: list[list[int]] = []

    while unvisited:
        current_pos = depot
        current_load = 0
        route: list[int] = []

        while True:
            feasible = [i for i in unvisited if current_load + weights[i] <= capacity_kg]
            if not feasible:
                break
            nxt = min(feasible, key=lambda i: dist(current_pos, coords[i]))
            route.append(nxt)
            unvisited.remove(nxt)
            current_load += weights[nxt]
            current_pos = coords[nxt]

        routes.append(two_opt(route, coords, depot))

    return routes


def evaluate_solution(
    name: str,
    routes: list[list[int]],
    coords: dict[int, tuple[float, float]],
    weights: dict[int, int],
    depot: tuple[float, float],
    n_orders: int,
) -> dict:
    dists = [route_distance(r, coords, depot) for r in routes]
    loads = [sum(weights[i] for i in r) for r in routes]
    total_dist = sum(dists)
    n_riders = len(routes)
    fixed_cost = n_riders * FIXED_COST_PER_TRIP_INR
    var_cost = total_dist * VAR_COST_PER_KM_INR
    total_cost = fixed_cost + var_cost
    return {
        "policy": name,
        "riders_used": n_riders,
        "total_distance_km": round(total_dist, 2),
        "avg_distance_per_rider_km": round(total_dist / n_riders, 2),
        "avg_bag_utilization_pct": round(float(np.mean([ld / RIDER_CAPACITY_KG * 100.0 for ld in loads])), 1),
        "fixed_dispatch_cost_inr": round(fixed_cost, 2),
        "variable_travel_cost_inr": round(var_cost, 2),
        "total_cost_inr": round(total_cost, 2),
        "cost_per_order_inr": round(total_cost / n_orders, 2),
        "route_distances": [round(d, 2) for d in dists],
        "route_loads": loads,
    }


def draw_routes_panel(
    ax: plt.Axes,
    title: str,
    routes: list[list[int]],
    coords: dict[int, tuple[float, float]],
    depot: tuple[float, float],
    hub_label: str,
    stats: dict,
    show_stop_numbers: bool = False,
) -> None:
    # 3.0 km SLA circle
    sla_circle = mpatches.Circle(
        depot,
        3.0,
        facecolor="#F1F5F9",
        alpha=0.45,
        edgecolor="#94A3B8",
        linestyle="--",
        linewidth=1.1,
        zorder=0,
    )
    ax.add_patch(sla_circle)

    for r_idx, route in enumerate(routes):
        col = ROUTE_COLORS[r_idx % len(ROUTE_COLORS)]
        pts = [depot] + [coords[i] for i in route] + [depot]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax.plot(xs, ys, color=col, lw=1.85, alpha=0.84, zorder=2, label=f"R{r_idx+1} ({len(route)} ord, {stats['route_loads'][r_idx]} kg, {stats['route_distances'][r_idx]:.1f} km)")

        # Customer markers
        for s_idx, node in enumerate(route):
            cx, cy = coords[node]
            ax.scatter(cx, cy, s=85, color=col, edgecolor="white", linewidth=1.2, zorder=4)
            if show_stop_numbers:
                ax.text(cx, cy, str(s_idx + 1), ha="center", va="center", fontsize=6.4, color="white", fontweight="bold", zorder=5)

    # Dark store hub
    ax.scatter(depot[0], depot[1], s=260, marker="s", color=FK_DARK, edgecolor="white", linewidth=2.0, zorder=6)
    ax.text(
        depot[0],
        depot[1] - 0.30,
        hub_label,
        ha="center",
        va="top",
        fontsize=8.0,
        fontweight="bold",
        color=FK_DARK,
        bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor=FK_DARK, lw=0.8, alpha=0.92),
        zorder=7,
    )

    ax.set_title(title, pad=8)
    ax.text(
        0.5,
        0.025,
        f"Riders: {stats['riders_used']}  |  Dist: {stats['total_distance_km']:.1f} km  |  Cost: ₹{stats['total_cost_inr']:,.0f} (₹{stats['cost_per_order_inr']:.1f}/order)  |  Bag Util: {stats['avg_bag_utilization_pct']:.0f}%",
        transform=ax.transAxes,
        ha="center",
        fontsize=8.2,
        fontweight="bold",
        color=FK_DARK,
        bbox=dict(boxstyle="round,pad=0.32", facecolor="white", edgecolor="#CBD5E1", lw=0.9, alpha=0.96),
        zorder=8,
    )
    ax.set_xlim(depot[0] - 3.3, depot[0] + 3.3)
    ax.set_ylim(depot[1] - 3.3, depot[1] + 3.3)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("East–West Coordinate (km)")
    ax.set_ylabel("North–South Coordinate (km)")
    ax.grid(True, alpha=0.65)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", fontsize=6.9, frameon=True, framealpha=0.92, ncol=1)


def plot_cvrp_comparison(
    base_routes: list[list[int]],
    opt_routes: list[list[int]],
    coords: dict[int, tuple[float, float]],
    depot: tuple[float, float],
    hub_info: dict,
    base_stats: dict,
    opt_stats: dict,
    unbatched_stats: dict,
) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 6.8))
    hub_label = f"{hub_info['store_id']}: {hub_info['store_name'].replace(' Hub', '')}"

    draw_routes_panel(
        ax1,
        "A. Baseline: Naive Random-FIFO Dispatch (No Clustering)",
        base_routes,
        coords,
        depot,
        hub_label,
        base_stats,
        show_stop_numbers=False,
    )
    draw_routes_panel(
        ax2,
        "B. Optimized: Nearest Neighbor + 2-opt CVRP",
        opt_routes,
        coords,
        depot,
        hub_label,
        opt_stats,
        show_stop_numbers=True,
    )

    dist_saved_km = base_stats["total_distance_km"] - opt_stats["total_distance_km"]
    dist_saved_pct = (dist_saved_km / base_stats["total_distance_km"]) * 100.0
    riders_saved = base_stats["riders_used"] - opt_stats["riders_used"]
    cost_saved_per_order = base_stats["cost_per_order_inr"] - opt_stats["cost_per_order_inr"]
    cost_saved_pct = (cost_saved_per_order / base_stats["cost_per_order_inr"]) * 100.0
    vs_unbatched_pct = (1.0 - opt_stats["total_distance_km"] / unbatched_stats["total_distance_km"]) * 100.0

    fig.suptitle(
        f"Stage 3: Last-Mile CVRP Route Optimization — {hub_info['store_name']} (25 Orders, {RIDER_CAPACITY_KG} kg Rider Cap)",
        fontsize=13,
        fontweight="bold",
        color=FK_DARK,
        y=0.975,
    )
    fig.text(
        0.5,
        0.923,
        f"vs. Naive FIFO:  Distance −{dist_saved_km:.1f} km (−{dist_saved_pct:.1f}%)   |   Riders Saved: {riders_saved} ({base_stats['riders_used']} → {opt_stats['riders_used']})   |   "
        f"Cost/Order: ₹{base_stats['cost_per_order_inr']:.1f} → ₹{opt_stats['cost_per_order_inr']:.1f} (−₹{cost_saved_per_order:.1f}, −{cost_saved_pct:.1f}%)",
        ha="center",
        fontsize=9.3,
        fontweight="bold",
        color=FK_GREEN,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#ECFDF5", edgecolor=FK_GREEN, lw=0.9),
    )
    fig.text(
        0.5,
        0.014,
        f"Reference — Unbatched 1-order/trip baseline: {unbatched_stats['riders_used']} riders, {unbatched_stats['total_distance_km']:.1f} km, "
        f"₹{unbatched_stats['cost_per_order_inr']:.1f}/order  (NN+2-opt cuts distance by {vs_unbatched_pct:.1f}% vs. unbatched).",
        ha="center",
        fontsize=8.2,
        color=FK_SLATE,
        style="italic",
    )

    plt.tight_layout(rect=[0, 0.035, 1, 0.895])
    out_path = CHARTS_DIR / "04_cvrp_routes_comparison.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    set_plot_style()

    with open(RESULTS_DIR / "stage2_network_summary.json", encoding="utf-8") as f:
        s2_summary = json.load(f)
    hub_info = s2_summary["busiest_open_store"]
    depot = (float(hub_info["x_km"]), float(hub_info["y_km"]))

    orders_df = pd.read_csv(DATA_DIR / "delivery_orders.csv").reset_index(drop=True)
    # Re-anchor dynamically around Stage 2 busiest hub using relative offsets
    orders_df["x_km"] = depot[0] + orders_df["dx_km"]
    orders_df["y_km"] = depot[1] + orders_df["dy_km"]

    coords = {int(i): (float(r["x_km"]), float(r["y_km"])) for i, r in orders_df.iterrows()}
    weights = {int(i): int(r["basket_weight_kg"]) for i, r in orders_df.iterrows()}
    n_orders = len(orders_df)

    # Solve all 3 policies
    unbatched_routes = unbatched_single_order_routes(orders_df)
    base_routes = naive_random_fifo_routes(orders_df, RIDER_CAPACITY_KG)
    opt_routes = nearest_neighbor_two_opt_cvrp(orders_df, coords, weights, depot, RIDER_CAPACITY_KG)

    unbatched_stats = evaluate_solution("Unbatched (1 order/trip)", unbatched_routes, coords, weights, depot, n_orders)
    base_stats = evaluate_solution("Naive Random-FIFO Batched", base_routes, coords, weights, depot, n_orders)
    opt_stats = evaluate_solution("NN + 2-opt CVRP", opt_routes, coords, weights, depot, n_orders)

    # Export detailed route table
    route_rows = []
    for label, routes in [("Baseline_Random_FIFO", base_routes), ("Optimized_NN_2opt", opt_routes)]:
        for r_idx, r in enumerate(routes, start=1):
            route_rows.append(
                {
                    "policy": label,
                    "rider_id": f"R{r_idx}",
                    "num_orders": len(r),
                    "total_weight_kg": sum(weights[i] for i in r),
                    "bag_utilization_pct": round(sum(weights[i] for i in r) / RIDER_CAPACITY_KG * 100.0, 1),
                    "route_distance_km": round(route_distance(r, coords, depot), 3),
                    "stop_sequence": " -> ".join([hub_info["store_id"]] + [orders_df.loc[i, "order_id"] for i in r] + [hub_info["store_id"]]),
                }
            )
    pd.DataFrame(route_rows).to_csv(RESULTS_DIR / "stage3_cvrp_routes.csv", index=False)

    # Savings summary
    dist_saved_km = base_stats["total_distance_km"] - opt_stats["total_distance_km"]
    dist_saved_pct = dist_saved_km / base_stats["total_distance_km"] * 100.0
    riders_saved = base_stats["riders_used"] - opt_stats["riders_used"]
    cost_saved_total = base_stats["total_cost_inr"] - opt_stats["total_cost_inr"]
    cost_saved_per_order = base_stats["cost_per_order_inr"] - opt_stats["cost_per_order_inr"]
    cost_saved_pct = cost_saved_total / base_stats["total_cost_inr"] * 100.0

    # Annualized extrapolation at busiest hub daily order volume (orders/day * 360)
    daily_hub_orders = float(hub_info["orders_assigned"])
    annual_hub_saving_inr = cost_saved_per_order * daily_hub_orders * 360.0
    total_net_orders = float(s2_summary["primary_solution"]["total_demand_orders"])
    annual_network_saving_inr = cost_saved_per_order * total_net_orders * 360.0

    summary = {
        "hub_store": hub_info,
        "orders_in_batch": n_orders,
        "total_weight_kg": int(orders_df["basket_weight_kg"].sum()),
        "rider_capacity_kg": RIDER_CAPACITY_KG,
        "fixed_cost_per_trip_inr": FIXED_COST_PER_TRIP_INR,
        "var_cost_per_km_inr": VAR_COST_PER_KM_INR,
        "theoretical_min_riders": int(math.ceil(orders_df["basket_weight_kg"].sum() / RIDER_CAPACITY_KG)),
        "unbatched_reference": {k: v for k, v in unbatched_stats.items() if not k.startswith("route_")},
        "baseline_random_fifo": {k: v for k, v in base_stats.items() if not k.startswith("route_")},
        "optimized_nn_2opt": {k: v for k, v in opt_stats.items() if not k.startswith("route_")},
        "savings_vs_fifo": {
            "distance_saved_km": round(dist_saved_km, 2),
            "distance_saved_pct": round(dist_saved_pct, 1),
            "riders_saved": int(riders_saved),
            "batch_cost_saved_inr": round(cost_saved_total, 2),
            "cost_per_order_saved_inr": round(cost_saved_per_order, 2),
            "cost_saved_pct": round(cost_saved_pct, 1),
            "annualized_hub_saving_inr": round(annual_hub_saving_inr, 2),
            "annualized_network_saving_inr": round(annual_network_saving_inr, 2),
        },
        "savings_vs_unbatched": {
            "distance_saved_km": round(unbatched_stats["total_distance_km"] - opt_stats["total_distance_km"], 2),
            "distance_saved_pct": round(
                (unbatched_stats["total_distance_km"] - opt_stats["total_distance_km"])
                / unbatched_stats["total_distance_km"]
                * 100.0,
                1,
            ),
            "riders_saved": int(unbatched_stats["riders_used"] - opt_stats["riders_used"]),
            "cost_per_order_saved_inr": round(
                unbatched_stats["cost_per_order_inr"] - opt_stats["cost_per_order_inr"], 2
            ),
            "cost_saved_pct": round(
                (unbatched_stats["total_cost_inr"] - opt_stats["total_cost_inr"])
                / unbatched_stats["total_cost_inr"]
                * 100.0,
                1,
            ),
        },
    }
    with open(RESULTS_DIR / "stage3_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    chart4 = plot_cvrp_comparison(
        base_routes, opt_routes, coords, depot, hub_info, base_stats, opt_stats, unbatched_stats
    )

    print("[Stage 3] Last-Mile CVRP Complete")
    print(
        f"  - Anchor Hub : {hub_info['store_id']} ({hub_info['store_name']}) | "
        f"25 orders, {summary['total_weight_kg']} kg total, {RIDER_CAPACITY_KG} kg cap (theo min {summary['theoretical_min_riders']} riders)"
    )
    print(
        f"  - Unbatched  : {unbatched_stats['riders_used']} riders | {unbatched_stats['total_distance_km']:.1f} km | "
        f"INR {unbatched_stats['cost_per_order_inr']:.2f}/order"
    )
    print(
        f"  - Naive FIFO : {base_stats['riders_used']} riders | {base_stats['total_distance_km']:.1f} km | "
        f"INR {base_stats['cost_per_order_inr']:.2f}/order"
    )
    print(
        f"  - NN + 2-opt : {opt_stats['riders_used']} riders | {opt_stats['total_distance_km']:.1f} km | "
        f"INR {opt_stats['cost_per_order_inr']:.2f}/order"
    )
    print(
        f"  - Savings vs FIFO: −{dist_saved_km:.1f} km (−{dist_saved_pct:.1f}%) | "
        f"{riders_saved} riders saved | −INR {cost_saved_per_order:.2f}/order (−{cost_saved_pct:.1f}%)"
    )
    print(f"  - Chart      : {chart4.name}")


if __name__ == "__main__":
    main()
