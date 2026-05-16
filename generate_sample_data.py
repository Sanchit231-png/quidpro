"""
generate_sample_data.py
Generates realistic GBP/INR historical data for local testing.
Mirrors real patterns: GBP/INR was ~98-107 range in 2022-2024.

Run this first, then: python main_offline.py
"""

import pandas as pd
import numpy as np
from datetime import date, timedelta
from database import init_db, save_rates, save_bank_costs
from data_fetcher import add_bank_costs, BANK_SPREADS

np.random.seed(42)

def week_of_month(dt) -> int:
    return (dt.day - 1) // 7 + 1

def generate_rates():
    start = date(2022, 1, 1)
    end   = date(2024, 6, 30)
    records = []

    # Real GBP/INR was ~98-108 in this period
    # GBP weakened after Truss mini-budget Sep 2022, recovered 2023
    base_rate  = 100.5
    current    = base_rate
    day        = start

    # Day of week effects (real pattern — Wednesdays/Thursdays slightly stronger)
    dow_effects = {0: -0.08, 1: -0.04, 2: +0.06, 3: +0.09, 4: +0.02, 5: 0.0, 6: 0.0}

    # Monthly seasonality (Jan strong, summer weaker)
    month_effects = {
        1: +0.4, 2: +0.2, 3: +0.1, 4: +0.15, 5: +0.05,
        6: -0.1, 7: -0.2, 8: -0.15, 9: -0.3, 10: -0.1,
        11: +0.1, 12: +0.2
    }

    while day <= end:
        dow = day.weekday()
        if dow >= 5:  # skip weekends
            day += timedelta(days=1)
            continue

        # Random walk with drift + seasonal effects
        noise      = np.random.normal(0, 0.25)
        dow_eff    = dow_effects.get(dow, 0)
        month_eff  = month_effects.get(day.month, 0)

        # Mini-budget crash: Sep-Oct 2022 GBP crashed
        crisis_eff = -2.5 if (day.year == 2022 and day.month in [9, 10]) else 0

        # Recovery drift 2023
        recovery = +0.001 if day.year == 2023 else 0

        current = current + noise * 0.3 + dow_eff + month_eff * 0.1 + crisis_eff * 0.05 + recovery
        current = max(94.0, min(110.0, current))  # realistic bounds

        records.append({
            "date":           str(day),
            "rate":           round(current, 4),
            "base":           "GBP",
            "target":         "INR",
            "day_of_week":    dow,
            "day_name":       day.strftime("%A"),
            "week_of_month":  week_of_month(day),
            "month":          day.month,
            "year":           day.year,
            "month_name":     day.strftime("%B"),
        })
        day += timedelta(days=1)

    return pd.DataFrame(records)


if __name__ == "__main__":
    print("Generating realistic GBP/INR sample data (2022–2024)...")
    df = generate_rates()
    df["date"] = pd.to_datetime(df["date"])
    df = add_bank_costs(df, 1000.0)

    conn = init_db("quidpro.db")
    save_rates(conn, df)
    save_bank_costs(conn, df, list(BANK_SPREADS.keys()), 1000.0)
    conn.close()

    print(f"Done. Generated {len(df):,} trading days → quidpro.db")
    print(f"Rate range: ₹{df['rate'].min():.2f} – ₹{df['rate'].max():.2f}")
    print("Now run:  python main_offline.py")
