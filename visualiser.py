"""
visualiser.py — QuidPro charts and dashboard.
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.patches as mpatches
import pandas as pd
import numpy as np
import sqlite3
from database import q

GREEN  = "#1E8449"
RED    = "#C0392B"
BLUE   = "#1F4E79"
ORANGE = "#E67E22"
PURPLE = "#6C3483"
LIGHT  = "#F4F6F7"


def dashboard(conn, day_df, week_df, month_df, vol_df, savings) -> None:
    """4-panel QuidPro dashboard."""

    fig, axes = plt.subplots(2, 2, figsize=(16, 11))
    fig.patch.set_facecolor("white")
    fig.suptitle(
        "QuidPro — Smart GBP/INR Transfer Timing for International Students\n"
        "Data: Frankfurter API (European Central Bank)  |  2022–2024",
        fontsize=13, fontweight="bold", y=0.98
    )

    # ── Panel 1: Best Day of Week ───────────────────────────────────────────
    ax = axes[0, 0]
    colors = [GREEN if i == 0 else (RED if i == len(day_df)-1 else BLUE)
              for i in range(len(day_df))]
    bars = ax.bar(day_df["day_name"], day_df["avg_rate"], color=colors, width=0.6, zorder=3)

    for bar, val in zip(bars, day_df["avg_rate"]):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05,
                f"₹{val:.2f}", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.set_title("Average GBP/INR Rate by Day of Week", fontsize=11, fontweight="bold")
    ax.set_ylabel("Average Rate (₹ per £1)", fontsize=9)
    ax.set_ylim(day_df["avg_rate"].min() * 0.998, day_df["avg_rate"].max() * 1.005)
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_facecolor(LIGHT)

    from matplotlib.patches import Patch
    ax.legend(handles=[
        Patch(color=GREEN, label="Best day to transfer"),
        Patch(color=RED,   label="Worst day to transfer"),
        Patch(color=BLUE,  label="Other days"),
    ], fontsize=8)

    # ── Panel 2: Rate Over Time with Volatility ─────────────────────────────
    ax = axes[0, 1]
    ax.plot(vol_df["date"], vol_df["rate"],
            color=BLUE, linewidth=1.5, alpha=0.9, label="GBP/INR Rate", zorder=3)

    # Shade high-volatility periods
    high_vol = vol_df[vol_df["is_high_volatility"]]
    for _, row in high_vol.iterrows():
        ax.axvspan(row["date"], row["date"] + pd.Timedelta(days=1),
                   alpha=0.15, color=RED, zorder=1)

    # 30-day moving average
    vol_df["ma30"] = vol_df["rate"].rolling(30).mean()
    ax.plot(vol_df["date"], vol_df["ma30"],
            color=ORANGE, linewidth=1.5, linestyle="--",
            label="30-day MA", zorder=4)

    ax.set_title("GBP/INR Rate Trend (Red = High Volatility — Avoid Transferring)",
                 fontsize=10, fontweight="bold")
    ax.set_ylabel("Rate (₹ per £1)", fontsize=9)
    ax.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%b %Y"))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha="right")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    ax.set_facecolor(LIGHT)

    # ── Panel 3: Annual Cost by Bank ────────────────────────────────────────
    ax = axes[1, 0]
    banks = [k for k in savings.keys() if not k.startswith("_")]
    costs = [savings[b]["annual_loss_gbp"] for b in banks]
    colors3 = [GREEN if b == "Wise" else (RED if costs[i] == max(costs) else BLUE)
               for i, b in enumerate(banks)]

    bars3 = ax.bar(banks, costs, color=colors3, width=0.6, zorder=3)
    for bar, val in zip(bars3, costs):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 20,
                f"£{val:,.0f}", ha="center", va="bottom",
                fontsize=9, fontweight="bold")

    ax.set_title("Annual Cost to Student by Transfer Provider\n(Based on £28,200 total annual transfers)",
                 fontsize=10, fontweight="bold")
    ax.set_ylabel("Annual Loss vs Mid-Market Rate (£)", fontsize=9)
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_facecolor(LIGHT)
    ax.legend(handles=[
        Patch(color=GREEN, label="Lowest cost"),
        Patch(color=RED,   label="Highest cost"),
    ], fontsize=8)

    # ── Panel 4: Best Month of Year ─────────────────────────────────────────
    ax = axes[1, 1]
    month_sorted = month_df.sort_values("month")
    bar_colors = [GREEN if r == month_df["avg_rate"].max()
                  else (RED if r == month_df["avg_rate"].min() else BLUE)
                  for r in month_sorted["avg_rate"]]

    ax.bar(month_sorted["month_name"], month_sorted["avg_rate"],
           color=bar_colors, width=0.6, zorder=3)
    ax.set_title("Average GBP/INR Rate by Month (Seasonal Patterns)",
                 fontsize=10, fontweight="bold")
    ax.set_ylabel("Average Rate (₹ per £1)", fontsize=9)
    ax.set_ylim(month_sorted["avg_rate"].min() * 0.997,
                month_sorted["avg_rate"].max() * 1.005)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=35, ha="right")
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_facecolor(LIGHT)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig("quidpro_dashboard.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("  Saved: quidpro_dashboard.png")


def saving_chart(savings: dict) -> None:
    """Bar chart showing how much each bank costs a student per year."""
    banks = [k for k in savings.keys() if not k.startswith("_")]
    wise_cost = savings.get("Wise", {}).get("annual_loss_gbp", 0)
    extra_costs = {b: round(savings[b]["annual_loss_gbp"] - wise_cost, 2)
                   for b in banks if b != "Wise"}

    fig, ax = plt.subplots(figsize=(9, 5))
    colors = [RED if v == max(extra_costs.values()) else ORANGE
              for v in extra_costs.values()]
    bars = ax.bar(extra_costs.keys(), extra_costs.values(),
                  color=colors, width=0.5, zorder=3)

    for bar, val in zip(bars, extra_costs.values()):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 10,
                f"£{val:,.0f}/yr\nextra", ha="center", va="bottom",
                fontsize=10, fontweight="bold", color=RED)

    ax.set_title("How Much MORE Students Pay vs Using Wise\n(Annual transfers of £28,200 — tuition + rent + living)",
                 fontsize=12, fontweight="bold")
    ax.set_ylabel("Extra Annual Cost vs Wise (£)", fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    ax.set_facecolor(LIGHT)
    plt.tight_layout()
    plt.savefig("quidpro_savings.png", dpi=150)
    plt.close()
    print("  Saved: quidpro_savings.png")
