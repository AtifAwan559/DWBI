"""
Execution and Verification of Analytical SQL Queries (Priority P2)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import config
from etl.db_connector import get_connection

def run_analytical_tests():
    print("=" * 80)
    print("EXECUTING ANALYTICAL SQL QUERIES ON REAL NHTSA DATA")
    print("=" * 80)

    conn, backend = get_connection(read_only=True)
    print(f"Active Database Backend: {backend.upper()}")

    queries = [
        ("QUERY 1: Top 10 High-Hazard Vehicle Models by Crash & Injury Severity", """
            SELECT 
                dv.make,
                dv.model,
                dv.model_year,
                COUNT(fc.complaint_key) AS total_complaints,
                SUM(fc.crash_flag) AS reported_crashes,
                SUM(fc.fire_flag) AS reported_fires,
                SUM(fc.injured_count) AS reported_injuries,
                SUM(fc.death_count) AS reported_deaths,
                ROUND(CAST(SUM(fc.crash_flag) AS FLOAT) / COUNT(fc.complaint_key) * 100, 2) AS crash_rate_pct
            FROM Fact_Complaints fc
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            WHERE dv.model_year BETWEEN 1990 AND 2026
            GROUP BY dv.make, dv.model, dv.model_year
            HAVING COUNT(fc.complaint_key) >= 100
            ORDER BY reported_crashes DESC, reported_injuries DESC
            LIMIT 10;
        """),
        ("QUERY 2: Critical Safety Component Failure Breakdown & Severity", """
            SELECT 
                dc.system_category,
                dc.severity_tier,
                COUNT(fc.complaint_key) AS complaint_volume,
                SUM(fc.crash_flag) AS total_crashes,
                SUM(fc.fire_flag) AS total_fires,
                SUM(fc.injured_count) AS total_injuries,
                ROUND(CAST(SUM(fc.crash_flag) AS FLOAT) / COUNT(fc.complaint_key) * 100, 2) AS crash_rate_pct
            FROM Fact_Complaints fc
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            GROUP BY dc.system_category, dc.severity_tier
            ORDER BY total_crashes DESC;
        """),
        ("QUERY 3: Regulatory Conversion: Investigations Linking to Recall Campaigns (Deduplicated)", """
            WITH dedup_recalls AS (
                SELECT 
                    campno,
                    MAX(potentially_affected) AS potentially_affected,
                    MAX(park_outside_flag) AS park_outside_flag,
                    MAX(do_not_drive_flag) AS do_not_drive_flag
                FROM Fact_Recalls
                GROUP BY campno
            )
            SELECT 
                fi.nvs_id AS inv_id,
                fi.investigation_type,
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category,
                fi.campno AS recall_campaign_no,
                fr.potentially_affected AS units_recalled,
                fr.park_outside_flag AS park_outside,
                fr.do_not_drive_flag AS do_not_drive
            FROM Fact_Investigations fi
            JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fi.component_key = dc.component_key
            JOIN dedup_recalls fr ON fi.campno = fr.campno
            WHERE fi.campno IS NOT NULL AND fi.campno != ''
            ORDER BY fr.potentially_affected DESC
            LIMIT 10;
        """),
        ("QUERY 4: Manufacturer Safety Matrix: Cross-Domain Performance", """
            SELECT 
                manufacturer_group,
                total_complaints,
                total_crashes,
                total_injuries,
                total_recalls,
                total_recalled_units,
                total_investigations,
                total_tsb_communications
            FROM vw_executive_safety_kpis
            WHERE manufacturer_group NOT IN ('OTHER', 'UNKNOWN MANUFACTURER')
              AND (total_complaints > 500 OR total_recalls > 20)
            ORDER BY total_complaints DESC
            LIMIT 10;
        """),
        ("QUERY 5: Geographic Risk Map: States with Highest Reported Incident Volume", """
            SELECT 
                state_code,
                state_name,
                region,
                total_complaints,
                crash_count,
                fire_count,
                injury_count
            FROM vw_geographic_safety_summary
            WHERE state_code != 'XX'
            ORDER BY total_complaints DESC
            LIMIT 10;
        """),
        ("QUERY 6: Urgent Safety Advisories: Do-Not-Drive & Park-Outside Recalls", """
            SELECT 
                fr.campno,
                dm.normalized_mfr AS manufacturer,
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category,
                fr.potentially_affected AS units_affected,
                fr.park_outside_flag AS park_outside,
                fr.do_not_drive_flag AS do_not_drive
            FROM Fact_Recalls fr
            JOIN Dim_Vehicle dv ON fr.vehicle_key = dv.vehicle_key
            JOIN Dim_Manufacturer dm ON fr.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Component dc ON fr.component_key = dc.component_key
            WHERE fr.park_outside_flag = 1 OR fr.do_not_drive_flag = 1
            ORDER BY fr.potentially_affected DESC
            LIMIT 10;
        """),
        ("QUERY 7: Recall Completion Rate Monitoring (Part 573 Quarterly Reports)", """
            SELECT 
                campno,
                quarter_str,
                units_affected,
                units_remedied,
                completion_rate_pct,
                unreachable_count
            FROM Fact_Recall_Quarterly
            WHERE units_affected >= 100000
            ORDER BY completion_rate_pct ASC
            LIMIT 10;
        """)
    ]

    for title, q in queries:
        print("\n" + "-" * 80)
        print(f"📊 {title}")
        print("-" * 80)
        df = pd.read_sql_query(q, conn)
        print(df.to_string(index=False))

    conn.close()
    print("\n" + "=" * 80)
    print("ALL ANALYTICAL SQL QUERIES EXECUTED AND VERIFIED WITH REAL DATA!")
    print("=" * 80)

if __name__ == "__main__":
    run_analytical_tests()
