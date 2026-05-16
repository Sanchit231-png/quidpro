"""
main.py — QuidPro: Smart GBP/INR Transfer Timing for International Students
============================================================================
Answers three questions every international student asks:
  1. What is the best DAY to transfer money?
  2. What is the best TIME OF MONTH to transfer?
  3. How much am I LOSING using my high-street bank vs optimal provider?

Data: Frankfurter API (European Central Bank) — free, no API key needed.

Run:  python main.py
"""

import pandas as pd
from data_fetcher import fetch_daily_rates, add_bank_costs, BANK_SPREADS
from database import init_db, save_rates, save_bank_costs, q
from analyser import (
    best_day_of_week, best_week_of_month, best_month_of_year,
    volatility_analysis, annual_saving_calculator,
    transfer_recommendation, rate_trend_analysis,
    STUDENT_PROFILE
)
from visualiser import dashboard, saving_chart

DB           = "quidpro.db"
START_DATE   = "2022-01-01"
END_DATE     = "2024-06-30"
TRANSFER_AMT = 1000.0   # per transaction (for per-transfer cost calc)
BANKS        = list(BANK_SPREADS.keys())


def main():
    print("=" * 65)
    print("  QuidPro — Smart Transfer Timing for International Students")
    print("=" * 65)

    # ── 1. Fetch Data ──────────────────────────────────────────────────
    print("\n[1/6] Fetching real GBP/INR rate data from ECB via Frankfurter API...")
    df = fetch_daily_rates(START_DATE, END_DATE, "GBP", "INR")

    if df.empty:
        print("  [ERROR] Could not fetch data. Check internet connection.")
        return

    df = add_bank_costs(df, TRANSFER_AMT)
    print(f"  Date range : {df['date'].min().date()} → {df['date'].max().date()}")
    print(f"  Trading days: {len(df):,}")
    print(f"  Rate range : ₹{df['rate'].min():.2f} – ₹{df['rate'].max():.2f} per £1")

    # ── 2. Store in SQLite ─────────────────────────────────────────────
    print("\n[2/6] Storing in SQLite database...")
    conn = init_db(DB)
    save_rates(conn, df)
    save_bank_costs(conn, df, BANKS, TRANSFER_AMT)
    count = q(conn, "SELECT COUNT(*) AS n FROM rates").iloc[0]["n"]
    print(f"  Stored {count:,} rate records.")

    # ── 3. SQL Analysis ────────────────────────────────────────────────
    print("\n[3/6] Running SQL analysis...")

    day_df   = best_day_of_week(conn)
    week_df  = best_week_of_month(conn)
    month_df = best_month_of_year(conn)
    trend    = rate_trend_analysis(conn)

    print("\n  Best days to transfer (highest avg rate = more ₹ per £):")
    print(day_df[["day_name", "avg_rate", "observations"]].to_string(index=False))

    print("\n  Best week of month:")
    print(week_df.to_string(index=False))

    print("\n  Best months (seasonal pattern):")
    print(month_df[["month_name", "avg_rate"]].head(4).to_string(index=False))

    print(f"\n  GBP trend: {trend['interpretation']}")

    # ── 4. Volatility & Anomaly Detection ─────────────────────────────
    print("\n[4/6] Calculating volatility windows...")
    vol_df = volatility_analysis(conn)
    high_vol_pct = round(100 * vol_df["is_high_volatility"].sum() / len(vol_df), 1)
    print(f"  High-volatility days: {vol_df['is_high_volatility'].sum()} ({high_vol_pct}% of trading days)")
    print(f"  Avg 30-day annualised volatility: {vol_df['volatility_30d'].mean():.1%}")

    # ── 5. Savings Calculator ──────────────────────────────────────────
    print("\n[5/6] Calculating annual student savings...")
    savings = annual_saving_calculator(conn)

    print(f"\n  Student profile: £{STUDENT_PROFILE['total_gbp']:,}/year total transfers")
    print(f"  (Tuition: £{STUDENT_PROFILE['tuition_gbp']:,}  |  Rent: £{STUDENT_PROFILE['rent_annual_gbp']:,}  |  Living: £{STUDENT_PROFILE['living_gbp']:,})\n")

    worst_bank  = max([k for k in savings if not k.startswith("_")],
                      key=lambda k: savings[k]["annual_loss_gbp"])
    best_bank   = min([k for k in savings if not k.startswith("_")],
                      key=lambda k: savings[k]["annual_loss_gbp"])
    max_saving  = savings[worst_bank]["vs_wise_saving_gbp"]
    timing_save = savings["_timing"]["timing_saving_gbp"]

    for bank in BANKS:
        loss = savings[bank]["annual_loss_gbp"]
        vs_wise = savings[bank]["vs_wise_saving_gbp"]
        print(f"  {bank:<15} Annual loss: £{loss:>7,.0f}  |  Extra vs Wise: £{vs_wise:>6,.0f}")

    print(f"\n  Timing saving (best vs worst day): £{timing_save:,.0f}/year")
    print(f"  Max total saving (timing + provider): £{round(max_saving + timing_save):,}/year")

    # ── 6. Transfer Recommendation ────────────────────────────────────
    print("\n[6/6] Generating transfer recommendation...")
    rec = transfer_recommendation(conn)
    print(f"""
  ┌─────────────────────────────────────────────────────┐
  │  QuidPro Transfer Recommendation                    │
  ├─────────────────────────────────────────────────────┤
  │  Today       : {rec['today_day']:<37}│
  │  Rate today  : ₹{rec['today_rate']:<36.4f}│
  │  30-day avg  : ₹{rec['avg_30d_rate']:<36.4f}│
  │  vs Average  : {rec['rate_vs_avg_pct']:+.2f}%{'':<35}│
  │  Day rank    : #{rec['day_rank']} of 5 days{'':<29}│
  │  Score       : {rec['score']}/100{'':<37}│
  ├─────────────────────────────────────────────────────┤
  │  → {rec['recommendation']:<49}│
  │    {rec['reason'][:49]:<49}│
  └─────────────────────────────────────────────────────┘""")

    # ── Visualise ──────────────────────────────────────────────────────
    print("\n  Generating dashboard...")
    dashboard(conn, day_df, week_df, month_df, vol_df, savings)
    saving_chart(savings)

    # ── Report ─────────────────────────────────────────────────────────
    report = build_report(day_df, week_df, month_df, savings, rec, trend, vol_df, high_vol_pct)
    with open("quidpro_report.txt", "w") as f:
        f.write(report)
    print("  Saved: quidpro_report.txt")

    conn.close()
    print("\n" + "=" * 65)
    print("  Files: quidpro.db | quidpro_dashboard.png |")
    print("         quidpro_savings.png | quidpro_report.txt")
    print("=" * 65)


def build_report(day_df, week_df, month_df, savings, rec, trend, vol_df, high_vol_pct):
    best_day    = day_df.iloc[0]["day_name"]
    best_day_r  = day_df.iloc[0]["avg_rate"]
    worst_day   = day_df.iloc[-1]["day_name"]
    worst_day_r = day_df.iloc[-1]["avg_rate"]
    best_week   = week_df.iloc[0]["week_of_month"]
    best_month  = month_df.iloc[0]["month_name"]
    timing_save = savings["_timing"]["timing_saving_gbp"]
    worst_bank  = max([k for k in savings if not k.startswith("_")],
                      key=lambda k: savings[k]["annual_loss_gbp"])
    max_save    = savings[worst_bank]["vs_wise_saving_gbp"]

    return f"""
=================================================================
  QUIDPRO — SMART TRANSFER REPORT
  GBP/INR Optimisation for International Students
  Data: European Central Bank via Frankfurter API
=================================================================

THE £10,000 QUESTION
  A typical Indian student in the UK transfers ~£28,200/year
  (tuition + rent + living costs). Using {worst_bank} vs Wise
  costs an extra £{max_save:,.0f}/year in hidden fees alone.
  Add timing optimisation (£{timing_save:,.0f}/year) and the
  total avoidable loss exceeds £{round(max_save + timing_save):,}/year.

BEST DAY TO TRANSFER
  {best_day} — avg rate ₹{best_day_r:.4f} per £1
  Avoid {worst_day} — avg rate only ₹{worst_day_r:.4f}
  Difference: ₹{best_day_r - worst_day_r:.4f} per £1
  On £28,200 annual transfers: £{round((best_day_r - worst_day_r) * 28200 / best_day_r):,} saving

BEST WEEK OF MONTH
  Week {best_week} of the month consistently shows the strongest
  GBP/INR rates. Plan rent and tuition payments accordingly.

BEST MONTH OF YEAR
  {best_month} historically offers the strongest GBP vs INR.
  Students should plan large transfers (tuition) for this period.

VOLATILITY RISK
  {high_vol_pct}% of trading days are high-volatility.
  Avoid transferring during volatile windows — rates can swing
  by ₹{round(vol_df['rate'].std() * 2, 2)} in a single day.

GBP TREND
  {trend['interpretation']}
  {'This means your £ buys fewer ₹ over time — transfer sooner rather than later.' if trend['direction'] == 'weakening' else 'GBP strengthening — holding off slightly may improve your rate.'}

TODAY'S RECOMMENDATION
  {rec['recommendation']}
  {rec['reason']}
=================================================================
"""


if __name__ == "__main__":
    main()
