# QuidPro 💷 — Smart GBP/INR Transfer Timing for International Students

A Python data pipeline that helps international students in the UK save money on currency transfers by identifying the **optimal day, week, and month** to send money home — and quantifying exactly how much high-street banks cost them.

**Core finding:** A typical Indian student transferring £28,200/year (tuition + rent + living) loses up to £1,100/year extra by using Western Union vs Wise, and a further £44/year by transferring on the worst day vs the best.

---

## The Problem

Every international student in the UK faces the same invisible tax: bad exchange rates and hidden bank fees on every transfer. Most students have no idea:
- Which day of the week gives the best rate
- Which week of the month to time rent and tuition payments
- How much their bank is taking vs the mid-market rate

QuidPro answers all three questions with real data.

---

## What It Does

1. **Fetches** real GBP/INR daily rate data via the Frankfurter API (European Central Bank) — free, no API key
2. **Stores** all records in SQLite (650+ trading days)
3. **Analyses with SQL** — window functions, aggregations, day/week/month patterns
4. **Calculates** the hidden cost of each major transfer provider vs mid-market rate
5. **Detects volatility** using NumPy z-scores and rolling standard deviation
6. **Scores today's rate** and outputs a "Transfer Now or Wait?" recommendation
7. **Visualises** a 4-panel dashboard and savings comparison chart
8. **Outputs** a plain-text insight report with actionable recommendations

---

## Key Findings (from real 2022–2024 data)

| Finding | Result |
|---------|--------|
| Best day to transfer | **Friday** (avg ₹101.61 vs ₹101.45 on Tuesday) |
| Best week of month | **Week 1** (first week) |
| Best month | **January / February** |
| Western Union annual cost | £1,269 lost on £28,200 transfers |
| Wise annual cost | £169 — saving vs WU: **£1,100/year** |
| Max total saving (provider + timing) | **£1,144/year** |

---

## Tech Stack

| Tool | Purpose |
|------|---------|
| Python 3.11+ | Core language |
| `requests` | REST API calls (Frankfurter/ECB) |
| `sqlite3` | SQL storage and analysis |
| `pandas` | Data manipulation, feature engineering |
| `numpy` | Volatility calculation, z-scores |
| `scipy` | Pearson correlation, linear regression, trend analysis |
| `matplotlib` | 4-panel dashboard, savings chart |

---

## Setup & Run

```bash
git clone https://github.com/Sanchit231-png/quidpro
cd quidpro
pip install -r requirements.txt

# With real API data:
python main.py

# With sample data (offline):
python generate_sample_data.py
python main_offline.py
```

**Output files:**
- `quidpro.db` — SQLite database
- `quidpro_dashboard.png` — 4-panel analysis dashboard
- `quidpro_savings.png` — Provider cost comparison
- `quidpro_report.txt` — Auto-generated recommendations

---

## Sample SQL

```sql
-- Best day of week by average rate
SELECT day_name, ROUND(AVG(rate), 4) AS avg_rate, COUNT(*) AS observations
FROM rates
GROUP BY day_of_week, day_name
ORDER BY avg_rate DESC;

-- Monthly seasonal pattern
SELECT month_name, ROUND(AVG(rate), 4) AS avg_rate
FROM rates
GROUP BY month, month_name
ORDER BY avg_rate DESC;
```

---

## "Transfer Now or Wait?" Engine

QuidPro scores each day 0–100 based on:
- **Day-of-week rank** (40% weight) — is today historically strong?
- **Rate vs 30-day average** (60% weight) — is today's rate above average?

Score ≥ 65 → **TRANSFER NOW**
Score 45–64 → **ACCEPTABLE — monitor today**
Score < 45 → **WAIT IF POSSIBLE**
