"""
Applies analytical views and indexes to the SQLite warehouse database.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from etl.db_connector import get_connection

def apply_views():
    conn, backend = get_connection()
    view_path = config.SQL_DIR / ("03_views_postgres.sql" if backend == "postgresql" else "03_views_analytics.sql")
    with open(view_path, "r", encoding="utf-8") as f:
        sql = f.read()

    if backend == "postgresql":
        cur = conn.cursor()
        cur.execute("SET search_path TO safety_dw, public;\n" + sql)
        conn.commit()
        cur.execute("SELECT table_name FROM information_schema.views WHERE table_schema = 'safety_dw'")
        views = [r[0] for r in cur.fetchall()]
    else:
        conn.executescript(sql)
        conn.commit()
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='view'")
        views = [r[0] for r in cur.fetchall()]

    print(f"Applied {len(views)} analytical views on {backend.upper()} successfully:")
    for v in views:
        cur.execute(f"SELECT COUNT(*) FROM {v}")
        cnt = cur.fetchone()[0]
        print(f"  • {v:35s}: {cnt:>8,} rows")

    conn.close()

if __name__ == "__main__":
    apply_views()
