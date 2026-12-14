"""
Master ETL Orchestrator for Automotive Safety Intelligence Data Warehouse
Supports CORE_2015_2024, FULL, and reproducible SAMPLE modes with full Source_Registry,
ETL_Execution_Log, Bridge tables, and Analytical Views.
"""

import sys
import time
import uuid
import shutil
import hashlib
import datetime
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from etl.load_dimensions import DimensionManager
from etl.transform_complaints import run_complaints_etl
from etl.transform_recalls import run_recalls_etl
from etl.transform_investigations import run_investigations_etl
from etl.transform_communications import run_communications_etl
from etl.transform_quarterly import run_quarterly_etl
from etl.reconciliation import ReconciliationAuditor


SOURCE_METADATA = [
    ("FLAT_CMPL", "FLAT_CMPL.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "1995-2026 (Core: 2015-2024)", "NHTSA FLAT_CMPL Data Dictionary (51 tab-delimited fields)"),
    ("FLAT_RCL_POST_2010", "FLAT_RCL_POST_2010.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "2010-2026 (Core: 2015-2024)", "NHTSA FLAT_RCL Data Dictionary (29 tab-delimited fields)"),
    ("FLAT_RCL_PRE_2010", "FLAT_RCL_PRE_2010.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "1966-2009 (Historical Extension)", "NHTSA FLAT_RCL Data Dictionary (29 tab-delimited fields)"),
    ("FLAT_INV", "FLAT_INV.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "1972-2026 (Core: 2015-2024)", "NHTSA FLAT_INV Data Dictionary (11 tab-delimited fields)"),
    ("FLAT_RCL_QRTLY", "FLAT_RCL_Qrtly_Rpts.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "2015-2026 (Extension)", "NHTSA Part 573 Quarterly Recall Reports (13 fields)"),
    ("MFR_COMMS_2015_2019", "MFR_COMMS_RECEIVED_2015-2019.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "2015-2019 (Core)", "NHTSA MFR_COMMS CSV Schema (5 columns)"),
    ("MFR_COMMS_2020_2024", "MFR_COMMS_RECEIVED_2020-2024.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "2020-2024 (Core)", "NHTSA MFR_COMMS CSV Schema (5 columns)"),
    ("MFR_COMMS_2025_2025", "MFR_COMMS_RECEIVED_2025-2025.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "2025 (Extended)", "NHTSA MFR_COMMS CSV Schema (5 columns)"),
    ("MFR_COMMS_2025_2026", "MFR_COMMS_RECEIVED_2025-2026.zip", "https://www.nhtsa.gov/nhtsa-datasets-and-apis", "2025-2026 (Extended)", "NHTSA MFR_COMMS CSV Schema (5 columns)"),
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def populate_source_registry(conn: sqlite3.Connection):
    cur = conn.cursor()
    now_iso = datetime.datetime.now().strftime("%Y-%m-%d")
    for name, fname, url, period, ref in SOURCE_METADATA:
        fpath = config.BASE_DIR / fname
        if fpath.exists():
            sz = fpath.stat().st_size
            chk = _sha256_file(fpath)
            status = "ACTIVE" if ("Core" in period or "Extension" in period or config.ETL_MODE != "CORE_2015_2024") else "STANDBY_EXTENDED"
        else:
            sz, chk, status = 0, "MISSING", "MISSING"
        cur.execute("""
            INSERT OR REPLACE INTO Source_Registry (
                dataset_name, original_filename, source_url, retrieval_date,
                file_size_bytes, sha256_checksum, source_period, data_dictionary_ref, processing_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (name, fname, url, now_iso, sz, chk, period, ref, status))
    conn.commit()


def log_execution(conn: sqlite3.Connection, run_id: str, dataset: str, fname: str, start_dt: str, end_dt: str, extracted: int, accepted: int, rejected: int, dupes: int, loaded: int, dur: float, status: str = "SUCCESS", err: str = None):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO ETL_Execution_Log (
            run_id, dataset_name, source_filename, start_time, end_time,
            rows_extracted, rows_accepted, rows_rejected, duplicate_rows,
            rows_loaded, duration_seconds, status, error_details
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (run_id, dataset, fname, start_dt, end_dt, extracted, accepted, rejected, dupes, loaded, dur, status, err))
    conn.commit()


def main():
    total_start = time.time()
    run_id = f"RUN-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    staging_db = config.DATA_DIR / "automotive_safety_dw_staging.db"
    if staging_db.exists():
        staging_db.unlink()

    print("=" * 80)
    print("AUTOMOTIVE SAFETY INTELLIGENCE DATA WAREHOUSE - MASTER ETL PIPELINE")
    print(f"Run ID: {run_id} | ETL Mode: {config.ETL_MODE}")
    print(f"Staging Target: {staging_db}")
    print("=" * 80)

    conn = sqlite3.connect(staging_db)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA cache_size = 40000;")

    dim_mgr = DimensionManager(conn)
    dim_mgr.init_schema()
    dim_mgr.populate_dim_date(start_year=1980, end_year=2030)
    dim_mgr.populate_dim_geography()
    dim_mgr.load_existing_caches()
    populate_source_registry(conn)

    etl_metrics = {}

    # 1. Complaints
    s_dt = datetime.datetime.now().isoformat(timespec="seconds")
    cmpl_m = run_complaints_etl(dim_mgr, max_rows=config.MAX_COMPLAINTS_TO_LOAD, etl_mode=config.ETL_MODE)
    e_dt = datetime.datetime.now().isoformat(timespec="seconds")
    etl_metrics["complaints"] = cmpl_m
    log_execution(conn, run_id, "Fact_Complaints", "FLAT_CMPL.zip", s_dt, e_dt,
                  cmpl_m["raw_rows_extracted"], cmpl_m["rows_accepted"], cmpl_m["rows_rejected_out_of_scope"],
                  cmpl_m["duplicate_records_skipped"], cmpl_m["clean_rows_loaded"], cmpl_m["elapsed_seconds"])

    # 2. Recalls
    s_dt = datetime.datetime.now().isoformat(timespec="seconds")
    rcl_m = run_recalls_etl(dim_mgr)
    e_dt = datetime.datetime.now().isoformat(timespec="seconds")
    etl_metrics["recalls"] = rcl_m
    log_execution(conn, run_id, "Fact_Recalls", "FLAT_RCL_POST_2010.zip + FLAT_RCL_PRE_2010.zip", s_dt, e_dt,
                  rcl_m["raw_recalls_extracted"], rcl_m["clean_recalls_loaded"], rcl_m["rows_rejected"],
                  0, rcl_m["clean_recalls_loaded"], rcl_m["elapsed_seconds"])

    # 3. Investigations
    s_dt = datetime.datetime.now().isoformat(timespec="seconds")
    inv_m = run_investigations_etl(dim_mgr)
    e_dt = datetime.datetime.now().isoformat(timespec="seconds")
    etl_metrics["investigations"] = inv_m
    log_execution(conn, run_id, "Fact_Investigations", "FLAT_INV.zip", s_dt, e_dt,
                  inv_m["raw_investigations_extracted"], inv_m["clean_investigations_loaded"], 0,
                  0, inv_m["clean_investigations_loaded"], inv_m["elapsed_seconds"])

    # 4. Populate Bridge_InvestigationRecall
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Bridge_InvestigationRecall (investigation_key, nvs_id, campno)
        SELECT DISTINCT i.investigation_key, i.nvs_id, i.campno
        FROM Fact_Investigations i
        WHERE i.campno IS NOT NULL AND i.campno != ''
          AND EXISTS (SELECT 1 FROM Fact_Recalls r WHERE r.campno = i.campno)
    """)
    conn.commit()
    bridge_ir_cnt = cur.execute("SELECT COUNT(*) FROM Bridge_InvestigationRecall").fetchone()[0]
    print(f"Populated Bridge_InvestigationRecall with {bridge_ir_cnt:,} verified links.")

    # 5. Communications
    s_dt = datetime.datetime.now().isoformat(timespec="seconds")
    comm_m = run_communications_etl(dim_mgr, max_rows=config.MAX_COMMS_TO_LOAD, etl_mode=config.ETL_MODE)
    e_dt = datetime.datetime.now().isoformat(timespec="seconds")
    etl_metrics["communications"] = comm_m
    log_execution(conn, run_id, "Fact_Communications", "MFR_COMMS_RECEIVED_*.zip", s_dt, e_dt,
                  comm_m["raw_comms_extracted"], comm_m["clean_comms_loaded"], comm_m["rows_rejected"],
                  comm_m["duplicate_comms_skipped"], comm_m["clean_comms_loaded"], comm_m["elapsed_seconds"])

    # 6. Quarterly Reports
    s_dt = datetime.datetime.now().isoformat(timespec="seconds")
    qtr_m = run_quarterly_etl(dim_mgr)
    e_dt = datetime.datetime.now().isoformat(timespec="seconds")
    etl_metrics["quarterly"] = qtr_m
    log_execution(conn, run_id, "Fact_Recall_Quarterly", "FLAT_RCL_Qrtly_Rpts.zip", s_dt, e_dt,
                  qtr_m["raw_reports_extracted"], qtr_m["clean_reports_loaded"], 0,
                  0, qtr_m["clean_reports_loaded"], qtr_m["elapsed_seconds"])

    # 7. Apply Analytical Views
    with open(config.SQL_DIR / "03_views_analytics.sql", "r", encoding="utf-8") as vf:
        conn.executescript(vf.read())
    conn.commit()
    print("Applied analytical SQL views to staging database.")

    # 8. Reconciliation
    auditor = ReconciliationAuditor(conn)
    audit_results = auditor.run_reconciliation(etl_metrics)

    conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    conn.close()

    # Atomic swap with backup preservation
    if config.SQLITE_DB_PATH.exists():
        backup_path = config.DATA_DIR / "automotive_safety_dw.pre_upgrade.bak"
        if not backup_path.exists():
            shutil.copy2(config.SQLITE_DB_PATH, backup_path)
            print(f"Backed up previous baseline DB to {backup_path}")
        config.SQLITE_DB_PATH.unlink()
    shutil.move(str(staging_db), str(config.SQLITE_DB_PATH))
    for ext in ("-wal", "-shm"):
        p = Path(str(staging_db) + ext)
        if p.exists():
            p.unlink()

    total_time = round(time.time() - total_start, 2)
    print("\n" + "=" * 80)
    print(f"MASTER ETL PIPELINE COMPLETED IN {total_time}s -> {config.SQLITE_DB_PATH}")
    print("=" * 80)
    for tbl, cnt in audit_results["counts"].items():
        print(f"  * {tbl:25s}: {cnt:>10,}")
    print("=" * 80)


if __name__ == "__main__":
    import os
    if os.getenv('WAREHOUSE_PROFILE', 'pakistan').lower() == 'us':
        main()
    else:
        from pakistan.run import main as pakistan_main
        pakistan_main()
