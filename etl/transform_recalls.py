"""
ETL Transformation and Ingestion Pipeline for Safety Recalls (POST_2010 & PRE_2010)
"""

import time
import pandas as pd
from typing import Dict, Any
import config
from etl.extract import NHTSAExtractor
from etl.load_dimensions import DimensionManager

# Official 29 Recalls Flat File Layout
RCL_COLUMNS = [
    "RECORD_ID", "CAMPNO", "MAKETXT", "MODELTXT", "YEARTXT",
    "MFR_CAMPAIGN_NO", "COMPNAME", "MFR_NAME", "BGMAN", "ENDMAN",
    "RCL_TYPECD", "POTAFF", "ODCDAT", "INFLUENCED_BY", "MFGTXT",
    "RCDATE", "DATEA", "RPNO", "FMVSS", "DESC_DEFECT",
    "CONSEQ_DEFECT", "CORRECTIVE_ACTION", "NOTES", "COMPONENT_CODE",
    "RECALL_SUBTYPE", "SUB_REASON", "OTHER", "DO_NOT_DRIVE", "PARK_OUTSIDE"
]


def run_recalls_etl(dim_mgr: DimensionManager) -> Dict[str, Any]:
    """Extracts, merges pre and post 2010 recalls, cleans, and loads into Fact_Recalls & Bridge_RecallVehicle."""
    print("=" * 70)
    print("STARTING ETL: FACT_RECALLS (PRE-2010 + POST-2010)")
    print("=" * 70)

    t0 = time.time()
    targets = [
        (config.BASE_DIR / "FLAT_RCL_POST_2010.zip", "FLAT_RCL_POST_2010.txt", "POST_2010"),
        (config.BASE_DIR / "FLAT_RCL_PRE_2010.zip", "FLAT_RCL_PRE_2010.txt", "PRE_2010"),
    ]

    metrics = {
        "raw_recalls_extracted": 0,
        "clean_recalls_loaded": 0,
        "rows_rejected": 0,
        "distinct_campaigns": 0,
        "dedup_units_affected": 0,
        "do_not_drive_rows": 0,
        "park_outside_rows": 0,
        "odi_influenced_count": 0,
        "elapsed_seconds": 0.0,
    }

    cursor = dim_mgr.conn.cursor()
    batch_to_insert = []
    bridge_batch = []
    campaign_units: Dict[str, int] = {}
    seen_bridge = set()

    for zip_path, internal_name, label in targets:
        print(f"Streaming {label} from {zip_path.name}...")
        chunk_gen = NHTSAExtractor.stream_tsv_chunks(
            zip_path=zip_path,
            internal_filename=internal_name,
            column_names=RCL_COLUMNS,
            chunksize=config.CHUNK_SIZE,
            usecols=list(range(len(RCL_COLUMNS))),
        )

        for chunk in chunk_gen:
            metrics["raw_recalls_extracted"] += len(chunk)

            for row in chunk.itertuples(index=False, name=None):
                campno = str(row[1]).strip().upper() if pd.notna(row[1]) else ""
                if not campno:
                    metrics["rows_rejected"] += 1
                    continue

                rec_id = str(row[0]).strip() if pd.notna(row[0]) else ""
                make = row[2] if pd.notna(row[2]) else None
                model = row[3] if pd.notna(row[3]) else None
                year = row[4] if pd.notna(row[4]) else None
                comp_desc = row[6] if pd.notna(row[6]) else None
                mfr_raw = (row[7] if pd.notna(row[7]) and str(row[7]).strip() else None) or (row[14] if pd.notna(row[14]) else None)

                vehicle_key = dim_mgr.get_or_create_vehicle(make, model, year)
                mfr_key = dim_mgr.get_or_create_manufacturer(mfr_raw)
                comp_key = dim_mgr.get_or_create_component(comp_desc)

                rc_date = (str(row[15]) if pd.notna(row[15]) and str(row[15]).strip() else None) or (str(row[16]) if pd.notna(row[16]) else None)
                recall_date_key = dim_mgr.resolve_date_key(rc_date)
                notif_date_key = dim_mgr.resolve_date_key(str(row[12]) if pd.notna(row[12]) else None)

                pot_aff = 0
                if pd.notna(row[11]):
                    s_aff = str(row[11]).strip()
                    if s_aff.isdigit():
                        pot_aff = int(s_aff)

                if campno not in campaign_units or pot_aff > campaign_units[campno]:
                    campaign_units[campno] = pot_aff

                inf_by = str(row[13]).strip().upper()[:50] if pd.notna(row[13]) else ""
                if "ODI" in inf_by:
                    metrics["odi_influenced_count"] += 1

                dnd_flag = 1 if pd.notna(row[27]) and str(row[27]).strip().upper() in ("YES", "Y", "TRUE", "1") else 0
                po_flag = 1 if pd.notna(row[28]) and str(row[28]).strip().upper() in ("YES", "Y", "TRUE", "1") else 0

                if dnd_flag:
                    metrics["do_not_drive_rows"] += 1
                if po_flag:
                    metrics["park_outside_rows"] += 1

                defect = str(row[19]).strip()[:1000] if pd.notna(row[19]) else ""
                conseq = str(row[20]).strip()[:1000] if pd.notna(row[20]) else ""
                action = str(row[21]).strip()[:1000] if pd.notna(row[21]) else ""

                batch_to_insert.append((
                    campno, rec_id, recall_date_key, notif_date_key,
                    vehicle_key, mfr_key, comp_key,
                    pot_aff, inf_by, po_flag, dnd_flag,
                    defect, conseq, action
                ))

                b_key = (campno, vehicle_key, mfr_key, comp_key)
                if b_key not in seen_bridge:
                    seen_bridge.add(b_key)
                    bridge_batch.append(b_key)

            if len(batch_to_insert) >= config.CHUNK_SIZE:
                cursor.executemany("""
                    INSERT INTO Fact_Recalls (
                        campno, source_record_id, recall_date_key, notif_date_key,
                        vehicle_key, manufacturer_key, component_key,
                        potentially_affected, influenced_by, park_outside_flag, do_not_drive_flag,
                        defect_description, consequence_summary, corrective_action
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, batch_to_insert)
                cursor.executemany("""
                    INSERT INTO Bridge_RecallVehicle (campno, vehicle_key, manufacturer_key, component_key)
                    VALUES (?, ?, ?, ?)
                """, bridge_batch)
                dim_mgr.conn.commit()
                metrics["clean_recalls_loaded"] += len(batch_to_insert)
                batch_to_insert.clear()
                bridge_batch.clear()

    if batch_to_insert:
        cursor.executemany("""
            INSERT INTO Fact_Recalls (
                campno, source_record_id, recall_date_key, notif_date_key,
                vehicle_key, manufacturer_key, component_key,
                potentially_affected, influenced_by, park_outside_flag, do_not_drive_flag,
                defect_description, consequence_summary, corrective_action
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch_to_insert)
        cursor.executemany("""
            INSERT INTO Bridge_RecallVehicle (campno, vehicle_key, manufacturer_key, component_key)
            VALUES (?, ?, ?, ?)
        """, bridge_batch)
        dim_mgr.conn.commit()
        metrics["clean_recalls_loaded"] += len(batch_to_insert)
        batch_to_insert.clear()
        bridge_batch.clear()

    metrics["distinct_campaigns"] = len(campaign_units)
    metrics["dedup_units_affected"] = sum(campaign_units.values())
    metrics["elapsed_seconds"] = round(time.time() - t0, 2)
    print("=" * 70)
    print(f"RECALLS ETL COMPLETE in {metrics['elapsed_seconds']}s")
    print(f"Loaded: {metrics['clean_recalls_loaded']:,} rows | Campaigns: {metrics['distinct_campaigns']:,} | Dedup Units: {metrics['dedup_units_affected']:,}")
    print("=" * 70)
    return metrics
