"""
ETL Transformation and Ingestion Pipeline for Vehicle Complaints (FLAT_CMPL)
Supports FULL, CORE_2015_2024 (100% of 2015-2024), and reproducible seeded SAMPLE modes.
"""

import time
import pandas as pd
from typing import Dict, Any, Optional
import config
from etl.extract import NHTSAExtractor
from etl.load_dimensions import DimensionManager

# Official 49 NHTSA Complaints column layout
CMPL_COLUMNS = [
    "CMPLID", "ODINO", "MFR_NAME", "MAKETXT", "MODELTXT", "YEARTXT",
    "CRASH", "FAILDATE", "FIRE", "INJURED", "DEATHS", "COMPDESC",
    "CITY", "STATE", "VIN", "DATEA", "LDATE", "MILES", "OCCURENCES",
    "CDESCR", "CMPL_TYPE", "POLICE_RPT_YN", "PURCH_DT", "ORIG_OWNER_YN",
    "ANTI_BRAKES_YN", "CRUISE_CONT_YN", "NUM_CYLS", "DRIVE_TRAIN",
    "FUEL_SYS", "FUEL_TYPE", "TRANS_TYPE", "VEH_SPEED", "DOT",
    "TIRE_SIZE", "LOC_OF_TIRE", "TIRE_FAIL_TYPE", "ORIG_EQUIP_YN",
    "MANUF_DT", "SEAT_TYPE", "RESTRAINT_TYPE", "DEALER_NAME", "DEALER_TEL",
    "DEALER_CITY", "DEALER_STATE", "DEALER_ZIP", "PROD_TYPE",
    "REPAIRED_YN", "MEDICAL_ATTN", "VEHICLES_TOWED_YN"
]

# Precomputed column indices for fast tuple unpacking
_IDX = {name: i for i, name in enumerate(CMPL_COLUMNS)}


def _safe_int(val, default=None):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return default
    s = str(val).strip()
    if s.isdigit():
        return int(s)
    return default


def run_complaints_etl(
    dim_mgr: DimensionManager,
    max_rows: Optional[int] = config.MAX_COMPLAINTS_TO_LOAD,
    etl_mode: str = config.ETL_MODE,
) -> Dict[str, Any]:
    """Extracts, profiles, cleans, and loads complaints into Fact_Complaints."""
    print("=" * 70)
    print("STARTING ETL: FACT_COMPLAINTS")
    print(f"Mode: {etl_mode} | Max Rows: {f'{max_rows:,}' if max_rows else 'UNLIMITED'} | Chunk: {config.CHUNK_SIZE:,}")
    print("=" * 70)

    t0 = time.time()
    zip_path = config.BASE_DIR / "FLAT_CMPL.zip"
    internal_name = "FLAT_CMPL.txt"

    metrics = {
        "raw_rows_extracted": 0,
        "rows_accepted": 0,
        "rows_rejected_out_of_scope": 0,
        "clean_rows_loaded": 0,
        "crashes_detected": 0,
        "fires_detected": 0,
        "total_injuries": 0,
        "total_deaths": 0,
        "null_vehicle_years": 0,
        "missing_state_codes": 0,
        "duplicate_records_skipped": 0,
        "elapsed_seconds": 0.0,
    }

    seen_cmplids = set()
    cursor = dim_mgr.conn.cursor()

    chunk_gen = NHTSAExtractor.stream_tsv_chunks(
        zip_path=zip_path,
        internal_filename=internal_name,
        column_names=CMPL_COLUMNS,
        chunksize=config.CHUNK_SIZE,
        max_rows=None,  # Stream all to allow core-period filtering or seeded sampling
        usecols=list(range(len(CMPL_COLUMNS))),
    )

    batch_to_insert = []
    chunk_num = 0
    core_start = config.CORE_START_YEAR
    core_end = config.CORE_END_YEAR

    i_cmplid = _IDX["CMPLID"]
    i_odino = _IDX["ODINO"]
    i_mfr = _IDX["MFR_NAME"]
    i_make = _IDX["MAKETXT"]
    i_model = _IDX["MODELTXT"]
    i_year = _IDX["YEARTXT"]
    i_crash = _IDX["CRASH"]
    i_fail = _IDX["FAILDATE"]
    i_fire = _IDX["FIRE"]
    i_inj = _IDX["INJURED"]
    i_death = _IDX["DEATHS"]
    i_comp = _IDX["COMPDESC"]
    i_state = _IDX["STATE"]
    i_datea = _IDX["DATEA"]
    i_ldate = _IDX["LDATE"]
    i_miles = _IDX["MILES"]
    i_cdescr = _IDX["CDESCR"]
    i_ctype = _IDX["CMPL_TYPE"]
    i_police = _IDX["POLICE_RPT_YN"]
    i_speed = _IDX["VEH_SPEED"]
    i_med = _IDX["MEDICAL_ATTN"]
    i_towed = _IDX["VEHICLES_TOWED_YN"]

    for chunk in chunk_gen:
        chunk_num += 1
        metrics["raw_rows_extracted"] += len(chunk)

        if etl_mode == "SAMPLE" and max_rows:
            # Deterministic reproducible fraction (~20% of chunk to span all years)
            chunk = chunk.sample(frac=0.20, random_state=config.SAMPLING_SEED + chunk_num)

        for row in chunk.itertuples(index=False, name=None):
            cmplid = str(row[i_cmplid]).strip() if pd.notna(row[i_cmplid]) else ""
            if not cmplid or cmplid in seen_cmplids:
                metrics["duplicate_records_skipped"] += 1
                continue

            date_logged = row[i_ldate] if pd.notna(row[i_ldate]) and str(row[i_ldate]).strip() else row[i_datea]
            date_key = dim_mgr.resolve_date_key(str(date_logged) if pd.notna(date_logged) else None)

            if etl_mode == "CORE_2015_2024":
                yr_val = date_key // 10000 if date_key > 0 else -1
                if not (core_start <= yr_val <= core_end):
                    metrics["rows_rejected_out_of_scope"] += 1
                    continue

            seen_cmplids.add(cmplid)
            metrics["rows_accepted"] += 1

            odino = (str(row[i_odino]).strip() if pd.notna(row[i_odino]) else "") or "UNKNOWN"
            mfr_raw = row[i_mfr] if pd.notna(row[i_mfr]) else None
            make = row[i_make] if pd.notna(row[i_make]) else None
            model = row[i_model] if pd.notna(row[i_model]) else None
            year = row[i_year] if pd.notna(row[i_year]) else None
            comp_desc = row[i_comp] if pd.notna(row[i_comp]) else None
            state = row[i_state] if pd.notna(row[i_state]) else None

            if not year or str(year).strip() in ("", "9999", "0"):
                metrics["null_vehicle_years"] += 1
            if not state or str(state).strip() == "":
                metrics["missing_state_codes"] += 1

            mfr_key = dim_mgr.get_or_create_manufacturer(mfr_raw)
            vehicle_key = dim_mgr.get_or_create_vehicle(make, model, year)
            comp_key = dim_mgr.get_or_create_component(comp_desc)
            geo_key = dim_mgr.resolve_geography_key(state)

            fail_date = str(row[i_fail]) if pd.notna(row[i_fail]) else None
            incident_date_key = dim_mgr.resolve_date_key(fail_date)

            crash_flag = 1 if pd.notna(row[i_crash]) and str(row[i_crash]).strip().upper() == "Y" else 0
            fire_flag = 1 if pd.notna(row[i_fire]) and str(row[i_fire]).strip().upper() == "Y" else 0

            injuries = _safe_int(row[i_inj], 0)
            deaths = _safe_int(row[i_death], 0)
            speed = _safe_int(row[i_speed], None)
            miles = _safe_int(row[i_miles], None)

            police_rpt = 1 if pd.notna(row[i_police]) and str(row[i_police]).strip().upper() == "Y" else 0
            med_attn = 1 if pd.notna(row[i_med]) and str(row[i_med]).strip().upper() == "Y" else 0
            towed = 1 if pd.notna(row[i_towed]) and str(row[i_towed]).strip().upper() == "Y" else 0

            cmpl_type = (str(row[i_ctype]).strip().upper()[:50] if pd.notna(row[i_ctype]) else "") or "UNKNOWN"
            cmpl_type_key = dim_mgr.get_or_create_complaint_type(cmpl_type)
            narrative = str(row[i_cdescr]).strip()[:400] if pd.notna(row[i_cdescr]) else ""

            if crash_flag:
                metrics["crashes_detected"] += 1
            if fire_flag:
                metrics["fires_detected"] += 1
            metrics["total_injuries"] += injuries
            metrics["total_deaths"] += deaths

            batch_to_insert.append((
                cmplid, odino, date_key, incident_date_key,
                vehicle_key, mfr_key, comp_key, geo_key,
                crash_flag, fire_flag, injuries, deaths,
                speed, miles, police_rpt, med_attn, towed,
                cmpl_type, cmpl_type_key, narrative
            ))

            if max_rows and (metrics["clean_rows_loaded"] + len(batch_to_insert)) >= max_rows:
                break

        if batch_to_insert:
            cursor.executemany("""
                INSERT INTO Fact_Complaints (
                    cmplid, odino, date_key, incident_date_key,
                    vehicle_key, manufacturer_key, component_key, geography_key,
                    crash_flag, fire_flag, injured_count, death_count,
                    speed_mph, mileage, police_reported, medical_attn, towed_flag,
                    complaint_type, complaint_type_key, summary_narrative
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch_to_insert)
            dim_mgr.conn.commit()
            metrics["clean_rows_loaded"] += len(batch_to_insert)
            batch_to_insert.clear()

        if chunk_num % 10 == 0:
            print(f"Chunk {chunk_num:02d} scanned ({metrics['raw_rows_extracted']:,} raw): Loaded {metrics['clean_rows_loaded']:,} complaints...")

        if max_rows and metrics["clean_rows_loaded"] >= max_rows:
            break

    metrics["elapsed_seconds"] = round(time.time() - t0, 2)
    print("=" * 70)
    print(f"COMPLAINTS ETL COMPLETE in {metrics['elapsed_seconds']}s")
    print(f"Extracted: {metrics['raw_rows_extracted']:,} | Loaded: {metrics['clean_rows_loaded']:,} | Out-of-Scope Skipped: {metrics['rows_rejected_out_of_scope']:,}")
    print("=" * 70)
    return metrics
