"""Focused tests for dashboard year, duration, and anomaly behavior."""

import sqlite3
import unittest

from analytics.anomaly_detection import ANOMALY_RESULT_COLUMNS, SafetyAnomalyDetector
from analytics.dashboard_queries import (
    closed_investigation_durations,
    component_severity_metrics,
    executive_manufacturer_metrics,
)


class TestDashboardCorrectness(unittest.TestCase):
    def _detect_annual_changes(self, group_counts):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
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
                date_key INTEGER,
                vehicle_key INTEGER,
                component_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER,
                geography_key INTEGER
            );
            CREATE TABLE Fact_Recalls(
                recall_key INTEGER PRIMARY KEY,
                vehicle_key INTEGER,
                component_key INTEGER,
                campno TEXT
            );
            INSERT INTO Dim_Date VALUES
                (20200101, 2020),
                (20210101, 2021);
            INSERT INTO Dim_Component VALUES
                (1, 'AIR BAGS', 'CRITICAL');
            """
        )
        vehicles = []
        complaints = []
        complaint_key = 1
        for vehicle_key, (make, previous_count, current_count) in enumerate(
            group_counts, start=1
        ):
            vehicles.append(
                (vehicle_key, make, f"MODEL {make}", 2020)
            )
            for date_key, count in (
                (20200101, previous_count),
                (20210101, current_count),
            ):
                for _ in range(count):
                    complaints.append(
                        (complaint_key, date_key, vehicle_key, 1, 0, 0, 0, 0, 1)
                    )
                    complaint_key += 1
        conn.executemany("INSERT INTO Dim_Vehicle VALUES (?, ?, ?, ?)", vehicles)
        conn.executemany(
            "INSERT INTO Fact_Complaints VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            complaints,
        )
        try:
            return SafetyAnomalyDetector(conn).detect_safety_signals(
                min_complaints=1
            )
        finally:
            conn.close()

    def test_executive_queries_apply_selected_year_range(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER, full_date TEXT);
            CREATE TABLE Dim_Manufacturer(
                manufacturer_key INTEGER PRIMARY KEY,
                normalized_mfr TEXT NOT NULL
            );
            CREATE TABLE Dim_Component(
                component_key INTEGER PRIMARY KEY,
                system_category TEXT NOT NULL,
                severity_tier TEXT NOT NULL
            );
            CREATE TABLE Fact_Complaints(
                complaint_key INTEGER PRIMARY KEY,
                manufacturer_key INTEGER NOT NULL,
                component_key INTEGER NOT NULL,
                date_key INTEGER NOT NULL,
                crash_flag INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (20200101, 2020, '2020-01-01'),
                (20210101, 2021, '2021-01-01');
            INSERT INTO Dim_Manufacturer VALUES
                (1, 'MFR A'),
                (2, 'MFR B');
            INSERT INTO Dim_Component VALUES
                (1, 'AIR BAGS', 'CRITICAL'),
                (2, 'SERVICE BRAKES', 'HIGH');
            INSERT INTO Fact_Complaints VALUES
                (1, 1, 1, 20200101, 1),
                (2, 1, 1, 20200101, 0),
                (3, 1, 1, 20210101, 1),
                (4, 2, 2, 20200101, 0),
                (5, 2, 2, 20210101, 1),
                (6, 2, 2, 20210101, 0);
            """
        )
        try:
            oem = executive_manufacturer_metrics(conn, 2020, 2020).set_index(
                "manufacturer_group"
            )
            components = component_severity_metrics(conn, 2020, 2020)

            self.assertEqual(int(oem.loc["MFR A", "total_complaints"]), 2)
            self.assertEqual(int(oem.loc["MFR A", "total_crashes"]), 1)
            self.assertEqual(int(oem.loc["MFR B", "total_complaints"]), 1)

            counts = components.set_index("system_category")["complaint_count"]
            self.assertEqual(int(counts["AIR BAGS"]), 2)
            self.assertEqual(int(counts["SERVICE BRAKES"]), 1)
        finally:
            conn.close()

    def test_closed_duration_excludes_open_missing_and_invalid_dates(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """
            CREATE TABLE Dim_Date(
                date_key INTEGER PRIMARY KEY,
                full_date TEXT
            );
            CREATE TABLE Dim_InvestigationStatus(
                investigation_status_key INTEGER PRIMARY KEY,
                investigation_type_name TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE Fact_Investigations(
                investigation_key INTEGER PRIMARY KEY,
                investigation_status_key INTEGER NOT NULL,
                status TEXT NOT NULL,
                open_date_key INTEGER NOT NULL,
                close_date_key INTEGER,
                duration_days INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (-1, '1900-01-01'),
                (20200101, '2020-01-01'),
                (20200111, '2020-01-11'),
                (20200121, '2020-01-21'),
                (20200131, '2020-01-31'),
                (20200201, 'invalid-date');
            INSERT INTO Dim_InvestigationStatus VALUES
                (1, 'Preliminary Evaluation', 'CLOSED'),
                (2, 'Preliminary Evaluation', 'OPEN');
            INSERT INTO Fact_Investigations VALUES
                (1, 1, 'CLOSED', 20200101, 20200111, 10),
                (2, 1, 'CLOSED', 20200101, 20200121, 20),
                (3, 2, 'OPEN', 20200101, -1, NULL),
                (4, 2, 'OPEN', 20200101, 20200111, 10),
                (5, 1, 'CLOSED', -1, 20200111, NULL),
                (6, 1, 'CLOSED', 20200121, 20200111, -10),
                (7, 1, 'CLOSED', 20200201, 20200131, 5),
                (8, 1, 'CLOSED', 20200101, 20200111, 99);
            """
        )
        try:
            durations = closed_investigation_durations(conn)

            self.assertEqual(len(durations), 1)
            self.assertEqual(
                durations.loc[0, "investigation_type_name"],
                "Preliminary Evaluation",
            )
            self.assertEqual(durations.loc[0, "avg_duration_days"], 15.0)
        finally:
            conn.close()

    def test_anomaly_velocity_uses_adjacent_calendar_year_counts(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """
            CREATE TABLE Dim_Date(
                date_key INTEGER PRIMARY KEY,
                year INTEGER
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
                date_key INTEGER NOT NULL,
                vehicle_key INTEGER NOT NULL,
                component_key INTEGER NOT NULL,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER,
                geography_key INTEGER
            );
            CREATE TABLE Fact_Recalls(
                recall_key INTEGER PRIMARY KEY,
                vehicle_key INTEGER,
                component_key INTEGER,
                campno TEXT
            );
            INSERT INTO Dim_Date VALUES
                (20200101, 2020),
                (20210101, 2021),
                (20220101, 2022);
            INSERT INTO Dim_Vehicle VALUES
                (1, 'MAKE A', 'MODEL A', 2020),
                (2, 'MAKE B', 'MODEL B', 2021);
            INSERT INTO Dim_Component VALUES
                (1, 'AIR BAGS', 'CRITICAL');
            """
        )
        complaint_rows = []
        key = 1
        for date_key, vehicle_key, count in [
            (20200101, 1, 2),
            (20210101, 1, 4),
            (20200101, 2, 1),
            (20220101, 2, 3),
        ]:
            for _ in range(count):
                complaint_rows.append(
                    (key, date_key, vehicle_key, 1, 0, 0, 0, 0, 1)
                )
                key += 1
        conn.executemany(
            "INSERT INTO Fact_Complaints VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            complaint_rows,
        )
        try:
            signals = SafetyAnomalyDetector(conn).detect_safety_signals(
                min_complaints=1
            )
            make_a_2021 = signals[
                (signals["make"] == "MAKE A") & (signals["complaint_year"] == 2021)
            ].iloc[0]
            make_b_2022 = signals[
                (signals["make"] == "MAKE B") & (signals["complaint_year"] == 2022)
            ].iloc[0]

            self.assertEqual(make_a_2021["previous_period_complaints"], 2)
            self.assertEqual(make_a_2021["complaint_change"], 2)
            self.assertEqual(make_a_2021["complaint_change_pct"], 100.0)
            self.assertEqual(make_a_2021["velocity_status"], "COMPARABLE")

            self.assertEqual(make_b_2022["previous_period_complaints"], 0)
            self.assertEqual(make_b_2022["complaint_change"], 3)
            self.assertTrue(
                pd_isna(make_b_2022["complaint_change_pct"])
            )
            self.assertEqual(
                make_b_2022["velocity_status"], "ZERO_PREVIOUS_PERIOD"
            )
        finally:
            conn.close()

    def test_missing_previous_period_is_explicit(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Dim_Vehicle(
                vehicle_key INTEGER PRIMARY KEY, make TEXT, model TEXT, model_year INTEGER
            );
            CREATE TABLE Dim_Component(
                component_key INTEGER PRIMARY KEY, system_category TEXT, severity_tier TEXT
            );
            CREATE TABLE Fact_Complaints(
                complaint_key INTEGER PRIMARY KEY, date_key INTEGER, vehicle_key INTEGER,
                component_key INTEGER, crash_flag INTEGER, fire_flag INTEGER,
                injured_count INTEGER, death_count INTEGER, geography_key INTEGER
            );
            CREATE TABLE Fact_Recalls(
                recall_key INTEGER PRIMARY KEY, vehicle_key INTEGER, component_key INTEGER,
                campno TEXT
            );
            INSERT INTO Dim_Date VALUES (20200101, 2020);
            INSERT INTO Dim_Vehicle VALUES (1, 'MAKE A', 'MODEL A', 2020);
            INSERT INTO Dim_Component VALUES (1, 'AIR BAGS', 'CRITICAL');
            INSERT INTO Fact_Complaints VALUES
                (1, 20200101, 1, 1, 0, 0, 0, 0, 1);
            """
        )
        try:
            signals = SafetyAnomalyDetector(conn).detect_safety_signals(
                min_complaints=1
            )

            self.assertEqual(len(signals), 1)
            self.assertEqual(
                signals.loc[0, "velocity_status"], "MISSING_PREVIOUS_PERIOD"
            )
            self.assertTrue(pd_isna(signals.loc[0, "complaint_change"]))
            self.assertTrue(pd_isna(signals.loc[0, "complaint_z_score"]))
            self.assertEqual(signals.loc[0, "urgency_tier"], "INSUFFICIENT HISTORY")
        finally:
            conn.close()

    def test_negative_high_z_score_is_not_classified_as_increase(self):
        group_counts = [
            (f"BASE {index}", 200, 100) for index in range(9)
        ] + [("TARGET", 200, 150)]
        signals = self._detect_annual_changes(group_counts)
        target = signals.loc[
            (signals["make"] == "TARGET") & (signals["complaint_year"] == 2021)
        ].iloc[0]

        self.assertGreaterEqual(target["complaint_z_score"], 2.5)
        self.assertEqual(target["complaint_change"], -50)
        self.assertNotEqual(
            target["safety_signal_type"],
            "STATISTICAL YEAR-OVER-YEAR COMPLAINT INCREASE",
        )
        self.assertNotEqual(target["urgency_tier"], "HIGH ANOMALY")
        self.assertNotIn("increased", target["explainable_rationale"].lower())
        self.assertIn(
            "No elevated annual complaint increase",
            target["explainable_rationale"],
        )

    def test_positive_high_z_score_is_classified_as_increase(self):
        group_counts = [
            (f"BASE {index}", 100, 90) for index in range(9)
        ] + [("TARGET", 50, 100)]
        signals = self._detect_annual_changes(group_counts)
        target = signals.loc[
            (signals["make"] == "TARGET") & (signals["complaint_year"] == 2021)
        ].iloc[0]

        self.assertGreaterEqual(target["complaint_z_score"], 2.5)
        self.assertEqual(target["complaint_change"], 50)
        self.assertEqual(
            target["safety_signal_type"],
            "STATISTICAL YEAR-OVER-YEAR COMPLAINT INCREASE",
        )
        self.assertEqual(target["urgency_tier"], "HIGH ANOMALY")
        self.assertIn("increased by 50", target["explainable_rationale"])

    def test_zero_change_is_not_described_as_increase_or_decrease(self):
        group_counts = [
            (f"BASE {index}", 100, 90) for index in range(9)
        ] + [("TARGET", 10, 10)]
        signals = self._detect_annual_changes(group_counts)
        target = signals.loc[
            (signals["make"] == "TARGET") & (signals["complaint_year"] == 2021)
        ].iloc[0]

        self.assertGreaterEqual(target["complaint_z_score"], 2.5)
        self.assertEqual(target["complaint_change"], 0)
        self.assertNotEqual(
            target["safety_signal_type"],
            "STATISTICAL YEAR-OVER-YEAR COMPLAINT INCREASE",
        )
        self.assertNotIn("increased", target["explainable_rationale"].lower())
        self.assertNotIn("decreased", target["explainable_rationale"].lower())

    def test_negative_change_below_threshold_is_not_classified_as_increase(self):
        signals = self._detect_annual_changes(
            [(f"GROUP {index}", 100, 90) for index in range(10)]
        )
        target = signals.loc[
            (signals["make"] == "GROUP 0") & (signals["complaint_year"] == 2021)
        ].iloc[0]

        self.assertLess(target["complaint_z_score"], 2.5)
        self.assertEqual(target["complaint_change"], -10)
        self.assertNotEqual(
            target["safety_signal_type"],
            "STATISTICAL YEAR-OVER-YEAR COMPLAINT INCREASE",
        )
        self.assertNotIn("increased", target["explainable_rationale"].lower())

    def test_empty_anomaly_results_have_stable_columns_and_summary(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Dim_Vehicle(
                vehicle_key INTEGER PRIMARY KEY, make TEXT, model TEXT, model_year INTEGER
            );
            CREATE TABLE Dim_Component(
                component_key INTEGER PRIMARY KEY, system_category TEXT, severity_tier TEXT
            );
            CREATE TABLE Fact_Complaints(
                complaint_key INTEGER PRIMARY KEY, date_key INTEGER, vehicle_key INTEGER,
                component_key INTEGER, crash_flag INTEGER, fire_flag INTEGER,
                injured_count INTEGER, death_count INTEGER, geography_key INTEGER
            );
            CREATE TABLE Fact_Recalls(
                recall_key INTEGER PRIMARY KEY, vehicle_key INTEGER, component_key INTEGER,
                campno TEXT
            );
            """
        )
        try:
            detector = SafetyAnomalyDetector(conn)
            signals = detector.detect_safety_signals()
            summary = detector.get_signal_summary()

            self.assertTrue(signals.empty)
            self.assertEqual(list(signals.columns), ANOMALY_RESULT_COLUMNS)
            self.assertEqual(
                summary,
                {
                    "total_signals_flagged": 0,
                    "critical_unaddressed_clusters": 0,
                    "statistical_velocity_spikes": 0,
                    "elevated_hazard_clusters": 0,
                    "monitored_recalls": 0,
                    "insufficient_history_clusters": 0,
                },
            )
        finally:
            conn.close()


def pd_isna(value):
    return value is None or value != value


if __name__ == "__main__":
    unittest.main(verbosity=2)
