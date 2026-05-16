"""
data_fetcher.py
Fetches real GBP/INR historical exchange rate data.
Uses frankfurter.app — completely free, no API key needed.
Also calculates bank rate vs mid-market spread (hidden fees).
"""

import requests
import time
from datetime import date, timedelta
import pandas as pd

BASE_URL = "https://api.frankfurter.app"
HEADERS  = {"User-Agent": "QuidPro/1.0 (student forex tool)"}

# Typical bank spread over mid-market (what HSBC/Barclays/NatWest charge students)
BANK_SPREADS = {
    "HSBC":     0.035,   # 3.5% over mid-market
    "Barclays": 0.032,
    "NatWest":  0.034,
    "Wise":     0.006,   # 0.6% — near mid-market
    "Western Union": 0.045,
}


def fetch_daily_rates(start: str, end: str, base: str = "GBP", target: str = "INR") -> pd.DataFrame:
    """
    Fetch daily GBP/INR rates between two dates.
    Returns DataFrame with date, rate, and derived columns.
    """
    print(f"      Fetching {base}/{target} rates from {start} to {end}...")
    url = f"{BASE_URL}/{start}..{end}?from={base}&to={target}"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        records = []
        for date_str, rates in data.get("rates", {}).items():
            records.append({
                "date":        date_str,
                "rate":        rates[target],
                "base":        base,
                "target":      target,
            })

        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)

        # Add time features
        df["day_of_week"]  = df["date"].dt.dayofweek      # 0=Mon, 6=Sun
        df["day_name"]     = df["date"].dt.day_name()
        df["week_of_month"] = df["date"].apply(week_of_month)
        df["month"]        = df["date"].dt.month
        df["year"]         = df["date"].dt.year
        df["month_name"]   = df["date"].dt.month_name()

        print(f"      Fetched {len(df):,} daily rate records.")
        return df

    except requests.RequestException as e:
        print(f"      [ERROR] API call failed: {e}")
        return pd.DataFrame()


def week_of_month(dt) -> int:
    """Return which week of the month a date falls in (1-4)."""
    return (dt.day - 1) // 7 + 1


def add_bank_costs(df: pd.DataFrame, transfer_amount_gbp: float = 1000.0) -> pd.DataFrame:
    """
    For each rate, calculate what each bank would give vs mid-market.
    Shows the hidden cost in INR and GBP equivalent per transfer.
    """
    df = df.copy()
    for bank, spread in BANK_SPREADS.items():
        bank_rate = df["rate"] * (1 - spread)
        df[f"{bank}_rate"]       = bank_rate.round(4)
        df[f"{bank}_inr_lost"]   = ((df["rate"] - bank_rate) * transfer_amount_gbp).round(2)
        df[f"{bank}_gbp_equiv"]  = (df[f"{bank}_inr_lost"] / df["rate"]).round(2)

    return df


def fetch_multiple_pairs(pairs: list, start: str, end: str) -> dict:
    """Fetch multiple currency pairs — for multi-currency students."""
    results = {}
    for base, target in pairs:
        key = f"{base}/{target}"
        df = fetch_daily_rates(start, end, base, target)
        if not df.empty:
            results[key] = df
        time.sleep(0.5)
    return results
