"""
analyser.py
Core QuidPro intelligence:
- Best day of week to transfer
- Best week of month to transfer
- Volatility windows to avoid
- Annual saving calculator
- "Transfer Now or Wait?" engine
"""

import numpy as np
import pandas as pd
from scipy import stats
import sqlite3
from database import q


# Typical Indian student annual UK costs
STUDENT_PROFILE = {
    "tuition_gbp":       15000,   # average international tuition
    "rent_annual_gbp":    8400,   # £700/month x 12
    "living_gbp":         4800,   # £400/month x 12
    "total_gbp":         28200,
}


def best_day_of_week(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    SQL: Average GBP/INR rate by day of week.
    Higher rate = more INR per GBP = better for sender.
    """
    return q(conn, """
        SELECT
            day_of_week,
            day_name,
            ROUND(AVG(rate), 4)  AS avg_rate,
            ROUND(MAX(rate), 4)  AS max_rate,
            ROUND(MIN(rate), 4)  AS min_rate,
            ROUND(AVG(rate) - MIN(AVG(rate)) OVER (), 4) AS above_worst,
            COUNT(*)             AS observations
        FROM rates
        GROUP BY day_of_week, day_name
        ORDER BY avg_rate DESC
    """)


def best_week_of_month(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    SQL: Average rate by week of month (1=first week, 4=last week).
    Reveals monthly seasonality patterns.
    """
    return q(conn, """
        SELECT
            week_of_month,
            ROUND(AVG(rate), 4)  AS avg_rate,
            ROUND(MAX(rate), 4)  AS max_rate,
            ROUND(MIN(rate), 4)  AS min_rate,
            COUNT(*)             AS observations
        FROM rates
        GROUP BY week_of_month
        ORDER BY avg_rate DESC
    """)


def best_month_of_year(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    SQL: Average rate by calendar month — reveals seasonal patterns.
    """
    return q(conn, """
        SELECT
            month,
            month_name,
            ROUND(AVG(rate), 4)  AS avg_rate,
            ROUND(MAX(rate), 4)  AS peak_rate,
            ROUND(MIN(rate), 4)  AS trough_rate,
            COUNT(*)             AS trading_days
        FROM rates
        GROUP BY month, month_name
        ORDER BY avg_rate DESC
    """)


def volatility_analysis(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Pandas + NumPy: Calculate rolling 7-day volatility.
    High volatility windows = risky to transfer (rate could swing badly).
    """
    df = q(conn, "SELECT date, rate FROM rates ORDER BY date")
    df["date"] = pd.to_datetime(df["date"])
    df["daily_return"]      = df["rate"].pct_change()
    df["volatility_7d"]     = df["daily_return"].rolling(7).std() * np.sqrt(252)
    df["volatility_30d"]    = df["daily_return"].rolling(30).std() * np.sqrt(252)
    df["rate_zscore"]       = stats.zscore(df["rate"].ffill())
    df["is_high_volatility"] = df["volatility_7d"] > df["volatility_7d"].quantile(0.75)
    return df.dropna(subset=["volatility_7d"])


def annual_saving_calculator(conn: sqlite3.Connection) -> dict:
    """
    The core QuidPro insight:
    How much does a student LOSE per year by using a high-street bank
    vs transferring on the optimal day via a low-cost service?

    Uses real historical rate differentials.
    """
    # Best vs worst day average rates
    day_df = best_day_of_week(conn)
    best_rate  = day_df.iloc[0]["avg_rate"]
    worst_rate = day_df.iloc[-1]["avg_rate"]

    # Bank cost comparison (annual)
    bank_df = q(conn, """
        SELECT bank,
               ROUND(AVG(inr_lost), 2)   AS avg_inr_lost_per_1k,
               ROUND(AVG(gbp_equiv), 2)  AS avg_gbp_lost_per_1k
        FROM bank_costs
        GROUP BY bank
        ORDER BY avg_gbp_lost_per_1k DESC
    """)

    total = STUDENT_PROFILE["total_gbp"]

    results = {}
    for _, row in bank_df.iterrows():
        bank        = row["bank"]
        gbp_per_1k  = row["avg_gbp_lost_per_1k"]
        annual_loss = round(gbp_per_1k * (total / 1000), 2)
        results[bank] = {
            "gbp_lost_per_1000":  gbp_per_1k,
            "annual_loss_gbp":    annual_loss,
            "vs_wise_saving_gbp": None  # calculated below
        }

    # Saving vs Wise (lowest cost baseline)
    wise_loss = results.get("Wise", {}).get("annual_loss_gbp", 0)
    for bank in results:
        results[bank]["vs_wise_saving_gbp"] = round(
            results[bank]["annual_loss_gbp"] - wise_loss, 2
        )

    # Timing saving (best day vs worst day, full annual amount)
    timing_saving_inr = (best_rate - worst_rate) * total
    timing_saving_gbp = round(timing_saving_inr / best_rate, 2)

    results["_timing"] = {
        "best_rate":          best_rate,
        "worst_rate":         worst_rate,
        "timing_saving_gbp":  timing_saving_gbp,
        "timing_saving_inr":  round(timing_saving_inr, 0),
    }

    return results


def transfer_recommendation(conn: sqlite3.Connection) -> dict:
    """
    QuidPro's core output: Should I transfer TODAY?
    Combines day-of-week score, current rate vs 30-day average,
    and volatility to give a recommendation.
    """
    from datetime import date

    # Get latest rate
    latest = q(conn, "SELECT * FROM rates ORDER BY date DESC LIMIT 1").iloc[0]
    today_rate   = latest["rate"]
    today_name   = latest["day_name"]
    today_dow    = latest["day_of_week"]

    # 30-day average
    avg_30d = q(conn, """
        SELECT ROUND(AVG(rate), 4) AS avg
        FROM (SELECT rate FROM rates ORDER BY date DESC LIMIT 30)
    """).iloc[0]["avg"]

    # Best day ranking
    day_df   = best_day_of_week(conn)
    day_rank = day_df[day_df["day_of_week"] == today_dow]
    rank_pos = day_df.index[day_df["day_of_week"] == today_dow].tolist()
    rank     = rank_pos[0] + 1 if rank_pos else 4

    # Rate vs average
    rate_vs_avg = round(((today_rate - avg_30d) / avg_30d) * 100, 2)

    # Score: 0-100
    day_score  = max(0, 100 - (rank - 1) * 20)   # rank 1 = 100, rank 5 = 0
    rate_score = 50 + min(50, max(-50, rate_vs_avg * 10))
    final_score = round((day_score * 0.4) + (rate_score * 0.6), 0)

    if final_score >= 65:
        recommendation = "TRANSFER NOW"
        reason = f"Today ({today_name}) is a strong transfer day and the rate is {abs(rate_vs_avg):.1f}% {'above' if rate_vs_avg > 0 else 'below'} the 30-day average."
    elif final_score >= 45:
        recommendation = "ACCEPTABLE — monitor today"
        reason = f"Rate is near the 30-day average. If you need to transfer this week, today is reasonable."
    else:
        recommendation = "WAIT IF POSSIBLE"
        reason = f"Today ({today_name}) historically underperforms and the rate is {abs(rate_vs_avg):.1f}% below the 30-day average."

    return {
        "today_rate":       today_rate,
        "today_day":        today_name,
        "avg_30d_rate":     avg_30d,
        "rate_vs_avg_pct":  rate_vs_avg,
        "day_rank":         rank,
        "score":            final_score,
        "recommendation":   recommendation,
        "reason":           reason,
    }


def rate_trend_analysis(conn: sqlite3.Connection) -> dict:
    """
    NumPy linear regression on rate over time.
    Is GBP strengthening or weakening vs INR?
    """
    df = q(conn, "SELECT date, rate FROM rates ORDER BY date")
    x  = np.arange(len(df))
    y  = df["rate"].values
    slope, intercept, r, p, se = stats.linregress(x, y)

    direction = "strengthening" if slope > 0 else "weakening"
    return {
        "slope":       round(slope, 6),
        "r_squared":   round(r**2, 4),
        "p_value":     round(p, 4),
        "direction":   direction,
        "significant": p < 0.05,
        "interpretation": f"GBP is {direction} against INR over this period (slope={slope:.4f}, R²={r**2:.3f})"
    }
