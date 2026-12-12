import os
import sys
import sqlite3
import time

def audit_database():
    db_path = 'data/automotive_safety_dw.db'
    if not os.path.exists(db_path):
        print(f"ERROR: Database file {db_path} does not exist!", flush=True)
        return

    print("=== 1. DATABASE TABLES & RECORD COUNTS ===", flush=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;").fetchall()]
    table_counts = {}
    for t in tables:
        count = cur.execute(f"SELECT COUNT(*) FROM {t};").fetchone()[0]
        table_counts[t] = count
        print(f"  {t:<25}: {count:>12,}", flush=True)

    views = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name;").fetchall()]
    print(f"\n=== 2. DATABASE VIEWS ({len(views)}) ===", flush=True)
    for v in views:
        t0 = time.time()
        try:
            count = cur.execute(f"SELECT COUNT(*) FROM {v};").fetchone()[0]
            elapsed = time.time() - t0
            print(f"  {v:<35}: {count:>10,} rows ({elapsed:.2f}s)", flush=True)
        except Exception as e:
            print(f"  {v:<35}: ERROR ({e})", flush=True)

    print("\n=== 3. PRIMARY KEY UNIQUENESS AUDIT ===", flush=True)
    pk_map = {
        'Dim_Date': 'date_key',
        'Dim_Geography': 'geography_key',
        'Dim_Manufacturer': 'manufacturer_key',
        'Dim_Vehicle': 'vehicle_key',
        'Dim_Component': 'component_key',
        'Fact_Complaints': 'complaint_key',
        'Fact_Recalls': 'recall_key',
        'Fact_Investigations': 'investigation_key',
        'Fact_Communications': 'communication_key',
        'Fact_Recall_Quarterly': 'quarterly_report_key'
    }
    for table, pk in pk_map.items():
        if table in tables:
            total = cur.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
            distinct_pk = cur.execute(f"SELECT COUNT(DISTINCT {pk}) FROM {table};").fetchone()[0]
            null_pk = cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {pk} IS NULL;").fetchone()[0]
            status = "PASS" if total == distinct_pk and null_pk == 0 else "FAIL"
            print(f"  {table:<25} PK={pk:<20} Total={total:>9,} Distinct={distinct_pk:>9,} Nulls={null_pk:>3} [{status}]", flush=True)

    print("\n=== 4. FOREIGN KEY ORPHAN AUDIT ===", flush=True)
    fk_checks = [
        ('Fact_Complaints', 'vehicle_key', 'Dim_Vehicle', 'vehicle_key'),
        ('Fact_Complaints', 'manufacturer_key', 'Dim_Manufacturer', 'manufacturer_key'),
        ('Fact_Complaints', 'component_key', 'Dim_Component', 'component_key'),
        ('Fact_Complaints', 'date_key', 'Dim_Date', 'date_key'),
        ('Fact_Complaints', 'geography_key', 'Dim_Geography', 'geography_key'),
        ('Fact_Recalls', 'vehicle_key', 'Dim_Vehicle', 'vehicle_key'),
        ('Fact_Recalls', 'manufacturer_key', 'Dim_Manufacturer', 'manufacturer_key'),
        ('Fact_Recalls', 'component_key', 'Dim_Component', 'component_key'),
        ('Fact_Recalls', 'recall_date_key', 'Dim_Date', 'date_key'),
        ('Fact_Investigations', 'vehicle_key', 'Dim_Vehicle', 'vehicle_key'),
        ('Fact_Investigations', 'manufacturer_key', 'Dim_Manufacturer', 'manufacturer_key'),
        ('Fact_Investigations', 'component_key', 'Dim_Component', 'component_key'),
        ('Fact_Investigations', 'open_date_key', 'Dim_Date', 'date_key'),
        ('Fact_Communications', 'vehicle_key', 'Dim_Vehicle', 'vehicle_key'),
        ('Fact_Communications', 'manufacturer_key', 'Dim_Manufacturer', 'manufacturer_key'),
    ]
    for ft, fk, dt, dpk in fk_checks:
        if ft in tables and dt in tables:
            orphan_count = cur.execute(f"""
                SELECT COUNT(*) FROM {ft} f 
                LEFT JOIN {dt} d ON f.{fk} = d.{dpk} 
                WHERE f.{fk} IS NOT NULL AND d.{dpk} IS NULL;
            """).fetchone()[0]
            null_count = cur.execute(f"SELECT COUNT(*) FROM {ft} WHERE {fk} IS NULL;").fetchone()[0]
            status = "PASS" if orphan_count == 0 else "FAIL"
            print(f"  {ft}.{fk} -> {dt}.{dpk}: Orphans={orphan_count:>5,} Nulls={null_count:>6,} [{status}]", flush=True)

    print("\n=== 5. FACT TABLE METRIC INTEGRITY & DATA ANOMALIES ===", flush=True)
    # Check Units Affected in Recalls
    rec_units_sum = cur.execute("SELECT SUM(potentially_affected) FROM Fact_Recalls;").fetchone()[0]
    rec_camp_count = cur.execute("SELECT COUNT(DISTINCT campno) FROM Fact_Recalls;").fetchone()[0]
    rec_camp_units_sum = cur.execute("""
        SELECT SUM(sub.max_aff) FROM (
            SELECT campno, MAX(potentially_affected) as max_aff FROM Fact_Recalls GROUP BY campno
        ) sub;
    """).fetchone()[0]
    print(f"  Fact_Recalls SUM(potentially_affected) (raw sum across rows): {rec_units_sum:,}", flush=True)
    print(f"  Fact_Recalls Distinct Campaigns (campno): {rec_camp_count:,}", flush=True)
    print(f"  Fact_Recalls Deduped Campaign Units (SUM MAX per campno): {rec_camp_units_sum:,}", flush=True)

    # Check Investigations Recall Links
    inv_campno_nonnull = cur.execute("SELECT COUNT(*) FROM Fact_Investigations WHERE campno IS NOT NULL AND campno != '' AND campno != 'None';").fetchone()[0]
    inv_matched_to_recalls = cur.execute("""
        SELECT COUNT(DISTINCT i.investigation_key) 
        FROM Fact_Investigations i 
        JOIN Fact_Recalls r ON i.campno = r.campno
        WHERE i.campno IS NOT NULL AND i.campno != '';
    """).fetchone()[0]
    distinct_inv_campno = cur.execute("SELECT COUNT(DISTINCT campno) FROM Fact_Investigations WHERE campno IS NOT NULL AND campno != '';").fetchone()[0]
    print(f"  Fact_Investigations with non-empty campno: {inv_campno_nonnull:,}", flush=True)
    print(f"  Fact_Investigations distinct campno values: {distinct_inv_campno:,}", flush=True)
    print(f"  Fact_Investigations joining to Fact_Recalls on indexed campno: {inv_matched_to_recalls:,}", flush=True)

    # Check Complaints Air Bag Statistics
    airbag_cmpl = cur.execute("""
        SELECT 
            COUNT(*) as total_cmpl,
            SUM(crash_flag) as crashes,
            SUM(fire_flag) as fires,
            SUM(injured_count) as injuries,
            SUM(death_count) as deaths
        FROM Fact_Complaints f
        JOIN Dim_Component c ON f.component_key = c.component_key
        WHERE c.system_category = 'AIR BAGS';
    """).fetchone()
    print(f"  Air Bag Complaints: Total={airbag_cmpl[0]:,}, Crashes={airbag_cmpl[1]:,} ({airbag_cmpl[1]/airbag_cmpl[0]*100:.2f}%), Fires={airbag_cmpl[2]:,}, Injuries={airbag_cmpl[3]:,}, Deaths={airbag_cmpl[4]:,}", flush=True)

    # Check Total Complaints metrics
    total_cmpl_metrics = cur.execute("""
        SELECT 
            COUNT(*) as total_cmpl,
            SUM(crash_flag) as crashes,
            SUM(fire_flag) as fires,
            SUM(injured_count) as injuries,
            SUM(death_count) as deaths
        FROM Fact_Complaints;
    """).fetchone()
    print(f"  All Complaints: Total={total_cmpl_metrics[0]:,}, Crashes={total_cmpl_metrics[1]:,} ({total_cmpl_metrics[1]/total_cmpl_metrics[0]*100:.2f}%), Fires={total_cmpl_metrics[2]:,}, Injuries={total_cmpl_metrics[3]:,}, Deaths={total_cmpl_metrics[4]:,}", flush=True)

    # Check Recalls Do-Not-Drive & Park-Outside
    rec_dnd = cur.execute("SELECT COUNT(*), COUNT(DISTINCT campno) FROM Fact_Recalls WHERE do_not_drive_flag = 1;").fetchone()
    rec_po = cur.execute("SELECT COUNT(*), COUNT(DISTINCT campno) FROM Fact_Recalls WHERE park_outside_flag = 1;").fetchone()
    print(f"  Recalls Do-Not-Drive: Rows={rec_dnd[0]:,}, Distinct Campaigns={rec_dnd[1]:,}", flush=True)
    print(f"  Recalls Park-Outside: Rows={rec_po[0]:,}, Distinct Campaigns={rec_po[1]:,}", flush=True)

    conn.close()

if __name__ == '__main__':
    audit_database()
