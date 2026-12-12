"""Focused tests for warehouse KPI grains using isolated SQLite fixtures."""

import sqlite3
import unittest


class TestKpiContracts(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript(
            """
            CREATE TABLE Fact_Recalls (
                recall_key INTEGER PRIMARY KEY,
                campno TEXT NOT NULL,
                potentially_affected INTEGER,
                do_not_drive_flag INTEGER,
                park_outside_flag INTEGER
            );
            CREATE TABLE Fact_Investigations (
                investigation_key INTEGER PRIMARY KEY,
                nvs_id TEXT NOT NULL,
                campno TEXT
            );
            CREATE TABLE Dim_Component (
                component_key INTEGER PRIMARY KEY,
                system_category TEXT NOT NULL
            );
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                component_key INTEGER NOT NULL,
                crash_flag INTEGER,
                FOREIGN KEY (component_key) REFERENCES Dim_Component(component_key)
            );

            INSERT INTO Fact_Recalls VALUES
                (1, 'C001', 100, 1, 0),
                (2, 'C001', 100, 1, 0),
                (3, 'C001', 150, 0, 1),
                (4, 'C002', 20, 1, 0),
                (5, 'C003', 5, NULL, NULL);

            INSERT INTO Fact_Investigations VALUES
                (1, 'NVS001', 'C001'),
                (2, 'NVS001', 'C001'),
                (3, 'NVS002', 'C002'),
                (4, 'NVS003', NULL);

            INSERT INTO Dim_Component VALUES
                (1, 'AIR BAGS'),
                (2, 'SERVICE BRAKES');

            INSERT INTO Fact_Complaints VALUES
                (1, 1, 1),
                (2, 1, 0),
                (3, 1, NULL),
                (4, 1, 1),
                (5, 2, 1);
            """
        )

    def tearDown(self):
        self.connection.close()

    def test_recall_rows_are_not_distinct_campaigns(self):
        row_count, campaign_count = self.connection.execute(
            "SELECT COUNT(*), COUNT(DISTINCT campno) FROM Fact_Recalls"
        ).fetchone()

        self.assertEqual(row_count, 5)
        self.assertEqual(campaign_count, 3)

    def test_campaign_units_use_maximum_once_per_campaign(self):
        units = self.connection.execute(
            """
            SELECT SUM(campaign_units)
            FROM (
                SELECT campno, MAX(potentially_affected) AS campaign_units
                FROM Fact_Recalls
                GROUP BY campno
            )
            """
        ).fetchone()[0]

        self.assertEqual(units, 175)

    def test_advisory_counts_deduplicate_campaigns_and_ignore_null_flags(self):
        dnd_campaigns, park_outside_campaigns, dnd_rows = self.connection.execute(
            """
            SELECT
                COUNT(DISTINCT CASE WHEN do_not_drive_flag = 1 THEN campno END),
                COUNT(DISTINCT CASE WHEN park_outside_flag = 1 THEN campno END),
                SUM(CASE WHEN do_not_drive_flag = 1 THEN 1 ELSE 0 END)
            FROM Fact_Recalls
            """
        ).fetchone()

        self.assertEqual(dnd_campaigns, 2)
        self.assertEqual(park_outside_campaigns, 1)
        self.assertEqual(dnd_rows, 3)

    def test_investigation_rows_are_not_distinct_nvs_ids(self):
        row_count, nvs_id_count = self.connection.execute(
            "SELECT COUNT(*), COUNT(DISTINCT nvs_id) FROM Fact_Investigations"
        ).fetchone()

        self.assertEqual(row_count, 4)
        self.assertEqual(nvs_id_count, 3)

    def test_airbag_crash_incidence_uses_complaint_rows_as_denominator(self):
        complaint_count, crash_count, incidence_pct = self.connection.execute(
            """
            SELECT
                COUNT(*),
                SUM(fc.crash_flag),
                100.0 * SUM(fc.crash_flag) / NULLIF(COUNT(*), 0)
            FROM Fact_Complaints fc
            JOIN Dim_Component dc ON dc.component_key = fc.component_key
            WHERE dc.system_category = 'AIR BAGS'
            """
        ).fetchone()

        self.assertEqual(complaint_count, 4)
        self.assertEqual(crash_count, 2)
        self.assertEqual(incidence_pct, 50.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
