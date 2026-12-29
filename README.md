# Flipkart (Grocery & Flipkart Minutes) — Regional Supply Chain & Quick-Commerce Turnaround

> *Independent Operations Research & Supply Chain Case Study | Public Benchmarks & Simulated Data (`seed=42`)*

An end-to-end, reproducible Python optimization portfolio modeling a **regional grocery & 10-minute quick-commerce turnaround** anchored in Andhra Pradesh (**Vijayawada Fulfillment Center** serving the **Vijayawada–Tadepalli–Guntur NH-16 corridor**).

It combines classical inventory control (**EOQ, Safety Stock, ROP, Newsvendor**), exact mathematical programming (**Capacitated Facility Location MILP in `PuLP`**), and vehicle routing (**Nearest Neighbor + 2-opt CVRP**) into a single executable pipeline generating executive-ready charts and business KPIs.

---

## Executive KPI Impact Summary

| Stage | Metric | Baseline | Optimized | Impact |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 1A — SKU-01 Rice** | EOQ & Annual Cost (Net of SS) | `Q = 1,000` · ₹225,000/yr | `Q* = 2,000` · ₹191,880/yr *(incl. ₹11,880 SS)* | **−₹33,120/yr net (−14.7%)** *(−₹45,000/yr gross cycle)* |
| **Stage 1A — SKU-01 Rice** | Reorder Point & CSL | `ROP = 800` (50.0% CSL) | `ROP = 932` (`SS = 132`, 95.0% CSL) | **+45 pp service level** |
| **Stage 1A — 12 Staples** | Portfolio Cost (Net of SS) | ₹1,735,790/yr *(no SS)* | ₹1,288,164/yr *(incl. ₹57,390 SS)* | **−₹447,626/yr net (−25.8%)** *(−₹505,016/yr gross cycle)* |
| **Stage 1B — SKU-13 Milk** | Newsvendor CR & `Q*` | `CR = 0.333` · `Q* = 279` | `CR = 0.571` · `Q* = 310` (₹25 @ 8 PM) | **SL 33.7% → 57.9%** |
| **Stage 1B — SKU-13 Milk** | Daily Overage Loss & Profit | ₹447/d loss · ₹4,909/d profit | ₹380/d loss · ₹5,313/d profit | **−15.0% waste · +₹145,367/yr** |
| **Stage 1B — 8 Perishables** | Portfolio Profit Uplift | ₹2,604/d overage loss | ₹2,135/d overage loss | **+₹806,278/yr** |
| **Stage 2 — Network MILP** | 2.5 vs. 3.0 vs. 4.0 km SLA | 2.5 km: 4 hubs (₹57,904/d) | **3.0 km: 4 hubs (₹55,208/d)** | **−₹970,610/yr vs. 2.5 km** |
| **Stage 2 — 3.0 km Optimal** | Cost/Order & Hub Load | Busiest: `DS-1` Benz Circle | ₹36.56/order · 64.0% net util | **Avg dist 1.30 km** |
| **Stage 3 — CVRP vs. FIFO** | Total Distance & Riders | 61.5 km · 8 riders | **33.1 km · 7 riders** *(theo. min)* | **−46.2% dist · 1 rider saved** |
| **Stage 3 — CVRP vs. FIFO** | Last-Mile Cost / Order | ₹43.92/order | **₹28.47/order** | **−₹15.45/ord (−35.2%)** |
| **Stage 3 — vs. Unbatched** | 1-Order/Trip Reference | 74.8 km · 25 riders · ₹80.89/ord | 33.1 km · 7 riders · ₹28.47/ord | **−55.8% dist · −64.8% cost** |

*For the full 1-page management narrative, root-cause diagnosis, and 90-day rollout plan, see [docs/EXECUTIVE_CASE_BRIEF.md](docs/EXECUTIVE_CASE_BRIEF.md).*

---

## Visual Walkthrough & Results

### Stage 1A — Staple Inventory Turnaround (EOQ + Safety Stock + ROP)
For anchor **SKU-01 (5 kg Sona Masoori Rice)** (`D = 72,000/yr`, `μd = 200/d`, `σd = 40/d`, `L = 4 days`, `S = ₹2,500`, `H = ₹90/unit/yr`), doubling order quantity from `1,000` to optimal **`EOQ = 2,000`** cuts replenishment orders from `72` to `36/yr` and saves **₹45,000/yr (20.0%)** in gross cycle cost. Adding `SS = 132` (`ROP = 932`) costs ₹11,880/yr in holding cost—leaving a **net ₹33,120/yr saving (−14.7%)** while raising Cycle Service Level from **50% to 95%**. Across all **12 staples**, gross cycle savings of ₹505,016/yr minus ₹57,390/yr in added safety stock holding cost yield a **net saving of ₹447,626/yr (−25.8%)**.

![EOQ Cost Trade-Off — SKU-01 Rice](outputs/charts/01_eoq_cost_tradeoff.png)

### Stage 1B — Perishable Waste Turnaround (Newsvendor + 8 PM Clearance Markdown)
For anchor **SKU-13 (Fresh Milk & Curd Combo)** (`D ~ N(300, 50)/day`, cost `₹40`, price `₹60`), introducing an **8 PM clearance discount** (`v = ₹25` salvage instead of `₹0` landfill loss) lifts the Critical Ratio from **`0.333 → 0.571`** and shifts optimal stock from **`Q* = 279 → 310`** (continuous `278.5 → 309.0`). Daily overage loss falls **15.0%** (`₹447 → ₹380/d`; **−62.5%** if holding `Q = 279` fixed), rescued units avoid landfill waste, and expected profit rises **+₹404/day (+₹145,367/yr)**.

![Newsvendor Salvage Impact — SKU-13 Milk](outputs/charts/02_newsvendor_salvage_impact.png)

### Stage 2 — Capacitated Dark Store Network Design (MILP in `PuLP`)
Modeling **5 candidate dark stores** and **12 urban zones** (`1,510 orders/day`) across the Vijayawada–Tadepalli–Guntur NH-16 corridor with:
- Binary location decisions $y_i \in \{0,1\}$ and continuous allocation flows $x_{ij} \ge 0$
- Demand satisfaction, capacity linking ($\sum_j x_{ij} \le K_i y_i$), **disaggregated tightening constraints** ($x_{ij} \le \min(D_j, K_i) y_i$), and strict SLA eligibility ($d_{ij} \le R_{\text{SLA}}$)

Sweeping the SLA radius reveals a clear strategic trade-off:
- **2.5 km:** 4 stores (`DS-2, DS-3, DS-4, DS-5`) — ₹57,904/day (₹38.35/ord, avg 1.52 km)
- **3.0 km (Selected 10-min SLA):** 4 stores (**`DS-1, DS-2, DS-3, DS-5`**) — **₹55,208/day (₹36.56/ord, avg 1.30 km)** — swaps `DS-4 → DS-1`, saving **₹9.71L/yr** vs. 2.5 km
- **4.0 km:** 3 stores (`DS-1, DS-2, DS-3`) — ₹53,196/day (₹35.23/ord, avg 1.54 km) — breaches 10-min SLA (max 3.90 km)

![Dark Store Network Map and SLA Trade-Off](outputs/charts/03_network_map_and_sla_tradeoff.png)

### Stage 3 — Last-Mile Delivery Routing (Nearest Neighbor + 2-opt CVRP)
Anchored at the busiest opened hub (**`DS-1` Benz Circle Hub**, 605 orders/day), routing a peak batch of **25 customer orders (90 kg total)** with a **14 kg rider bag capacity** (theoretical min = `7 riders`):
- **Naive Random-FIFO Batched:** 8 riders, 61.5 km, ₹43.92/order (80.4% bag util)
- **Nearest Neighbor + 2-opt CVRP:** **7 riders**, **33.1 km**, **₹28.47/order** (**91.8% bag util**)
- **Savings vs. FIFO:** **−28.4 km (−46.2%)**, **1 rider saved (12.5%)**, **−₹15.45/order (−35.2%)** *(extrapolates to ₹83.99L/yr across 1,510 daily network orders)*
- **Reference vs. Unbatched (1 order/trip):** −55.8% distance, 18 riders saved, −64.8% cost/order

![Last-Mile CVRP Routes Comparison](outputs/charts/04_cvrp_routes_comparison.png)

---

## Repository Structure

```text
flipkart-quick-commerce-case-stud/
├── data/                                 # Deterministically generated CSV datasets (seed=42)
│   ├── skus_inventory.csv                # 20 SKUs (12 staples + 8 perishables)
│   ├── dark_stores.csv                   # 5 candidate dark stores (Vijayawada–Tadepalli)
│   ├── customer_zones.csv                # 12 urban demand zones (1,510 orders/day)
│   └── delivery_orders.csv               # 25 orders anchored to busiest hub (90 kg total)
├── src/
│   ├── 01_generate_data.py               # Reproducible data generator
│   ├── 02_inventory_optimization.py      # Stage 1: EOQ, SS, ROP & Newsvendor
│   ├── 03_network_design_milp.py         # Stage 2: Capacitated Facility Location MILP (PuLP)
│   ├── 04_last_mile_cvrp.py              # Stage 3: NN + 2-opt CVRP routing heuristic
│   └── run_all.py                        # Master pipeline runner + KPI summary table
├── outputs/
│   ├── charts/                           # 4 high-resolution 300 DPI PNG charts
│   └── results/                          # Summary CSV & JSON outputs from every stage
├── docs/
│   └── EXECUTIVE_CASE_BRIEF.md           # 1-page Operations Manager Case Brief
├── requirements.txt
├── .gitignore
└── README.md
```

---

## How to Run

```bash
# 1. Clone repository & enter directory
git clone https://github.com/Srihari-175-malla/flipkart-quick-commerce-case-study.git
cd flipkart-quick-commerce-case-study

# 2. (Optional) Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run full end-to-end pipeline (generates data, solves all 3 stages, exports charts & KPIs)
python src/run_all.py
```

---

## Methodology Notes & Disclaimer
- **Deterministic Reproducibility:** All stochastic inputs use `numpy.random.default_rng(42)` so every CSV, chart, and JSON metric regenerates identically.
- **Distance & Cost Benchmarks:** Planar Euclidean km coordinates centered at Benz Circle (`0.0, 0.0`) approximate the Vijayawada–Tadepalli corridor within the Vijayawada–Guntur NH-16 service area. Fixed rents, variable ₹/km rider costs, and basket margins reflect public Indian quick-commerce benchmarks.
- **Non-Affiliation:** This is an independent educational/portfolio case study. Flipkart, Flipkart Grocery, and Flipkart Minutes are trademarks of their respective owners. No proprietary or internal company data is used.
