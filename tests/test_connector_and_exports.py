"""Focused tests for read-only database connections and Power BI export contracts."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd

import config
from analytics.anomaly_detection import ANOMALY_RESULT_COLUMNS
from analytics.dashboard_queries import quarterly_recall_kpis, quarterly_recall_summary
from dashboard.ui_components import SIDEBAR_GROUPS, get_page_breadcrumbs
from etl.db_connector import get_connection
from powerbi.export_powerbi_data import export_powerbi_datasets


class TestConnectorAndExports(unittest.TestCase):
    def _create_fixture_warehouse(self, db_path: Path) -> None:
        conn = sqlite3.connect(db_path)
        conn.executescript((config.SQL_DIR / "02_schema_sqlite.sql").read_text(encoding="utf-8"))
        conn.executescript((config.SQL_DIR / "03_views_analytics.sql").read_text(encoding="utf-8"))
        conn.executescript(
            """
            INSERT INTO Dim_Date VALUES
                (20200101, '2020-01-01', 2020, 1, 'Q1', 1, 'January', '2020-01', 1, 'Wednesday', 0),
                (20210101, '2021-01-01', 2021, 1, 'Q1', 1, 'January', '2021-01', 1, 'Friday', 0);
            INSERT INTO Dim_Manufacturer (manufacturer_key, manufacturer_name, normalized_mfr)
                VALUES (1, 'TEST OEM LLC', 'TEST OEM');
            INSERT INTO Dim_Vehicle (vehicle_key, make, model, model_year)
                VALUES (1, 'TESTMAKE', 'TESTMODEL', 2020);
            INSERT INTO Dim_Component (component_key, component_name, system_category, severity_tier, is_safety_critical)
                VALUES (1, 'AIR BAGS', 'AIR BAGS', 'CRITICAL', 1);
            INSERT INTO Dim_Geography (geography_key, state_code, state_name, region)
                VALUES (1, 'CA', 'California', 'West');
            INSERT INTO Dim_ComplaintType VALUES (1, 'EVOQ', 'Web Questionnaire');
            INSERT INTO Dim_InvestigationStatus VALUES (1, 'PE', 'Preliminary Evaluation', 'CLOSED');
            INSERT INTO Dim_CommunicationType VALUES (1, '2020-2024', 'TSB', 'Technical Service Bulletin');

            INSERT INTO Fact_Complaints (
                complaint_key, cmplid, odino, date_key, incident_date_key,
                vehicle_key, manufacturer_key, component_key, geography_key,
                crash_flag, fire_flag, injured_count, death_count, complaint_type_key, summary_narrative
            ) VALUES
                (1, 'C1', 'O1', 20200101, 20200101, 1, 1, 1, 1, 1, 0, 1, 0, 1, 'airbag alert'),
                (2, 'C2', 'O2', 20210101, 20210101, 1, 1, 1, 1, 0, 0, 0, 0, 1, 'airbag light');

            INSERT INTO Fact_Recalls (
                recall_key, campno, recall_date_key, vehicle_key, manufacturer_key,
                component_key, potentially_affected, park_outside_flag, do_not_drive_flag, defect_description
            ) VALUES (1, '21V000001', 20210101, 1, 1, 1, 500, 0, 0, 'Sample recall');

            INSERT INTO Fact_Investigations (
                investigation_key, nvs_id, campno, open_date_key, close_date_key,
                vehicle_key, manufacturer_key, component_key, investigation_status_key,
                investigation_type, status, duration_days, subject
            ) VALUES (1, 'PE20001', '21V000001', 20200101, 20210101, 1, 1, 1, 1, 'Preliminary Evaluation', 'CLOSED', 366, 'Sample subject');

            INSERT INTO Bridge_InvestigationRecall VALUES (1, 1, 'PE20001', '21V000001');
            INSERT INTO Bridge_RecallVehicle VALUES (1, '21V000001', 1, 1, 1);
            INSERT INTO Fact_Communications (communication_key, tsb_id, vehicle_key, manufacturer_key, communication_type_key, source_period, summary_text)
                VALUES (1, 'TSB-1', 1, 1, 1, '2020-2024', 'Brake check bulletin');
            INSERT INTO Fact_Recall_Quarterly VALUES (1, '21V000001', '2021-1', 500, 250, 10, 50.0, '2021-04-01');
            """
        )
        conn.commit()
        conn.close()

    def test_readonly_connection_blocks_writes_and_preserves_journal_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "ro_test.db"
            writer, backend = get_connection(sqlite_path=db_path, read_only=False)
            self.assertEqual(backend, "sqlite")
            writer.execute("CREATE TABLE t (x INTEGER)")
            writer.execute("INSERT INTO t VALUES (1)")
            writer.commit()
            writer.execute("PRAGMA journal_mode = DELETE;")
            writer.close()

            ro_conn, ro_backend = get_connection(sqlite_path=db_path, read_only=True)
            try:
                self.assertEqual(ro_backend, "sqlite")
                self.assertEqual(ro_conn.execute("SELECT x FROM t").fetchone()[0], 1)
                self.assertEqual(ro_conn.execute("PRAGMA journal_mode;").fetchone()[0].lower(), "delete")
                with self.assertRaises(sqlite3.OperationalError):
                    ro_conn.execute("INSERT INTO t VALUES (2)")
            finally:
                ro_conn.close()

    def test_export_powerbi_datasets_writes_valid_24_csvs_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            db_path = tmp_dir / "fixture_dw.db"
            out_dir = tmp_dir / "exported"
            self._create_fixture_warehouse(db_path)

            manifest = export_powerbi_datasets(
                export_dir=out_dir,
                sqlite_path=db_path,
                min_anomaly_complaints=1,
            )
            self.assertEqual(len(manifest), 24)
            manifest_file = out_dir / "export_manifest.json"
            self.assertTrue(manifest_file.exists())
            parsed_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed_manifest["backend"], "sqlite")

            anom_df = pd.read_csv(out_dir / "powerbi_safety_anomalies.csv")
            self.assertEqual(list(anom_df.columns), ANOMALY_RESULT_COLUMNS)
            self.assertFalse(anom_df.empty)

            exec_df = pd.read_csv(out_dir / "powerbi_executive_kpis.csv")
            self.assertEqual(int(exec_df.iloc[0]["total_complaints"]), 2)
            self.assertEqual(int(exec_df.iloc[0]["total_recalled_units"]), 500)

    def test_quarterly_recall_queries_and_ui_breadcrumbs(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Fact_Recall_Quarterly (
                quarterly_report_key INTEGER PRIMARY KEY,
                campno TEXT NOT NULL,
                quarter_str TEXT NOT NULL,
                units_affected INTEGER,
                units_remedied INTEGER,
                unreachable_count INTEGER,
                completion_rate_pct REAL
            );
            INSERT INTO Fact_Recall_Quarterly VALUES
                (1, '21V001', '2021-1', 120000, 60000, 100, 50.0),
                (2, '21V002', '2021-2', 20000, 15000, 50, 75.0);
            """
        )
        kpis = quarterly_recall_kpis(conn, search_campno="21V", min_units=50000).iloc[0]
        rows = quarterly_recall_summary(conn, search_campno="21V", min_units=50000)
        self.assertEqual(int(kpis["report_rows"]), 1)
        self.assertEqual(int(kpis["distinct_campaigns"]), 1)
        self.assertEqual(float(kpis["avg_completion_pct"]), 50.0)
        self.assertEqual(rows["Campaign No"].tolist(), ["21V001"])

        all_pages = [it["id"] for g in SIDEBAR_GROUPS for it in g["items"]]
        for expected in [
            "Executive Overview",
            "Vehicle Complaints",
            "Vehicle Recalls",
            "Defect Investigations",
            "Manufacturer Communications",
            "Quarterly Recall Reports",
            "AI Intelligence",
            "Anomaly Analysis",
            "Forecasting",
        ]:
            self.assertIn(expected, all_pages)
            self.assertEqual(get_page_breadcrumbs(expected)[-1], expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
