"""
Controlled SQLite-to-PostgreSQL Warehouse Migration Script.
Migrates dimensions, facts, bridges, governance tables, and analytical views
from the validated SQLite baseline to PostgreSQL using chunked bulk loading.
"""

import os
import sys
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config

MIGRATION_ORDER = [
    # 1. Dimensions
    ("Dim_Date", "date_key", False),
    ("Dim_Geography", "geography_key", True),
    ("Dim_Manufacturer", "manufacturer_key", True),
    ("Dim_Vehicle", "vehicle_key", True),
    ("Dim_Component", "component_key", True),
    ("Dim_ComplaintType", "complaint_type_key", True),
    ("Dim_InvestigationStatus", "investigation_status_key", True),
    ("Dim_CommunicationType", "communication_type_key", True),
    # 2. Facts
    ("Fact_Complaints", "complaint_key", True),
    ("Fact_Recalls", "recall_key", True),
    ("Fact_Investigations", "investigation_key", True),
    ("Fact_Communications", "communication_key", True),
    ("Fact_Recall_Quarterly", "quarterly_report_key", True),
    # 3. Bridges & Governance
    ("Bridge_RecallVehicle", "bridge_id", True),
    ("Bridge_InvestigationRecall", "bridge_id", True),
    ("ETL_Execution_Log", "execution_id", True),
    ("Source_Registry", "source_id", True),
]


def migrate_to_postgres(batch_size: int = 25000):
    if not config.is_postgres_configured():
        print("ERROR: DATABASE_URL is not configured for PostgreSQL (must start with postgresql://).")
        sys.exit(1)

    try:
        import psycopg2
        from psycopg2.extras import execute_values
    except ImportError:
        print("ERROR: psycopg2 is not installed. Run: pip install psycopg2-binary")
        sys.exit(1)

    if not config.SQLITE_DB_PATH.exists():
        print(f"ERROR: Source SQLite database not found at {config.SQLITE_DB_PATH}")
        sys.exit(1)

    sqlite_conn = sqlite3.connect(config.SQLITE_DB_PATH)
    pg_conn = psycopg2.connect(config.DATABASE_URL)
    pg_cur = pg_conn.cursor()

    print("=" * 70)
    print("STARTING SQLITE -> POSTGRESQL WAREHOUSE MIGRATION")
    print("=" * 70)

    # 1. Apply PostgreSQL DDL
    ddl_path = config.SQL_DIR / "01_schema_postgres.sql"
    with open(ddl_path, "r", encoding="utf-8") as f:
        pg_cur.execute(f.read())
    pg_conn.commit()
    print("Applied PostgreSQL schema DDL (safety_dw).")

    # 2. Migrate tables in dependency order
    s_cur = sqlite_conn.cursor()
    reconciliation = []

    for table, pk_col, has_serial in MIGRATION_ORDER:
        s_cur.execute(f"SELECT * FROM {table}")
        cols = [d[0] for d in s_cur.description]
        col_list = ", ".join(cols)
        insert_sql = f"INSERT INTO safety_dw.{table} ({col_list}) VALUES %s"

        total_migrated = 0
        while True:
            rows = s_cur.fetchmany(batch_size)
            if not rows:
                break
            execute_values(pg_cur, insert_sql, rows, page_size=5000)
            total_migrated += len(rows)

        if has_serial and total_migrated > 0:
            pg_cur.execute(
                f"SELECT setval(pg_get_serial_sequence('safety_dw.{table}', '{pk_col}'), COALESCE((SELECT MAX({pk_col}) FROM safety_dw.{table}), 1));"
            )
        pg_conn.commit()

        pg_cur.execute(f"SELECT COUNT(*) FROM safety_dw.{table}")
        pg_count = pg_cur.fetchone()[0]
        status = "PASS" if pg_count == total_migrated else "FAIL"
        reconciliation.append((table, total_migrated, pg_count, status))
        print(f"  {table:<28}: SQLite={total_migrated:>10,} -> PostgreSQL={pg_count:>10,} [{status}]")

    # 3. Apply Analytical Views
    views_path = config.SQL_DIR / "03_views_postgres.sql"
    with open(views_path, "r", encoding="utf-8") as f:
        pg_cur.execute("SET search_path TO safety_dw, public;\n" + f.read())
    pg_conn.commit()
    print("Recreated analytical SQL views in PostgreSQL.")

    pg_conn.close()
    sqlite_conn.close()
    print("=" * 70)
    print("MIGRATION & RECONCILIATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    migrate_to_postgres()
