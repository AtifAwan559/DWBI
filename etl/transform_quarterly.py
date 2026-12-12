"""
ETL Transformation for Quarterly Recall Completion Reports (FLAT_RCL_Qrtly_Rpts)
"""

import time
import pandas as pd
from typing import Dict, Any
import config
from etl.extract import NHTSAExtractor
from etl.load_dimensions import DimensionManager

QTR_COLUMNS = [
    "MFR_NAME", "CAMPNO", "BLANK1", "DEFECT_SUMMARY", "RC_DATE", "BLANK2",
    "REPORT_SEQ", "QUARTER_STR", "UNITS_AFFECTED", "UNITS_REMEDIED",
    "UNREACHABLE", "REMOVED", "REPORT_DATE"
]

def run_quarterly_etl(dim_mgr: DimensionManager) -> Dict[str, Any]:
    """Extracts and loads recall completion metrics into Fact_Recall_Quarterly."""
    print("=" * 70)
    print("STARTING ETL: FACT_RECALL_QUARTERLY")
    print("=" * 70)

    t0 = time.time()
    zip_path = config.BASE_DIR / "FLAT_RCL_Qrtly_Rpts.zip"
    internal_name = "FLAT_RCL_Qrtly_Rpts.txt"

    metrics = {
        "raw_reports_extracted": 0,
        "clean_reports_loaded": 0,
        "elapsed_seconds": 0.0
    }

    cursor = dim_mgr.conn.cursor()
    batch_to_insert = []

    chunk_gen = NHTSAExtractor.stream_tsv_chunks(
        zip_path=zip_path,
        internal_filename=internal_name,
        column_names=QTR_COLUMNS,
        chunksize=config.CHUNK_SIZE,
        usecols=list(range(len(QTR_COLUMNS)))
    )

    for chunk in chunk_gen:
        metrics["raw_reports_extracted"] += len(chunk)

        for _, row in chunk.iterrows():
            campno = str(row.get("CAMPNO", "")).strip().upper()
            qtr = str(row.get("QUARTER_STR", "")).strip()
            if not campno or not qtr:
                continue

            try:
                aff = int(float(row.get("UNITS_AFFECTED", 0))) if pd.notna(row.get("UNITS_AFFECTED")) and str(row.get("UNITS_AFFECTED")).strip().isdigit() else 0
            except (ValueError, TypeError):
                aff = 0

            try:
                rem = int(float(row.get("UNITS_REMEDIED", 0))) if pd.notna(row.get("UNITS_REMEDIED")) and str(row.get("UNITS_REMEDIED")).strip().isdigit() else 0
            except (ValueError, TypeError):
                rem = 0

            try:
                unreach = int(float(row.get("UNREACHABLE", 0))) if pd.notna(row.get("UNREACHABLE")) and str(row.get("UNREACHABLE")).strip().isdigit() else 0
            except (ValueError, TypeError):
                unreach = 0

            rate = round((rem / aff * 100.0), 2) if aff > 0 and rem <= aff else (100.0 if aff > 0 and rem > aff else 0.0)

            batch_to_insert.append((
                campno, qtr, aff, rem, unreach, rate
            ))

        if len(batch_to_insert) >= config.CHUNK_SIZE:
            cursor.executemany("""
                INSERT INTO Fact_Recall_Quarterly (
                    campno, quarter_str, units_affected, units_remedied, unreachable_count, completion_rate_pct
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, batch_to_insert)
            dim_mgr.conn.commit()
            metrics["clean_reports_loaded"] += len(batch_to_insert)
            batch_to_insert.clear()

    if batch_to_insert:
        cursor.executemany("""
            INSERT INTO Fact_Recall_Quarterly (
                campno, quarter_str, units_affected, units_remedied, unreachable_count, completion_rate_pct
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, batch_to_insert)
        dim_mgr.conn.commit()
        metrics["clean_reports_loaded"] += len(batch_to_insert)
        batch_to_insert.clear()

    metrics["elapsed_seconds"] = round(time.time() - t0, 2)
    print("=" * 70)
    print(f"QUARTERLY ETL COMPLETE in {metrics['elapsed_seconds']}s")
    print(f"Loaded: {metrics['clean_reports_loaded']:,} records")
    print("=" * 70)
    return metrics
