"""
ETL Transformation and Ingestion Pipeline for Defect Investigations (FLAT_INV)
"""

import time
import datetime
import pandas as pd
from typing import Dict, Any, Optional
import config
from etl.extract import NHTSAExtractor
from etl.load_dimensions import DimensionManager

INV_COLUMNS = [
    "NVS_ID", "MAKETXT", "MODELTXT", "YEARTXT", "COMPNAME",
    "MFR_NAME", "OPENDATE", "CLOSEDATE", "CAMPNO", "SUBJECT", "SUMMARY"
]


def _calc_duration_days(open_key: int, close_key: int) -> Optional[int]:
    if open_key <= 0 or close_key <= 0:
        return None
    try:
        d1 = datetime.datetime.strptime(str(open_key), "%Y%m%d").date()
        d2 = datetime.datetime.strptime(str(close_key), "%Y%m%d").date()
        diff = (d2 - d1).days
        return diff if diff >= 0 else None
    except ValueError:
        return None


def run_investigations_etl(dim_mgr: DimensionManager) -> Dict[str, Any]:
    """Extracts, cleans, maps CAMPNO links, and loads into Fact_Investigations."""
    print("=" * 70)
    print("STARTING ETL: FACT_INVESTIGATIONS")
    print("=" * 70)

    t0 = time.time()
    zip_path = config.BASE_DIR / "FLAT_INV.zip"
    internal_name = "FLAT_INV.txt"

    metrics = {
        "raw_investigations_extracted": 0,
        "clean_investigations_loaded": 0,
        "investigations_with_campno_ref": 0,
        "open_investigations": 0,
        "closed_investigations": 0,
        "elapsed_seconds": 0.0,
    }

    cursor = dim_mgr.conn.cursor()
    batch_to_insert = []

    inv_type_map = {
        "PE": "Preliminary Evaluation",
        "EA": "Engineering Analysis",
        "RQ": "Recall Query",
        "DP": "Defect Petition",
        "AQ": "Audit Query",
        "IN": "Investigation",
        "EQ": "Equipment Query",
    }

    chunk_gen = NHTSAExtractor.stream_tsv_chunks(
        zip_path=zip_path,
        internal_filename=internal_name,
        column_names=INV_COLUMNS,
        chunksize=config.CHUNK_SIZE,
        usecols=list(range(len(INV_COLUMNS))),
    )

    for chunk in chunk_gen:
        metrics["raw_investigations_extracted"] += len(chunk)

        for row in chunk.itertuples(index=False, name=None):
            nvs_id = str(row[0]).strip().upper() if pd.notna(row[0]) else ""
            if not nvs_id:
                continue

            make = row[1] if pd.notna(row[1]) else None
            model = row[2] if pd.notna(row[2]) else None
            year = row[3] if pd.notna(row[3]) else None
            comp_desc = row[4] if pd.notna(row[4]) else None
            mfr_raw = row[5] if pd.notna(row[5]) else None

            vehicle_key = dim_mgr.get_or_create_vehicle(make, model, year)
            mfr_key = dim_mgr.get_or_create_manufacturer(mfr_raw)
            comp_key = dim_mgr.get_or_create_component(comp_desc)

            open_date_key = dim_mgr.resolve_date_key(str(row[6]) if pd.notna(row[6]) else None)
            close_date_key = dim_mgr.resolve_date_key(str(row[7]) if pd.notna(row[7]) else None)
            duration_days = _calc_duration_days(open_date_key, close_date_key)

            campno = str(row[8]).strip().upper() if pd.notna(row[8]) else ""
            if campno and campno != "NONE":
                metrics["investigations_with_campno_ref"] += 1
            else:
                campno = None

            inv_prefix = nvs_id[:2]
            inv_type = inv_type_map.get(inv_prefix, f"Inquiry ({inv_prefix})")
            status = "CLOSED" if close_date_key > 0 else "OPEN"
            if status == "OPEN":
                metrics["open_investigations"] += 1
            else:
                metrics["closed_investigations"] += 1

            inv_status_key = dim_mgr.get_or_create_investigation_status(inv_prefix, inv_type, status)
            subj = str(row[9]).strip()[:500] if pd.notna(row[9]) else ""
            summary = str(row[10]).strip()[:1000] if pd.notna(row[10]) else ""

            batch_to_insert.append((
                nvs_id, campno, open_date_key, close_date_key,
                vehicle_key, mfr_key, comp_key,
                inv_type, status, inv_status_key, duration_days, subj, summary
            ))

        if len(batch_to_insert) >= config.CHUNK_SIZE:
            cursor.executemany("""
                INSERT INTO Fact_Investigations (
                    nvs_id, campno, open_date_key, close_date_key,
                    vehicle_key, manufacturer_key, component_key,
                    investigation_type, status, investigation_status_key, duration_days, subject, summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch_to_insert)
            dim_mgr.conn.commit()
            metrics["clean_investigations_loaded"] += len(batch_to_insert)
            batch_to_insert.clear()

    if batch_to_insert:
        cursor.executemany("""
            INSERT INTO Fact_Investigations (
                nvs_id, campno, open_date_key, close_date_key,
                vehicle_key, manufacturer_key, component_key,
                investigation_type, status, investigation_status_key, duration_days, subject, summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch_to_insert)
        dim_mgr.conn.commit()
        metrics["clean_investigations_loaded"] += len(batch_to_insert)
        batch_to_insert.clear()

    metrics["elapsed_seconds"] = round(time.time() - t0, 2)
    print("=" * 70)
    print(f"INVESTIGATIONS ETL COMPLETE in {metrics['elapsed_seconds']}s")
    print(f"Loaded: {metrics['clean_investigations_loaded']:,} | With CAMPNO Ref: {metrics['investigations_with_campno_ref']:,}")
    print(f"Open: {metrics['open_investigations']:,} | Closed: {metrics['closed_investigations']:,}")
    print("=" * 70)
    return metrics
