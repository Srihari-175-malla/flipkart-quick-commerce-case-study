"""Generate deterministic (seeded) realistic datasets for the Flipkart
(Grocery & Flipkart Minutes) Vijayawada-Guntur Regional Supply Chain Case Study.

Outputs (saved to data/):
  - skus_inventory.csv  : 20 SKUs (12 staples for EOQ/ROP + 8 perishables for Newsvendor)
  - dark_stores.csv     : 5 candidate dark store locations (Vijayawada-Tadepalli-Guntur corridor)
  - customer_zones.csv  : 12 urban customer demand zones with daily orders
  - delivery_orders.csv : 25 customer delivery orders assigned to the busiest opened dark store

All data are simulated using public Indian quick-commerce benchmarks.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def generate_skus_inventory(rng: np.random.Generator) -> pd.DataFrame:
    """Create 20 SKUs: 12 staples (EOQ/ROP) and 8 perishables (Newsvendor)."""
    rows: list[dict] = []

    # Anchor SKU A (Staple) - exact specification from case brief
    rows.append(
        {
            "sku_id": "SKU-01",
            "sku_name": "5 kg Sona Masoori Rice",
            "category": "Staple",
            "is_anchor": True,
            "annual_demand": 72000,
            "operating_days": 360,
            "daily_demand_mean": 200.0,
            "daily_demand_std": 40.0,
            "lead_time_days": 4,
            "ordering_cost_inr": 2500.0,
            "holding_cost_inr_yr": 90.0,
            "target_csl": 0.95,
            "current_order_qty": 1000,
            "current_rop": 800,
            "unit_cost_inr": 280.0,
            "selling_price_inr": 335.0,
            "salvage_base_inr": np.nan,
            "salvage_clearance_inr": np.nan,
        }
    )

    # 11 additional simulated staple SKUs
    staple_specs = [
        ("SKU-02", "5 kg Sharbati Atta", 160, 30, 3, 2200, 72, 0.95, 850, 480, 210, 260),
        ("SKU-03", "1 kg Toor Dal", 180, 32, 4, 1800, 48, 0.95, 900, 720, 128, 162),
        ("SKU-04", "1 L Refined Sunflower Oil", 210, 38, 3, 2000, 52, 0.95, 1100, 630, 132, 165),
        ("SKU-05", "1 kg Premium Sugar", 240, 35, 3, 1500, 24, 0.95, 1400, 720, 42, 52),
        ("SKU-06", "5 kg Basmati Rice", 85, 18, 5, 2800, 115, 0.96, 550, 425, 420, 515),
        ("SKU-07", "500 g Thick Poha", 140, 26, 3, 1400, 26, 0.95, 800, 420, 38, 50),
        ("SKU-08", "500 g Besan (Gram Flour)", 110, 22, 4, 1500, 30, 0.95, 650, 440, 54, 70),
        ("SKU-09", "250 g Assam CTC Tea", 150, 28, 4, 1900, 44, 0.95, 750, 600, 108, 138),
        ("SKU-10", "1 kg Iodized Salt", 280, 40, 2, 1200, 18, 0.98, 1800, 560, 22, 28),
        ("SKU-11", "200 g Digestive Biscuits", 190, 34, 3, 1600, 28, 0.95, 1000, 570, 34, 45),
        ("SKU-12", "1 kg Liquid Detergent", 95, 20, 5, 2400, 68, 0.95, 600, 475, 168, 215),
    ]
    for sku_id, name, mu, sd, lt, s_cost, h_cost, csl, cur_q, cur_rop, u_cost, price in staple_specs:
        # Tiny deterministic jitter on non-anchor std dev only to keep realistic spread
        jitter_sd = round(float(sd + rng.uniform(-1.5, 1.5)), 1)
        rows.append(
            {
                "sku_id": sku_id,
                "sku_name": name,
                "category": "Staple",
                "is_anchor": False,
                "annual_demand": int(mu * 360),
                "operating_days": 360,
                "daily_demand_mean": float(mu),
                "daily_demand_std": jitter_sd,
                "lead_time_days": int(lt),
                "ordering_cost_inr": float(s_cost),
                "holding_cost_inr_yr": float(h_cost),
                "target_csl": float(csl),
                "current_order_qty": int(cur_q),
                "current_rop": int(cur_rop),
                "unit_cost_inr": float(u_cost),
                "selling_price_inr": float(price),
                "salvage_base_inr": np.nan,
                "salvage_clearance_inr": np.nan,
            }
        )

    # Anchor SKU B (Perishable) - exact specification from case brief
    rows.append(
        {
            "sku_id": "SKU-13",
            "sku_name": "Fresh Milk & Curd Combo",
            "category": "Perishable",
            "is_anchor": True,
            "annual_demand": 108000,
            "operating_days": 360,
            "daily_demand_mean": 300.0,
            "daily_demand_std": 50.0,
            "lead_time_days": 1,
            "ordering_cost_inr": np.nan,
            "holding_cost_inr_yr": np.nan,
            "target_csl": np.nan,
            "current_order_qty": 300,
            "current_rop": np.nan,
            "unit_cost_inr": 40.0,
            "selling_price_inr": 60.0,
            "salvage_base_inr": 0.0,
            "salvage_clearance_inr": 25.0,
        }
    )

    # 7 additional simulated perishable SKUs
    perishable_specs = [
        ("SKU-14", "Brown Bread (400 g)", 180, 34, 28, 45, 0, 18),
        ("SKU-15", "Farm Fresh Eggs (6-pack)", 220, 42, 34, 54, 0, 22),
        ("SKU-16", "Malai Paneer (200 g)", 140, 28, 62, 95, 0, 38),
        ("SKU-17", "Coriander & Mint Bunch", 160, 36, 12, 22, 0, 6),
        ("SKU-18", "Hybrid Tomatoes (1 kg)", 250, 52, 24, 38, 0, 14),
        ("SKU-19", "Robusta Bananas (1 doz)", 190, 38, 30, 48, 0, 18),
        ("SKU-20", "Greek Yogurt Cup (400 g)", 95, 22, 58, 92, 0, 36),
    ]
    for sku_id, name, mu, sd, u_cost, price, salv_base, salv_clr in perishable_specs:
        rows.append(
            {
                "sku_id": sku_id,
                "sku_name": name,
                "category": "Perishable",
                "is_anchor": False,
                "annual_demand": int(mu * 360),
                "operating_days": 360,
                "daily_demand_mean": float(mu),
                "daily_demand_std": float(sd),
                "lead_time_days": 1,
                "ordering_cost_inr": np.nan,
                "holding_cost_inr_yr": np.nan,
                "target_csl": np.nan,
                "current_order_qty": int(mu),
                "current_rop": np.nan,
                "unit_cost_inr": float(u_cost),
                "selling_price_inr": float(price),
                "salvage_base_inr": float(salv_base),
                "salvage_clearance_inr": float(salv_clr),
            }
        )

    return pd.DataFrame(rows)


def generate_dark_stores() -> pd.DataFrame:
    """5 candidate dark store hubs across Vijayawada-Tadepalli (Vijayawada-Guntur corridor).

    Coordinates are planar km offsets centered at Benz Circle (0.0, 0.0).
    Fixed daily rent reflects Indian Tier-2 dark store lease + utilities + base staff.
    """
    stores = [
        {
            "store_id": "DS-1",
            "store_name": "Benz Circle Hub",
            "area": "Central Vijayawada",
            "x_km": 0.0,
            "y_km": 0.0,
            "capacity_orders_day": 740,
            "fixed_daily_rent_inr": 8200.0,
            "var_cost_per_order_km_inr": 12.5,
        },
        {
            "store_id": "DS-2",
            "store_name": "Patamata Hub",
            "area": "East Vijayawada",
            "x_km": 2.4,
            "y_km": -0.5,
            "capacity_orders_day": 580,
            "fixed_daily_rent_inr": 8300.0,
            "var_cost_per_order_km_inr": 12.5,
        },
        {
            "store_id": "DS-3",
            "store_name": "Governorpet Hub",
            "area": "West-Central Vijayawada",
            "x_km": -2.3,
            "y_km": 0.6,
            "capacity_orders_day": 560,
            "fixed_daily_rent_inr": 7600.0,
            "var_cost_per_order_km_inr": 12.5,
        },
        {
            "store_id": "DS-4",
            "store_name": "Gunadala Hub",
            "area": "North-East Vijayawada",
            "x_km": 1.6,
            "y_km": 2.4,
            "capacity_orders_day": 480,
            "fixed_daily_rent_inr": 6800.0,
            "var_cost_per_order_km_inr": 12.5,
        },
        {
            "store_id": "DS-5",
            "store_name": "Tadepalli Corridor Hub",
            "area": "NH-16 VJA-GNT Link",
            "x_km": -1.1,
            "y_km": -2.6,
            "capacity_orders_day": 480,
            "fixed_daily_rent_inr": 6500.0,
            "var_cost_per_order_km_inr": 12.5,
        },
    ]
    return pd.DataFrame(stores)


def generate_customer_zones() -> pd.DataFrame:
    """12 customer demand zones in Vijayawada-Tadepalli-Guntur NH-16 corridor."""
    zones = [
        ("CZ-01", "Labbipet", 0.1, -0.3, 190),
        ("CZ-02", "Moghalrajpuram", 0.8, 0.6, 150),
        ("CZ-03", "Suryaraopet", -0.9, 0.1, 160),
        ("CZ-04", "Auto Nagar", 3.5, -0.7, 125),
        ("CZ-05", "Kanuru", 3.2, -1.6, 110),
        ("CZ-06", "Currency Nagar", 2.1, 0.8, 105),
        ("CZ-07", "Bhavanipuram", -4.0, 1.3, 120),
        ("CZ-08", "One Town / Wynchpet", -3.1, -0.2, 130),
        ("CZ-09", "Ramavarappadu", 2.7, 2.3, 95),
        ("CZ-10", "Madhura Nagar", 0.2, 2.6, 105),
        ("CZ-11", "Krishna Lanka", -0.3, -1.5, 115),
        ("CZ-12", "Tadepalli (GNT Link)", -1.9, -3.4, 105),
    ]
    return pd.DataFrame(
        [
            {
                "zone_id": zid,
                "zone_name": name,
                "x_km": float(x),
                "y_km": float(y),
                "daily_demand_orders": int(d),
            }
            for zid, name, x, y, d in zones
        ]
    )


def generate_delivery_orders(
    rng: np.random.Generator, dark_stores: pd.DataFrame
) -> pd.DataFrame:
    """Generate 25 realistic customer delivery orders within a 2.8 km radius of
    the primary hub (DS-1 Benz Circle; CVRP stage re-anchors if another hub wins).

    Also stores (dx_km, dy_km) relative offsets so coordinates stay strictly aligned
    with whichever opened dark store is busiest in Stage 2.
    """
    hub = dark_stores.loc[dark_stores["store_id"] == "DS-1"].iloc[0]
    n_orders = 25

    # Stratified angular sectors with slight clustering for realistic residential pockets
    cluster_centers = [
        (0.85, 0.95),    # Moghalrajpuram
        (1.65, -0.45),   # Gayatri Nagar / Patamata border
        (0.35, -1.35),   # Krishna Lanka East
        (-1.25, -0.65),  # Governorpet South
        (-1.10, 1.25),   # Suryaraopet North
        (0.15, 2.05),    # Madhura Nagar
    ]

    records = []
    for idx in range(n_orders):
        cx, cy = cluster_centers[idx % len(cluster_centers)]
        dx = float(cx + rng.normal(0.0, 0.42))
        dy = float(cy + rng.normal(0.0, 0.42))
        # Clamp strictly within 2.8 km SLA radius (leaving buffer inside 3.0 km)
        dist = float(np.hypot(dx, dy))
        if dist > 2.75:
            scale = 2.75 / dist
            dx *= scale
            dy *= scale
        elif dist < 0.35:
            scale = 0.55 / max(dist, 1e-6)
            dx *= scale
            dy *= scale

        # Grocery basket weight in kg (integer 2-6 kg; rider bag capacity = 14 kg)
        weight_kg = int(rng.choice([2, 3, 4, 5, 6], p=[0.20, 0.28, 0.26, 0.16, 0.10]))
        order_value = int(rng.integers(180, 950))
        dispatch_seq = idx + 1

        records.append(
            {
                "order_id": f"ORD-{idx + 1:02d}",
                "dispatch_sequence": dispatch_seq,
                "hub_store_id_default": str(hub["store_id"]),
                "dx_km": round(dx, 3),
                "dy_km": round(dy, 3),
                "x_km": round(float(hub["x_km"]) + dx, 3),
                "y_km": round(float(hub["y_km"]) + dy, 3),
                "basket_weight_kg": weight_kg,
                "order_value_inr": order_value,
            }
        )

    df = pd.DataFrame(records)
    # Shuffle dispatch arrival order deterministically so sequential FIFO mimics random arrivals
    shuffled_order = rng.permutation(len(df))
    df["dispatch_sequence"] = shuffled_order + 1
    df = df.sort_values("dispatch_sequence").reset_index(drop=True)
    return df


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    skus_df = generate_skus_inventory(rng)
    stores_df = generate_dark_stores()
    zones_df = generate_customer_zones()
    orders_df = generate_delivery_orders(rng, stores_df)

    skus_df.to_csv(DATA_DIR / "skus_inventory.csv", index=False)
    stores_df.to_csv(DATA_DIR / "dark_stores.csv", index=False)
    zones_df.to_csv(DATA_DIR / "customer_zones.csv", index=False)
    orders_df.to_csv(DATA_DIR / "delivery_orders.csv", index=False)

    print("[Stage 0] Data Generation Complete (seed=42)")
    print(f"  - skus_inventory.csv  : {len(skus_df)} SKUs ({(skus_df['category']=='Staple').sum()} staples, {(skus_df['category']=='Perishable').sum()} perishables)")
    print(f"  - dark_stores.csv     : {len(stores_df)} candidate dark stores (total cap: {stores_df['capacity_orders_day'].sum():,} orders/day)")
    print(f"  - customer_zones.csv  : {len(zones_df)} zones (total demand: {zones_df['daily_demand_orders'].sum():,} orders/day)")
    print(f"  - delivery_orders.csv : {len(orders_df)} orders (total weight: {orders_df['basket_weight_kg'].sum()} kg)")


if __name__ == "__main__":
    main()
