"""Focused tests for the read-only warehouse AI service."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from analytics.ai_service import AIService, AnalysisFilters


class TestAIService(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.executescript(
            """
            CREATE TABLE Dim_Date(
                date_key INTEGER PRIMARY KEY,
                full_date TEXT,
                year INTEGER
            );
            CREATE TABLE Dim_Manufacturer(
                manufacturer_key INTEGER PRIMARY KEY,
                normalized_mfr TEXT
            );
            CREATE TABLE Dim_Vehicle(
                vehicle_key INTEGER PRIMARY KEY,
                make TEXT,
                model TEXT,
                model_year INTEGER
            );
            CREATE TABLE Dim_Component(
                component_key INTEGER PRIMARY KEY,
                system_category TEXT,
                severity_tier TEXT
            );
            CREATE TABLE Fact_Complaints(
                complaint_key INTEGER PRIMARY KEY,
                cmplid TEXT,
                odino TEXT,
                date_key INTEGER,
                manufacturer_key INTEGER,
                vehicle_key INTEGER,
                component_key INTEGER,
                summary_narrative TEXT,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER,
                geography_key INTEGER
            );
            CREATE TABLE Fact_Recalls(
                recall_key INTEGER PRIMARY KEY,
                campno TEXT,
                recall_date_key INTEGER,
                manufacturer_key INTEGER,
                vehicle_key INTEGER,
                component_key INTEGER,
                potentially_affected INTEGER
            );
            CREATE TABLE Fact_Investigations(
                investigation_key INTEGER PRIMARY KEY,
                nvs_id TEXT,
                open_date_key INTEGER,
                manufacturer_key INTEGER,
                vehicle_key INTEGER,
                component_key INTEGER,
                investigation_type TEXT,
                status TEXT
            );
            CREATE TABLE Bridge_InvestigationRecall(
                investigation_key INTEGER,
                campno TEXT
            );
            CREATE TABLE Dim_CommunicationType(
                communication_type_key INTEGER PRIMARY KEY,
                source_period TEXT
            );
            CREATE TABLE Fact_Communications(
                communication_key INTEGER PRIMARY KEY,
                tsb_id TEXT,
                communication_type_key INTEGER,
                manufacturer_key INTEGER,
                vehicle_key INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (20200101, '2020-01-01', 2020),
                (20210101, '2021-01-01', 2021),
                (20220101, '2022-01-01', 2022);
            INSERT INTO Dim_Manufacturer VALUES
                (1, 'MAKE A GROUP'),
                (2, 'MAKE B GROUP');
            INSERT INTO Dim_Vehicle VALUES
                (1, 'MAKE A', 'MODEL A', 2020),
                (2, 'MAKE B', 'MODEL B', 2021);
            INSERT INTO Dim_Component VALUES
                (1, 'AIR BAGS', 'CRITICAL'),
                (2, 'BRAKES', 'HIGH');
            INSERT INTO Fact_Complaints VALUES
                (1, 'C1', 'O1', 20200101, 1, 1, 1, 'airbag failed to deploy', 1, 0, 1, 0, 1),
                (2, 'C2', 'O2', 20200101, 1, 1, 1, 'airbag light stayed on', 0, 0, 0, 0, 1),
                (3, 'C3', 'O3', 20210101, 1, 1, 1, 'airbag deployment issue', 0, 0, 0, 0, 1),
                (4, 'C4', 'O4', 20220101, 2, 2, 2, 'brake pedal lost pressure', 0, 0, 0, 0, 2);
            INSERT INTO Fact_Recalls VALUES
                (1, '22V100000', 20220101, 1, 1, 1, 1000);
            INSERT INTO Fact_Investigations VALUES
                (1, 'PE20-001', 20200101, 1, 1, 1, 'PE', 'CLOSED'),
                (2, 'PE20-001', 20200101, 1, 1, 1, 'PE', 'CLOSED');
            INSERT INTO Bridge_InvestigationRecall VALUES
                (1, '22V100000');
            INSERT INTO Dim_CommunicationType VALUES (1, '2020-2024');
            INSERT INTO Fact_Communications VALUES
                (1, 'TSB-1', 1, 1, 1),
                (2, 'TSB-1', 1, 1, 1);
            """
        )
        self.service = AIService(self.conn)

    def test_shared_filters_bound_manufacturer_make_model_component_and_years(self):
        filters = AnalysisFilters(
            2020, 2021, manufacturer="MAKE A GROUP", make="MAKE A",
            model="MODEL A", component="AIR BAGS"
        )
        records = self.service.complaint_records(filters)
        ranking = self.service.manufacturer_complaint_ranking(filters)

        self.assertEqual(records["complaint_key"].tolist(), [3, 2, 1])
        self.assertEqual(ranking.iloc[0]["complaint_rows"], 3)
        self.assertEqual(ranking.iloc[0]["manufacturer"], "MAKE A GROUP")

    def test_taxonomy_groups_keep_source_labels_and_bounded_text_evidence(self):
        groups = self.service.complaint_taxonomy_groups(
            AnalysisFilters(2020, 2022, component="AIR BAGS"), sample_size=2
        )

        self.assertEqual(groups.iloc[0]["system_category"], "AIR BAGS")
        self.assertEqual(groups.iloc[0]["complaint_count"], 3)
        self.assertLessEqual(groups.iloc[0]["sampled_records"], 2)
        self.assertIn("airbag", groups.iloc[0]["dominant_terms"])
        self.assertTrue(groups.iloc[0]["representative_examples"])

    def test_forecast_backtests_persistence_baseline_and_returns_empirical_band(self):
        result = self.service.forecast_complaints(
            AnalysisFilters(2020, 2022, manufacturer="MAKE A GROUP")
        )

        self.assertTrue(result["available"])
        self.assertEqual(result["model_name"], "Last-observation persistence baseline")
        self.assertEqual(result["metrics"]["backtest_periods"], 2)
        self.assertEqual(result["metrics"]["mae"], 1.0)
        self.assertEqual(result["forecast"]["year"].tolist(), [2023, 2024])
        self.assertIn("not a calibrated", result["interval_method"])

    def test_forecast_empty_scope_is_unavailable_not_success_shaped_zeroes(self):
        result = self.service.forecast_complaints(
            AnalysisFilters(2020, 2022, manufacturer="UNKNOWN GROUP")
        )

        self.assertFalse(result["available"])
        self.assertIn("No complaint rows", result["reason"])
        self.assertTrue(result["forecast"].empty)

    def test_existing_anomaly_detector_uses_selected_filters(self):
        signals = self.service.detect_anomalies(
            AnalysisFilters(
                2020, 2022, manufacturer="MAKE A GROUP",
                make="MAKE A", component="AIR BAGS"
            ),
            min_complaints=1,
        )

        self.assertEqual(signals["make"].unique().tolist(), ["MAKE A"])
        self.assertEqual(signals["system_category"].unique().tolist(), ["AIR BAGS"])
        self.assertTrue(signals["complaint_year"].between(2020, 2022).all())

    def test_bridge_links_and_cooccurrence_are_labeled_separately(self):
        filters = AnalysisFilters(2020, 2022, manufacturer="MAKE A GROUP")
        links = self.service.direct_investigation_recall_links(filters)
        investigation_summary = self.service.model_investigation_summary(filters)
        communications = self.service.communication_context(filters)
        recalls = self.service.available_recalls(filters)

        self.assertEqual(links["campno"].tolist(), ["22V100000"])
        self.assertEqual(
            investigation_summary.iloc[0]["investigation_source_rows"], 2
        )
        self.assertEqual(investigation_summary.iloc[0]["distinct_nvs_ids"], 1)
        self.assertEqual(
            investigation_summary.iloc[0]["bridge_linked_source_rows"], 1
        )
        self.assertEqual(communications.iloc[0]["expanded_coverage_rows"], 2)
        self.assertEqual(communications.iloc[0]["distinct_tsb_ids"], 1)
        self.assertEqual(recalls.iloc[0]["campno"], "22V100000")

    def test_safe_question_mapping_does_not_execute_unsupported_sql(self):
        filters = AnalysisFilters(2020, 2022)
        recall_answer = self.service.answer_question(
            "Show available recalls associated with the selected manufacturer",
            AnalysisFilters(2020, 2022, manufacturer="MAKE A GROUP"),
        )
        unsupported = self.service.answer_question(
            "DROP TABLE Fact_Complaints", filters
        )

        self.assertEqual(recall_answer["intent"], "available_recall_campaigns")
        self.assertTrue(recall_answer["supported"])
        self.assertFalse(unsupported["supported"])
        self.assertIn("No SQL was generated", unsupported["limitation"])
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM Fact_Complaints").fetchone()[0],
            4,
        )

    def test_missing_classifier_is_reported_without_inventing_a_prediction(self):
        result = self.service.complaint_classification_status()

        self.assertFalse(result["available"])
        self.assertIsNone(result["prediction"])
        self.assertIsNone(result["confidence"])
        self.assertIn("No trained", result["reason"])

    def test_readonly_connection_rejects_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "warehouse.db"
            writable = sqlite3.connect(database_path)
            writable.execute("CREATE TABLE sample(value INTEGER)")
            writable.commit()
            writable.close()

            readonly_service = AIService.open_readonly(database_path)
            try:
                self.assertEqual(
                    readonly_service.conn.execute(
                        "SELECT COUNT(*) FROM sample"
                    ).fetchone()[0],
                    0,
                )
                with self.assertRaises(sqlite3.OperationalError):
                    readonly_service.conn.execute("INSERT INTO sample VALUES (1)")
            finally:
                readonly_service.conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
