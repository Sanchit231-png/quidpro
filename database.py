"""
database.py — SQLite storage for QuidPro rate data.
"""

import sqlite3
import pandas as pd


def init_db(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS rates (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            date           TEXT    NOT NULL,
            rate           REAL    NOT NULL,
            base           TEXT    NOT NULL,
            target         TEXT    NOT NULL,
            day_of_week    INTEGER,
            day_name       TEXT,
            week_of_month  INTEGER,
            month          INTEGER,
            year           INTEGER,
            month_name     TEXT,
            UNIQUE(date, base, target)
        );
        CREATE TABLE IF NOT EXISTS bank_costs (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT,
            rate            REAL,
            bank            TEXT,
            bank_rate       REAL,
            inr_lost        REAL,
            gbp_equiv       REAL,
            transfer_amount REAL,
            UNIQUE(date, bank)
        );
    """)
    conn.commit()
    return conn


def save_rates(conn: sqlite3.Connection, df: pd.DataFrame) -> None:
    cols = ["date", "rate", "base", "target",
            "day_of_week", "day_name", "week_of_month", "month", "year", "month_name"]
    df[cols].assign(date=df["date"].astype(str)).to_sql(
        "rates", conn, if_exists="replace", index=False
    )
    conn.commit()


def save_bank_costs(conn: sqlite3.Connection, df: pd.DataFrame,
                    banks: list, transfer_amount: float) -> None:
    records = []
    for _, row in df.iterrows():
        for bank in banks:
            records.append({
                "date":            str(row["date"])[:10],
                "rate":            row["rate"],
                "bank":            bank,
                "bank_rate":       row.get(f"{bank}_rate", None),
                "inr_lost":        row.get(f"{bank}_inr_lost", None),
                "gbp_equiv":       row.get(f"{bank}_gbp_equiv", None),
                "transfer_amount": transfer_amount,
            })
    pd.DataFrame(records).to_sql("bank_costs", conn, if_exists="replace", index=False)
    conn.commit()


def q(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)
