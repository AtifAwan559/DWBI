"""Deterministic teaching scenarios, never observations or calibrated crash risks."""
import random

SEED = 20261215
COUNT = 10000
METHOD = 'pbs-severity-v2; seed=20261215; faults uniform; profiles independent; see Scenario_Calibration'
FAULTS = ('Brake failure', 'Tyre burst', 'Steering fault', 'Engine stall', 'No mechanical fault assigned')
SEVERITIES = ('Fatal', 'Nonfatal')


def generate(conn):
    """Reference market profiles without implying that the listed vehicles crashed."""
    profiles = conn.execute('''SELECT listing_key FROM Fact_Listings f
        JOIN Dim_Vehicle v USING(vehicle_key)
        WHERE asking_price_pkr IS NOT NULL AND v.make != 'UNKNOWN'
        AND v.model != 'UNKNOWN' ORDER BY listing_key''').fetchall()
    if not profiles:
        raise ValueError('No priced vehicle profiles available for scenarios')
    # Use the latest internally consistent national row, not the sum of regions.
    basis = conn.execute("""SELECT accident_key,fatal_accidents,nonfatal_accidents
        FROM vw_accidents WHERE region='Pakistan' AND fatal_accidents>=0
        AND nonfatal_accidents>=0 AND accidents=fatal_accidents+nonfatal_accidents
        AND accidents>0 ORDER BY year DESC LIMIT 1""").fetchone()
    if basis is None:
        raise ValueError('No internally consistent national calibration record')
    conn.execute('DELETE FROM Scenario_Calibration')
    conn.execute('INSERT INTO Scenario_Calibration VALUES (?,?,?,?,?,?)',
        ('pbs-national-latest-consistent', *basis, basis[1] / (basis[1] + basis[2]),
         'Reported fatal/nonfatal crash mix only; not probability of a vehicle crashing'))
    rng = random.Random(SEED)
    conn.executemany('''INSERT INTO Synthetic_Crash_Scenarios
        (scenario_id,listing_key,mechanical_fault,severity,is_synthetic,generation_method)
        VALUES (?,?,?,?,1,?)''', [
        (f'SIM-{i:06d}', rng.choice(profiles)[0], rng.choice(FAULTS),
         rng.choices(SEVERITIES, weights=basis[1:], k=1)[0], METHOD) for i in range(1, COUNT + 1)
    ])
    count, labelled = conn.execute('SELECT COUNT(*),SUM(is_synthetic) FROM Synthetic_Crash_Scenarios').fetchone()
    if count != COUNT or labelled != COUNT:
        raise ValueError('Synthetic scenario provenance validation failed')
    return {'rows': count, 'seed': SEED, 'method': METHOD,
            'included_in_observed_fact_counts': False, 'calibration_accident_key': basis[0],
            'fatal_probability': basis[1] / (basis[1] + basis[2])}
