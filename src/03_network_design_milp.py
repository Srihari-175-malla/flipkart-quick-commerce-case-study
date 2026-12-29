"""Stage 2: Capacitated Dark Store Network Design (MILP using PuLP).

Models 5 candidate dark store hubs across Vijayawada-Tadepalli (Vijayawada-Guntur corridor)
serving 12 urban customer demand zones.

Formulation:
  Decision variables:
    y_i in {0, 1}  : 1 if candidate dark store i is opened
    x_ij >= 0      : daily orders fulfilled from store i to zone j

  Minimize:
    sum_i FixedRent_i * y_i  +  sum_(i,j in E) VarCost_ij * x_ij

  Subject to:
    1) Demand satisfaction       : sum_(i: (i,j) in E) x_ij == D_j         for all j
    2) Capacity linking          : sum_(j: (i,j) in E) x_ij <= K_i * y_i   for all i
    3) Disaggregated tightening  : x_ij <= min(D_j, K_i) * y_i             for all (i,j) in E
    4) Strict SLA eligibility    : E = {(i, j) : dist_km(i, j) <= R_sla}

Runs sensitivity sweep across R_sla in [2.5, 3.0, 4.0] km (3.0 km = 10-min delivery SLA).

Outputs:
  - outputs/results/stage2_sla_sweep.csv
  - outputs/results/stage2_assignments_3km.csv
  - outputs/results/stage2_network_summary.json
  - outputs/charts/03_network_map_and_sla_tradeoff.png
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import pulp

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = PROJECT_ROOT / "outputs" / "results"
CHARTS_DIR = PROJECT_ROOT / "outputs" / "charts"

SLA_SWEEP_KM = [2.5, 3.0, 4.0]
PRIMARY_SLA_KM = 3.0

FK_BLUE = "#2874F0"
FK_DARK = "#0F172A"
FK_SLATE = "#475569"
FK_GREEN = "#059669"
FK_RED = "#DC2626"
FK_AMBER = "#D97706"
STORE_PALETTE = {
    "DS-1": "#2874F0",
    "DS-2": "#059669",
    "DS-3": "#D97706",
    "DS-4": "#7C3AED",
    "DS-5": "#DC2626",
}


def set_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12.2,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.2,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.facecolor": "white",
            "figure.facecolor": "white",
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.65,
        }
    )


def compute_distance_matrix(stores: pd.DataFrame, zones: pd.DataFrame) -> dict[tuple[str, str], float]:
    """Euclidean distance (km) between every candidate store i and customer zone j."""
    dists: dict[tuple[str, str], float] = {}
    for _, s in stores.iterrows():
        for _, z in zones.iterrows():
            d = math.hypot(float(s["x_km"]) - float(z["x_km"]), float(s["y_km"]) - float(z["y_km"]))
            dists[(str(s["store_id"]), str(z["zone_id"]))] = d
    return dists


def solve_cflp_milp(
    stores: pd.DataFrame,
    zones: pd.DataFrame,
    dists: dict[tuple[str, str], float],
    sla_radius_km: float,
) -> dict:
    """Solve the Capacitated Facility Location MILP with disaggregated tightening."""
    store_ids = stores["store_id"].astype(str).tolist()
    zone_ids = zones["zone_id"].astype(str).tolist()
    cap = dict(zip(store_ids, stores["capacity_orders_day"].astype(float)))
    fixed_rent = dict(zip(store_ids, stores["fixed_daily_rent_inr"].astype(float)))
    var_rate = dict(zip(store_ids, stores["var_cost_per_order_km_inr"].astype(float)))
    demand = dict(zip(zone_ids, zones["daily_demand_orders"].astype(float)))

    eligible_pairs = [(i, j) for i in store_ids for j in zone_ids if dists[(i, j)] <= sla_radius_km]

    prob = pulp.LpProblem(f"Flipkart_DarkStore_CFLP_{sla_radius_km}km", pulp.LpMinimize)

    # Decision variables
    y = pulp.LpVariable.dicts("open_store", store_ids, cat="Binary")
    x = pulp.LpVariable.dicts("flow", eligible_pairs, lowBound=0, cat="Continuous")

    # Objective: Fixed daily rent + Variable delivery cost
    prob += (
        pulp.lpSum(fixed_rent[i] * y[i] for i in store_ids)
        + pulp.lpSum(var_rate[i] * dists[(i, j)] * x[(i, j)] for (i, j) in eligible_pairs),
        "Total_Daily_Network_Cost_INR",
    )

    # 1. Demand satisfaction
    for j in zone_ids:
        elig_i = [i for i in store_ids if (i, j) in x]
        if not elig_i:
            raise ValueError(f"Zone {j} has no eligible dark store within {sla_radius_km} km SLA!")
        prob += (
            pulp.lpSum(x[(i, j)] for i in elig_i) == demand[j],
            f"Demand_{j}",
        )

    # 2. Capacity linking constraints
    for i in store_ids:
        elig_j = [j for j in zone_ids if (i, j) in x]
        prob += (
            pulp.lpSum(x[(i, j)] for j in elig_j) <= cap[i] * y[i],
            f"Capacity_{i}",
        )

    # 3. Disaggregated tightening constraints: x_ij <= min(D_j, K_i) * y_i
    for i, j in eligible_pairs:
        prob += (
            x[(i, j)] <= min(demand[j], cap[i]) * y[i],
            f"Tighten_{i}_{j}",
        )

    solver = pulp.PULP_CBC_CMD(msg=0)
    status_code = prob.solve(solver)
    status_name = pulp.LpStatus[status_code]
    if status_name != "Optimal":
        raise RuntimeError(f"MILP failed at SLA={sla_radius_km} km with status: {status_name}")

    open_stores = [i for i in store_ids if pulp.value(y[i]) > 0.5]
    assignments = []
    store_load = {i: 0.0 for i in store_ids}
    total_fixed = sum(fixed_rent[i] for i in open_stores)
    total_var = 0.0
    total_order_km = 0.0
    max_assigned_dist = 0.0

    for i, j in eligible_pairs:
        qty = float(pulp.value(x[(i, j)]) or 0.0)
        if qty > 1e-4:
            d_ij = dists[(i, j)]
            c_ij = var_rate[i] * d_ij * qty
            total_var += c_ij
            total_order_km += d_ij * qty
            store_load[i] += qty
            max_assigned_dist = max(max_assigned_dist, d_ij)
            assignments.append(
                {
                    "store_id": i,
                    "zone_id": j,
                    "orders_assigned": round(qty, 2),
                    "distance_km": round(d_ij, 3),
                    "var_cost_inr": round(c_ij, 2),
                }
            )

    total_demand = sum(demand.values())
    total_cost = total_fixed + total_var
    open_cap = sum(cap[i] for i in open_stores)
    avg_dist = total_order_km / total_demand

    return {
        "sla_radius_km": sla_radius_km,
        "status": status_name,
        "open_stores_count": len(open_stores),
        "open_stores": open_stores,
        "store_load": {i: round(v, 2) for i, v in store_load.items() if i in open_stores},
        "total_open_capacity": int(open_cap),
        "network_utilization_pct": round((total_demand / open_cap) * 100.0, 1),
        "total_demand_orders": int(total_demand),
        "fixed_rent_inr_day": round(total_fixed, 2),
        "variable_delivery_inr_day": round(total_var, 2),
        "total_cost_inr_day": round(total_cost, 2),
        "cost_per_order_inr": round(total_cost / total_demand, 2),
        "avg_distance_km": round(avg_dist, 3),
        "max_assigned_distance_km": round(max_assigned_dist, 3),
        "assignments": assignments,
    }


def plot_network_and_tradeoff(
    stores: pd.DataFrame,
    zones: pd.DataFrame,
    primary_res: dict,
    sweep_df: pd.DataFrame,
) -> Path:
    """Chart 3: 2-panel spatial assignment map (3 km SLA) + Cost vs. SLA Trade-off."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 6.2), gridspec_kw={"width_ratios": [1.32, 1.0]})

    store_lookup = stores.set_index("store_id")
    zone_lookup = zones.set_index("zone_id")
    open_set = set(primary_res["open_stores"])

    # --- Panel A: Spatial Map (3.0 km SLA Optimal Network) ---
    # Coverage circles first (underneath)
    for sid in primary_res["open_stores"]:
        s = store_lookup.loc[sid]
        col = STORE_PALETTE[sid]
        circ = mpatches.Circle(
            (s["x_km"], s["y_km"]),
            PRIMARY_SLA_KM,
            facecolor=col,
            alpha=0.055,
            edgecolor=col,
            linestyle="--",
            linewidth=1.1,
            zorder=1,
        )
        ax1.add_patch(circ)

    # Assignment arcs scaled by order flow
    for a in primary_res["assignments"]:
        s = store_lookup.loc[a["store_id"]]
        z = zone_lookup.loc[a["zone_id"]]
        col = STORE_PALETTE[a["store_id"]]
        lw = 1.2 + 3.0 * (a["orders_assigned"] / 165.0)
        ax1.plot(
            [s["x_km"], z["x_km"]],
            [s["y_km"], z["y_km"]],
            color=col,
            linewidth=lw,
            alpha=0.72,
            zorder=2,
        )

    # Customer zones
    zone_primary_store = {}
    for a in primary_res["assignments"]:
        zid = a["zone_id"]
        if zid not in zone_primary_store or a["orders_assigned"] > zone_primary_store[zid][1]:
            zone_primary_store[zid] = (a["store_id"], a["orders_assigned"])

    # Manual offsets for crisp non-overlapping zone labels
    zone_label_offsets = {
        "CZ-01": (0.28, -0.58),
        "CZ-02": (-0.05, 0.62),
        "CZ-03": (-0.65, -0.58),
        "CZ-04": (0.85, 0.25),
        "CZ-05": (0.05, -0.58),
        "CZ-06": (0.72, 0.52),
        "CZ-07": (-0.15, -0.58),
        "CZ-08": (-0.25, -0.62),
        "CZ-09": (0.65, 0.55),
        "CZ-10": (-0.25, 0.58),
        "CZ-11": (0.92, -0.32),
        "CZ-12": (0.0, -0.58),
    }

    for _, z in zones.iterrows():
        zid = str(z["zone_id"])
        p_sid = zone_primary_store[zid][0]
        col = STORE_PALETTE[p_sid]
        size = 75 + 0.55 * float(z["daily_demand_orders"])
        ax1.scatter(
            z["x_km"],
            z["y_km"],
            s=size,
            color="white",
            edgecolor=col,
            linewidth=2.0,
            zorder=4,
        )
        ox, oy = zone_label_offsets.get(zid, (0.0, 0.3))
        short_name = z["zone_name"].split("/")[0].replace(" (GNT Link)", "").strip()
        ax1.text(
            z["x_km"] + ox,
            z["y_km"] + oy,
            f"{zid} {short_name}\n({int(z['daily_demand_orders'])})",
            fontsize=6.6,
            color=FK_DARK,
            ha="center",
            va="center",
            zorder=6,
            bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.86),
        )

    # Candidate dark stores (open vs closed) — callout boxes placed in open pockets
    store_label_offsets = {
        "DS-1": (-1.35, 1.55),
        "DS-2": (0.95, -2.55),
        "DS-3": (-1.85, 2.35),
        "DS-4": (0.0, -0.52),
        "DS-5": (-1.95, -0.35),
    }
    for _, s in stores.iterrows():
        sid = str(s["store_id"])
        ox, oy = store_label_offsets.get(sid, (0, 0.38))
        lx, ly = float(s["x_km"]) + ox, float(s["y_km"]) + oy
        if sid in open_set:
            col = STORE_PALETTE[sid]
            load = int(round(primary_res["store_load"][sid]))
            cap = int(s["capacity_orders_day"])
            ax1.scatter(
                s["x_km"],
                s["y_km"],
                s=220,
                marker="s",
                color=col,
                edgecolor="white",
                linewidth=2.0,
                zorder=5,
            )
            ax1.annotate(
                f"{sid}: {s['store_name'].replace(' Hub', '').replace(' Corridor', '')}\n[{load}/{cap} ord]",
                xy=(s["x_km"], s["y_km"]),
                xytext=(lx, ly),
                fontsize=7.0,
                fontweight="bold",
                color=col,
                ha="center",
                va="center",
                zorder=7,
                bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor=col, lw=0.95, alpha=0.96),
                arrowprops=dict(arrowstyle="-", color=col, lw=0.85, alpha=0.7),
            )
        else:
            ax1.scatter(
                s["x_km"],
                s["y_km"],
                s=180,
                marker="X",
                color="#94A3B8",
                edgecolor="#475569",
                linewidth=1.1,
                zorder=5,
            )
            ax1.text(
                lx,
                ly,
                f"{sid} (Closed)",
                fontsize=6.9,
                fontweight="bold",
                color="#64748B",
                ha="center",
                va="center",
                zorder=7,
                bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="#CBD5E1", lw=0.6, alpha=0.92),
            )

    ax1.set_title(
        f"A. Optimal Dark Store Network (R_SLA = {PRIMARY_SLA_KM:.1f} km | {primary_res['open_stores_count']} Stores Open)"
    )
    ax1.set_xlabel("East–West Offset from Benz Circle (km)")
    ax1.set_ylabel("North–South Offset from Benz Circle (km)")
    ax1.set_xlim(-5.9, 5.6)
    ax1.set_ylim(-5.0, 4.4)
    ax1.set_aspect("equal", adjustable="box")
    ax1.grid(True, alpha=0.7)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Compact legend
    legend_handles = [
        plt.Line2D([0], [0], marker="s", color="w", label="Open Dark Store", markerfacecolor=FK_BLUE, markersize=9),
        plt.Line2D([0], [0], marker="X", color="w", label="Closed Candidate", markerfacecolor="#94A3B8", markeredgecolor="#475569", markersize=9),
        plt.Line2D([0], [0], marker="o", color="w", label="Customer Zone (Orders/d)", markerfacecolor="white", markeredgecolor=FK_SLATE, markeredgewidth=1.8, markersize=8),
        plt.Line2D([0], [0], color=FK_SLATE, ls="--", lw=1.2, label="3.0 km SLA Boundary"),
    ]
    ax1.legend(handles=legend_handles, loc="lower right", fontsize=7.6, frameon=True, framealpha=0.95)

    # --- Panel B: Cost vs. SLA Radius Trade-Off ---
    x = np.arange(len(sweep_df))
    fixed_vals = sweep_df["fixed_rent_inr_day"].values / 1000.0
    var_vals = sweep_df["variable_delivery_inr_day"].values / 1000.0
    tot_vals = sweep_df["total_cost_inr_day"].values / 1000.0

    w = 0.56
    ax2.bar(x, fixed_vals, width=w, color=FK_BLUE, edgecolor="white", lw=1.0, label="Fixed Dark Store Rent", zorder=3)
    ax2.bar(
        x,
        var_vals,
        width=w,
        bottom=fixed_vals,
        color=FK_AMBER,
        edgecolor="white",
        lw=1.0,
        label="Variable Delivery Cost",
        zorder=3,
    )

    # Overlay trend line for total cost
    ax2.plot(x, tot_vals, color=FK_DARK, marker="o", markersize=7, lw=2.0, zorder=5, label="Total Daily Cost")

    for xi, f_v, v_v, t_v, row in zip(x, fixed_vals, var_vals, tot_vals, sweep_df.itertuples()):
        ax2.text(
            xi,
            t_v + 1.4,
            f"₹{row.total_cost_inr_day:,.0f}/d\n({row.open_stores_count} stores | ₹{row.cost_per_order_inr:.1f}/ord)",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color=FK_DARK,
            zorder=6,
            bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.85),
        )
        ax2.text(xi, f_v / 2, f"₹{f_v:.1f}k", ha="center", va="center", fontsize=8.0, color="white", fontweight="bold")
        ax2.text(xi, f_v + v_v / 2, f"₹{v_v:.1f}k", ha="center", va="center", fontsize=8.0, color="white", fontweight="bold")

    # Highlight chosen 3.0 km SLA cleanly with badge below bar base + subtle box outline
    ax2.text(
        1,
        2.0,
        "Selected\n10-min SLA",
        ha="center",
        va="bottom",
        fontsize=7.6,
        fontweight="bold",
        color=FK_GREEN,
        bbox=dict(boxstyle="round,pad=0.22", facecolor="#ECFDF5", edgecolor=FK_GREEN, lw=0.9),
        zorder=6,
    )

    ax2.set_title("B. Cost vs. SLA Radius Trade-Off (MILP Sweep)")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{r:.1f} km SLA" for r in sweep_df["sla_radius_km"]], fontsize=9.8, fontweight="bold")
    ax2.set_ylabel("Total Daily Network Cost (INR thousands)")
    ax2.yaxis.set_major_formatter(mticker.FormatStrFormatter("₹%dk"))
    ax2.set_ylim(0, max(tot_vals) * 1.24)
    ax2.grid(True, axis="y", alpha=0.8)
    ax2.legend(loc="upper right", fontsize=8.2)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # Extra info line on avg distance
    dist_note = "  |  ".join(
        f"{r.sla_radius_km:.1f}km: avg {r.avg_distance_km:.2f} km, util {r.network_utilization_pct:.0f}%"
        for r in sweep_df.itertuples()
    )
    fig.suptitle(
        "Stage 2: Capacitated Dark Store Network Design (MILP) — Vijayawada–Tadepalli (VJA–GNT Corridor)",
        fontsize=13,
        fontweight="bold",
        color=FK_DARK,
        y=0.97,
    )
    fig.text(
        0.5,
        0.916,
        f"Total Demand: {primary_res['total_demand_orders']:,} orders/day across 12 zones  |  {dist_note}",
        ha="center",
        fontsize=8.9,
        color=FK_SLATE,
    )

    plt.tight_layout(rect=[0, 0.01, 1, 0.89])
    out_path = CHARTS_DIR / "03_network_map_and_sla_tradeoff.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    set_plot_style()

    stores = pd.read_csv(DATA_DIR / "dark_stores.csv")
    zones = pd.read_csv(DATA_DIR / "customer_zones.csv")
    dists = compute_distance_matrix(stores, zones)

    sweep_results = []
    primary_res = None
    for r_sla in SLA_SWEEP_KM:
        res = solve_cflp_milp(stores, zones, dists, r_sla)
        sweep_results.append(res)
        if abs(r_sla - PRIMARY_SLA_KM) < 1e-6:
            primary_res = res

    assert primary_res is not None

    sweep_rows = [
        {
            "sla_radius_km": r["sla_radius_km"],
            "status": r["status"],
            "open_stores_count": r["open_stores_count"],
            "open_stores": ", ".join(r["open_stores"]),
            "total_open_capacity": r["total_open_capacity"],
            "network_utilization_pct": r["network_utilization_pct"],
            "fixed_rent_inr_day": r["fixed_rent_inr_day"],
            "variable_delivery_inr_day": r["variable_delivery_inr_day"],
            "total_cost_inr_day": r["total_cost_inr_day"],
            "cost_per_order_inr": r["cost_per_order_inr"],
            "avg_distance_km": r["avg_distance_km"],
            "max_assigned_distance_km": r["max_assigned_distance_km"],
        }
        for r in sweep_results
    ]
    sweep_df = pd.DataFrame(sweep_rows)
    sweep_df.to_csv(RESULTS_DIR / "stage2_sla_sweep.csv", index=False)

    assign_df = pd.DataFrame(primary_res["assignments"]).merge(
        stores[["store_id", "store_name"]], on="store_id", how="left"
    ).merge(
        zones[["zone_id", "zone_name"]], on="zone_id", how="left"
    ).sort_values(["store_id", "zone_id"])
    assign_df.to_csv(RESULTS_DIR / "stage2_assignments_3km.csv", index=False)

    # Identify busiest opened dark store at primary 3.0 km SLA
    busiest_sid, busiest_load = max(primary_res["store_load"].items(), key=lambda kv: kv[1])
    busiest_row = stores.loc[stores["store_id"] == busiest_sid].iloc[0]

    # Compare 3.0 km vs 2.5 km and 4.0 km
    c_25 = sweep_df.loc[sweep_df["sla_radius_km"] == 2.5, "total_cost_inr_day"].iloc[0]
    c_30 = sweep_df.loc[sweep_df["sla_radius_km"] == 3.0, "total_cost_inr_day"].iloc[0]
    c_40 = sweep_df.loc[sweep_df["sla_radius_km"] == 4.0, "total_cost_inr_day"].iloc[0]

    summary = {
        "primary_sla_km": PRIMARY_SLA_KM,
        "primary_solution": {k: v for k, v in primary_res.items() if k != "assignments"},
        "busiest_open_store": {
            "store_id": busiest_sid,
            "store_name": str(busiest_row["store_name"]),
            "x_km": float(busiest_row["x_km"]),
            "y_km": float(busiest_row["y_km"]),
            "orders_assigned": float(busiest_load),
            "capacity_orders_day": int(busiest_row["capacity_orders_day"]),
            "utilization_pct": round(busiest_load / float(busiest_row["capacity_orders_day"]) * 100.0, 1),
        },
        "sla_sweep": sweep_rows,
        "cost_delta_25_to_30_inr_day": round(float(c_25 - c_30), 2),
        "cost_delta_30_to_40_inr_day": round(float(c_30 - c_40), 2),
        "annualized_saving_30_vs_25_inr": round(float((c_25 - c_30) * 360), 2),
    }
    with open(RESULTS_DIR / "stage2_network_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    chart3 = plot_network_and_tradeoff(stores, zones, primary_res, sweep_df)

    print("[Stage 2] Dark Store Network MILP Complete")
    for r in sweep_rows:
        print(
            f"  - SLA {r['sla_radius_km']:.1f} km : {r['open_stores_count']} stores [{r['open_stores']}] | "
            f"Fixed INR {r['fixed_rent_inr_day']:,.0f} + Var INR {r['variable_delivery_inr_day']:,.0f} = "
            f"INR {r['total_cost_inr_day']:,.0f}/day (INR {r['cost_per_order_inr']:.2f}/ord, avg {r['avg_distance_km']:.2f} km)"
        )
    print(
        f"  - Busiest Hub (3.0 km) : {busiest_sid} ({busiest_row['store_name']}) — "
        f"{busiest_load:.0f}/{int(busiest_row['capacity_orders_day'])} orders ({summary['busiest_open_store']['utilization_pct']:.1f}% util)"
    )
    print(f"  - Chart : {chart3.name}")


if __name__ == "__main__":
    main()
