"""Read-only, grain-aware query functions shared by dashboard and tests."""

from pathlib import Path
import sqlite3
import pandas as pd
from pakistan.build import DB


def connect(path=DB):
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError(
            f"Warehouse missing: {path}. Run python -m pakistan.run first."
        )
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    return conn


def query(sql, params=(), path=DB):
    conn = connect(path)
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


def market(start, end, category=None):
    sql = "SELECT * FROM vw_market_monthly WHERE year BETWEEN ? AND ?"
    params = [start, end]
    if category:
        sql += " AND category=?"
        params.append(category)
    return query(sql + " ORDER BY period_key,make,model,measure", params)


def accidents(region):
    return query("SELECT * FROM vw_accidents WHERE region=? ORDER BY year", (region,))


def listings(source, make=None):
    sql = "SELECT * FROM vw_listings WHERE source_key=?"
    params = [source]
    if make:
        sql += " AND make=?"
        params.append(make)
    return query(sql + " ORDER BY listing_key", params)


def observed_sum(series):
    return series.sum(min_count=1)


def fatal_share(frame):
    if frame.empty:
        return None
    # Only compare rows with both observed operands.
    available = frame[["accidents", "fatal_accidents"]].dropna()
    total = available.accidents.sum()
    return 100 * available.fatal_accidents.sum() / total if total else None
