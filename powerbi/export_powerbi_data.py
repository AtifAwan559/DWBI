"""
Power BI Data Exporter: Dumps curated analytical tables and views to CSVs for Power BI import.
"""

import json
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import config
from analytics.anomaly_detection import SafetyAnomalyDetector
from etl.db_connector import get_connection


def export_powerbi_datasets(
    export_dir: Optional[Path] = None,
    sqlite_path: Optional[Path] = None,
    min_anomaly_complaints: int = 10,
):
    print("=" * 70)
    print("EXPORTING CURATED CSV DATASETS FOR POWER BI DASHBOARD")
    print("=" * 70)

    out_dir = Path(export_dir) if export_dir else (config.POWERBI_DIR / "exported_views")
    out_dir.mkdir(parents=True, exist_ok=True)

    conn, backend = get_connection(sqlite_path=sqlite_path, read_only=True)
    print(f"Exporting from backend: {backend.upper()}")

    manifest = []

    views_to_export = [
        ("vw_executive_safety_kpis", "powerbi_executive_kpis.csv", "full_view"),
        ("vw_component_severity_rankings", "powerbi_component_severity.csv", "full_view"),
        ("vw_geographic_safety_summary", "powerbi_geographic_summary.csv", "full_view"),
        ("vw_temporal_safety_trends", "powerbi_temporal_trends.csv", "full_view"),
        ("vw_recurring_vehicle_defects", "powerbi_recurring_defects.csv", "full_view"),
        ("vw_investigation_to_recall_pipeline", "powerbi_investigation_pipeline.csv", "full_view"),
        ("vw_investigation_analytics", "powerbi_investigation_analytics.csv", "full_view"),
        ("vw_communication_analysis", "powerbi_communication_analysis.csv", "full_view"),
    ]

    for view_name, file_name, scope_kind in views_to_export:
        print(f"Exporting {view_name} -> {file_name}...")
        df = pd.read_sql_query(f"SELECT * FROM {view_name}", conn)
        out_path = out_dir / file_name
        df.to_csv(out_path, index=False)
        manifest.append({"file": file_name, "scope": scope_kind, "rows": len(df)})
        print(f"  Saved {len(df):,} rows to {out_path.name}")

    # Export Anomaly Signals
    print("Generating & Exporting Early-Warning Safety Anomaly Signals...")
    detector = SafetyAnomalyDetector(conn)
    anomalies_df = detector.detect_safety_signals(min_complaints=min_anomaly_complaints)
    anom_path = out_dir / "powerbi_safety_anomalies.csv"
    anomalies_df.to_csv(anom_path, index=False)
    manifest.append({
        "file": "powerbi_safety_anomalies.csv",
        "scope": f"derived_detector_min_{min_anomaly_complaints}",
        "rows": len(anomalies_df),
    })
    print(f"  Saved {len(anomalies_df):,} anomaly signals to {anom_path.name}")

    # Export Sample Fact & Conformed Dimension Extracts (deterministic ordering on all LIMIT queries)
    print("Exporting Star-Schema Dimension and Fact extracts...")
    dim_tables = [
        ("SELECT * FROM Dim_Date WHERE year BETWEEN 1995 AND 2026 ORDER BY date_key", "dim_date.csv", "filtered_1995_2026"),
        ("SELECT * FROM Dim_Geography ORDER BY geography_key", "dim_geography.csv", "full_table"),
        ("SELECT * FROM Dim_Manufacturer WHERE manufacturer_key IN (SELECT DISTINCT manufacturer_key FROM Fact_Complaints) ORDER BY manufacturer_key", "dim_manufacturer.csv", "filtered_complaint_linked"),
        ("SELECT * FROM Dim_Component ORDER BY component_key", "dim_component.csv", "full_table"),
        ("SELECT * FROM Dim_ComplaintType ORDER BY complaint_type_key", "dim_complaint_type.csv", "full_table"),
        ("SELECT * FROM Dim_InvestigationStatus ORDER BY investigation_status_key", "dim_investigation_status.csv", "full_table"),
        ("SELECT * FROM Dim_CommunicationType ORDER BY communication_type_key", "dim_communication_type.csv", "full_table"),
        ("SELECT * FROM Bridge_InvestigationRecall ORDER BY bridge_id", "bridge_investigation_recall.csv", "full_table"),
        ("SELECT * FROM Bridge_RecallVehicle ORDER BY bridge_id LIMIT 50000", "bridge_recall_vehicle_sample.csv", "limited_sample_50000"),
        ("SELECT * FROM Dim_Vehicle WHERE vehicle_key IN (SELECT DISTINCT vehicle_key FROM Fact_Complaints) ORDER BY vehicle_key LIMIT 50000", "dim_vehicle_sample.csv", "filtered_limited_50000"),
        ("SELECT * FROM Fact_Complaints ORDER BY complaint_key LIMIT 50000", "fact_complaints_sample.csv", "limited_sample_50000"),
        ("SELECT * FROM Fact_Recalls ORDER BY recall_key LIMIT 50000", "fact_recalls_sample.csv", "limited_sample_50000"),
        ("SELECT * FROM Fact_Investigations ORDER BY investigation_key LIMIT 25000", "fact_investigations_sample.csv", "limited_sample_25000"),
        ("SELECT * FROM Fact_Communications ORDER BY communication_key LIMIT 25000", "fact_communications_sample.csv", "limited_sample_25000"),
        ("SELECT * FROM Fact_Recall_Quarterly ORDER BY quarterly_report_key LIMIT 25000", "fact_quarterly_sample.csv", "limited_sample_25000"),
    ]
    for sql, fname, scope_kind in dim_tables:
        df = pd.read_sql_query(sql, conn)
        out_path = out_dir / fname
        df.to_csv(out_path, index=False)
        manifest.append({"file": fname, "scope": scope_kind, "rows": len(df)})
        print(f"  Exported {fname}: {len(df):,} rows ({scope_kind})")

    manifest_path = out_dir / "export_manifest.json"
    manifest_path.write_text(json.dumps({"backend": backend, "exports": manifest}, indent=2), encoding="utf-8")
    conn.close()
    print("=" * 70)
    print(f"ALL POWER BI CSV EXPORTS SAVED TO: {out_dir}")
    print("=" * 70)
    return manifest


if __name__ == "__main__":
    import os
    if os.getenv('WAREHOUSE_PROFILE', 'pakistan').lower() == 'us':
        export_powerbi_datasets()
    else:
        from pakistan.export import export
        print(json.dumps(export(), indent=2))
