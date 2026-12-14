"""
Repeatable Automated Verification Suite for Automotive Safety Intelligence DW.
Uses built-in unittest (no external dependencies required).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from etl.db_connector import get_connection
from analytics.anomaly_detection import SafetyAnomalyDetector


class TestAutomotiveSafetyDW(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not config.SQLITE_DB_PATH.exists():
            raise unittest.SkipTest('Legacy US warehouse is not installed; Pakistan tests cover the active project.')
        cls.conn, cls.backend = get_connection(read_only=True)
        cls.cur = cls.conn.cursor()

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_01_source_archives_exist(self):
        archives = [
            "FLAT_CMPL.zip", "FLAT_INV.zip", "FLAT_RCL_POST_2010.zip",
            "FLAT_RCL_PRE_2010.zip", "FLAT_RCL_Qrtly_Rpts.zip",
            "MFR_COMMS_RECEIVED_2015-2019.zip", "MFR_COMMS_RECEIVED_2020-2024.zip",
            "MFR_COMMS_RECEIVED_2025-2025.zip", "MFR_COMMS_RECEIVED_2025-2026.zip",
        ]
        for a in archives:
            p = config.BASE_DIR / a
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"Missing or empty archive: {a}")

    def test_02_all_tables_exist(self):
        expected = [
            "Dim_Date", "Dim_Geography", "Dim_Manufacturer", "Dim_Vehicle",
            "Dim_Component", "Dim_ComplaintType", "Dim_InvestigationStatus", "Dim_CommunicationType",
            "Fact_Complaints", "Fact_Recalls", "Fact_Investigations",
            "Fact_Communications", "Fact_Recall_Quarterly",
            "Bridge_RecallVehicle", "Bridge_InvestigationRecall",
            "ETL_Execution_Log", "Source_Registry",
        ]
        rows = self.cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        existing = {r[0] for r in rows}
        for tbl in expected:
            self.assertIn(tbl, existing, f"Missing table: {tbl}")

    def test_03_pk_uniqueness(self):
        pks = {
            "Dim_Date": "date_key",
            "Dim_Geography": "geography_key",
            "Dim_Manufacturer": "manufacturer_key",
            "Dim_Vehicle": "vehicle_key",
            "Dim_Component": "component_key",
            "Dim_ComplaintType": "complaint_type_key",
            "Dim_InvestigationStatus": "investigation_status_key",
            "Dim_CommunicationType": "communication_type_key",
            "Fact_Complaints": "complaint_key",
            "Fact_Recalls": "recall_key",
            "Fact_Investigations": "investigation_key",
            "Fact_Communications": "communication_key",
            "Fact_Recall_Quarterly": "quarterly_report_key",
            "Bridge_RecallVehicle": "bridge_id",
            "Bridge_InvestigationRecall": "bridge_id",
        }
        for tbl, pk in pks.items():
            total, distinct_cnt, nulls = self.cur.execute(
                f"SELECT COUNT(*), COUNT(DISTINCT {pk}), SUM(CASE WHEN {pk} IS NULL THEN 1 ELSE 0 END) FROM {tbl}"
            ).fetchone()
            self.assertEqual(total, distinct_cnt, f"Duplicate PKs in {tbl}")
            self.assertEqual(nulls or 0, 0, f"Null PKs in {tbl}")

    def test_04_foreign_key_integrity(self):
        fks = [
            ("Fact_Complaints", "vehicle_key", "Dim_Vehicle", "vehicle_key"),
            ("Fact_Complaints", "manufacturer_key", "Dim_Manufacturer", "manufacturer_key"),
            ("Fact_Complaints", "component_key", "Dim_Component", "component_key"),
            ("Fact_Complaints", "date_key", "Dim_Date", "date_key"),
            ("Fact_Complaints", "geography_key", "Dim_Geography", "geography_key"),
            ("Fact_Complaints", "complaint_type_key", "Dim_ComplaintType", "complaint_type_key"),
            ("Fact_Recalls", "vehicle_key", "Dim_Vehicle", "vehicle_key"),
            ("Fact_Recalls", "manufacturer_key", "Dim_Manufacturer", "manufacturer_key"),
            ("Fact_Recalls", "component_key", "Dim_Component", "component_key"),
            ("Fact_Recalls", "recall_date_key", "Dim_Date", "date_key"),
            ("Fact_Investigations", "vehicle_key", "Dim_Vehicle", "vehicle_key"),
            ("Fact_Investigations", "manufacturer_key", "Dim_Manufacturer", "manufacturer_key"),
            ("Fact_Investigations", "component_key", "Dim_Component", "component_key"),
            ("Fact_Investigations", "open_date_key", "Dim_Date", "date_key"),
            ("Fact_Investigations", "investigation_status_key", "Dim_InvestigationStatus", "investigation_status_key"),
            ("Fact_Communications", "vehicle_key", "Dim_Vehicle", "vehicle_key"),
            ("Fact_Communications", "manufacturer_key", "Dim_Manufacturer", "manufacturer_key"),
            ("Fact_Communications", "communication_type_key", "Dim_CommunicationType", "communication_type_key"),
            ("Bridge_InvestigationRecall", "investigation_key", "Fact_Investigations", "investigation_key"),
        ]
        for ft, fk, dt, dpk in fks:
            orphans = self.cur.execute(
                f"SELECT COUNT(*) FROM {ft} f LEFT JOIN {dt} d ON f.{fk} = d.{dpk} WHERE f.{fk} IS NOT NULL AND d.{dpk} IS NULL"
            ).fetchone()[0]
            self.assertEqual(orphans, 0, f"Orphan keys found in {ft}.{fk} -> {dt}.{dpk}")

    def test_05_core_period_and_grain_protection(self):
        core_cmpl = self.cur.execute(
            "SELECT COUNT(*) FROM Fact_Complaints fc JOIN Dim_Date dd ON fc.date_key = dd.date_key WHERE dd.year BETWEEN 2015 AND 2024"
        ).fetchone()[0]
        self.assertGreater(core_cmpl, 800000, "Core 2015-2024 complaints should be fully loaded (>800k)")

        dedup_units = self.cur.execute(
            "SELECT SUM(max_aff) FROM (SELECT campno, MAX(potentially_affected) AS max_aff FROM Fact_Recalls GROUP BY campno)"
        ).fetchone()[0]
        self.assertLess(dedup_units, 2_000_000_000, "Recalled units must be deduplicated by campaign (< 2B)")

        inv_cnt = self.cur.execute("SELECT COUNT(*) FROM Fact_Investigations").fetchone()[0]
        pipe_cnt = self.cur.execute("SELECT COUNT(*) FROM vw_investigation_to_recall_pipeline").fetchone()[0]
        self.assertEqual(inv_cnt, pipe_cnt, "Investigation-to-recall pipeline must preserve 1:1 grain")

    def test_06_governance_and_anomaly_engine(self):
        log_cnt = self.cur.execute("SELECT COUNT(*) FROM ETL_Execution_Log WHERE status = 'SUCCESS'").fetchone()[0]
        self.assertGreaterEqual(log_cnt, 5, "ETL_Execution_Log must record all 5 domain runs")

        reg_cnt = self.cur.execute("SELECT COUNT(*) FROM Source_Registry").fetchone()[0]
        self.assertEqual(reg_cnt, 9, "Source_Registry must track all 9 NHTSA archives")

        detector = SafetyAnomalyDetector(self.conn)
        df = detector.detect_safety_signals(min_complaints=15)
        self.assertFalse(df.empty, "Anomaly detector must return valid signals")


if __name__ == "__main__":
    unittest.main(verbosity=2)
