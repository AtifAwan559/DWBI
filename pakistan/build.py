"""Build a validated Pakistan warehouse from immutable downloaded sources."""

import ast
import calendar
from datetime import date, datetime, timezone
import hashlib
from functools import lru_cache
from io import StringIO
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import uuid

import openpyxl
import pandas as pd
import pdfplumber

from pakistan.download import DATA, RAW, ROOT

DB = DATA / "pakistan_automotive_dw.db"
LISTING_SOURCES = [
    "pakistan-used-cars",
    "cars-with-various-details-of-a-vehicle-from-entire-pakistan-region",
]
FACTS = [
    "Fact_Rawalpindi",
    "Fact_Market",
    "Fact_Listings",
    "Fact_Reviews",
    "Fact_Accidents",
    "Fact_Registrations",
    "Fact_District_Indicators",
    "Fact_Rescue_Snapshot",
]


def clean(value):
    if value is None:
        return ""
    text = str(value).strip()
    if text.startswith("[") and text.endswith("]"):
        try:
            parts = ast.literal_eval(text)
            text = str(parts[0]) if parts else ""
        except (ValueError, SyntaxError):
            pass
    return " ".join(text.split())


def number(value):
    text = clean(value).replace(",", "")
    if text.lower() in ("", "-", "--", "nan", "none", "n/a"):
        return None
    try:
        n = float(text)
        return n if n >= 0 and n < float("inf") else None
    except ValueError:
        return None


def price(value):
    text = clean(value).lower().replace(",", "").replace("pkr", "").strip()
    match = re.fullmatch(r"([\d.]+)\s*(lacs?|lakhs?|crores?)?", text)
    if not match:
        return None
    n = number(match[1])
    if not n:
        return None
    multiplier = (
        10_000_000
        if (match[2] or "").startswith("crore")
        else 100_000
        if match[2]
        else 1
    )
    return n * multiplier


def numeric_unit(value):
    match = re.search(r"[\d,]+(?:\.\d+)?", clean(value))
    return number(match[0]) if match else None


@lru_cache(maxsize=4096)
def listing_date(text):
    parsed = pd.to_datetime(text, errors="coerce")
    return None if pd.isna(parsed) else parsed.date().isoformat()


def read_records(source):
    return json.loads((RAW / f"{source}.json").read_text())


class Loader:
    def __init__(self, conn):
        self.conn = conn
        self.cache = {}

    def insert(self, table, **values):
        columns = ",".join(values)
        return self.conn.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({','.join('?' for _ in values)})",
            tuple(values.values()),
        ).lastrowid

    def issue(self, source, row, kind, details):
        self.insert(
            "Data_Quality_Issues",
            source_key=source,
            source_row=str(row),
            issue_type=kind,
            details=details,
        )

    def dim(self, table, key, **values):
        cache_key = (table, tuple(values.values()))
        if cache_key not in self.cache:
            self.cache[cache_key] = self.insert(table, **values)
        return self.cache[cache_key]

    def geo(self, name, level="region", province=None):
        name = clean(name).title() or "Unknown"
        aliases = {
            "The Punjab": "Punjab",
            "Khyber Pakhtunkhwa": "Khyber Pakhtunkhwa",
            "Mandi Baha-Ud-Din": "Mandi Bahauddin",
        }
        name = aliases.get(name, name)
        # Parent values are descriptive; natural identity is name + geography level.
        cache_key = ("geo", name, level)
        if cache_key not in self.cache:
            self.cache[cache_key] = self.insert(
                "Dim_Geography", name=name, level=level, province=province
            )
        return self.cache[cache_key]

    def vehicle(self, make, model, year=None, category="Passenger vehicle"):
        yr = number(year)
        yr = int(yr) if yr is not None and 1900 <= yr <= date.today().year + 1 else -1
        return self.dim(
            "Dim_Vehicle",
            "vehicle_key",
            make=clean(make).upper() or "UNKNOWN",
            model=clean(model).upper() or "UNKNOWN",
            model_year=yr,
            category=category,
        )

    def period(self, key, label, start=None, end=None, year=None, grain="unknown"):
        self.conn.execute(
            "INSERT OR IGNORE INTO Dim_Period VALUES (?,?,?,?,?,?)",
            (key, label, start, end, year, grain),
        )
        return key

    def month(self, year, month):
        key = f"{year:04d}-{month:02d}"
        return self.period(
            key,
            key,
            key + "-01",
            f"{key}-{calendar.monthrange(year, month)[1]:02d}",
            year,
            "month",
        )

    def fiscal(self, label):
        match = re.fullmatch(r"(\d{4})\s*-\s*(\d{2})\s*\*?\s*", label.strip())
        if not match or (int(match[1]) + 1) % 100 != int(match[2]):
            raise ValueError(f"Invalid fiscal year: {label!r}")
        label = f"{match[1]}-{match[2]}"
        y = int(match[1])
        return self.period(
            "FY" + label, label, f"{y}-07-01", f"{y + 1}-06-30", y, "fiscal_year"
        )

    def year(self, year):
        y = int(year)
        return self.period(str(y), str(y), f"{y}-01-01", f"{y}-12-31", y, "year")


def load_market(loader):
    source = "pama-official"
    workbook = openpyxl.load_workbook(RAW / f"{source}.xlsx", data_only=True)
    months = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
    categories = {
        "PASSENGER CARS",
        "TRUCKS",
        "BUSES",
        "LCVS, VANS & JEEPS (4X4)",
        "LCVS, VANS & JEEPS",
        "FARM TRACTORS",
        "MOTORCYCLES & THREE-WHEELERS",
    }
    for sheet in workbook:
        if not re.fullmatch(r"20\d\d-\d\d", sheet.title):
            raise ValueError(f"Unrecognized PAMA sheet {sheet.title}")
        start_year = int(sheet.title[:4])
        month_columns = None
        for row in sheet.iter_rows(values_only=True):
            columns = {}
            for col, value in enumerate(row):
                match = re.fullmatch(
                    r"([A-Za-z]+)\s*['’]?\s*(\d{2}|\d{4})", clean(value)
                )
                if match and match[1][:3].lower() in months:
                    month = months[match[1][:3].lower()]
                    year = start_year if month >= 7 else start_year + 1
                    columns[col] = (year, month)
            if len(columns) == 12:
                month_columns = columns
                break
        if month_columns is None:
            raise ValueError(f"No complete monthly header: {sheet.title}")
        category, classification, model = "", "", ""
        sheet_count = 0
        for rownum, row in enumerate(sheet.iter_rows(values_only=True), 1):
            label, measure = clean(row[1]), clean(row[2]).lower().rstrip(".")
            if label.upper() in categories:
                category = label.upper()
                classification = ""
            if measure not in ("prod", "sale"):
                if label and (
                    "cc" in label.lower()
                    or label.upper()
                    in ("JEEPS (4X4)", "PICK-UPS", "JEEPS & PICKUPS", "ELECTRIC CAR")
                ):
                    classification = label
                continue
            if label:
                model = label
            if not model or not category:
                raise ValueError(f"PAMA missing model/category: {sheet.title}:{rownum}")
            metric = "Production" if measure == "prod" else "Sales"
            is_total = "TOTAL" in model.upper()
            make = model.split()[0]
            vehicle = (
                None if is_total else loader.vehicle(make, model, category=category)
            )
            for col, (year, month) in month_columns.items():
                raw = row[col]
                value = number(raw)
                if value is not None and int(value) != value:
                    raise ValueError("Fractional PAMA vehicle count")
                key = (
                    f"{sheet.title}!{openpyxl.utils.get_column_letter(col + 1)}{rownum}"
                )
                period = loader.month(year, month)
                if is_total:
                    loader.insert(
                        "Market_Source_Totals",
                        source_row=key,
                        period_key=period,
                        category=category,
                        label=model,
                        measure=metric,
                        units=value,
                    )
                else:
                    if value is None and clean(raw) not in ("", "-", "--"):
                        loader.issue(source, key, "unparsed_market_value", repr(raw))
                    loader.insert(
                        "Fact_Market",
                        source_key=source,
                        source_row=key,
                        period_key=period,
                        vehicle_key=vehicle,
                        measure=metric,
                        units=value,
                        classification=classification,
                    )
                    sheet_count += 1
        if not sheet_count:
            raise ValueError("Empty market worksheet")
    workbook.close()


def load_listings(loader):
    for source in LISTING_SOURCES:
        seen = set()
        for row in read_records(source):
            raw_id = str(row["_id"])
            digest = hashlib.sha256(
                json.dumps(
                    {k: v for k, v in row.items() if k not in ("_id", "S.No")},
                    sort_keys=True,
                ).encode()
            ).hexdigest()
            if digest in seen:
                loader.issue(
                    source,
                    raw_id,
                    "duplicate_listing_content",
                    "Exact repeated source content excluded; no stable cross-source listing ID available.",
                )
                continue
            seen.add(digest)
            if source == LISTING_SOURCES[0]:
                make, model, year = row.get("Brand"), row.get("Model"), row.get("Year")
                city, mileage, fuel = (
                    row.get("Registered City"),
                    number(row.get("KMs Driven")),
                    row.get("Fuel"),
                )
                title = f"{clean(make)} {clean(model)} {clean(year)}".strip()
                transmission, engine, updated = "", None, None
            else:
                title = clean(row.get("NAME"))
                parts = title.split(" ", 1)
                make, model = parts[0], parts[1] if len(parts) > 1 else ""
                year = numeric_unit(row.get("Model"))
                model = re.sub(r"\s+\d{4}$", "", model)
                city, mileage, fuel = (
                    row.get("Registration"),
                    numeric_unit(row.get("Mileage")),
                    row.get("Engine Type"),
                )
                transmission, engine = (
                    clean(row.get("Transmission")),
                    numeric_unit(row.get("Engine Capacity")),
                )
                updated = listing_date(clean(row.get("Updated on")))
            amount = price(row.get("Price"))
            if amount is None:
                loader.issue(
                    source,
                    raw_id,
                    "missing_price",
                    "Missing, nonpositive or nonnumeric asking price; retained as NULL.",
                )
            if not clean(make) or not clean(model):
                loader.issue(
                    source,
                    raw_id,
                    "missing_vehicle_identity",
                    "Make or model missing; retained as UNKNOWN.",
                )
            period = (
                loader.month(int(updated[:4]), int(updated[5:7]))
                if updated
                else loader.period("UNKNOWN", "Observation date unavailable")
            )
            loader.insert(
                "Fact_Listings",
                source_key=source,
                source_row=raw_id,
                vehicle_key=loader.vehicle(make, model, year),
                geography_key=loader.geo(city, "registration_city"),
                period_key=period,
                asking_price_pkr=amount,
                mileage_km=mileage,
                fuel=clean(fuel) or None,
                transmission=transmission or None,
                engine_cc=engine,
                condition=clean(row.get("Condition")) or None,
                title=title,
                updated_date=updated,
                content_hash=digest,
            )

            listing_key = loader.conn.execute(
                "SELECT listing_key FROM Fact_Listings WHERE source_key=? AND source_row=?",
                (source, raw_id),
            ).fetchone()[0]
            for feature in sorted({clean(row.get(f"Feature_{i}")) for i in range(1, 17)} - {""}):
                loader.conn.execute(
                    "INSERT INTO Listing_Features(listing_key,feature) VALUES (?,?)",
                    (listing_key, feature),
                )


def load_reviews(loader):
    source = "pakistan-car-reviews"
    for row in read_records(source):
        title = clean(row["Car Model"])
        match = re.match(r"^(\d{4})\s+(\S+)\s+(.*)", title)
        year, make, model = match.groups() if match else (None, "UNKNOWN", title)
        ratings = {}
        for src, col in [
            ("Style", "style"),
            ("Comfort", "comfort"),
            ("Fuel Economy", "fuel_economy"),
            ("Performance", "performance"),
            ("Value for Money", "value_for_money"),
        ]:
            rating = numeric_unit(row.get(src))
            ratings[col] = rating if rating is not None and 1 <= rating <= 5 else None
        text = clean(row.get("Review"))
        if text.startswith("Do you find this review helpful?"):
            loader.issue(
                source,
                row["_id"],
                "review_boilerplate",
                "Review text is website interface text; ratings retained, narrative omitted.",
            )
            text = None
        loader.insert(
            "Fact_Reviews",
            source_key=source,
            source_row=str(row["_id"]),
            vehicle_key=loader.vehicle(make, model, year),
            review_text=text,
            **ratings,
        )


def add_accident(loader, source, row_id, region, label, values, priority):
    level = (
        "country"
        if region.title() == "Pakistan"
        else "territory"
        if region.title() == "Islamabad"
        else "province"
    )
    geo = loader.geo(region, level)
    period = loader.fiscal(label)
    previous = loader.conn.execute(
        "SELECT * FROM Fact_Accidents WHERE geography_key=? AND period_key=? AND is_canonical=1",
        (geo, period),
    ).fetchone()
    canonical = int(previous is None or priority)
    if previous and priority:
        loader.conn.execute(
            "UPDATE Fact_Accidents SET is_canonical=0 WHERE geography_key=? AND period_key=?",
            (geo, period),
        )
        if list(previous[5:11]) != values:
            loader.issue(
                source,
                row_id,
                "accident_source_revision",
                "Official PBS table takes precedence over historical republication for this region and period.",
            )
    loader.insert(
        "Fact_Accidents",
        source_key=source,
        source_row=str(row_id),
        period_key=period,
        geography_key=geo,
        **dict(
            zip(
                [
                    "accidents",
                    "fatal_accidents",
                    "nonfatal_accidents",
                    "killed",
                    "injured",
                    "vehicles_involved",
                ],
                values,
            )
        ),
        is_canonical=canonical,
    )
    if values[0] != values[1] + values[2]:
        loader.issue(
            source,
            row_id,
            "source_arithmetic_mismatch",
            f"Reported total {values[0]} differs from fatal + nonfatal {values[1] + values[2]}; source values preserved.",
        )


def load_accidents(loader):
    source = "traffic-accidents-in-pakistan-last-11-years"
    cols = [
        "Total number of accidents",
        "Fatal Accidents",
        "Non-Fatal Accidents",
        "Killed",
        "Injured",
        "Total number of vehicles involved",
    ]
    for row in read_records(source):
        add_accident(
            loader,
            source,
            row["_id"],
            row["Region"],
            row["Year"],
            [int(row[c]) for c in cols],
            False,
        )
    source = "pbs-annual"
    headings = {
        "PAKISTAN",
        "PUNJAB",
        "SINDH",
        "KHYBER PAKHTUNKHWA",
        "BALOCHISTAN",
        "ISLAMABAD",
    }
    count = 0
    with pdfplumber.open(RAW / f"{source}.pdf") as pdf:
        region = None
        for page_number, page in enumerate(pdf.pages, 1):
            for line in page.extract_text().splitlines():
                if line.strip() in headings:
                    region = line.strip()
                match = re.fullmatch(
                    r"(\d{4}-\d{2})\s*\*?\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
                    line.strip(),
                )
                if match:
                    if not region:
                        raise ValueError("PBS row without region")
                    add_accident(
                        loader,
                        source,
                        f"p{page_number}:{region}:{match[1]}",
                        region,
                        match[1],
                        list(map(int, match.groups()[1:])),
                        True,
                    )
                    count += 1
    if count < 60:
        raise ValueError("PBS extraction unexpectedly incomplete")


def load_regional(loader):
    source = (
        "motor-vehicles-registered-by-type-division-and-district-the-punjab-uptil-2021"
    )
    for row in read_records(source):
        name = clean(row["Division/ District"])
        level = (
            "province"
            if name == "The Punjab"
            else "division"
            if "Divn" in name
            else "district"
        )
        for category, value in row.items():
            if category in ("_id", "Division/ District"):
                continue
            loader.insert(
                "Fact_Registrations",
                source_key=source,
                source_row=str(row["_id"]),
                period_key=loader.year(2021),
                geography_key=loader.geo(name, level, "Punjab"),
                category=category,
                registered_vehicles=number(value),
            )
    source = "punjab-accident-and-casualties"
    for row in read_records(source):
        loader.insert(
            "Fact_District_Indicators",
            source_key=source,
            source_row=str(row["_id"]),
            period_key=loader.year(row["YEAR"]),
            geography_key=loader.geo(row["DISTRICT"], "district", "Punjab"),
            indicator=clean(row["Factors"]),
            value=number(row["Accident ratio"]),
        )
    source = "rescue-punjab"
    html = (RAW / f"{source}.html").read_text()
    match = re.search(
        r"From\s+(\d{1,2}/\d{1,2}/\d{4})\s+To\s+(\d{1,2}/\d{1,2}/\d{4})",
        re.sub("<[^>]+>", " ", html),
        re.I,
    )
    if not match:
        raise ValueError("Rescue reporting period missing")
    start, end = [
        datetime.strptime(x, "%d/%m/%Y").date().isoformat() for x in match.groups()
    ]
    period = loader.period(
        "RESCUE:" + end, f"{start} to {end}", start, end, int(end[:4]), "snapshot"
    )
    tables = pd.read_html(StringIO(html))
    table = next(
        t
        for t in tables
        if "District" in t.columns
        or "District" in t.astype(str).to_string(index=False, header=False)
    )
    # HTML uses ordinary cells for its heading row.
    if "District" not in table.columns:
        header = next(
            i for i in range(len(table)) if str(table.iloc[i, 0]).strip() == "District"
        )
        table.columns = table.iloc[header].tolist()
        table = table.iloc[header + 1 :]
    for _, row in table.iterrows():
        name = clean(row["District"])
        if name.lower() == "total":
            continue
        loader.insert(
            "Fact_Rescue_Snapshot",
            source_key=source,
            geography_key=loader.geo(name, "district", "Punjab"),
            period_key=period,
            road_accidents=number(row["Road Accidents"]),
            emergency_calls=number(row["Emergency Calls"]),
            patients_rescued=number(row["Patients Rescued"]),
        )


def validate(conn):
    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("SQLite integrity check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("Foreign-key check failed")
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in FACTS}
    if any(v == 0 for v in counts.values()):
        raise ValueError("Required fact domain is empty")
    duplicates = conn.execute(
        "SELECT COUNT(*) FROM (SELECT period_key,vehicle_key,measure,classification FROM Fact_Market GROUP BY 1,2,3,4 HAVING COUNT(*)>1)"
    ).fetchone()[0]
    if duplicates:
        raise ValueError(f"Duplicate market grain: {duplicates}")
    controls = conn.execute("""SELECT t.source_row,t.units,SUM(f.units) AS actual
      FROM Market_Source_Totals t JOIN Fact_Market f ON t.period_key=f.period_key AND t.measure=f.measure
      JOIN Dim_Vehicle v ON f.vehicle_key=v.vehicle_key AND t.category=v.category
      WHERE upper(replace(t.label,' ','')) IN ('TOTALCARS','TOTALTRUCKS','TOTALBUSES','TOTALTRACTORS','TOTAL2/3WHEELERS')
      GROUP BY t.source_row""").fetchall()
    mismatches = [r for r in controls if r[1] != r[2]]
    if mismatches:
        raise ValueError(
            f"PAMA source subtotal reconciliation failed: {mismatches[:5]}"
        )
    if len(controls) < 1900:
        raise ValueError("Insufficient source subtotal controls")
    if (
        conn.execute("SELECT COUNT(DISTINCT period_key) FROM Fact_Market").fetchone()[0]
        < 200
    ):
        raise ValueError("Historical market coverage incomplete")
    return {
        "integrity": "ok",
        "foreign_key_orphans": 0,
        "duplicate_market_grains": 0,
        "market_subtotal_checks": len(controls),
        "counts": counts,
        "rawalpindi_calls": conn.execute("SELECT COUNT(*) FROM vw_rawalpindi_calls").fetchone()[0],
        "canonical_accident_rows": conn.execute(
            "SELECT COUNT(*) FROM vw_accidents"
        ).fetchone()[0],
        "issues_by_type": dict(
            conn.execute(
                "SELECT issue_type,COUNT(*) FROM Data_Quality_Issues GROUP BY issue_type"
            )
        ),
    }


def build(target=DB):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((DATA / "download_manifest.json").read_text())
    for item in manifest:
        if (
            hashlib.sha256((ROOT / item["file"]).read_bytes()).hexdigest()
            != item["sha256"]
        ):
            raise ValueError(f"Checksum mismatch: {item['id']}")
    started = datetime.now(timezone.utc).isoformat()
    fd, temp = tempfile.mkstemp(
        prefix="pakistan_staging_", suffix=".db", dir=target.parent
    )
    os.close(fd)
    conn = sqlite3.connect(temp)
    try:
        conn.executescript((ROOT / "sql/05_schema_pakistan.sql").read_text())
        loader = Loader(conn)
        for item in manifest:
            loader.insert(
                "Source_Registry",
                source_key=item["id"],
                title=item["title"],
                source_url=item["page"],
                publisher_url=item.get("publisher_url", item["url"]),
                license=item["license"],
                downloaded_at=item["downloaded_at"],
                sha256=item["sha256"],
                local_file=item["file"],
                raw_rows=item["rows_downloaded"],
                notes=item.get("notes"),
            )
        for fn in [
            load_market,
            load_listings,
            load_reviews,
            load_accidents,
            load_regional,
        ]:
            print(getattr(fn, "__name__", "loader"), flush=True)
            fn(loader)
        from pakistan.scenarios import generate

        from pakistan.evidence import extract

        from pakistan import rawalpindi

        rawalpindi.load(loader, RAW / "rawalpindi-rta.zip")
        extract(conn)
        scenarios = generate(conn)
        report = validate(conn)
        report["synthetic_scenarios"] = scenarios
        loader.insert(
            "ETL_Execution_Log",
            run_id=str(uuid.uuid4()),
            started_at=started,
            completed_at=datetime.now(timezone.utc).isoformat(),
            status="SUCCESS",
            fact_rows=sum(report["counts"].values()),
            validation_json=json.dumps(report),
        )
        conn.commit()
        conn.close()
        os.replace(temp, target)
    except Exception:
        conn.close()
        Path(temp).unlink(missing_ok=True)
        raise
    (DATA / "validation_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    build()
