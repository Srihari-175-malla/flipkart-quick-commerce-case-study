"""Master Pipeline Runner: Flipkart (Grocery & Flipkart Minutes) Regional Turnaround.

Executes all 4 scripts sequentially via subprocess (ensuring clean isolation & deterministic
reproduction) and prints an executive KPI summary table from the generated JSON results.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
RESULTS_DIR = PROJECT_ROOT / "outputs" / "results"

SCRIPTS = [
    "01_generate_data.py",
    "02_inventory_optimization.py",
    "03_network_design_milp.py",
    "04_last_mile_cvrp.py",
]


def print_executive_summary() -> None:
    with open(RESULTS_DIR / "stage1_summary.json", encoding="utf-8") as f:
        s1 = json.load(f)
    with open(RESULTS_DIR / "stage2_network_summary.json", encoding="utf-8") as f:
        s2 = json.load(f)
    with open(RESULTS_DIR / "stage3_summary.json", encoding="utf-8") as f:
        s3 = json.load(f)

    a = s1["sku_a_rice"]
    b = s1["sku_b_milk"]
    p2 = s2["primary_solution"]
    c25 = next(r for r in s2["sla_sweep"] if abs(r["sla_radius_km"] - 2.5) < 1e-6)
    c40 = next(r for r in s2["sla_sweep"] if abs(r["sla_radius_km"] - 4.0) < 1e-6)
    sf = s3["savings_vs_fifo"]
    su = s3["savings_vs_unbatched"]

    rows = [
        (
            "Stage 1A (SKU-01 Rice)",
            "EOQ / Cycle Cost",
            f"Q={a['current_Q']:,} | ₹{a['current_cycle_cost_inr']:,.0f}/yr",
            f"Q*={int(round(a['optimal_EOQ'])):,} | ₹{a['optimal_cycle_cost_inr']:,.0f}/yr",
            f"−₹{a['annual_cycle_saving_inr']:,.0f}/yr (−{a['cycle_saving_pct']:.1f}%)",
        ),
        (
            "Stage 1A (SKU-01 Rice)",
            "ROP & CSL (95%)",
            f"ROP={a['current_ROP']} ({a['current_CSL_pct']:.0f}% CSL)",
            f"ROP={a['optimal_ROP']} (SS={a['optimal_SS']}, {a['target_CSL_pct']:.0f}% CSL)",
            f"+{a['target_CSL_pct'] - a['current_CSL_pct']:.0f} pp CSL",
        ),
        (
            "Stage 1A (12 Staples)",
            "Net Saving (incl. SS)",
            f"₹{s1['portfolio_staples_current_cycle_cost_inr']:,.0f}/yr (no SS)",
            f"₹{s1['portfolio_staples_optimal_total_cost_incl_ss_inr']:,.0f}/yr (incl. ₹{s1['portfolio_staples_ss_holding_cost_inr']:,.0f} SS)",
            f"−₹{s1['portfolio_staples_net_saving_incl_ss_inr']:,.0f}/yr (−{s1['portfolio_staples_net_saving_pct']:.1f}% net)",
        ),
        (
            "Stage 1B (SKU-13 Milk)",
            "Newsvendor CR & Q*",
            f"CR={b['CR_base']:.3f} | Q*={b['Q_star_base']}",
            f"CR={b['CR_clearance']:.3f} | Q*={b['Q_star_clearance']} (8 PM ₹25)",
            f"SL {b['service_level_base_pct']:.1f}% → {b['service_level_clearance_pct']:.1f}%",
        ),
        (
            "Stage 1B (SKU-13 Milk)",
            "Overage Loss / Profit",
            f"₹{b['exp_overage_cost_base_inr_day']:.0f}/d loss | ₹{b['exp_profit_base_inr_day']:,.0f}/d profit",
            f"₹{b['exp_overage_cost_opt_inr_day']:.0f}/d loss | ₹{b['exp_profit_clearance_inr_day']:,.0f}/d profit",
            f"−{b['opt_overage_cost_cut_pct']:.1f}% waste | +₹{b['annual_profit_gain_inr']:,.0f}/yr",
        ),
        (
            "Stage 1B (8 Perish.)",
            "Portfolio Profit Gain",
            f"₹{s1['portfolio_perishables_base_overage_cost_inr_day']:,.0f}/d overage",
            f"₹{s1['portfolio_perishables_opt_overage_cost_inr_day']:,.0f}/d overage",
            f"+₹{s1['portfolio_perishables_annual_profit_gain_inr']:,.0f}/yr",
        ),
        (
            "Stage 2 (MILP Network)",
            "2.5 vs 3.0 vs 4.0 km",
            f"2.5km: {c25['open_stores_count']} stores (₹{c25['total_cost_inr_day']:,.0f}/d)",
            f"3.0km: {p2['open_stores_count']} stores (₹{p2['total_cost_inr_day']:,.0f}/d)",
            f"4.0km: {c40['open_stores_count']} stores (₹{c40['total_cost_inr_day']:,.0f}/d)",
        ),
        (
            "Stage 2 (3.0 km Hub)",
            "Cost/Order & Util.",
            f"Busiest: {s2['busiest_open_store']['store_id']}",
            f"₹{p2['cost_per_order_inr']:.2f}/ord | {p2['network_utilization_pct']:.1f}% util",
            f"Avg dist {p2['avg_distance_km']:.2f} km",
        ),
        (
            "Stage 3 (CVRP vs FIFO)",
            "Distance & Riders",
            f"{s3['baseline_random_fifo']['total_distance_km']:.1f} km | {s3['baseline_random_fifo']['riders_used']} riders",
            f"{s3['optimized_nn_2opt']['total_distance_km']:.1f} km | {s3['optimized_nn_2opt']['riders_used']} riders",
            f"−{sf['distance_saved_pct']:.1f}% dist | {sf['riders_saved']} rider(s) saved",
        ),
        (
            "Stage 3 (CVRP vs FIFO)",
            "Cost / Order (INR)",
            f"₹{s3['baseline_random_fifo']['cost_per_order_inr']:.2f}/order",
            f"₹{s3['optimized_nn_2opt']['cost_per_order_inr']:.2f}/order",
            f"−₹{sf['cost_per_order_saved_inr']:.2f}/ord (−{sf['cost_saved_pct']:.1f}%)",
        ),
        (
            "Stage 3 (vs Unbatched)",
            "1-Order/Trip Ref.",
            f"{s3['unbatched_reference']['total_distance_km']:.1f} km | {s3['unbatched_reference']['riders_used']} riders",
            f"{s3['optimized_nn_2opt']['total_distance_km']:.1f} km | {s3['optimized_nn_2opt']['riders_used']} riders",
            f"−{su['distance_saved_pct']:.1f}% dist | −{su['cost_saved_pct']:.1f}% cost",
        ),
    ]

    w_stage, w_metric, w_base, w_opt, w_imp = 24, 22, 30, 32, 32
    line = "+" + "-" * (w_stage + 2) + "+" + "-" * (w_metric + 2) + "+" + "-" * (w_base + 2) + "+" + "-" * (w_opt + 2) + "+" + "-" * (w_imp + 2) + "+"
    print("\n" + "=" * len(line))
    print("  FLIPKART (GROCERY & FLIPKART MINUTES) — EXECUTIVE KPI SUMMARY (VIJAYAWADA–GUNTUR CORRIDOR)")
    print("=" * len(line))
    print(line)
    print(f"| {'Stage':<{w_stage}} | {'Metric':<{w_metric}} | {'Baseline':<{w_base}} | {'Optimized':<{w_opt}} | {'Impact':<{w_imp}} |")
    print(line)
    for st, me, ba, op, im in rows:
        print(f"| {st:<{w_stage}} | {me:<{w_metric}} | {ba:<{w_base}} | {op:<{w_opt}} | {im:<{w_imp}} |")
    print(line)
    print(
        f"\nCombined Illustrative Annualized Impact (Network-Wide, 360 days/yr):\n"
        f"  • Inventory Turnaround (12 Staples net of SS + 8 Perishables)     : INR {s1['portfolio_staples_net_saving_incl_ss_inr'] + s1['portfolio_perishables_annual_profit_gain_inr']:,.0f}/yr\n"
        f"    (Staples gross cycle saving INR {s1['portfolio_staples_annual_cycle_saving_inr']:,.0f}/yr minus INR {s1['portfolio_staples_ss_holding_cost_inr']:,.0f}/yr added SS holding cost)\n"
        f"  • Last-Mile CVRP Extrapolation ({p2['total_demand_orders']:,} orders/day vs. FIFO)       : INR {sf['annualized_network_saving_inr']:,.0f}/yr\n"
        f"  • Note: Stage 2 SLA optimization selects 3.0 km network (saves INR {s2['annualized_saving_30_vs_25_inr']:,.0f}/yr vs. 2.5 km SLA)."
    )


def main() -> None:
    # Ensure UTF-8 stdout on Windows consoles for ₹ symbol
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("Starting Flipkart Regional Supply Chain & Quick-Commerce Turnaround Pipeline...\n")
    for script in SCRIPTS:
        script_path = SRC_DIR / script
        print(f">>> Running {script} ...")
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(PROJECT_ROOT),
            check=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Script failed: {script}")
        print()

    print_executive_summary()
    print("\nPipeline completed successfully with zero errors.")


if __name__ == "__main__":
    main()
