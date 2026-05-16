"""
main_offline.py — Run QuidPro using sample data (no API needed).
Run after: python generate_sample_data.py
"""

from database import init_db, q
from analyser import (
    best_day_of_week, best_week_of_month, best_month_of_year,
    volatility_analysis, annual_saving_calculator,
    transfer_recommendation, rate_trend_analysis,
    STUDENT_PROFILE
)
from visualiser import dashboard, saving_chart
from data_fetcher import BANK_SPREADS

DB    = "quidpro.db"
BANKS = list(BANK_SPREADS.keys())


def main():
    print("=" * 65)
    print("  QuidPro — Smart Transfer Timing (Offline Mode)")
    print("=" * 65)

    conn  = init_db(DB)
    count = q(conn, "SELECT COUNT(*) AS n FROM rates").iloc[0]["n"]
    rates = q(conn, "SELECT MIN(date) AS s, MAX(date) AS e, MIN(rate) AS lo, MAX(rate) AS hi FROM rates").iloc[0]
    print(f"\n  Loaded {count:,} trading days | {rates['s'][:10]} → {rates['e'][:10]}")
    print(f"  Rate range: ₹{rates['lo']:.2f} – ₹{rates['hi']:.2f} per £1")

    print("\n[1/5] SQL Analysis...")
    day_df   = best_day_of_week(conn)
    week_df  = best_week_of_month(conn)
    month_df = best_month_of_year(conn)
    trend    = rate_trend_analysis(conn)

    print("\n  Best days to transfer:")
    print(day_df[["day_name", "avg_rate", "observations"]].to_string(index=False))
    print(f"\n  GBP trend: {trend['interpretation']}")

    print("\n[2/5] Volatility analysis...")
    vol_df = volatility_analysis(conn)
    high_vol_pct = round(100 * vol_df["is_high_volatility"].sum() / len(vol_df), 1)
    print(f"  High-volatility days: {vol_df['is_high_volatility'].sum()} ({high_vol_pct}%)")

    print("\n[3/5] Annual savings calculator...")
    savings = annual_saving_calculator(conn)
    timing_save = savings["_timing"]["timing_saving_gbp"]
    worst_bank  = max([k for k in savings if not k.startswith("_")],
                      key=lambda k: savings[k]["annual_loss_gbp"])
    max_save    = savings[worst_bank]["vs_wise_saving_gbp"]

    print(f"\n  Annual transfers: £{STUDENT_PROFILE['total_gbp']:,}")
    for bank in BANKS:
        loss    = savings[bank]["annual_loss_gbp"]
        vs_wise = savings[bank]["vs_wise_saving_gbp"]
        print(f"  {bank:<15}  Annual loss: £{loss:>6,.0f}  |  Extra vs Wise: £{vs_wise:>5,.0f}")

    print(f"\n  Timing saving: £{timing_save:,.0f}/year")
    print(f"  MAX TOTAL SAVING: £{round(max_save + timing_save):,}/year ← headline number")

    print("\n[4/5] Transfer recommendation...")
    rec = transfer_recommendation(conn)
    print(f"""
  ┌──────────────────────────────────────────────┐
  │  Today     : {rec['today_day']:<32}│
  │  Rate      : ₹{rec['today_rate']:<31.4f}│
  │  30d avg   : ₹{rec['avg_30d_rate']:<31.4f}│
  │  Score     : {rec['score']}/100{'':<30}│
  ├──────────────────────────────────────────────┤
  │  → {rec['recommendation']:<42}│
  └──────────────────────────────────────────────┘""")

    print("\n[5/5] Generating charts...")
    dashboard(conn, day_df, week_df, month_df, vol_df, savings)
    saving_chart(savings)

    conn.close()
    print("\n  Done. Check: quidpro_dashboard.png · quidpro_savings.png")
    print("=" * 65)


if __name__ == "__main__":
    main()
