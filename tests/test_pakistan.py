"""Business-grain, source reconciliation, read-only, and dashboard regression tests."""

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
from pakistan import build as b
from pakistan import queries as q
from pakistan.export import export


class TestPakistanNormalization(unittest.TestCase):
    def test_fiscal_chart_labels_are_categories_not_calendar_dates(self):
        import plotly.express as px
        from dashboard.pakistan_app import chart

        frame = pd.DataFrame(
            {"fiscal_year": ["2011-12", "2012-13"], "accidents": [10, 20]}
        )
        figure = px.line(
            frame, x="fiscal_year", y="accidents", labels={"fiscal_year": "Fiscal year"}
        )
        with patch("dashboard.pakistan_app.st.plotly_chart"):
            chart(figure)
        self.assertEqual(figure.layout.xaxis.type, "category")

    def test_pkr_units_and_missing_prices(self):
        self.assertEqual(b.price("PKR 27.95 lacs"), 2795000)
        self.assertEqual(b.price("PKR 1.2 crore"), 12000000)
        self.assertEqual(b.price(380000), 380000)
        for value in ["Call for price", "", None, 0, "-500"]:
            self.assertIsNone(b.price(value))

    def test_zero_is_observed_but_missing_is_not(self):
        self.assertEqual(b.number("0"), 0)
        self.assertIsNone(b.number("-"))
        self.assertTrue(pd.isna(q.observed_sum(pd.Series([None, None], dtype=float))))
        self.assertEqual(q.observed_sum(pd.Series([0, None])), 0)

    def test_fatal_share_is_weighted_and_empty_is_unavailable(self):
        frame = pd.DataFrame({"accidents": [10, 90], "fatal_accidents": [5, 9]})
        self.assertEqual(q.fatal_share(frame), 14)
        self.assertIsNone(q.fatal_share(frame.iloc[:0]))

    def test_fiscal_footnotes_do_not_create_additional_years(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript((b.ROOT / "sql/05_schema_pakistan.sql").read_text())
        loader = b.Loader(conn)
        self.assertEqual(loader.fiscal("2012-13 * "), loader.fiscal("2012-13"))
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM Dim_Period").fetchone()[0], 1
        )
        with self.assertRaises(ValueError):
            loader.fiscal("2012-15")
        conn.close()


@unittest.skipUnless(
    b.DB.exists(), "Run python -m pakistan.run to install downloaded datasets"
)
class TestPakistanWarehouse(unittest.TestCase):
    def setUp(self):
        self.conn = q.connect()

    def tearDown(self):
        self.conn.close()

    def test_sources_are_complete_and_checksum_verified(self):
        for item in json.loads((b.DATA / "download_manifest.json").read_text()):
            self.assertEqual(
                hashlib.sha256((b.ROOT / item["file"]).read_bytes()).hexdigest(),
                item["sha256"],
            )
            if item["kind"] == "ckan":
                self.assertEqual(
                    len(json.loads((b.ROOT / item["file"]).read_text())),
                    item["rows_downloaded"],
                )

    def test_source_subtotals_and_database_constraints(self):
        report = b.validate(self.conn)
        self.assertGreaterEqual(report["market_subtotal_checks"], 1900)
        self.assertGreater(report["counts"]["Fact_Listings"], 30000)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        with self.assertRaises(sqlite3.OperationalError):
            self.conn.execute("DELETE FROM Fact_Listings")

    def test_official_source_cells_match(self):
        actual = self.conn.execute(
            "SELECT units FROM Fact_Market WHERE source_row='2007-08!D9'"
        ).fetchone()[0]
        self.assertEqual(actual, 554)
        actual = self.conn.execute(
            "SELECT accidents,killed FROM vw_accidents WHERE region='Pakistan' AND fiscal_year='2010-11'"
        ).fetchone()
        self.assertEqual(actual, (9723, 5271))

    def test_canonical_accidents_do_not_duplicate_source_editions(self):
        frame = q.query("SELECT * FROM vw_accidents")
        self.assertFalse(frame.duplicated(["region", "fiscal_year"]).any())
        frame = frame[(frame.year >= 2010)]
        self.assertEqual(set(frame.source_key), {"pbs-annual"})
        self.assertEqual(len(q.accidents("Pakistan")), 15)

    def test_national_context_aligns_fiscal_year_not_calendar_year(self):
        expected = self.conn.execute(
            "SELECT SUM(units) FROM Fact_Market WHERE measure='Sales' AND period_key BETWEEN '2010-07' AND '2011-06'"
        ).fetchone()[0]
        row = self.conn.execute(
            "SELECT sales_units,accidents,sales_months FROM vw_national_fiscal_context WHERE fiscal_year='2010-11'"
        ).fetchone()
        self.assertEqual(row, (expected, 9723, 12))

    def test_registration_totals_are_not_added_to_districts(self):
        province = self.conn.execute(
            "SELECT registered_vehicles FROM vw_registration_stock WHERE geography_level='province' AND category='Total'"
        ).fetchone()[0]
        districts = self.conn.execute(
            "SELECT SUM(registered_vehicles) FROM vw_registration_stock WHERE geography_level='district' AND category='Total'"
        ).fetchone()[0]
        self.assertEqual(province, 21135261)
        self.assertEqual(districts, province)

    def test_unknown_listing_dates_are_not_model_years(self):
        count = self.conn.execute(
            "SELECT COUNT(*) FROM Fact_Listings WHERE source_key=? AND period_key!=?",
            (b.LISTING_SOURCES[0], "UNKNOWN"),
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_exact_duplicate_accounting(self):
        manifest = {
            x["id"]: x
            for x in json.loads((b.DATA / "download_manifest.json").read_text())
        }
        for source in b.LISTING_SOURCES:
            loaded = self.conn.execute(
                "SELECT COUNT(*) FROM Fact_Listings WHERE source_key=?", (source,)
            ).fetchone()[0]
            rejected = self.conn.execute(
                "SELECT COUNT(*) FROM Data_Quality_Issues WHERE source_key=? AND issue_type='duplicate_listing_content'",
                (source,),
            ).fetchone()[0]
            self.assertEqual(loaded + rejected, manifest[source]["rows_downloaded"])

    def test_failed_build_preserves_previous_database(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "existing.db"
            target.write_bytes(b"previous warehouse")
            with patch.object(
                b, "load_market", side_effect=ValueError("invalid source")
            ):
                with self.assertRaises(ValueError):
                    b.build(target)
            self.assertEqual(target.read_bytes(), b"previous warehouse")
            self.assertEqual(list(Path(directory).glob("*staging*")), [])

    def test_exports_are_full_and_repeatable(self):
        with tempfile.TemporaryDirectory() as directory:
            first = export(output=directory)
            second = export(output=directory)
            self.assertEqual(first, second)
            listed = next(r for r in first if r["file"] == "Fact_Listings.csv")
            self.assertEqual(
                listed["rows"],
                self.conn.execute("SELECT COUNT(*) FROM Fact_Listings").fetchone()[0],
            )


@unittest.skipUnless(b.DB.exists(), "Pakistan warehouse not built")
class TestPakistanDashboard(unittest.TestCase):
    def test_rawalpindi_call_filters(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(b.ROOT / "dashboard/app.py"), default_timeout=45).run()
        app.sidebar.radio[0].set_value("Rawalpindi crash causes").run()
        self.assertEqual([m.value for m in app.metric[:2]], ["40,561", "46,187"])
        app.selectbox[1].set_value("Tyre Burst").run()
        self.assertEqual([m.value for m in app.metric], ["351", "481", "83", "6"])
        app.selectbox[2].set_value("Cars").run()
        self.assertEqual([m.value for m in app.metric[:2]], ["83", "117"])
        self.assertEqual(app.dataframe[0].value["Patient rows"].sum(), 117)

    def test_all_workspaces_and_empty_safety_filter(self):
        from streamlit.testing.v1 import AppTest
        from dashboard.pakistan_app import PAGES

        app = AppTest.from_file(
            str(b.ROOT / "dashboard/app.py"), default_timeout=45
        ).run()
        self.assertEqual(len(app.exception), 0)
        for page in PAGES:
            app.sidebar.radio[0].set_value(page).run()
            self.assertEqual(len(app.exception), 0, f"{page}: {app.exception}")
        app.sidebar.radio[0].set_value("Road safety").run()
        app.multiselect[0].set_value([]).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(all(metric.value == "N/A" for metric in app.metric))


if __name__ == "__main__":
    unittest.main()
