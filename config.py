"""
Automotive Safety Intelligence Data Warehouse - Configuration Module
"""

import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
SQL_DIR = BASE_DIR / "sql"
REPORTS_DIR = BASE_DIR / "reports"
POWERBI_DIR = BASE_DIR / "powerbi"
PRESENTATION_DIR = BASE_DIR / "presentation"

# Ensure directories exist
for p in [DATA_DIR, PROCESSED_DIR, SQL_DIR, REPORTS_DIR, POWERBI_DIR, PRESENTATION_DIR]:
    p.mkdir(parents=True, exist_ok=True)

# Database Configuration
def _load_env_file():
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

_load_env_file()

SQLITE_DB_PATH = Path(os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "automotive_safety_dw.db")))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{SQLITE_DB_PATH.as_posix()}")

def is_postgres_configured() -> bool:
    return DATABASE_URL.lower().startswith("postgresql")

# ETL Chunking, Scope & Reproducible Loading Strategy
# ETL_MODE options: "CORE_2015_2024" (100% of 2015-2024 core period), "FULL" (all years), "SAMPLE" (seeded sample)
ETL_MODE = os.getenv("ETL_MODE", "CORE_2015_2024")
CORE_START_YEAR = 2015
CORE_END_YEAR = 2024
SAMPLING_SEED = 42

CHUNK_SIZE = 50000
MAX_COMPLAINTS_TO_LOAD = None if ETL_MODE in ("FULL", "CORE_2015_2024") else 300000
MAX_RECALLS_TO_LOAD = None          # Load all recalls (329k records)
MAX_INVESTIGATIONS_TO_LOAD = None   # Load all investigations (154k records)
MAX_COMMS_TO_LOAD = None if ETL_MODE in ("FULL", "CORE_2015_2024") else 250000

COMPLAINT_TYPE_MAP = {
    "EVOQ": "Electronic Vehicle Owner Questionnaire (Web)",
    "IVOQ": "Interactive Vehicle Owner Questionnaire (Phone/IVR)",
    "VOQ": "Vehicle Owner Questionnaire (Paper/Mail)",
    "LETR": "Consumer Letter / Written Correspondence",
    "RC": "Regional / Recall Hotline Complaint",
    "MVOQ": "Mobile / App Vehicle Owner Questionnaire",
    "INS": "Insurance / Fleet Incident Report",
    "RP": "Representative / Congressional Inquiry",
    "CON": "Consumer Hotline Contact",
    "OTHE": "Other / Miscellaneous Intake Channel",
    "UNKNOWN": "Unknown / Unspecified Intake Channel",
}

# Top OEM Normalization mapping
OEM_MAP = {
    "FORD": "FORD MOTOR COMPANY",
    "LINCOLN": "FORD MOTOR COMPANY",
    "MERCURY": "FORD MOTOR COMPANY",
    "CHEVROLET": "GENERAL MOTORS",
    "GMC": "GENERAL MOTORS",
    "CADILLAC": "GENERAL MOTORS",
    "BUICK": "GENERAL MOTORS",
    "PONTIAC": "GENERAL MOTORS",
    "SATURN": "GENERAL MOTORS",
    "OLDSMOBILE": "GENERAL MOTORS",
    "TOYOTA": "TOYOTA MOTOR CORP",
    "LEXUS": "TOYOTA MOTOR CORP",
    "SCION": "TOYOTA MOTOR CORP",
    "HONDA": "HONDA MOTOR CO",
    "ACURA": "HONDA MOTOR CO",
    "NISSAN": "NISSAN MOTOR CO",
    "INFINITI": "NISSAN MOTOR CO",
    "HYUNDAI": "HYUNDAI MOTOR GROUP",
    "KIA": "HYUNDAI MOTOR GROUP",
    "GENESIS": "HYUNDAI MOTOR GROUP",
    "CHRYSLER": "STELLANTIS",
    "DODGE": "STELLANTIS",
    "JEEP": "STELLANTIS",
    "RAM": "STELLANTIS",
    "PLYMOUTH": "STELLANTIS",
    "TESLA": "TESLA INC",
    "BMW": "BMW GROUP",
    "MINI": "BMW GROUP",
    "VOLKSWAGEN": "VOLKSWAGEN GROUP",
    "AUDI": "VOLKSWAGEN GROUP",
    "PORSCHE": "VOLKSWAGEN GROUP",
    "SUBARU": "SUBARU CORP",
    "MAZDA": "MAZDA MOTOR CORP",
    "VOLVO": "VOLVO CARS",
    "MERCEDES-BENZ": "MERCEDES-BENZ GROUP",
}

# Standardized Safety System Categories & Severity
SYSTEM_CATEGORY_RULES = [
    ("AIR BAG", "AIR BAGS", "CRITICAL", True),
    ("SEAT BELT", "SEAT BELTS", "CRITICAL", True),
    ("BRAKE", "SERVICE BRAKES", "CRITICAL", True),
    ("STEERING", "STEERING", "CRITICAL", True),
    ("FUEL", "FUEL SYSTEM", "CRITICAL", True),
    ("FIRE", "FIRE / THERMAL", "CRITICAL", True),
    ("ELECTRICAL", "ELECTRICAL SYSTEM", "HIGH", True),
    ("POWER TRAIN", "POWER TRAIN / TRANSMISSION", "HIGH", False),
    ("TRANSMISSION", "POWER TRAIN / TRANSMISSION", "HIGH", False),
    ("ENGINE", "ENGINE & COOLING", "HIGH", False),
    ("SUSPENSION", "SUSPENSION", "HIGH", False),
    ("TIRE", "TIRES & WHEELS", "HIGH", True),
    ("WHEEL", "TIRES & WHEELS", "HIGH", True),
    ("FORWARD COLLISION", "ADAS & ACTIVE SAFETY", "HIGH", True),
    ("LANE DEPARTURE", "ADAS & ACTIVE SAFETY", "HIGH", True),
    ("VISIBILITY", "VISIBILITY & WIPERS", "MODERATE", False),
    ("LIGHTING", "EXTERIOR LIGHTING", "MODERATE", False),
    ("STRUCTURE", "STRUCTURE & BODY", "MODERATE", False),
    ("LATCH", "DOORS & LATCHES", "MODERATE", False),
    ("LOCK", "DOORS & LATCHES", "MODERATE", False),
    ("SEAT", "SEATS & RESTRAINTS", "MODERATE", False),
    ("CHILD", "CHILD SAFETY SEAT", "HIGH", True),
    ("EQUIPMENT", "VEHICLE EQUIPMENT", "LOW", False),
]

# US State Code to Name and Region Map
US_STATES = {
    "AL": ("Alabama", "South"), "AK": ("Alaska", "West"), "AZ": ("Arizona", "West"),
    "AR": ("Arkansas", "South"), "CA": ("California", "West"), "CO": ("Colorado", "West"),
    "CT": ("Connecticut", "Northeast"), "DE": ("Delaware", "South"), "FL": ("Florida", "South"),
    "GA": ("Georgia", "South"), "HI": ("Hawaii", "West"), "ID": ("Idaho", "West"),
    "IL": ("Illinois", "Midwest"), "IN": ("Indiana", "Midwest"), "IA": ("Iowa", "Midwest"),
    "KS": ("Kansas", "Midwest"), "KY": ("Kentucky", "South"), "LA": ("Louisiana", "South"),
    "ME": ("Maine", "Northeast"), "MD": ("Maryland", "South"), "MA": ("Massachusetts", "Northeast"),
    "MI": ("Michigan", "Midwest"), "MN": ("Minnesota", "Midwest"), "MS": ("Mississippi", "South"),
    "MO": ("Missouri", "Midwest"), "MT": ("Montana", "West"), "NE": ("Nebraska", "Midwest"),
    "NV": ("Nevada", "West"), "NH": ("New Hampshire", "Northeast"), "NJ": ("New Jersey", "Northeast"),
    "NM": ("New Mexico", "West"), "NY": ("New York", "Northeast"), "NC": ("North Carolina", "South"),
    "ND": ("North Dakota", "Midwest"), "OH": ("Ohio", "Midwest"), "OK": ("Oklahoma", "South"),
    "OR": ("Oregon", "West"), "PA": ("Pennsylvania", "Northeast"), "RI": ("Rhode Island", "Northeast"),
    "SC": ("South Carolina", "South"), "SD": ("South Dakota", "Midwest"), "TN": ("Tennessee", "South"),
    "TX": ("Texas", "South"), "UT": ("Utah", "West"), "VT": ("Vermont", "Northeast"),
    "VA": ("Virginia", "South"), "WA": ("Washington", "West"), "WV": ("West Virginia", "South"),
    "WI": ("Wisconsin", "Midwest"), "WY": ("Wyoming", "West"), "DC": ("District of Columbia", "South"),
    "PR": ("Puerto Rico", "Territory"), "VI": ("Virgin Islands", "Territory"), "GU": ("Guam", "Territory")
}
