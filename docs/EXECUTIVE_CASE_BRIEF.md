# Executive Operations Case Brief
**Flipkart (Grocery & Flipkart Minutes) — Regional Supply Chain & Quick-Commerce Turnaround**  
*Vijayawada Fulfillment Center → Vijayawada–Tadepalli–Guntur Corridor | Independent Case Study (Public Benchmarks & Simulated Data)*

---

## 1. Business Problem
Regional grocery & 10-minute quick-commerce operations face a classic three-front margin squeeze:
1. **Working-capital & stockout bleed at the FC:** Heuristic ordering quantities (`Q = 1,000` on high-velocity rice) inflate replenishment freight, while zero safety stock (`ROP = 800`) leaves fast-moving staples exposed to ~50% stockout risk per cycle. On perishables, rigid zero-salvage purchasing causes daily landfill write-offs or conservative under-ordering.
2. **Dark store real-estate vs. 10-minute SLA tension:** Opening too few micro-warehouses breaches the strict 3.0 km (10-minute) delivery promise; opening poorly located hubs inflates fixed lease and rider line-haul costs.
3. **Unclustered last-mile dispatch:** Dispatching orders in random FIFO arrival waves sends riders crisscrossing the same neighborhoods, driving excess kilometers, wasted bag capacity, and unsustainable per-order delivery cost.

## 2. Root Causes
- **Policy inertia over demand math:** Reorder rules omit lead-time demand variability ($\sigma_d \sqrt{L}$), ordering cost/holding cost balance (EOQ), and perishable salvage economics (Newsvendor Critical Ratio).
- **Decoupled footprint planning:** Candidate dark stores are evaluated heuristically rather than jointly minimizing fixed rent and distance-weighted demand under capacity and SLA constraints.
- **No spatial batching or route sequencing:** Arrival-order batching ignores geographic proximity, creating avoidable deadhead trips and sub-optimal fleet utilization.

## 3. Optimization Approach & Key Trade-Offs

| Stage | Mathematical Tool | Core Decision & Key Trade-Off |
| :--- | :--- | :--- |
| **Stage 1A — Staples (12 SKUs)** | EOQ + Normal Safety Stock / ROP | Balance fewer replenishment orders (`(D/Q)·S`) against higher cycle stock (`(Q/2)·H`); add `SS = z·σd·√L` to lift CSL from 50% → 95%+. |
| **Stage 1B — Perishables (8 SKUs)** | Newsvendor Model (Zero vs. ₹25 8 PM Clearance) | Raise Critical Ratio `Cu/(Cu+Co)` via end-of-day markdown salvage; increases `Q*` and service level while lowering unit overage loss and eliminating landfill disposal. |
| **Stage 2 — Network Design** | Capacitated Facility Location MILP (`PuLP` CBC) | Minimize `Fixed Rent + Variable Delivery Cost` with capacity linking, disaggregated tightening (`x_ij ≤ min(D_j, K_i)·y_i`), and strict `R_SLA` eligibility across 2.5, 3.0, and 4.0 km sweeps. |
| **Stage 3 — Last-Mile Routing** | Nearest Neighbor + 2-opt CVRP (14 kg bag cap) | Cluster nearby orders up to rider bag capacity and untangle crossings via exhaustive 2-opt edge swaps at the busiest hub (`DS-1`, 605 ord/day). |

**Key Strategic Trade-Offs Observed:**
- **Safety Stock Cost vs. Availability (SKU-01):** Carrying `132` units of safety stock costs `₹11,880/yr` in extra holding cost, yet EOQ cuts cycle cost by `₹45,000/yr`—leaving a **net `₹33,120/yr` saving** *and* jumping cycle service level from **50% → 95%**.
- **Waste Units vs. Financial Waste & Profit (SKU-13):** Under the 8 PM ₹25 clearance, optimal `Q*` rises from `279 → 310` (lifting service level from `33.7% → 57.9%`). While more units enter the 8 PM clearance window (`25.3 u/d` cleared vs. `11.2 u/d` landfilled), effective daily overage loss drops **15.0%** (`₹447 → ₹380/d`, or **−62.5%** at fixed `Q=279`), rescued units avoid landfill disposal, and expected profit grows **`+₹404/day` (`+₹1.45L/yr`)**.
- **Strict 3.0 km SLA vs. 4.0 km Cost (Stage 2):** Relaxing SLA from `3.0 km → 4.0 km` closes `DS-5` and trims `₹2,012/day` (`₹36.56 → ₹35.23/order`), but pushes max distance to `3.90 km` (breaching the 10-min promise). Tightening to `2.5 km` forces `DS-4` open in place of central `DS-1`, adding **`₹2,696/day` (`₹9.71L/yr`)** and raising avg distance (`1.30 → 1.52 km`). **Recommendation: Operate the 4-store 3.0 km network (`DS-1, DS-2, DS-3, DS-5`).**

## 4. Quantified Business Impact (360 Operating Days/Year)

| Turnaround Lever | Baseline | Optimized | Quantified Impact |
| :--- | :--- | :--- | :--- |
| **SKU-01 Rice (EOQ & ROP)** | `Q=1,000`, `ROP=800`, `₹225,000/yr`, `50%` CSL | `Q*=2,000`, `ROP=932`, `₹191,880/yr` *(incl. ₹11,880 SS)*, `95%` CSL | **`−₹33,120/yr` net (−14.7%)** *(−₹45,000 gross)*; **+45 pp CSL** |
| **12 Staples Portfolio (Net of SS)** | `₹1,735,790/yr` *(no SS)* | `₹1,288,164/yr` *(incl. ₹57,390 SS)* | **`−₹447,626/yr` net (−25.8%)** *(−₹505,016 gross)* |
| **SKU-13 Milk (8 PM Clearance)** | `CR=0.333`, `Q*=279`, `₹447/d` loss, `₹4,909/d` profit | `CR=0.571`, `Q*=310`, `₹380/d` loss, `₹5,313/d` profit | **`−15.0%` overage loss**; **`+₹145,367/yr`** profit |
| **8 Perishables Portfolio** | `₹2,604/d` overage loss | `₹2,135/d` overage loss | **`−18.0%` overage loss**; **`+₹806,278/yr`** profit |
| **Stage 2 Network (3.0 km SLA)** | `2.5 km`: 4 stores (`₹57,904/d`) | `3.0 km`: `DS-1,2,3,5` (`₹55,208/d`) | **`−₹970,610/yr`** vs. 2.5 km; `₹36.56/ord` |
| **Stage 3 CVRP (vs. Naive FIFO)** | `8 riders`, `61.5 km`, `₹43.92/ord` | `7 riders`, `33.1 km`, `₹28.47/ord` | **`−46.2%` dist, 1 rider saved, `−₹15.45/ord` (−35.2%)** |
| **Stage 3 CVRP (vs. Unbatched)** | `25 riders`, `74.8 km`, `₹80.89/ord` | `7 riders`, `33.1 km`, `₹28.47/ord` | **`−55.8%` dist, 18 riders saved, `−64.8%` cost/ord** |

> **Illustrative Network-Wide Run-Rate:**  
> Inventory optimization net of safety stock holding cost (`₹12.54L/yr` across 20 sampled SKUs: `₹4.48L/yr` net staples + `₹8.06L/yr` perishables) + Stage 3 CVRP extrapolated over `1,510 orders/day` (`₹83.99L/yr` vs. naive FIFO) unlocks **`₹96.53L/yr` (`~₹9.65M/yr`)** in simulated annualized benefit—before scaling across hundreds of additional SKUs or the Guntur feeder hubs.

## 5. Recommended 90-Day Rollout Roadmap
1. **Days 1–30 (Quick Wins):** Deploy automated EOQ/ROP parameters in the Vijayawada FC ERP for top-50 staple SKUs and launch the app-based **8 PM Flash Clearance** for dairy/bakery/produce SKUs.
2. **Days 31–60 (Routing Pilot):** Roll out spatial NN + 2-opt batching at **Benz Circle Hub (`DS-1`)** targeting `>90%` rider bag utilization and real-time SLA tracking within 3.0 km.
3. **Days 61–90 (Network Rebalance):** Validate real travel-time isochrones via GPS traces, finalize dark store leases across `DS-1, DS-2, DS-3, DS-5`, and extend the same MILP template to Guntur feeder dark stores.

*Disclaimer: Independent portfolio case study. All datasets are deterministically simulated (`seed=42`) using public Indian quick-commerce benchmarks; no proprietary Flipkart data is used.*
