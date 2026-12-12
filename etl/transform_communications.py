"""
ETL Transformation and Ingestion Pipeline for Manufacturer Communications (TSBs)
Supports CORE_2015_2024, FULL, and SAMPLE modes with deduplication and source_period tracking.
"""

import time
import pandas as pd
from typing import Dict, Any, Set, Tuple, Optional
import config
from etl.extract import NHTSAExtractor
from etl.load_dimensions import DimensionManager


def run_communications_etl(
    dim_mgr: DimensionManager,
    max_rows: Optional[int] = config.MAX_COMMS_TO_LOAD,
    etl_mode: str = config.ETL_MODE,
) -> Dict[str, Any]:
    """Extracts, deduplicates, and loads manufacturer communications/TSBs into Fact_Communications."""
    print("=" * 70)
    print("STARTING ETL: FACT_COMMUNICATIONS (TSBs)")
    print(f"Mode: {etl_mode} | Max Rows: {f'{max_rows:,}' if max_rows else 'UNLIMITED'}")
    print("=" * 70)

    t0 = time.time()
    # Core 2015-2024 archives first; extended 2025-2026 archives only in FULL/SAMPLE
    targets = [
        (config.BASE_DIR / "MFR_COMMS_RECEIVED_2015-2019.zip", "MFR_COMMS_RECEIVED_2015-2019.csv", "2015-2019"),
        (config.BASE_DIR / "MFR_COMMS_RECEIVED_2020-2024.zip", "MFR_COMMS_RECEIVED_2020-2024.csv", "2020-2024"),
    ]
    if etl_mode != "CORE_2015_2024":
        targets.extend([
            (config.BASE_DIR / "MFR_COMMS_RECEIVED_2025-2025.zip", "MFR_COMMS_RECEIVED_2025-2025.csv", "2025-2025"),
            (config.BASE_DIR / "MFR_COMMS_RECEIVED_2025-2026.zip", "MFR_COMMS_RECEIVED_2025-2026.csv", "2025-2026"),
        ])

    metrics = {
        "raw_comms_extracted": 0,
        "clean_comms_loaded": 0,
        "duplicate_comms_skipped": 0,
        "rows_rejected": 0,
        "unique_tsb_count": 0,
        "elapsed_seconds": 0.0,
    }

    seen_pairs: Set[Tuple[str, str, str, str]] = set()
    cursor = dim_mgr.conn.cursor()
    batch_to_insert = []
    total_loaded = 0

    for zip_path, internal_name, source_period in targets:
        if not zip_path.exists():
            continue
        print(f"Streaming communications ({source_period}) from {zip_path.name}...")
        comm_type_key = dim_mgr.get_or_create_communication_type(source_period)

        chunk_gen = NHTSAExtractor.stream_csv_chunks(
            zip_path=zip_path,
            internal_filename=internal_name,
            chunksize=config.CHUNK_SIZE,
        )

        for chunk in chunk_gen:
            metrics["raw_comms_extracted"] += len(chunk)

            for row in chunk.itertuples(index=False, name=None):
                tsb_id = str(row[0]).strip() if pd.notna(row[0]) else ""
                if not tsb_id:
                    metrics["rows_rejected"] += 1
                    continue

                make = str(row[1]).strip().upper() if pd.notna(row[1]) else "UNKNOWN"
                model = str(row[2]).strip().upper() if pd.notna(row[2]) else "UNKNOWN"
                year_field = str(row[3]).strip() if pd.notna(row[3]) else ""
                summary = str(row[4]).strip()[:1000] if len(row) > 4 and pd.notna(row[4]) else ""

                years = [y.strip() for y in year_field.split(",") if y.strip().isdigit()]
                if not years:
                    years = ["9999"]

                for yr in years[:3]:
                    dedup_key = (tsb_id, make, model, yr)
                    if dedup_key in seen_pairs:
                        metrics["duplicate_comms_skipped"] += 1
                        continue
                    seen_pairs.add(dedup_key)

                    vehicle_key = dim_mgr.get_or_create_vehicle(make, model, yr)
                    mfr_key = dim_mgr.get_or_create_manufacturer(make)

                    batch_to_insert.append((
                        tsb_id, vehicle_key, mfr_key, comm_type_key, source_period, summary
                    ))
                    total_loaded += 1

                    if max_rows and total_loaded >= max_rows:
                        break
                if max_rows and total_loaded >= max_rows:
                    break

            if len(batch_to_insert) >= config.CHUNK_SIZE:
                cursor.executemany("""
                    INSERT INTO Fact_Communications (
                        tsb_id, vehicle_key, manufacturer_key, communication_type_key, source_period, summary_text
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, batch_to_insert)
                dim_mgr.conn.commit()
                metrics["clean_comms_loaded"] += len(batch_to_insert)
                batch_to_insert.clear()

            if max_rows and total_loaded >= max_rows:
                break
        if max_rows and total_loaded >= max_rows:
            break

    if batch_to_insert:
        cursor.executemany("""
            INSERT INTO Fact_Communications (
                tsb_id, vehicle_key, manufacturer_key, communication_type_key, source_period, summary_text
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, batch_to_insert)
        dim_mgr.conn.commit()
        metrics["clean_comms_loaded"] += len(batch_to_insert)
        batch_to_insert.clear()

    metrics["unique_tsb_count"] = len(seen_pairs)
    metrics["elapsed_seconds"] = round(time.time() - t0, 2)
    print("=" * 70)
    print(f"COMMUNICATIONS ETL COMPLETE in {metrics['elapsed_seconds']}s")
    print(f"Loaded: {metrics['clean_comms_loaded']:,} records | Duplicates Skipped: {metrics['duplicate_comms_skipped']:,}")
    print("=" * 70)
    return metrics
