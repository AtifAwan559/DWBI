"""
Dimension Loading and Surrogate Key Lookup Manager
"""

import sqlite3
import datetime
import pandas as pd
from typing import Dict, Tuple, Optional
import config

class DimensionManager:
    """Manages static pre-population and dynamic in-memory surrogate key caching."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.vehicle_cache: Dict[Tuple[str, str, int], int] = {}
        self.mfr_cache: Dict[str, int] = {}
        self.comp_cache: Dict[str, int] = {}
        self.geo_cache: Dict[str, int] = {}
        self.date_cache: Dict[int, int] = {}
        self.cmpl_type_cache: Dict[str, int] = {}
        self.inv_status_cache: Dict[Tuple[str, str], int] = {}
        self.comm_type_cache: Dict[Tuple[str, str], int] = {}

    def init_schema(self, schema_sql_path: Optional[str] = None):
        """Executes the DDL schema to prepare the warehouse."""
        if not schema_sql_path:
            schema_sql_path = config.SQL_DIR / "02_schema_sqlite.sql"
        with open(schema_sql_path, "r", encoding="utf-8") as f:
            ddl = f.read()
        self.conn.executescript(ddl)
        self.conn.commit()
        print("Initialized warehouse schema successfully.")

    def populate_dim_date(self, start_year: int = 1980, end_year: int = 2030):
        """Populates Dim_Date covering past incident dates through current active models."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM Dim_Date")
        if cursor.fetchone()[0] > 0:
            print("Dim_Date already populated.")
            self._load_date_cache()
            return

        print(f"Generating Dim_Date records from {start_year} to {end_year}...")
        records = []
        
        # Unknown/missing date record
        records.append((-1, "1900-01-01", 1900, 0, "Unknown", 0, "Unknown", "1900-00", 0, "Unknown", 0))

        start_date = datetime.date(start_year, 1, 1)
        end_date = datetime.date(end_year, 12, 31)
        cur = start_date
        delta = datetime.timedelta(days=1)

        while cur <= end_date:
            date_key = int(cur.strftime("%Y%m%d"))
            full_date = cur.strftime("%Y-%m-%d")
            year = cur.year
            month = cur.month
            day = cur.day
            quarter = (month - 1) // 3 + 1
            quarter_name = f"Q{quarter}"
            month_name = cur.strftime("%B")
            month_year = cur.strftime("%Y-%m")
            day_of_week = cur.strftime("%A")
            is_weekend = 1 if cur.weekday() >= 5 else 0

            records.append((
                date_key, full_date, year, quarter, quarter_name,
                month, month_name, month_year, day, day_of_week, is_weekend
            ))
            cur += delta

        cursor.executemany("""
            INSERT INTO Dim_Date (
                date_key, full_date, year, quarter, quarter_name,
                month, month_name, month_year, day, day_of_week, is_weekend
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, records)
        self.conn.commit()
        print(f"Dim_Date populated with {len(records):,} dates.")
        self._load_date_cache()

    def populate_dim_geography(self):
        """Populates Dim_Geography with US 50 States, DC, territories and Unknown."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM Dim_Geography")
        if cursor.fetchone()[0] > 0:
            print("Dim_Geography already populated.")
            self._load_geo_cache()
            return

        print("Populating Dim_Geography...")
        records = []
        # Default unknown geography
        records.append(("XX", "Unknown / Not Reported", "Unknown", "United States"))

        for code, (name, region) in config.US_STATES.items():
            records.append((code, name, region, "United States"))

        cursor.executemany("""
            INSERT INTO Dim_Geography (state_code, state_name, region, country)
            VALUES (?, ?, ?, ?)
        """, records)
        self.conn.commit()
        print(f"Dim_Geography populated with {len(records)} jurisdictions.")
        self._load_geo_cache()

    def _load_date_cache(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT date_key FROM Dim_Date")
        for row in cursor.fetchall():
            self.date_cache[row[0]] = row[0]

    def _load_geo_cache(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT state_code, geography_key FROM Dim_Geography")
        for row in cursor.fetchall():
            self.geo_cache[row[0]] = row[1]

    def load_existing_caches(self):
        """Loads existing DB surrogate keys into in-memory dictionaries for sub-millisecond ETL lookups."""
        cursor = self.conn.cursor()
        
        # Vehicle
        cursor.execute("SELECT make, model, model_year, vehicle_key FROM Dim_Vehicle")
        for r in cursor.fetchall():
            self.vehicle_cache[(r[0], r[1], r[2])] = r[3]

        # Manufacturer
        cursor.execute("SELECT manufacturer_name, manufacturer_key FROM Dim_Manufacturer")
        for r in cursor.fetchall():
            self.mfr_cache[r[0]] = r[1]

        # Component
        cursor.execute("SELECT component_name, component_key FROM Dim_Component")
        for r in cursor.fetchall():
            self.comp_cache[r[0]] = r[1]

        self._load_geo_cache()
        self._load_date_cache()

        cursor.execute("SELECT complaint_type_code, complaint_type_key FROM Dim_ComplaintType")
        for r in cursor.fetchall():
            self.cmpl_type_cache[r[0]] = r[1]

        cursor.execute("SELECT investigation_type_code, status, investigation_status_key FROM Dim_InvestigationStatus")
        for r in cursor.fetchall():
            self.inv_status_cache[(r[0], r[1])] = r[2]

        cursor.execute("SELECT source_period, document_category, communication_type_key FROM Dim_CommunicationType")
        for r in cursor.fetchall():
            self.comm_type_cache[(r[0], r[1])] = r[2]

        print(f"Caches loaded: {len(self.vehicle_cache):,} Vehicles, {len(self.mfr_cache):,} MFRs, {len(self.comp_cache):,} Components.")

    def get_or_create_manufacturer(self, raw_mfr: Optional[str]) -> int:
        """Returns surrogate key for manufacturer; creates if missing."""
        name = (raw_mfr.strip() if raw_mfr and isinstance(raw_mfr, str) else "UNKNOWN MANUFACTURER").upper()
        if not name:
            name = "UNKNOWN MANUFACTURER"

        if name in self.mfr_cache:
            return self.mfr_cache[name]

        # Determine normalized parent
        normalized = "OTHER"
        for kw, parent in config.OEM_MAP.items():
            if kw in name:
                normalized = parent
                break
        if normalized == "OTHER":
            normalized = name[:50]

        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO Dim_Manufacturer (manufacturer_name, normalized_mfr)
            VALUES (?, ?)
        """, (name, normalized))
        cursor.execute("SELECT manufacturer_key FROM Dim_Manufacturer WHERE manufacturer_name = ?", (name,))
        row = cursor.fetchone()
        key = row[0] if row else 1
        self.mfr_cache[name] = key
        return key

    def get_or_create_vehicle(self, make: Optional[str], model: Optional[str], year: Optional[str]) -> int:
        """Returns surrogate key for vehicle; creates if missing."""
        c_make = (make.strip().upper() if make and isinstance(make, str) else "UNKNOWN")
        c_model = (model.strip().upper() if model and isinstance(model, str) else "UNKNOWN")
        try:
            c_year = int(float(year)) if year and str(year).strip().isdigit() else 9999
            if c_year < 1900 or c_year > 2035:
                c_year = 9999
        except (ValueError, TypeError):
            c_year = 9999

        triplet = (c_make, c_model, c_year)
        if triplet in self.vehicle_cache:
            return self.vehicle_cache[triplet]

        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO Dim_Vehicle (make, model, model_year)
            VALUES (?, ?, ?)
        """, triplet)
        cursor.execute("""
            SELECT vehicle_key FROM Dim_Vehicle WHERE make = ? AND model = ? AND model_year = ?
        """, triplet)
        row = cursor.fetchone()
        key = row[0] if row else 1
        self.vehicle_cache[triplet] = key
        return key

    def get_or_create_component(self, raw_comp: Optional[str]) -> int:
        """Categorizes raw component text and returns surrogate key."""
        comp_name = (raw_comp.strip().upper() if raw_comp and isinstance(raw_comp, str) else "UNKNOWN")
        if not comp_name:
            comp_name = "UNKNOWN"

        if comp_name in self.comp_cache:
            return self.comp_cache[comp_name]

        category = "OTHER / UNKNOWN"
        severity = "MODERATE"
        critical = 0

        for kw, cat, sev, crit in config.SYSTEM_CATEGORY_RULES:
            if kw in comp_name:
                category = cat
                severity = sev
                critical = 1 if crit else 0
                break

        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO Dim_Component (component_name, system_category, severity_tier, is_safety_critical)
            VALUES (?, ?, ?, ?)
        """, (comp_name, category, severity, critical))
        cursor.execute("SELECT component_key FROM Dim_Component WHERE component_name = ?", (comp_name,))
        row = cursor.fetchone()
        key = row[0] if row else 1
        self.comp_cache[comp_name] = key
        return key

    def resolve_geography_key(self, state: Optional[str]) -> int:
        """Maps two-letter state code to geography surrogate key."""
        if not state or not isinstance(state, str):
            return self.geo_cache.get("XX", 1)
        st = state.strip().upper()[:2]
        return self.geo_cache.get(st, self.geo_cache.get("XX", 1))

    def resolve_date_key(self, date_str: Optional[str]) -> int:
        """Converts YYYYMMDD string or variations into validated date_key."""
        if not date_str or not isinstance(date_str, str):
            return -1
        cleaned = "".join([c for c in str(date_str) if c.isdigit()])
        if len(cleaned) == 8:
            try:
                val = int(cleaned)
                if val in self.date_cache:
                    return val
            except ValueError:
                pass
        return -1

    def get_or_create_complaint_type(self, code: Optional[str]) -> int:
        c = (code.strip().upper() if code and isinstance(code, str) else "UNKNOWN") or "UNKNOWN"
        if c in self.cmpl_type_cache:
            return self.cmpl_type_cache[c]
        desc = config.COMPLAINT_TYPE_MAP.get(c, f"NHTSA Intake Channel ({c})")
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO Dim_ComplaintType (complaint_type_code, complaint_type_desc) VALUES (?, ?)",
            (c, desc),
        )
        cursor.execute("SELECT complaint_type_key FROM Dim_ComplaintType WHERE complaint_type_code = ?", (c,))
        key = cursor.fetchone()[0]
        self.cmpl_type_cache[c] = key
        return key

    def get_or_create_investigation_status(self, inv_code: str, inv_name: str, status: str) -> int:
        pair = (inv_code, status)
        if pair in self.inv_status_cache:
            return self.inv_status_cache[pair]
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO Dim_InvestigationStatus (investigation_type_code, investigation_type_name, status) VALUES (?, ?, ?)",
            (inv_code, inv_name, status),
        )
        cursor.execute(
            "SELECT investigation_status_key FROM Dim_InvestigationStatus WHERE investigation_type_code = ? AND status = ?",
            pair,
        )
        key = cursor.fetchone()[0]
        self.inv_status_cache[pair] = key
        return key

    def get_or_create_communication_type(self, source_period: str, doc_category: str = "Technical Service Bulletin / MFR Communication") -> int:
        pair = (source_period, doc_category)
        if pair in self.comm_type_cache:
            return self.comm_type_cache[pair]
        desc = f"NHTSA Manufacturer Communications received in {source_period}"
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO Dim_CommunicationType (source_period, document_category, description) VALUES (?, ?, ?)",
            (source_period, doc_category, desc),
        )
        cursor.execute(
            "SELECT communication_type_key FROM Dim_CommunicationType WHERE source_period = ? AND document_category = ?",
            pair,
        )
        key = cursor.fetchone()[0]
        self.comm_type_cache[pair] = key
        return key
