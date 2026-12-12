"""Focused tests for dashboard query grains and presentation inputs."""

import sqlite3
import unittest
from pathlib import Path

import pandas as pd

from analytics.dashboard_queries import (
    closed_investigation_durations,
    communication_record_explorer,
    communication_source_periods,
    communication_summary,
    component_severity_metrics,
    complaint_coverage_overlap,
    complaint_crash_incidence_percent,
    complaint_record_explorer,
    executive_complaint_metrics,
    executive_complaint_trend_metrics,
    executive_investigation_metrics,
    executive_recall_metrics,
    executive_manufacturer_metrics,
    format_binary_observation,
    format_nullable_count,
    format_observed_sum,
    investigation_summary_metrics,
    investigation_record_explorer,
    recall_campaign_summary,
)


class TestDashboardQueryAggregationGrains(unittest.TestCase):
    def test_investigation_rows_and_distinct_nvs_ids_are_separate_grains(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_InvestigationStatus (
                investigation_status_key INTEGER PRIMARY KEY,
                investigation_type_code TEXT,
                investigation_type_name TEXT,
                status TEXT
            );
            CREATE TABLE Fact_Investigations (
                investigation_key INTEGER PRIMARY KEY,
                investigation_status_key INTEGER,
                nvs_id TEXT,
                duration_days INTEGER
            );
            CREATE TABLE Bridge_InvestigationRecall (investigation_key INTEGER);
            INSERT INTO Dim_InvestigationStatus VALUES
                (1, 'PE', 'Preliminary Evaluation', 'OPEN'),
                (2, 'PE', 'Preliminary Evaluation', 'CLOSED');
            INSERT INTO Fact_Investigations VALUES
                (1, 1, 'NVS-1', NULL),
                (2, 1, 'NVS-1', NULL),
                (3, 1, 'NVS-2', NULL),
                (4, 2, 'NVS-1', 10);
            CREATE VIEW vw_investigation_analytics AS
            SELECT
                dis.investigation_type_code,
                dis.investigation_type_name,
                dis.status,
                COUNT(fi.investigation_key) AS investigation_rows,
                COUNT(DISTINCT fi.nvs_id) AS distinct_investigations,
                ROUND(AVG(fi.duration_days), 1) AS avg_duration_days,
                SUM(
                    CASE WHEN EXISTS (
                        SELECT 1
                        FROM Bridge_InvestigationRecall bir
                        WHERE bir.investigation_key = fi.investigation_key
                    ) THEN 1 ELSE 0 END
                ) AS matched_to_recall_rows
            FROM Fact_Investigations fi
            JOIN Dim_InvestigationStatus dis
                ON fi.investigation_status_key = dis.investigation_status_key
            GROUP BY
                dis.investigation_type_code,
                dis.investigation_type_name,
                dis.status;
            """
        )

        summary = investigation_summary_metrics(conn).set_index("status")

        self.assertEqual(
            int(summary.loc["OPEN", "Investigation Source Rows"]), 3
        )
        self.assertEqual(
            int(summary.loc["OPEN", "Distinct NVS IDs (within type/status)"]), 2
        )
        self.assertEqual(
            int(summary.loc["CLOSED", "Investigation Source Rows"]), 1
        )
        self.assertEqual(
            int(summary.loc["CLOSED", "Distinct NVS IDs (within type/status)"]), 1
        )

    def test_component_plot_labels_include_severity_and_counts_are_complaint_rows(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Dim_Component (
                component_key INTEGER PRIMARY KEY,
                system_category TEXT,
                severity_tier TEXT
            );
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                component_key INTEGER,
                date_key INTEGER,
                crash_flag INTEGER,
                vehicle_key INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (1, 2020), (2, 2021);
            INSERT INTO Dim_Component VALUES
                (1, 'BRAKES', 'HIGH'),
                (2, 'BRAKES', 'CRITICAL'),
                (3, 'AIR BAGS', 'HIGH'),
                (4, NULL, NULL);
            INSERT INTO Fact_Complaints VALUES
                (1, 1, 1, 1, 10),
                (2, 1, 2, 0, 10),
                (3, 2, 1, 1, 10),
                (4, 3, 1, 0, 20),
                (5, 4, 2, 0, 30);
            """
        )

        metrics = component_severity_metrics(conn, 2020, 2021).set_index(
            "component_label"
        )

        self.assertEqual(
            set(metrics.index),
            {
                "BRAKES / HIGH",
                "BRAKES / CRITICAL",
                "AIR BAGS / HIGH",
                "Unknown / Unspecified",
            },
        )
        self.assertEqual(int(metrics.loc["BRAKES / HIGH", "complaint_count"]), 2)
        self.assertEqual(int(metrics.loc["BRAKES / CRITICAL", "complaint_count"]), 1)
        self.assertEqual(
            int(metrics["complaint_count"].sum()), 5
        )
        self.assertEqual(int(metrics.loc["BRAKES / HIGH", "crash_count"]), 1)

    def test_recall_summary_labels_estimates_and_counts_model_year_configurations(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Dim_Vehicle (
                vehicle_key INTEGER PRIMARY KEY,
                make TEXT,
                model TEXT,
                model_year INTEGER
            );
            CREATE TABLE Dim_Manufacturer (
                manufacturer_key INTEGER PRIMARY KEY,
                normalized_mfr TEXT
            );
            CREATE TABLE Fact_Recalls (
                recall_key INTEGER PRIMARY KEY,
                recall_date_key INTEGER,
                campno TEXT,
                vehicle_key INTEGER,
                manufacturer_key INTEGER,
                potentially_affected INTEGER,
                do_not_drive_flag INTEGER,
                park_outside_flag INTEGER,
                defect_description TEXT
            );
            INSERT INTO Dim_Date VALUES
                (20200101, 2020), (20210101, 2021);
            INSERT INTO Dim_Vehicle VALUES
                (1, 'MAKE A', 'MODEL X', 2020),
                (2, 'MAKE A', 'MODEL X', 2021);
            INSERT INTO Dim_Manufacturer VALUES (1, 'MAKE A');
            INSERT INTO Fact_Recalls VALUES
                (1, 20200101, 'C-100', 1, 1, 100, 0, 0, 'Description A'),
                (2, 20200101, 'C-100', 2, 1, 300, 1, 0, 'Description B'),
                (3, 20210101, 'C-100', 2, 1, 250, 0, 1, 'Description B'),
                (4, 20200101, 'C-200', 1, 1, 50, 0, 0, 'Description C');
            """
        )

        campaigns = recall_campaign_summary(conn)

        self.assertEqual(len(campaigns), 2)
        campaign = campaigns.set_index("Campaign No").loc["C-100"]
        self.assertEqual(campaign.name, "C-100")
        self.assertEqual(
            campaign["Potentially Affected Units (Estimate)"], 300
        )
        self.assertEqual(
            campaign["Distinct Make/Model/Model-Year Configurations"], 2
        )
        self.assertEqual(campaign["Do Not Drive"], 1)

        selected_2020 = executive_recall_metrics(conn, 2020, 2020).iloc[0]
        selected_2021 = executive_recall_metrics(conn, 2021, 2021).iloc[0]
        self.assertEqual(selected_2020["campaigns"], 2)
        self.assertEqual(selected_2020["fleet_units"], 350)
        self.assertEqual(selected_2021["campaigns"], 1)
        self.assertEqual(selected_2021["fleet_units"], 250)
        self.assertEqual(
            set(recall_campaign_summary(conn, "C-200")["Campaign No"]), {"C-200"}
        )
        self.assertEqual(
            set(recall_campaign_summary(conn, "Description B")["Campaign No"]),
            {"C-100"},
        )

    def test_closed_duration_query_excludes_open_invalid_and_inconsistent_rows(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, full_date TEXT);
            CREATE TABLE Dim_InvestigationStatus (
                investigation_status_key INTEGER PRIMARY KEY,
                investigation_type_name TEXT,
                status TEXT
            );
            CREATE TABLE Fact_Investigations (
                investigation_key INTEGER PRIMARY KEY,
                investigation_status_key INTEGER,
                status TEXT,
                open_date_key INTEGER,
                close_date_key INTEGER,
                duration_days INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (20200101, '2020-01-01'),
                (20200111, '2020-01-11'),
                (20200121, '2020-01-21'),
                (20200201, 'not-a-date');
            INSERT INTO Dim_InvestigationStatus VALUES
                (1, 'Preliminary Evaluation', 'CLOSED'),
                (2, 'Preliminary Evaluation', 'OPEN');
            INSERT INTO Fact_Investigations VALUES
                (1, 1, 'CLOSED', 20200101, 20200111, 10),
                (2, 2, 'OPEN', 20200101, 20200111, 10),
                (3, 1, 'CLOSED', 20200121, 20200111, -10),
                (4, 1, 'CLOSED', 20200101, 20200111, 9),
                (5, 1, 'CLOSED', 20200201, 20200111, 0);
            """
        )

        durations = closed_investigation_durations(conn)

        self.assertEqual(len(durations), 1)
        self.assertEqual(durations.loc[0, "avg_duration_days"], 10.0)


class TestDashboardFilterScopes(unittest.TestCase):
    def test_complaint_metrics_respect_year_boundaries_and_empty_results(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                date_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (1, 2014), (2, 2015), (3, 2024), (4, 2025);
            INSERT INTO Fact_Complaints VALUES
                (1, 1, 1, 0, 1, 0),
                (2, 2, 0, 1, 0, 0),
                (3, 3, 1, 0, 2, 1),
                (4, 4, 0, 0, 0, 0);
            """
        )

        self.assertIsNone(complaint_coverage_overlap(1995, 2014))
        self.assertEqual(complaint_coverage_overlap(2014, 2016), (2015, 2016))
        self.assertEqual(complaint_coverage_overlap(2018, 2020), (2018, 2020))

        core = executive_complaint_metrics(conn, 2015, 2024).iloc[0]
        self.assertEqual(core["total_complaints"], 2)
        self.assertEqual(core["total_crashes"], 1)
        self.assertEqual(core["crash_observations"], 2)
        self.assertEqual(core["total_injuries"], 2)
        self.assertEqual(core["injury_observations"], 2)
        self.assertEqual(core["total_deaths"], 1)
        self.assertEqual(core["death_observations"], 2)
        self.assertEqual(complaint_crash_incidence_percent(core), 50.0)

        partial_overlap = executive_complaint_metrics(conn, 2014, 2016).iloc[0]
        before_coverage = executive_complaint_metrics(conn, 1995, 2014).iloc[0]
        outside_loaded_rows = executive_complaint_metrics(conn, 2026, 2026).iloc[0]
        self.assertEqual(partial_overlap["total_complaints"], 1)
        self.assertEqual(before_coverage["total_complaints"], 0)
        self.assertEqual(outside_loaded_rows["total_complaints"], 0)
        self.assertTrue(pd.isna(outside_loaded_rows["total_crashes"]))
        self.assertEqual(outside_loaded_rows["crash_observations"], 0)
        self.assertIsNone(complaint_crash_incidence_percent(outside_loaded_rows))
        partial_trend = executive_complaint_trend_metrics(conn, 2014, 2016)
        self.assertEqual(partial_trend["year"].tolist(), [2015])

    def test_complaint_metrics_distinguish_null_zero_and_mixed_observations(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                date_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER
            );
            INSERT INTO Dim_Date VALUES (1, 2020), (2, 2021), (3, 2022);
            INSERT INTO Fact_Complaints VALUES
                (1, 1, NULL, NULL, NULL, NULL),
                (2, 1, NULL, NULL, NULL, NULL),
                (3, 2, 0, 0, 0, 0),
                (4, 2, 0, 0, 0, 0),
                (5, 3, 1, NULL, NULL, 3),
                (6, 3, NULL, 0, 2, NULL);
            """
        )

        all_null = executive_complaint_metrics(conn, 2020, 2020).iloc[0]
        measured_zero = executive_complaint_metrics(conn, 2021, 2021).iloc[0]
        mixed = executive_complaint_metrics(conn, 2022, 2022).iloc[0]

        self.assertEqual(all_null["total_complaints"], 2)
        for value_column, count_column in (
            ("total_crashes", "crash_observations"),
            ("total_fires", "fire_observations"),
            ("total_injuries", "injury_observations"),
            ("total_deaths", "death_observations"),
        ):
            self.assertTrue(pd.isna(all_null[value_column]))
            self.assertEqual(all_null[count_column], 0)
            self.assertEqual(format_observed_sum(all_null[value_column], 0), "N/A")
        self.assertIsNone(complaint_crash_incidence_percent(all_null))

        self.assertEqual(measured_zero["total_crashes"], 0)
        self.assertEqual(measured_zero["crash_observations"], 2)
        self.assertEqual(format_observed_sum(measured_zero["total_crashes"], 2), "0")
        self.assertEqual(complaint_crash_incidence_percent(measured_zero), 0.0)
        self.assertEqual(format_observed_sum(measured_zero["total_injuries"], 2), "0")
        self.assertEqual(format_observed_sum(measured_zero["total_deaths"], 2), "0")

        self.assertEqual(mixed["total_complaints"], 2)
        self.assertEqual(mixed["total_crashes"], 1)
        self.assertEqual(mixed["crash_observations"], 1)
        self.assertEqual(complaint_crash_incidence_percent(mixed), 50.0)
        self.assertEqual(mixed["total_injuries"], 2)
        self.assertEqual(mixed["injury_observations"], 1)
        self.assertEqual(format_observed_sum(mixed["total_injuries"], 1), "2")
        self.assertEqual(mixed["total_deaths"], 3)
        self.assertEqual(mixed["death_observations"], 1)
        self.assertEqual(format_observed_sum(mixed["total_deaths"], 1), "3")

    def test_empty_complaint_query_within_valid_overlap_is_unavailable(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                date_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER
            );
            INSERT INTO Dim_Date VALUES
                (1, 2023), (2, 2024), (3, 2025);
            INSERT INTO Fact_Complaints VALUES
                (1, 3, 1, 0, 1, 0);
            """
        )

        selected_range = (2023, 2026)
        overlap = complaint_coverage_overlap(*selected_range)
        self.assertEqual(overlap, (2023, 2024))
        metrics = executive_complaint_metrics(conn, *selected_range).iloc[0]

        self.assertEqual(metrics["total_complaints"], 0)
        self.assertEqual(metrics["crash_observations"], 0)
        self.assertTrue(pd.isna(metrics["total_crashes"]))
        self.assertIsNone(complaint_crash_incidence_percent(metrics))
        self.assertEqual(format_observed_sum(metrics["total_injuries"], 0), "N/A")
        self.assertEqual(format_observed_sum(metrics["total_deaths"], 0), "N/A")

    def test_component_metrics_can_be_empty_when_complaint_rows_exist(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Dim_Component (
                component_key INTEGER PRIMARY KEY,
                system_category TEXT,
                severity_tier TEXT
            );
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                component_key INTEGER,
                date_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER
            );
            INSERT INTO Dim_Date VALUES (1, 2020);
            INSERT INTO Fact_Complaints VALUES (1, 99, 1, 0, 0, 0, 0);
            """
        )

        complaint_rows = executive_complaint_metrics(conn, 2020, 2020).iloc[0]
        components = component_severity_metrics(conn, 2020, 2020)

        self.assertEqual(complaint_rows["total_complaints"], 1)
        self.assertTrue(components.empty)
        self.assertIn("component_label", components.columns)

    def test_executive_investigation_metrics_filter_by_open_year_and_keep_distinct_ids(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Fact_Investigations (
                investigation_key INTEGER PRIMARY KEY,
                nvs_id TEXT,
                status TEXT,
                open_date_key INTEGER
            );
            INSERT INTO Dim_Date VALUES (1, 2020), (2, 2021);
            INSERT INTO Fact_Investigations VALUES
                (1, 'NVS-A', 'OPEN', 1),
                (2, 'NVS-A', 'CLOSED', 1),
                (3, 'NVS-B', 'OPEN', 2);
            """
        )

        selected_2020 = executive_investigation_metrics(conn, 2020, 2020).iloc[0]
        selected_2021 = executive_investigation_metrics(conn, 2021, 2021).iloc[0]
        self.assertEqual(selected_2020["total_inv"], 1)
        self.assertEqual(selected_2020["open_inv"], 1)
        self.assertEqual(selected_2021["total_inv"], 1)
        self.assertEqual(selected_2021["open_inv"], 1)

    def test_complaint_explorer_make_component_and_narrative_or_odino_search(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(
                date_key INTEGER PRIMARY KEY, full_date TEXT, year INTEGER
            );
            CREATE TABLE Dim_Vehicle (
                vehicle_key INTEGER PRIMARY KEY, make TEXT, model TEXT, model_year INTEGER
            );
            CREATE TABLE Dim_Component (
                component_key INTEGER PRIMARY KEY, system_category TEXT
            );
            CREATE TABLE Dim_Geography (
                geography_key INTEGER PRIMARY KEY, state_code TEXT
            );
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                odino TEXT,
                date_key INTEGER,
                vehicle_key INTEGER,
                component_key INTEGER,
                geography_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER,
                summary_narrative TEXT
            );
            INSERT INTO Dim_Date VALUES
                (1, '2020-01-01', 2020),
                (2, '2021-01-01', 2021),
                (3, '2022-01-01', 2022);
            INSERT INTO Dim_Vehicle VALUES
                (1, 'MAKE A', 'MODEL X', 2020),
                (2, 'MAKE B', 'MODEL Y', 2021),
                (3, 'MAKE A', 'MODEL Z', 2022);
            INSERT INTO Dim_Component VALUES
                (1, 'BRAKES'), (2, 'AIR BAGS');
            INSERT INTO Dim_Geography VALUES (1, 'AA');
            INSERT INTO Fact_Complaints VALUES
                (1, 'ODINO-1', 1, 1, 1, 1, 1, 0, 0, 0, 'brake pedal issue'),
                (2, 'ODINO-2', 2, 2, 1, 1, 0, 0, 0, NULL, 'engine stalls'),
                (3, 'ODINO-3', 3, 3, 2, 1, 0, 0, 1, 2, 'airbag warning');
            """
        )

        by_make = complaint_record_explorer(conn, make="MAKE A")
        by_component = complaint_record_explorer(conn, component_system="BRAKES")
        by_narrative = complaint_record_explorer(conn, search_term="stalls")
        by_odino = complaint_record_explorer(conn, search_term="ODINO-3")
        no_matches = complaint_record_explorer(conn, search_term="no matching record")
        selected_year = complaint_record_explorer(
            conn, start_year=2021, end_year=2021
        )

        self.assertEqual(set(by_make["ODINO"]), {"ODINO-1", "ODINO-3"})
        self.assertEqual(set(by_component["ODINO"]), {"ODINO-1", "ODINO-2"})
        self.assertEqual(set(by_narrative["ODINO"]), {"ODINO-2"})
        self.assertEqual(set(by_odino["ODINO"]), {"ODINO-3"})
        self.assertTrue(no_matches.empty)
        self.assertEqual(set(selected_year["ODINO"]), {"ODINO-2"})
        self.assertTrue(pd.isna(by_narrative.loc[0, "Deaths"]))
        self.assertEqual(by_odino.loc[0, "Deaths"], 2)

    def test_binary_observation_formatter_distinguishes_zero_from_missing(self):
        self.assertEqual(format_binary_observation(1), "Yes")
        self.assertEqual(format_binary_observation(0), "No")
        self.assertEqual(format_binary_observation(None), "Unknown")
        self.assertEqual(format_binary_observation(float("nan")), "Unknown")
        self.assertEqual(format_binary_observation(2), "Unexpected (2)")

    def test_investigation_linkage_selection_filters_only_linked_or_unmatched_rows(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Vehicle (
                vehicle_key INTEGER PRIMARY KEY, make TEXT, model TEXT, model_year INTEGER
            );
            CREATE TABLE Dim_Component (
                component_key INTEGER PRIMARY KEY, system_category TEXT
            );
            CREATE TABLE Fact_Investigations (
                investigation_key INTEGER PRIMARY KEY,
                nvs_id TEXT,
                investigation_type TEXT,
                status TEXT,
                vehicle_key INTEGER,
                component_key INTEGER,
                duration_days INTEGER,
                campno TEXT,
                subject TEXT,
                open_date_key INTEGER
            );
            CREATE TABLE Bridge_InvestigationRecall (investigation_key INTEGER);
            INSERT INTO Dim_Vehicle VALUES
                (1, 'MAKE A', 'MODEL X', 2020), (2, 'MAKE B', 'MODEL Y', 2021);
            INSERT INTO Dim_Component VALUES (1, 'BRAKES');
            INSERT INTO Fact_Investigations VALUES
                (1, 'NVS-1', 'PE', 'OPEN', 1, 1, NULL, NULL, 'open subject', 20200101),
                (2, 'NVS-2', 'PE', 'CLOSED', 2, 1, 10, 'C-1', 'closed subject', 20210101);
            INSERT INTO Bridge_InvestigationRecall VALUES (2);
            """
        )

        all_rows = investigation_record_explorer(conn, "All")
        linked_rows = investigation_record_explorer(
            conn, "Directly Linked to Fact_Recalls"
        )
        unmatched_rows = investigation_record_explorer(conn, "Unmatched / No Recall")

        self.assertEqual(set(all_rows["NVS ID"]), {"NVS-1", "NVS-2"})
        self.assertEqual(set(all_rows["Status"]), {"OPEN", "CLOSED"})
        self.assertEqual(set(linked_rows["NVS ID"]), {"NVS-2"})
        self.assertEqual(set(unmatched_rows["NVS ID"]), {"NVS-1"})
        with self.assertRaises(ValueError):
            investigation_record_explorer(conn, "Unsupported")

    def test_communications_source_period_make_and_keyword_filters(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_CommunicationType (
                communication_type_key INTEGER PRIMARY KEY,
                source_period TEXT,
                document_category TEXT
            );
            CREATE TABLE Dim_Vehicle (
                vehicle_key INTEGER PRIMARY KEY, make TEXT, model TEXT, model_year INTEGER
            );
            CREATE TABLE Dim_Manufacturer (
                manufacturer_key INTEGER PRIMARY KEY, normalized_mfr TEXT
            );
            CREATE TABLE Fact_Communications (
                communication_key INTEGER PRIMARY KEY,
                tsb_id TEXT,
                vehicle_key INTEGER,
                manufacturer_key INTEGER,
                communication_type_key INTEGER,
                source_period TEXT,
                summary_text TEXT
            );
            INSERT INTO Dim_CommunicationType VALUES
                (1, '2015-2019', 'TSB'),
                (2, '2020-2024', 'TSB'),
                (3, '2025-2026', 'TSB');
            INSERT INTO Dim_Vehicle VALUES
                (1, 'MAKE A', 'MODEL X', 2018),
                (2, 'MAKE A', 'MODEL X', 2021),
                (3, 'MAKE B', 'MODEL Y', 2022),
                (4, 'MAKE B', 'MODEL Y', 2025);
            INSERT INTO Dim_Manufacturer VALUES
                (1, 'MAKE A'), (2, 'MAKE B');
            INSERT INTO Fact_Communications VALUES
                (1, 'TSB-1', 1, 1, 1, '2015-2019', 'Brake system notice'),
                (2, 'TSB-2', 2, 1, 2, '2020-2024', 'Engine system notice'),
                (3, 'TSB-3', 3, 2, 2, '2020-2024', 'Brake pedal notice'),
                (4, 'TSB-4', 4, 2, 3, '2025-2026', 'Brake warning notice');
            CREATE VIEW vw_communication_analysis AS
            SELECT dct.source_period,
                   dct.document_category,
                   dm.normalized_mfr AS manufacturer_group,
                   COUNT(fc.communication_key) AS communication_count
            FROM Fact_Communications fc
            JOIN Dim_CommunicationType dct
                ON fc.communication_type_key = dct.communication_type_key
            JOIN Dim_Manufacturer dm
                ON fc.manufacturer_key = dm.manufacturer_key
            GROUP BY dct.source_period, dct.document_category, dm.normalized_mfr;
            """
        )

        self.assertEqual(
            communication_source_periods(conn),
            ["2015-2019", "2020-2024", "2025-2026"],
        )
        all_periods = communication_summary(conn)
        selected_period = communication_summary(conn, "2020-2024")
        self.assertEqual(set(all_periods["source_period"]), {
            "2015-2019", "2020-2024", "2025-2026"
        })
        self.assertEqual(set(selected_period["source_period"]), {"2020-2024"})
        self.assertEqual(int(selected_period["bulletins"].sum()), 2)

        keyword_rows = communication_record_explorer(conn, search_term="engine")
        make_rows = communication_record_explorer(
            conn, search_term="brake", make="make b"
        )
        period_rows = communication_record_explorer(
            conn, search_term="brake", source_period="2020-2024"
        )
        self.assertEqual(set(keyword_rows["TSB ID"]), {"TSB-2"})
        self.assertEqual(set(make_rows["TSB ID"]), {"TSB-3", "TSB-4"})
        self.assertEqual(set(period_rows["TSB ID"]), {"TSB-3"})


class TestNullableExecutiveAggregations(unittest.TestCase):
    def test_manufacturer_crash_aggregates_preserve_null_zero_and_observed_values(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Date(date_key INTEGER PRIMARY KEY, year INTEGER);
            CREATE TABLE Dim_Manufacturer (
                manufacturer_key INTEGER PRIMARY KEY,
                normalized_mfr TEXT
            );
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                manufacturer_key INTEGER,
                date_key INTEGER,
                crash_flag INTEGER
            );
            INSERT INTO Dim_Date VALUES (1, 2020), (2, 2021);
            INSERT INTO Dim_Manufacturer VALUES
                (1, 'ALL NULL'),
                (2, 'ALL ZERO'),
                (3, 'POSITIVE'),
                (4, 'MIXED');
            INSERT INTO Fact_Complaints VALUES
                (1, 1, 1, NULL),
                (2, 1, 1, NULL),
                (3, 1, 2, 1),
                (4, 2, 1, 0),
                (5, 2, 1, 0),
                (6, 3, 1, 1),
                (7, 3, 1, 1),
                (8, 4, 1, NULL),
                (9, 4, 1, 0),
                (10, 4, 1, 1);
            """
        )

        metrics = executive_manufacturer_metrics(conn, 2020, 2020).set_index(
            "manufacturer_group"
        )

        self.assertEqual(metrics.loc["ALL NULL", "total_complaints"], 2)
        self.assertTrue(pd.isna(metrics.loc["ALL NULL", "total_crashes"]))
        self.assertEqual(metrics.loc["ALL NULL", "crash_observations"], 0)
        self.assertEqual(
            format_observed_sum(
                metrics.loc["ALL NULL", "total_crashes"],
                int(metrics.loc["ALL NULL", "crash_observations"]),
            ),
            "N/A",
        )

        self.assertEqual(metrics.loc["ALL ZERO", "total_complaints"], 2)
        self.assertEqual(metrics.loc["ALL ZERO", "total_crashes"], 0)
        self.assertEqual(metrics.loc["ALL ZERO", "crash_observations"], 2)
        self.assertEqual(
            format_observed_sum(
                metrics.loc["ALL ZERO", "total_crashes"],
                int(metrics.loc["ALL ZERO", "crash_observations"]),
            ),
            "0",
        )

        self.assertEqual(metrics.loc["POSITIVE", "total_crashes"], 2)
        self.assertEqual(metrics.loc["POSITIVE", "crash_observations"], 2)
        self.assertEqual(
            format_observed_sum(
                metrics.loc["POSITIVE", "total_crashes"],
                int(metrics.loc["POSITIVE", "crash_observations"]),
            ),
            "2",
        )

        self.assertEqual(metrics.loc["MIXED", "total_complaints"], 3)
        self.assertEqual(metrics.loc["MIXED", "total_crashes"], 1)
        self.assertEqual(metrics.loc["MIXED", "crash_observations"], 2)
        self.assertEqual(
            format_observed_sum(
                metrics.loc["MIXED", "total_crashes"],
                int(metrics.loc["MIXED", "crash_observations"]),
            ),
            "1",
        )

    def test_nullable_count_formatter_is_used_for_cross_domain_crash_display(self):
        displayed = pd.Series([None, 0, 1234]).map(format_nullable_count)

        self.assertEqual(displayed.tolist(), ["N/A", "0", "1,234"])

    def test_executive_view_preserves_nullable_complaint_sums_in_both_sql_files(self):
        project_root = Path(__file__).resolve().parents[1]
        view_paths = {
            "sqlite": project_root / "sql" / "03_views_analytics.sql",
            "postgres": project_root / "sql" / "03_views_postgres.sql",
        }
        view_definitions = {}
        for backend, path in view_paths.items():
            sql = path.read_text(encoding="utf-8")
            start = sql.index("CREATE VIEW vw_executive_safety_kpis AS")
            end = sql.index(";", start) + 1
            view_definitions[backend] = sql[start:end]

        nullable_measures = (
            "total_crashes",
            "total_fires",
            "total_injuries",
            "total_deaths",
        )
        for measure in nullable_measures:
            expression = rf"SUM\(c\.{measure}\)\s+AS\s+{measure}"
            self.assertRegex(view_definitions["sqlite"], expression)
            self.assertRegex(view_definitions["postgres"], expression)
            self.assertNotRegex(
                view_definitions["sqlite"],
                rf"COALESCE\s*\(\s*SUM\(c\.{measure}\)",
            )
            self.assertNotRegex(
                view_definitions["postgres"],
                rf"COALESCE\s*\(\s*SUM\(c\.{measure}\)",
            )

        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.executescript(
            """
            CREATE TABLE Dim_Manufacturer (
                manufacturer_key INTEGER PRIMARY KEY,
                normalized_mfr TEXT
            );
            CREATE TABLE Fact_Complaints (
                complaint_key INTEGER PRIMARY KEY,
                manufacturer_key INTEGER,
                crash_flag INTEGER,
                fire_flag INTEGER,
                injured_count INTEGER,
                death_count INTEGER
            );
            CREATE TABLE Fact_Recalls (
                manufacturer_key INTEGER,
                campno TEXT,
                potentially_affected INTEGER
            );
            CREATE TABLE Fact_Investigations (
                manufacturer_key INTEGER,
                nvs_id TEXT
            );
            CREATE TABLE Fact_Communications (manufacturer_key INTEGER);
            INSERT INTO Dim_Manufacturer VALUES
                (1, 'ALL NULL'), (2, 'ALL ZERO'), (3, 'POSITIVE'), (4, 'MIXED');
            INSERT INTO Fact_Complaints VALUES
                (1, 1, NULL, NULL, NULL, NULL),
                (2, 1, NULL, NULL, NULL, NULL),
                (3, 2, 0, 0, 0, 0),
                (4, 2, 0, 0, 0, 0),
                (5, 3, 1, 1, 2, 1),
                (6, 3, 1, 0, 1, 1),
                (7, 4, NULL, NULL, NULL, NULL),
                (8, 4, 0, 0, 0, 0),
                (9, 4, 1, 1, 2, 1);
            """
        )
        conn.execute(view_definitions["sqlite"])

        results = pd.read_sql_query(
            "SELECT * FROM vw_executive_safety_kpis", conn
        ).set_index("manufacturer_group")
        for measure in nullable_measures:
            self.assertTrue(pd.isna(results.loc["ALL NULL", measure]))
            self.assertEqual(results.loc["ALL ZERO", measure], 0)
        self.assertEqual(results.loc["ALL NULL", "total_complaints"], 2)
        self.assertEqual(results.loc["POSITIVE", "total_crashes"], 2)
        self.assertEqual(results.loc["MIXED", "total_crashes"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
