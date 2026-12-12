# Automotive Safety Intelligence Data Warehouse with BI Analytics

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.15-blue.svg)](https://www.python.org/)
[![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20SQLite-green.svg)](https://www.postgresql.org/)
[![BI](https://img.shields.io/badge/BI-Streamlit%20%7C%20Power%20BI-orange.svg)](https://streamlit.io/)
[![Verification](https://img.shields.io/badge/Verification-SQLite%20Verified-brightgreen.svg)](#)

A finalized **Automotive Product Quality and Safety Intelligence Data Warehouse & BI Platform** integrating five regulatory streams from the **National Highway Traffic Safety Administration (NHTSA) Office of Defects Investigation (ODI)**.

> **Operational Scope:** **SQLite** (`data/automotive_safety_dw.db`) is the validated, operational warehouse backend for the MVP demonstration (read-only connections for Streamlit and Power BI exports). **PostgreSQL** and **Microsoft Fabric** are documented as future cloud/enterprise enhancements because neither a local PostgreSQL server nor Fabric capacity/credentials are provisioned in this environment.

---

## 🚀 Executive Summary & Highlights

- **Authentic NHTSA Data Across 5 Domains:** 9 official NHTSA ZIP archives powering Vehicle Complaints, Safety Recalls, Defect Investigations, Manufacturer Communications (TSBs), and Part 573 Quarterly Recall Reports.
- **Enterprise Dimensional Model:** 8 conformed dimensions, 5 fact tables (**3,275,958 fact rows**; **3,655,302 total rows across all 17 tables**), 2 bridge tables, and 2 governance tables.
- **Verified Referential Integrity:** 0 duplicate primary keys across all 17 tables, 0 orphan keys across 23 declared foreign keys, and 0 NULLs in complaint crash/fire flags and quarterly completion percentages.
- **9-Page Interactive Streamlit BI Cockpit:** Strictly read-only SQLite connection (`mode=ro`, `query_only=ON`), transparent filter scoping, NULL-safe `N/A` formatting, cross-domain bridge traceability, ETL governance monitoring, statistical anomaly signals, and a read-only **AI Intelligence** workspace.
- **AI / Statistical Analytics (Verified Baselines):** Annual complaint-count-change Z-score & unaddressed severity signal detector (`SafetyAnomalyDetector`) plus a rolling-origin backtested persistence forecast baseline (`MAE = 10,618.6`, `RMSE = 12,350.7`, `sMAPE = 11.98%`). No fabricated ML classifiers are claimed.
- **Power BI Package:** 24 deterministically ordered CSV exports (`powerbi/exported_views/` + `export_manifest.json`), audited DAX measure formulas (`powerbi/dax_measures.txt`), and a corrected 4-page Power BI implementation guide.
- **University Presentation:** Updated 9-slide PowerPoint deck aligned with verified metrics (`presentation/Automotive_Safety_Warehouse_Presentation.pptx`).

---

## 📊 Warehouse Topology & Verified Counts

All table counts below were verified directly against the read-only SQLite warehouse (`data/automotive_safety_dw.db`).

| Entity Name | Entity Type | Verified Rows | Grain / Purpose |
| :--- | :--- | ---: | :--- |
| **`Dim_Date`** | Conformed Dimension | **18,629** | Calendar days (1980–2030) plus `-1` Unknown |
| **`Dim_Vehicle`** | Conformed Dimension | **107,001** | Unique `(Make, Model, Model_Year)` configurations |
| **`Dim_Manufacturer`** | Conformed Dimension | **4,648** | Legal entities mapped to normalized parent OEMs |
| **`Dim_Component`** | Conformed Dimension | **815** | Standardized 18 safety systems with hazard tiering |
| **`Dim_Geography`** | Conformed Dimension | **55** | US 50 States, DC, territories, and `XX` Unknown |
| **`Dim_ComplaintType`** | Type Dimension | **9** | Intake channel taxonomy (`EVOQ`, `IVOQ`, `VOQ`, etc.) |
| **`Dim_InvestigationStatus`** | Type Dimension | **19** | Investigation type × status combinations |
| **`Dim_CommunicationType`** | Type Dimension | **2** | Communication source period labels (`2015-2019`, `2020-2024`) |
| **`Fact_Complaints`** | Core Fact | **907,934** | Consumer field allegations (100% of 2015–2024 core dates verified) |
| **`Fact_Recalls`** | Core Fact | **329,949** | Recall application rows across **30,465** distinct campaigns |
| **`Fact_Investigations`** | Regulatory Fact | **154,502** | Federal inquiry rows across **5,359** distinct `nvs_id` cases |
| **`Fact_Communications`** | Technical Fact | **1,806,153** | Manufacturer TSB rows (`880,176` in `2015-2019`; `925,977` in `2020-2024`) |
| **`Fact_Recall_Quarterly`** | Regulatory Fact | **77,420** | Part 573 remedy completion filings |
| **`Bridge_InvestigationRecall`** | Bridge | **52,081** | Verified investigation-to-recall campaign matches (**1,454** NVS IDs / **2,453** campaigns) |
| **`Bridge_RecallVehicle`** | Bridge | **196,071** | Campaign-to-vehicle applicability rows |
| **`ETL_Execution_Log`** | Governance | **5** | ETL execution audit trail |
| **`Source_Registry`** | Governance | **9** | Source archive inventory with SHA-256 checksums |
| **Five Fact Tables** | **Fact Subtotal** | **3,275,958** | Core fact records across all 5 NHTSA domains |
| **All 17 Physical Tables** | **Full Warehouse** | **3,655,302** | Dimensions + Facts + Bridges + Governance (`0` duplicate PKs, `0` FK orphans) |

---

## 📁 Project Directory Structure

```
Automotive_Safety_Warehouse/
├── .env.example                               # Safe environment template
├── README.md                                  # Executive documentation
├── requirements.txt                           # Python dependencies
├── config.py                                  # Central configuration, paths, OEM mappings, ETL mode
│
├── data/
│   ├── automotive_safety_dw.db                # SQLite warehouse database (1.6 GB, core 2015-2024)
│   ├── automotive_safety_dw.pre_upgrade.bak   # Pre-upgrade backup baseline
│   └── processed/                             # Processed analytical datasets
│
├── etl/
│   ├── __init__.py
│   ├── db_connector.py                        # Unified PostgreSQL/SQLite dual-backend connector
│   ├── extract.py                             # Zero-disk zip streaming reader
│   ├── load_dimensions.py                     # Dimension generator with 8 dim caches
│   ├── migrate_sqlite_to_postgres.py          # Chunked SQLite → PostgreSQL migration
│   ├── transform_complaints.py                # Core 2015-2024 date-filtered complaint loading
│   ├── transform_recalls.py                   # Pre/Post-2010 recalls + Bridge_RecallVehicle
│   ├── transform_investigations.py            # Investigation status key + duration calculation
│   ├── transform_communications.py            # 2015-2024 archive-scoped TSB loading
│   ├── transform_quarterly.py                 # Part 573 remedy completion rate calculations
│   ├── reconciliation.py                      # Source-to-target reconciliation & integrity auditor
│   └── run_etl.py                             # Master ETL orchestrator with governance logging
│
├── sql/
│   ├── 01_schema_postgres.sql                 # PostgreSQL DDL artifact (not run)
│   ├── 02_schema_sqlite.sql                   # Portable SQLite DDL
│   ├── 03_views_analytics.sql                 # 8 Kimball drill-across analytical views
│   ├── 03_views_postgres.sql                  # PostgreSQL-specific analytical views
│   └── 04_analytical_queries.sql              # Presentation-ready verification SQL queries
│
├── analytics/
│   ├── __init__.py
│   ├── ai_service.py                          # Read-only AI workspace services & forecast baseline
│   ├── anomaly_detection.py                   # Annual complaint-change Z-score & severity detector
│   ├── create_views.py                        # View execution script
│   ├── dashboard_queries.py                   # Scoped, NULL-safe query helpers for Streamlit
│   └── test_queries.py                        # Read-only analytical SQL verification runner
│
├── dashboard/
│   └── app.py                                 # Interactive 9-page read-only Streamlit BI app
│
├── powerbi/
│   ├── PowerBI_Implementation_Guide.md        # 4-page dashboard blueprint and model guide
│   ├── dax_measures.txt                       # Production DAX measure formulas
│   ├── export_powerbi_data.py                 # Deterministic read-only CSV exporter
│   └── exported_views/                        # 24 curated CSV files + export_manifest.json
│
├── reports/
│   ├── data_quality_report.md                 # Data quality audit & hygiene findings
│   ├── source_to_target_reconciliation.md     # Reconciliation & FK verification matrix
│   └── kpi_reconciliation.md                  # KPI cross-verification (SQL vs Streamlit vs DAX)
│
├── tests/
│   ├── test_ai_service.py                     # 9 unit tests for AI Intelligence services
│   ├── test_connector_and_exports.py          # Read-only connector & Power BI export tests
│   ├── test_dashboard_correctness.py          # 9 anomaly & dashboard correctness tests
│   ├── test_dashboard_queries.py              # 16 filter-scope, grain & NULL-handling tests
│   ├── test_kpi_contracts.py                  # 5 KPI grain contract tests
│   └── test_warehouse.py                      # 6 live SQLite warehouse & integrity tests
│
├── AI_HANDOVER/                               # Independent technical validation & roadmap reports
│
├── docs/
│   ├── architecture.md                        # Architecture overview & Mermaid diagrams
│   ├── star_schema.md                         # Star schema ER diagram & entity definitions
│   └── data_dictionary.md                     # Field-level data dictionary
│
└── presentation/
    ├── generate_presentation.py               # Slide deck generator using python-pptx
    └── Automotive_Safety_Warehouse_Presentation.pptx # Updated 9-slide PowerPoint presentation
```

---

## 🛠️ Step-by-Step Execution Guide

### 1. Environment Setup
```bash
# Clone or navigate to the workspace
cd Automotive_Safety_Warehouse

# Install required dependencies
pip install -r requirements.txt
```

### 2. Run Master ETL Pipeline (Optional if DB already built)
To rebuild or rerun the full streaming ingestion:
```bash
python etl/run_etl.py
```
*The configured ETL_MODE defaults to `CORE_2015_2024`; the configuration defines 2015–2024 scope. Successful period coverage, total processed volume, and memory use have not been independently verified. Set `ETL_MODE=FULL` in `.env` to request all years.*

### 3. Verify Automated Test Suite
Run all automated unit, KPI, dashboard, export, and live warehouse integrity tests:
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```
*(To run only fast fixture tests without scanning the 1.6 GB warehouse, run: `python -m unittest tests/test_kpi_contracts.py tests/test_dashboard_queries.py tests/test_dashboard_correctness.py tests/test_ai_service.py tests/test_connector_and_exports.py`.)*

### 4. Verify Analytical SQL Queries
Execute the 7 analytical queries via read-only connection:
```bash
python -u analytics/test_queries.py
```

### 5. Launch the Interactive Streamlit BI Dashboard (Teacher Demonstration)
Start the 9-page read-only dashboard:
```bash
python -m streamlit run dashboard/app.py --server.port 8501
```
Open **[http://localhost:8501](http://localhost:8501)** in your web browser.

**Recommended 5-Minute Live Walkthrough:**
1. **Page 1 (Executive Intelligence):** Show 2015–2024 default metrics (`907,934` complaints, `5.2%` crash incidence, `9,993` campaigns for 2015–2024 / `30,465` across all loaded recall years), then change year slider to `1995–2014` to demonstrate explicit out-of-coverage handling (`N/A`).
2. **Page 2 & 3 (Complaints & Recalls):** Filter complaints by Make (`TESLA` / `FORD`) and inspect source narrative details; switch to Recalls for `Do-Not-Drive` (`213` campaigns) and `Park-Outside` (`107` campaigns) + Part 573 quarterly completion tracking.
3. **Page 4 & 6 (Investigations & Cross-Domain):** Compare investigation rows vs distinct NVS IDs and show verified `Bridge_InvestigationRecall` links separately from vehicle-level co-occurrence.
4. **Page 8 & 9 (Anomalies & AI Intelligence):** Show explainable annual complaint-change Z-score signals (disclaimed as non-defects) and explore Page 9's backtested persistence forecast baseline + allowlisted natural-language Q&A.

### 6. Export Power BI CSV Datasets
Regenerate deterministic curated CSVs and `export_manifest.json` via read-only SQLite connection:
```bash
python -u powerbi/export_powerbi_data.py
```

### 7. Generate / View the University Presentation Deck
Re-generate the PowerPoint presentation at any time:
```bash
python presentation/generate_presentation.py
```
The file is saved to `presentation/Automotive_Safety_Warehouse_Presentation.pptx`.

---

## 🔬 Verified Analytical Highlights (Core 2015–2024 Complaints)

1. **Air Bag System Post-Collision Reporting:**  
   Among **93,428** consumer air bag complaints, **13.54%** (`12,653`) involved a crash flag and `13,619` injuries. This reflects post-collision reporting behavior rather than an engineering failure rate or fleet hazard ratio.
2. **Fire-Flagged Complaint Concentration:**  
   `ENGINE & COOLING` (`5,723` fire-flagged allegations across `123,658` complaints) and `ELECTRICAL SYSTEM` (`5,210` fire-flagged allegations across `112,558` complaints) lead thermal complaint volume.
3. **Investigation-to-Recall Linkage:**  
   `Bridge_InvestigationRecall` contains **52,081** verified campaign-number matches covering **1,454** distinct NVS IDs and **2,453** recall campaigns (while transparently preserving `73,680` non-null unmatched and `28,741` null `campno` investigation rows).
4. **Urgent Safety Advisories:**  
   Identified **213 distinct Do-Not-Drive campaigns** (`2,141` flagged recall rows) and **107 distinct Park-Outside campaigns** (`1,432` flagged recall rows) out of `30,465` distinct campaigns (`1,391,829,178` sum of per-campaign maximum affected-unit estimates).
5. **Anomaly & Forecast Baseline (2015–2024):**  
   `SafetyAnomalyDetector(min_complaints=15)` flags **10,083** annual vehicle-component signals (**70** `CRITICAL / UNADDRESSED`, **130** `HIGH ANOMALY` increases, **136** total with `complaint_z_score >= 2.5`). The persistence forecast baseline yields `MAE = 10,618.6`, `RMSE = 12,350.7`, `sMAPE = 11.98%` over 9 rolling-origin periods.

---

## ⚠️ Known Limitations & Future Cloud Enhancements

- **PostgreSQL Deployment Deferred:** Production PostgreSQL DDL and migration scripts exist (`sql/01_schema_postgres.sql`, `etl/migrate_sqlite_to_postgres.py`), but no local PostgreSQL server or driver (`psycopg2`/`psycopg`) is installed and documented migration blockers remain (`AI_HANDOVER/POSTGRESQL_READINESS_AUDIT.md`).
- **Power BI Desktop Unavailable Locally:** All 24 CSVs (`export_manifest.json`) and DAX measures are prepared and validated, but no `.pbix` file could be compiled/opened locally because Power BI Desktop is not installed.
- **Microsoft Fabric Integration (Future Enhancement):** Environment checks confirmed no Azure/Fabric CLI (`az`/`fab`), credentials, workspace, or capacity are available on this machine. Recommended cloud architecture once Fabric capacity is provisioned: create a Fabric Lakehouse, upload the full CSV views from `powerbi/exported_views/` into Delta tables (`Fact_*`, `Dim_*`, `Bridge_*`), orchestrate incremental refreshes via a Fabric Data Pipeline, and connect Power BI in Direct Lake mode using `powerbi/dax_measures.txt`.
- **Non-Enforced Campaign Joins & Sampled Fact CSVs:** `campno` links across recalls/investigations/quarterly tables are logical joins rather than declared foreign keys; `fact_*_sample.csv` files are row-limited (25k–50k) extracts for schema prototyping and must not be summed as full-table KPIs.

---

## 📋 Acceptance Verification Matrix

| Requirement | Deliverable | Status | Evidence |
| :--- | :--- | :--- | :--- |
| **Real NHTSA Source Data** | 9 official ZIP archives | **VERIFIED** | `test_01_source_archives_exist` passes; all 5 domains loaded |
| **Dimensional SQLite Warehouse** | 17 tables + 8 analytical views | **VERIFIED** | 3,655,302 total rows; `0` duplicate PKs; `0` FK orphans; all 8 views executed |
| **Analytical SQL Queries** | 7 presentation SQL queries | **VERIFIED** | `python -u analytics/test_queries.py` executes cleanly read-only |
| **Interactive BI Dashboard** | 9-page read-only Streamlit app | **VERIFIED** | Tested across all 9 pages + 7 AI workspaces + HTTP 200 live check |
| **Power BI Export Package** | 24 CSVs + manifest + DAX + guide | **VERIFIED** | Deterministic read-only export completed (`export_manifest.json`) |
| **AI / Anomaly Analytics** | `anomaly_detection.py` + `ai_service.py` | **VERIFIED** | Backtested baseline + filtered Z-score detector verified on real data |
| **PostgreSQL & Microsoft Fabric** | Cloud / RDBMS extensions | **FUTURE ENHANCEMENT** | Unavailable in local environment (`POSTGRESQL_READINESS_AUDIT.md`) |
| **Presentation Deliverable** | 9-slide PowerPoint deck | **VERIFIED** | `presentation/Automotive_Safety_Warehouse_Presentation.pptx` regenerated |

---
*Developed for University Capstone Presentation in Data Warehouse Architecture and Big Data Analytics.*
