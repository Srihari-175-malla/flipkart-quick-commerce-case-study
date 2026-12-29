"""Stage 1: Inventory Turnaround Optimization (EOQ, Safety Stock, ROP & Newsvendor).

Models 20 SKUs across Flipkart Grocery & Flipkart Minutes (Vijayawada FC):
  - 12 Staple SKUs    : EOQ + Safety Stock + Reorder Point (ROP) optimization
  - 8 Perishable SKUs : Newsvendor model comparing Zero-Salvage vs. 8 PM Clearance Discount

Anchor SKUs:
  - SKU-01 (5 kg Sona Masoori Rice)   : D=72,000, mu=200/d, sd=40/d, L=4d, S=INR 2,500, H=INR 90/u/yr
  - SKU-13 (Fresh Milk & Curd Combo)  : mu=300/d, sd=50/d, c=INR 40, p=INR 60, v=0 vs. v=INR 25

Outputs:
  - outputs/results/stage1_staples_eoq.csv
  - outputs/results/stage1_perishables_newsvendor.csv
  - outputs/results/stage1_summary.json
  - outputs/charts/01_eoq_cost_tradeoff.png
  - outputs/charts/02_newsvendor_salvage_impact.png
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from scipy.stats import norm

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = PROJECT_ROOT / "outputs" / "results"
CHARTS_DIR = PROJECT_ROOT / "outputs" / "charts"

# Clean corporate palette (Flipkart-inspired)
FK_BLUE = "#2874F0"
FK_DARK = "#0F172A"
FK_SLATE = "#475569"
FK_GREEN = "#059669"
FK_RED = "#DC2626"
FK_AMBER = "#D97706"
FK_LIGHT_BG = "#F8FAFC"


def set_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.facecolor": "white",
            "figure.facecolor": "white",
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "legend.frameon": True,
            "legend.facecolor": "white",
            "legend.edgecolor": "#CBD5E1",
        }
    )


def optimize_staples(df_staples: pd.DataFrame) -> pd.DataFrame:
    """Compute EOQ, Safety Stock, ROP, CSL, and total cost comparison for staple SKUs."""
    records = []
    for _, row in df_staples.iterrows():
        D = float(row["annual_demand"])
        mu_d = float(row["daily_demand_mean"])
        sd_d = float(row["daily_demand_std"])
        L = float(row["lead_time_days"])
        S = float(row["ordering_cost_inr"])
        H = float(row["holding_cost_inr_yr"])
        target_csl = float(row["target_csl"])
        cur_Q = float(row["current_order_qty"])
        cur_ROP = float(row["current_rop"])

        # Lead-time demand distribution
        mu_lt = mu_d * L
        sd_lt = sd_d * math.sqrt(L)

        # Current policy metrics
        cur_orders_yr = D / cur_Q
        cur_order_cost = cur_orders_yr * S
        cur_hold_cost = (cur_Q / 2.0) * H
        cur_ss = max(0.0, cur_ROP - mu_lt)
        cur_ss_hold_cost = cur_ss * H
        cur_cycle_total_cost = cur_order_cost + cur_hold_cost
        cur_total_cost_incl_ss = cur_cycle_total_cost + cur_ss_hold_cost
        cur_z = (cur_ROP - mu_lt) / sd_lt if sd_lt > 0 else 0.0
        cur_csl = float(norm.cdf(cur_z))

        # Optimal EOQ + Safety Stock + ROP
        eoq = math.sqrt((2.0 * D * S) / H)
        z_target = float(norm.ppf(target_csl))
        ss_exact = z_target * sd_lt
        ss_opt = math.ceil(ss_exact)
        rop_opt = math.ceil(mu_lt + ss_exact)

        opt_orders_yr = D / eoq
        opt_order_cost = opt_orders_yr * S
        opt_hold_cost = (eoq / 2.0) * H
        opt_ss_hold_cost = ss_opt * H
        opt_cycle_total_cost = opt_order_cost + opt_hold_cost
        opt_total_cost_incl_ss = opt_cycle_total_cost + opt_ss_hold_cost

        cycle_saving = cur_cycle_total_cost - opt_cycle_total_cost
        cycle_saving_pct = (cycle_saving / cur_cycle_total_cost) * 100.0
        total_saving_incl_ss = cur_total_cost_incl_ss - opt_total_cost_incl_ss

        records.append(
            {
                "sku_id": row["sku_id"],
                "sku_name": row["sku_name"],
                "is_anchor": bool(row["is_anchor"]),
                "annual_demand": int(D),
                "lead_time_days": int(L),
                "sigma_lt": round(sd_lt, 2),
                "current_Q": int(cur_Q),
                "optimal_EOQ": round(eoq, 1),
                "current_orders_yr": round(cur_orders_yr, 1),
                "optimal_orders_yr": round(opt_orders_yr, 1),
                "current_ROP": int(cur_ROP),
                "optimal_SS": int(ss_opt),
                "optimal_ROP": int(rop_opt),
                "z_target": round(z_target, 3),
                "current_CSL_pct": round(cur_csl * 100.0, 1),
                "target_CSL_pct": round(target_csl * 100.0, 1),
                "current_ordering_cost_inr": round(cur_order_cost, 2),
                "current_holding_cost_inr": round(cur_hold_cost, 2),
                "current_cycle_cost_inr": round(cur_cycle_total_cost, 2),
                "optimal_ordering_cost_inr": round(opt_order_cost, 2),
                "optimal_holding_cost_inr": round(opt_hold_cost, 2),
                "optimal_cycle_cost_inr": round(opt_cycle_total_cost, 2),
                "optimal_ss_holding_cost_inr": round(opt_ss_hold_cost, 2),
                "optimal_total_cost_incl_ss_inr": round(opt_total_cost_incl_ss, 2),
                "annual_cycle_saving_inr": round(cycle_saving, 2),
                "cycle_saving_pct": round(cycle_saving_pct, 2),
                "net_saving_incl_ss_inr": round(total_saving_incl_ss, 2),
            }
        )
    return pd.DataFrame(records)


def newsvendor_metrics(mu: float, sd: float, p: float, c: float, v: float, Q: float | None = None) -> dict:
    """Exact closed-form Normal Newsvendor metrics.

    Note on leftover units:
      E[(Q - D)^+] = sigma * [phi(z) + z * Phi(z)]
      E[(D - Q)^+] = sigma * [phi(z) - z * (1 - Phi(z))]
      E[Profit]    = (p - c)*Q - (p - v)*E[(Q - D)^+]  (equivalently)
                   = (p - c)*mu - (p - v)*sigma*phi(z) when Q = Q*
    """
    cu = p - c
    co = c - v
    cr = cu / (cu + co)
    z_star = float(norm.ppf(cr))
    q_cont = mu + z_star * sd
    q_use = math.ceil(q_cont) if Q is None else float(Q)
    z_use = (q_use - mu) / sd

    phi = float(norm.pdf(z_use))
    cdf = float(norm.cdf(z_use))

    # Expected leftover units at end of day and expected stockout units
    exp_leftover = sd * (phi + z_use * cdf)
    exp_shortage = sd * (phi - z_use * (1.0 - cdf))
    exp_sales_full = mu - exp_shortage
    exp_overage_cost = co * exp_leftover
    exp_salvage_rev = v * exp_leftover
    exp_profit = (p - c) * exp_sales_full - (c - v) * exp_leftover

    return {
        "Cu": cu,
        "Co": co,
        "CR": cr,
        "z": z_use,
        "Q_cont": q_cont,
        "Q": int(q_use),
        "exp_leftover_units": exp_leftover,
        "exp_shortage_units": exp_shortage,
        "exp_sales_full": exp_sales_full,
        "exp_overage_cost_inr": exp_overage_cost,
        "exp_salvage_rev_inr": exp_salvage_rev,
        "exp_profit_inr": exp_profit,
        "service_level_pct": cdf * 100.0,
    }


def optimize_perishables(df_perish: pd.DataFrame) -> pd.DataFrame:
    """Compare Base (zero salvage) vs. 8 PM Clearance Discount salvage for perishable SKUs."""
    records = []
    for _, row in df_perish.iterrows():
        mu = float(row["daily_demand_mean"])
        sd = float(row["daily_demand_std"])
        c = float(row["unit_cost_inr"])
        p = float(row["selling_price_inr"])
        v0 = float(row["salvage_base_inr"])
        v1 = float(row["salvage_clearance_inr"])
        days = int(row["operating_days"])

        base = newsvendor_metrics(mu, sd, p, c, v0)
        # Counterfactual: applying clearance discount to same base Q (pure waste cost cut)
        fixed_q_clr = newsvendor_metrics(mu, sd, p, c, v1, Q=base["Q"])
        # Full re-optimization with 8 PM clearance salvage
        opt_clr = newsvendor_metrics(mu, sd, p, c, v1)

        daily_profit_gain = opt_clr["exp_profit_inr"] - base["exp_profit_inr"]
        overage_cost_reduction_opt = base["exp_overage_cost_inr"] - opt_clr["exp_overage_cost_inr"]
        overage_cost_reduction_pct = (overage_cost_reduction_opt / base["exp_overage_cost_inr"]) * 100.0
        fixed_q_waste_cost_cut_pct = (
            (base["exp_overage_cost_inr"] - fixed_q_clr["exp_overage_cost_inr"])
            / base["exp_overage_cost_inr"]
            * 100.0
        )

        records.append(
            {
                "sku_id": row["sku_id"],
                "sku_name": row["sku_name"],
                "is_anchor": bool(row["is_anchor"]),
                "mu_daily": mu,
                "sd_daily": sd,
                "cost_inr": c,
                "price_inr": p,
                "salvage_base_inr": v0,
                "salvage_clearance_inr": v1,
                "CR_base": round(base["CR"], 3),
                "Q_star_base": base["Q"],
                "Q_star_base_cont": round(base["Q_cont"], 2),
                "service_level_base_pct": round(base["service_level_pct"], 1),
                "exp_landfill_units_base": round(base["exp_leftover_units"], 2),
                "exp_overage_cost_base_inr_day": round(base["exp_overage_cost_inr"], 2),
                "exp_profit_base_inr_day": round(base["exp_profit_inr"], 2),
                "CR_clearance": round(opt_clr["CR"], 3),
                "Q_star_clearance": opt_clr["Q"],
                "Q_star_clearance_cont": round(opt_clr["Q_cont"], 2),
                "service_level_clearance_pct": round(opt_clr["service_level_pct"], 1),
                "exp_cleared_units_opt": round(opt_clr["exp_leftover_units"], 2),
                "exp_salvage_rev_opt_inr_day": round(opt_clr["exp_salvage_rev_inr"], 2),
                "exp_overage_cost_opt_inr_day": round(opt_clr["exp_overage_cost_inr"], 2),
                "exp_overage_cost_fixedQ_inr_day": round(fixed_q_clr["exp_overage_cost_inr"], 2),
                "fixedQ_overage_cost_cut_pct": round(fixed_q_waste_cost_cut_pct, 1),
                "opt_overage_cost_cut_inr_day": round(overage_cost_reduction_opt, 2),
                "opt_overage_cost_cut_pct": round(overage_cost_reduction_pct, 1),
                "exp_profit_clearance_inr_day": round(opt_clr["exp_profit_inr"], 2),
                "daily_profit_gain_inr": round(daily_profit_gain, 2),
                "annual_profit_gain_inr": round(daily_profit_gain * days, 2),
            }
        )
    return pd.DataFrame(records)


def plot_eoq_tradeoff(sku_a_row: pd.Series, sku_a_res: pd.Series) -> Path:
    """Chart 1: Ordering vs. Holding vs. Total Cycle Cost curve for SKU A."""
    D = float(sku_a_row["annual_demand"])
    S = float(sku_a_row["ordering_cost_inr"])
    H = float(sku_a_row["holding_cost_inr_yr"])
    q_cur = float(sku_a_res["current_Q"])
    q_opt = float(sku_a_res["optimal_EOQ"])

    q_vals = np.linspace(550, 3800, 400)
    ord_cost = (D / q_vals) * S
    hold_cost = (q_vals / 2.0) * H
    tot_cost = ord_cost + hold_cost

    cur_tot = float(sku_a_res["current_cycle_cost_inr"])
    opt_tot = float(sku_a_res["optimal_cycle_cost_inr"])
    saving = float(sku_a_res["annual_cycle_saving_inr"])
    saving_pct = float(sku_a_res["cycle_saving_pct"])

    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    ax.plot(q_vals, tot_cost / 1000, color=FK_DARK, lw=2.8, label="Total Cycle Cost (Ordering + Holding)")
    ax.plot(q_vals, ord_cost / 1000, color=FK_RED, lw=2.0, ls="--", label="Annual Ordering Cost: (D/Q)·S")
    ax.plot(q_vals, hold_cost / 1000, color=FK_BLUE, lw=2.0, ls="-.", label="Annual Holding Cost: (Q/2)·H")

    # Highlight Current Q=1,000 vs Optimal EOQ=2,000
    ax.axvline(q_cur, color=FK_RED, lw=1.2, ls=":", alpha=0.8)
    ax.axvline(q_opt, color=FK_GREEN, lw=1.2, ls=":", alpha=0.8)

    ax.scatter([q_cur], [cur_tot / 1000], color=FK_RED, s=110, zorder=5, edgecolor="white", linewidth=1.6)
    ax.scatter([q_opt], [opt_tot / 1000], color=FK_GREEN, s=130, zorder=5, edgecolor="white", linewidth=1.6, marker="D")

    # Cost gap bracket arrow between current and optimal total cost
    ax.annotate(
        "",
        xy=(q_cur + 55, opt_tot / 1000),
        xytext=(q_cur + 55, cur_tot / 1000),
        arrowprops=dict(arrowstyle="<->", color=FK_GREEN, lw=1.8),
    )
    ax.text(
        q_cur + 175,
        (cur_tot + opt_tot) / 2000 + 38,
        f"−INR {saving:,.0f}/yr cycle ({saving_pct:.1f}%)\nNet of SS hold: −INR {sku_a_res['net_saving_incl_ss_inr']:,.0f}/yr",
        color=FK_GREEN,
        fontsize=8.5,
        fontweight="bold",
        va="center",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor=FK_GREEN, lw=0.7, alpha=0.95),
    )

    ax.annotate(
        f"Current Policy\nQ = {int(q_cur):,} units\nCost = INR {cur_tot:,.0f}/yr\nROP = {int(sku_a_res['current_ROP'])} (50% CSL)",
        xy=(q_cur, cur_tot / 1000),
        xytext=(q_cur + 280, cur_tot / 1000 + 82),
        fontsize=8.8,
        fontweight="bold",
        color=FK_RED,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#FEF2F2", edgecolor=FK_RED, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=FK_RED, lw=1.3),
    )
    ax.annotate(
        f"Optimal EOQ Policy\nQ* = {int(round(q_opt)):,} units\nCost = INR {opt_tot:,.0f}/yr\nROP = {int(sku_a_res['optimal_ROP'])} (95% CSL, SS={int(sku_a_res['optimal_SS'])})",
        xy=(q_opt, opt_tot / 1000),
        xytext=(q_opt + 280, opt_tot / 1000 - 110),
        fontsize=8.8,
        fontweight="bold",
        color=FK_GREEN,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#ECFDF5", edgecolor=FK_GREEN, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=FK_GREEN, lw=1.3),
    )

    # Crossover callout
    ax.scatter([q_opt], [(opt_tot / 2) / 1000], color=FK_AMBER, s=65, zorder=5, edgecolor="white", linewidth=1.2)
    ax.text(
        q_opt,
        (opt_tot / 2) / 1000 - 38,
        "Ordering = Holding\n(INR 90k each)",
        ha="center",
        fontsize=8.2,
        color=FK_SLATE,
        bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="#E2E8F0", lw=0.7, alpha=0.92),
    )

    ax.set_title("Stage 1A: EOQ Cost Trade-Off — SKU-01 (5 kg Sona Masoori Rice)", pad=14)
    fig.text(
        0.5,
        0.925,
        "D = 72,000 units/yr  |  S = INR 2,500/order  |  H = INR 90/unit/yr  |  L = 4 days, σd = 40/day  |  Safety Stock Hold = INR 11,880/yr",
        ha="center",
        fontsize=9,
        color=FK_SLATE,
    )
    ax.set_xlabel("Order Quantity, Q (units per replenishment order)")
    ax.set_ylabel("Annual Inventory Cost (INR thousands)")
    ax.set_xlim(550, 3800)
    ax.set_ylim(0, 380)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("₹%dk"))
    ax.grid(True, alpha=0.8)
    ax.legend(loc="upper right", fontsize=9.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0.01, 1, 0.91])
    out_path = CHARTS_DIR / "01_eoq_cost_tradeoff.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def plot_newsvendor_impact(sku_b_row: pd.Series, sku_b_res: pd.Series) -> Path:
    """Chart 2: Newsvendor CR, Optimal Q*, Overage/Waste Cost & Daily Profit (Base vs. 8 PM Clearance)."""
    mu = float(sku_b_row["daily_demand_mean"])
    sd = float(sku_b_row["daily_demand_std"])
    c = float(sku_b_row["unit_cost_inr"])
    p = float(sku_b_row["selling_price_inr"])
    v0 = float(sku_b_row["salvage_base_inr"])
    v1 = float(sku_b_row["salvage_clearance_inr"])

    q_grid = np.linspace(190, 390, 300)
    prof_base = [newsvendor_metrics(mu, sd, p, c, v0, q)["exp_profit_inr"] for q in q_grid]
    prof_clr = [newsvendor_metrics(mu, sd, p, c, v1, q)["exp_profit_inr"] for q in q_grid]

    q_b = int(sku_b_res["Q_star_base"])
    q_c = int(sku_b_res["Q_star_clearance"])
    p_b = float(sku_b_res["exp_profit_base_inr_day"])
    p_c = float(sku_b_res["exp_profit_clearance_inr_day"])
    cr_b = float(sku_b_res["CR_base"])
    cr_c = float(sku_b_res["CR_clearance"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.8), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # Panel A: Expected Daily Profit Curve vs. Order Quantity Q
    ax1.plot(q_grid, prof_base, color=FK_RED, lw=2.3, ls="--", label=f"No Clearance (v = ₹0 | CR = {cr_b:.3f})")
    ax1.plot(q_grid, prof_clr, color=FK_GREEN, lw=2.6, label=f"8 PM Clearance (v = ₹25 | CR = {cr_c:.3f})")
    ax1.axvline(mu, color=FK_SLATE, lw=1.0, ls=":", alpha=0.8, label=f"Mean Demand (μ = {int(mu)}/day)")

    ax1.scatter([q_b], [p_b], color=FK_RED, s=110, zorder=5, edgecolor="white", lw=1.5)
    ax1.scatter([q_c], [p_c], color=FK_GREEN, s=120, zorder=5, edgecolor="white", lw=1.5, marker="D")

    ax1.annotate(
        f"Base Q* = {q_b}\n₹{p_b:,.0f}/day",
        xy=(q_b, p_b),
        xytext=(q_b - 58, p_b - 330),
        fontsize=8.7,
        fontweight="bold",
        color=FK_RED,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor=FK_RED, lw=0.9),
        arrowprops=dict(arrowstyle="->", color=FK_RED, lw=1.2),
    )
    ax1.annotate(
        f"Clearance Q* = {q_c}\n₹{p_c:,.0f}/day (+₹{p_c - p_b:,.0f}/d)",
        xy=(q_c, p_c),
        xytext=(q_c + 8, p_c - 320),
        fontsize=8.7,
        fontweight="bold",
        color=FK_GREEN,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#ECFDF5", edgecolor=FK_GREEN, lw=0.9),
        arrowprops=dict(arrowstyle="->", color=FK_GREEN, lw=1.2),
    )

    ax1.set_title("A. Expected Daily Profit vs. Order Quantity (Q)")
    ax1.set_xlabel("Daily Order Quantity, Q (combos/day)")
    ax1.set_ylabel("Expected Daily Profit (INR)")
    ax1.yaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax1.set_xlim(190, 395)
    ax1.set_ylim(3800, 5600)
    ax1.grid(True, alpha=0.8)
    ax1.legend(loc="lower center", fontsize=8.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: Overage / Waste Financial Loss & Landfill Impact
    scenarios = [
        f"Base Policy\n(v=₹0, Q*={q_b})",
        f"8 PM Clearance\n(Fixed Q={q_b})",
        f"8 PM Clearance\n(Optimal Q*={q_c})",
    ]
    overage_costs = [
        float(sku_b_res["exp_overage_cost_base_inr_day"]),
        float(sku_b_res["exp_overage_cost_fixedQ_inr_day"]),
        float(sku_b_res["exp_overage_cost_opt_inr_day"]),
    ]
    bar_colors = [FK_RED, FK_AMBER, FK_GREEN]
    x = np.arange(len(scenarios))
    bars = ax2.bar(x, overage_costs, color=bar_colors, width=0.58, edgecolor="white", linewidth=1.2, zorder=3)

    sub_labels = [
        f"{sku_b_res['exp_landfill_units_base']:.1f} units/d\nlandfill loss",
        f"−{sku_b_res['fixedQ_overage_cost_cut_pct']:.1f}% cost\n({sku_b_res['exp_landfill_units_base']:.1f} u rescued)",
        f"−{sku_b_res['opt_overage_cost_cut_pct']:.1f}% cost\n({sku_b_res['exp_cleared_units_opt']:.1f} u cleared)",
    ]
    for bar, val, slbl in zip(bars, overage_costs, sub_labels):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            val + 14,
            f"₹{val:,.0f}/day",
            ha="center",
            va="bottom",
            fontsize=9.8,
            fontweight="bold",
            color=FK_DARK,
        )
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            val / 2,
            slbl,
            ha="center",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color="white",
        )

    ax2.set_title("B. Expected Daily Waste / Overage Cost Impact")
    ax2.set_xticks(x)
    ax2.set_xticklabels(scenarios, fontsize=9.0)
    ax2.set_ylabel("Expected Daily Overage Loss (INR/day)")
    ax2.yaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax2.set_ylim(0, 540)
    ax2.grid(True, axis="y", alpha=0.8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # Note about rescued units
    ax2.text(
        0.5,
        0.92,
        f"Annual Profit Uplift: +₹{sku_b_res['annual_profit_gain_inr']:,.0f}/yr  |  SL: {sku_b_res['service_level_base_pct']:.1f}% → {sku_b_res['service_level_clearance_pct']:.1f}%",
        transform=ax2.transAxes,
        ha="center",
        fontsize=8.3,
        color=FK_GREEN,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#ECFDF5", edgecolor=FK_GREEN, lw=0.8),
    )

    fig.suptitle(
        "Stage 1B: Newsvendor Model & 8 PM Clearance Markdown — SKU-13 (Fresh Milk & Curd Combo)",
        fontsize=13,
        fontweight="bold",
        color=FK_DARK,
        y=0.97,
    )
    fig.text(
        0.5,
        0.915,
        "Demand ~ N(μ=300, σ=50)/day  |  Cost = ₹40  |  Price = ₹60  |  Salvage: ₹0 → ₹25 at 8 PM  |  Rescued units eliminate landfill disposal",
        ha="center",
        fontsize=9,
        color=FK_SLATE,
    )
    plt.tight_layout(rect=[0, 0.01, 1, 0.89])
    out_path = CHARTS_DIR / "02_newsvendor_salvage_impact.png"
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    set_plot_style()

    skus_df = pd.read_csv(DATA_DIR / "skus_inventory.csv")
    df_staples = skus_df[skus_df["category"] == "Staple"].copy()
    df_perish = skus_df[skus_df["category"] == "Perishable"].copy()

    staples_res = optimize_staples(df_staples)
    perish_res = optimize_perishables(df_perish)

    staples_res.to_csv(RESULTS_DIR / "stage1_staples_eoq.csv", index=False)
    perish_res.to_csv(RESULTS_DIR / "stage1_perishables_newsvendor.csv", index=False)

    sku_a_row = df_staples.loc[df_staples["sku_id"] == "SKU-01"].iloc[0]
    sku_a_res = staples_res.loc[staples_res["sku_id"] == "SKU-01"].iloc[0]
    sku_b_row = df_perish.loc[df_perish["sku_id"] == "SKU-13"].iloc[0]
    sku_b_res = perish_res.loc[perish_res["sku_id"] == "SKU-13"].iloc[0]

    chart1 = plot_eoq_tradeoff(sku_a_row, sku_a_res)
    chart2 = plot_newsvendor_impact(sku_b_row, sku_b_res)

    summary = {
        "total_skus": int(len(skus_df)),
        "staples_count": int(len(staples_res)),
        "perishables_count": int(len(perish_res)),
        "sku_a_rice": sku_a_res.to_dict(),
        "sku_b_milk": sku_b_res.to_dict(),
        "portfolio_staples_current_cycle_cost_inr": round(float(staples_res["current_cycle_cost_inr"].sum()), 2),
        "portfolio_staples_optimal_cycle_cost_inr": round(float(staples_res["optimal_cycle_cost_inr"].sum()), 2),
        "portfolio_staples_annual_cycle_saving_inr": round(float(staples_res["annual_cycle_saving_inr"].sum()), 2),
        "portfolio_staples_cycle_saving_pct": round(
            float(staples_res["annual_cycle_saving_inr"].sum() / staples_res["current_cycle_cost_inr"].sum() * 100.0), 2
        ),
        "portfolio_staples_ss_holding_cost_inr": round(float(staples_res["optimal_ss_holding_cost_inr"].sum()), 2),
        "portfolio_staples_optimal_total_cost_incl_ss_inr": round(float(staples_res["optimal_total_cost_incl_ss_inr"].sum()), 2),
        "portfolio_staples_net_saving_incl_ss_inr": round(float(staples_res["net_saving_incl_ss_inr"].sum()), 2),
        "portfolio_staples_net_saving_pct": round(
            float(staples_res["net_saving_incl_ss_inr"].sum() / staples_res["current_cycle_cost_inr"].sum() * 100.0), 2
        ),
        "portfolio_staples_avg_current_csl_pct": round(float(staples_res["current_CSL_pct"].mean()), 1),
        "portfolio_staples_avg_target_csl_pct": round(float(staples_res["target_CSL_pct"].mean()), 1),
        "portfolio_perishables_daily_profit_gain_inr": round(float(perish_res["daily_profit_gain_inr"].sum()), 2),
        "portfolio_perishables_annual_profit_gain_inr": round(float(perish_res["annual_profit_gain_inr"].sum()), 2),
        "portfolio_perishables_base_overage_cost_inr_day": round(
            float(perish_res["exp_overage_cost_base_inr_day"].sum()), 2
        ),
        "portfolio_perishables_opt_overage_cost_inr_day": round(
            float(perish_res["exp_overage_cost_opt_inr_day"].sum()), 2
        ),
        "portfolio_perishables_overage_cost_cut_pct": round(
            float(
                (
                    perish_res["exp_overage_cost_base_inr_day"].sum()
                    - perish_res["exp_overage_cost_opt_inr_day"].sum()
                )
                / perish_res["exp_overage_cost_base_inr_day"].sum()
                * 100.0
            ),
            2,
        ),
    }

    with open(RESULTS_DIR / "stage1_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("[Stage 1] Inventory Optimization Complete")
    print(
        f"  - SKU-01 Rice : Q {int(sku_a_res['current_Q']):,} -> {int(round(sku_a_res['optimal_EOQ'])):,} | "
        f"ROP {int(sku_a_res['current_ROP'])} -> {int(sku_a_res['optimal_ROP'])} (SS={int(sku_a_res['optimal_SS'])}, CSL 50% -> 95%) | "
        f"Cycle Saving: INR {sku_a_res['annual_cycle_saving_inr']:,.0f}/yr ({sku_a_res['cycle_saving_pct']:.1f}%)"
    )
    print(
        f"  - SKU-13 Milk : CR {sku_b_res['CR_base']:.3f} -> {sku_b_res['CR_clearance']:.3f} | "
        f"Q* {sku_b_res['Q_star_base']} -> {sku_b_res['Q_star_clearance']} | "
        f"Overage Cost: INR {sku_b_res['exp_overage_cost_base_inr_day']:.0f} -> {sku_b_res['exp_overage_cost_opt_inr_day']:.0f}/d (-{sku_b_res['opt_overage_cost_cut_pct']:.1f}%) | "
        f"Profit +INR {sku_b_res['daily_profit_gain_inr']:.0f}/d (+INR {sku_b_res['annual_profit_gain_inr']:,.0f}/yr)"
    )
    print(f"  - Portfolio   : 12 Staples gross cycle save INR {summary['portfolio_staples_annual_cycle_saving_inr']:,.0f}/yr ({summary['portfolio_staples_cycle_saving_pct']:.1f}%) | "
          f"SS hold INR {summary['portfolio_staples_ss_holding_cost_inr']:,.0f}/yr | "
          f"Net save INR {summary['portfolio_staples_net_saving_incl_ss_inr']:,.0f}/yr ({summary['portfolio_staples_net_saving_pct']:.1f}%) | "
          f"8 Perishables add INR {summary['portfolio_perishables_annual_profit_gain_inr']:,.0f}/yr")
    print(f"  - Charts      : {chart1.name}, {chart2.name}")


if __name__ == "__main__":
    main()
