"""Verify provenance, reproducibility and separation of simulated crash links."""
import sqlite3
import unittest
from pakistan.build import DB, ROOT
from pakistan.scenarios import generate, COUNT


class ScenarioTests(unittest.TestCase):
    def test_provenance_and_real_profile_links(self):
        with sqlite3.connect(f'file:{DB}?mode=ro', uri=True) as c:
            rows = c.execute('SELECT COUNT(*),SUM(is_synthetic),COUNT(DISTINCT scenario_id) FROM vw_synthetic_vehicle_safety').fetchone()
            self.assertEqual(rows, (COUNT, COUNT, COUNT))
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertGreater(c.execute('SELECT COUNT(*) FROM Listing_Features').fetchone()[0], 0)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM vw_accidents').fetchone()[0], 86)
            self.assertEqual(c.execute('SELECT fact_rows FROM ETL_Execution_Log').fetchone()[0], 107165)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM vw_synthetic_vehicle_safety WHERE reference_asking_price_pkr IS NULL OR generation_method IS NULL').fetchone()[0], 0)

    def test_observed_calibration_and_traceable_reviews(self):
        with sqlite3.connect(f'file:{DB}?mode=ro', uri=True) as c:
            basis = c.execute('SELECT fatal_count,nonfatal_count,fatal_probability FROM Scenario_Calibration').fetchone()
            self.assertEqual(basis[:2], (4331, 5659))
            self.assertAlmostEqual(basis[2], 4331 / 9990)
            observed = c.execute("SELECT AVG(severity='Fatal') FROM Synthetic_Crash_Scenarios").fetchone()[0]
            self.assertLess(abs(observed - basis[2]), 0.02)
            self.assertEqual({r[0] for r in c.execute('SELECT DISTINCT severity FROM Synthetic_Crash_Scenarios')}, {'Fatal', 'Nonfatal'})
            evidence = c.execute('SELECT e.excerpt,r.review_text FROM Review_Topic_Evidence e JOIN Fact_Reviews r USING(review_key)').fetchall()
            self.assertGreater(len(evidence), 0)
            self.assertTrue(all(excerpt in review for excerpt, review in evidence))

    def test_deterministic_generation_and_label_constraint(self):
        with sqlite3.connect(f'file:{DB}?mode=ro', uri=True) as source, sqlite3.connect(':memory:') as c:
            source.backup(c)
            original = c.execute('SELECT * FROM Synthetic_Crash_Scenarios ORDER BY scenario_id').fetchall()
            c.execute('DELETE FROM Synthetic_Crash_Scenarios')
            generate(c)
            self.assertEqual(original, c.execute('SELECT * FROM Synthetic_Crash_Scenarios ORDER BY scenario_id').fetchall())
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('UPDATE Synthetic_Crash_Scenarios SET is_synthetic=0')

    def test_scenario_dashboard(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(ROOT / 'dashboard/pakistan_app.py'), default_timeout=30).run()
        app.sidebar.radio[0].set_value('Synthetic safety scenarios').run()
        self.assertFalse(list(app.exception))
        self.assertIn('SYNTHETIC', app.warning[0].value)
        app.multiselect[0].set_value(['Brake failure']).run()
        self.assertFalse(list(app.exception))
        self.assertEqual(set(app.dataframe[-1].value.mechanical_fault), {'Brake failure'})
