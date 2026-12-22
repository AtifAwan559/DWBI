# Pakistan Automotive Market & Road Safety Intelligence

A working data warehouse and Streamlit BI project combining Pakistani vehicle-market data, road accidents, registrations, owner reviews, and emergency-response statistics.

The active project uses **real downloaded data**, stored locally in `data/pakistan/`. No synthetic records or artificial row multiplication are used. The original US/NHTSA implementation is retained as a legacy profile.

## Run locally

Python 3.12 is the tested environment. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pakistan.run
streamlit run dashboard/app.py
```

A virtual environment and built warehouse have already been created in this workspace. To start the existing dashboard:

```bash
.venv/bin/python -m streamlit run dashboard/app.py
```

Open http://localhost:8501.

## Download, rebuild, export, test

```bash
# Download missing sources, validate cached checksums, build and export
.venv/bin/python -m pakistan.run

# Rebuild entirely offline from downloaded source files
.venv/bin/python -m pakistan.run --offline

# Explicitly retrieve current editions from the registered URLs
.venv/bin/python -m pakistan.run --refresh

# Export every table and analytical view, without row limits
.venv/bin/python -m pakistan.export

# Bundle the installed database, raw sources, CSV exports and provenance
.venv/bin/python -m pakistan.bundle

# Fixture, source-reconciliation and dashboard tests
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
```

The familiar `python etl/run_etl.py` and `python powerbi/export_powerbi_data.py` entry points now default to Pakistan. The downloader needs network access; cached rebuilds and the dashboard do not.

## Installed data

| Fact table | Rows | Grain / coverage |
|---|---:|---|
| Fact_Market | 18,840 | Reported vehicle/model group × month × production/sales; July 2007–June 2026 |
| Fact_Listings | 38,415 | Historical listing source record after exact-content deduplication |
| Fact_Reviews | 2,808 | Source owner-review record with ratings |
| Fact_Accidents | 138 | Region × fiscal year × source edition; 86 canonical records |
| Fact_Registrations | 460 | Geography level × vehicle category; Punjab stock up to 2021 |
| Fact_District_Indicators | 280 | District × year × published indicator; 2011 and 2019 |
| Fact_Rescue_Snapshot | 37 | District × cumulative reporting window |
| Rawalpindi patient records | 46,187 | 40,561 grouped emergency calls |
| **Total fact rows** | **107,165** | Includes source editions of accident records, not unique incidents |

Raw listing downloads contain 44,446 rows; 6,031 exact repeated-content rows are excluded. Records without asking prices remain present with NULL prices. Source record counts must not be confused with accident counts or vehicle sales volumes.

## Sources

Ten downloaded resources are registered in `pakistan/sources.json`. The source manifest records URLs, retrieval timestamps, licenses as reported, SHA-256 hashes, and downloaded counts.

- [PAMA official monthly production and sales](https://pama.org.pk/monthly-production-sales-of-vehicles/): original historical workbook; the canonical market source.
- [Open Data Pakistan PAMA republication](https://opendata.com.pk/dataset/pama): archived for comparison only; conflicting rows and category omissions make it unsuitable for the active market facts.
- [Pakistan used cars](https://opendata.com.pk/dataset/pakistan-used-cars): historical listing dataset, accessed through the public CKAN API.
- [Detailed Pakistan vehicle listings](https://opendata.com.pk/dataset/cars-with-various-details-of-a-vehicle-from-entire-pakistan-region): historical vehicle specifications and asking prices.
- [Pakistan car reviews](https://opendata.com.pk/dataset/pakistan-car-reviews): owner ratings, with interface boilerplate removed from narrative fields.
- [PBS annual traffic accidents](https://www.pbs.gov.pk/wp-content/uploads/2020/07/Traffic-Accident-Yearly.pdf): primary annual series through FY 2022–23.
- [Historical accident republication](https://opendata.com.pk/dataset/traffic-accidents-in-pakistan-last-11-years): adds FY 2008–09 and 2009–10. Primary PBS rows take precedence in overlapping periods.
- [Punjab registered vehicles](https://opendata.com.pk/dataset/motor-vehicles-registered-by-type-division-and-district-the-punjab-uptil-2021): province/division/district registration stock.
- [Punjab district accident indicators](https://opendata.com.pk/dataset/punjab-accident-and-casualties): published regional ratios.
- [Rescue 1122 performance](https://www.rescue.gov.pk/performance.aspx): cumulative district activity; the downloaded reporting window is stored in Dim_Period.

No live PakWheels scraping is used. Public accessibility is not treated as a license: unspecified reuse terms remain explicit in Source_Registry. Preserve attribution and review the source terms before redistributing downloaded material.

## Dashboard workspaces

Overview; Vehicle market; Used-car listings; Road safety; Regional context; Owner reviews; Market & safety context; Sources & quality.

Filters are local to each workspace. Listings are analyzed one source at a time because cross-source vehicle identity cannot be established. The national comparison aligns monthly sales to July–June fiscal years and does not imply causation or calculate accident rates using sales as a fleet denominator.

## Data quality and publication

The pipeline verifies checksums, uses a new staging database, enforces foreign keys and business-grain uniqueness, reconciles **2,016 official PAMA monthly category subtotals**, and publishes with `os.replace` only after validation. A failed rebuild preserves the previous warehouse.

Known source issues are visible in the dashboard and `Data_Quality_Issues`: missing prices/vehicle identity, duplicate listing content, review-interface text, and two reported accident arithmetic inconsistencies. Original accident values remain unchanged. Unknown dates and numeric values remain unknown, not zero.

This is a reproducible **full-refresh** pipeline, not incremental CDC. Dimension history/SCD2 and model-level accident attribution are not implemented.

## Files

- `pakistan/download.py`: paginated source acquisition and checksums.
- `pakistan/build.py`: cleaning, dimensions, fact loading, source precedence, validation and publication.
- `sql/05_schema_pakistan.sql`: dimensional schema and analytical views.
- `pakistan/queries.py`: read-only analytical access.
- `dashboard/pakistan_app.py`: active BI application.
- `data/pakistan/pakistan_automotive_dw.db`: installed SQLite warehouse.
- `data/pakistan/raw/`: downloaded source snapshots.
- `data/pakistan/exports/`: full CSV datasets and export manifest for Power BI.
- `data/pakistan/validation_report.json`: actual computed audit results.
- `docs/pakistan_model.md`: grain, relationships, and KPI contracts.
- `powerbi/Pakistan_Implementation_Guide.md`: Power BI modeling and measures.

Generated data is git-ignored; the registered downloader makes it reproducible on another machine. Exact historical snapshots can be retained using the local dataset bundle rather than refreshed URLs.

The bundle is saved as `data/pakistan/pakistan_dataset_bundle.zip`. It includes data and documentation; use the repository code for rebuilding and running the dashboard. `requirements.lock` records the exact installed package versions for reproducible environment setup (`pip install -r requirements.lock`).

## Legacy US project

```bash
WAREHOUSE_PROFILE=us .venv/bin/python -m streamlit run dashboard/app.py
WAREHOUSE_PROFILE=us .venv/bin/python etl/run_etl.py
```

The US warehouse and NHTSA archives are not installed here. Its documentation is preserved in `docs/legacy_us_readme.md` and `docs/legacy_us_project_status.md`; older NHTSA reports and handover documents describe that legacy dataset, not this Pakistan build. US fixture tests remain runnable, while unavailable US live-database tests are explicitly skipped.

### Vehicle features, prices and simulated mechanical-fault scenarios

The **Synthetic safety scenarios** dashboard workspace connects real Pakistan listing profiles and advertised features to **10,000 explicitly synthetic** fault/severity scenarios. This is an academic demonstration of the intended vehicle-safety warehouse, not evidence that the referenced cars crashed. Official accident totals remain separate. Full provenance and assumptions: [model documentation](docs/pakistan_model.md#synthetic-vehicle-safety-teaching-layer).

Dataset: `data/pakistan/exports/vw_synthetic_vehicle_safety.csv`. Rebuild with `python -m pakistan.run --offline`; refresh the downloadable archive with `python -m pakistan.bundle`.

Scenario severity now uses the internally consistent PBS FY2021–22 fatal/nonfatal mix, with a source-linked calibration table. Owner-review topic excerpts are also available for inspection. Mechanical faults and vehicle–crash links remain simulated; this is historical decision support, not a real-time crash feed.

Open **Rawalpindi crash causes** for the [Rawalpindi records](https://www.kaggle.com/datasets/irakozekelly/road-traffic-accident-dataset-pakistan). Run `python -m pakistan.run` once to fetch the new archive before using offline mode.
