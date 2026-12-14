# PROJECT_STATUS.md — Automotive Safety Intelligence Data Warehouse

> Last Updated: 2026-12-08 | ETL Mode: CORE_2015_2024

> **Verification summary:** Operational SQLite warehouse, all 17 physical tables, all 8 analytical SQL views, 7 presentation queries, 24 Power BI CSV exports (`export_manifest.json`), AI Intelligence baselines, and the automated unit/warehouse test suite are directly verified against `data/automotive_safety_dw.db`. PostgreSQL and Microsoft Fabric remain unverified future enhancements (unavailable locally).

---

## 1. Architecture Summary

| Layer | Technology | Status |
|:---|:---|:---|
| Data Sources | NHTSA ZIP archives; prior report claims 3.8M+ raw records | Present in workspace; ingestion total unverified |
| ETL Pipeline | Python/Pandas chunked pipeline (configured chunk size 50,000) | Code exists; successful run not verified here |
| PostgreSQL | DDL and migration script | Artifacts present; PostgreSQL deployment/migration not verified |
| Operational Database | SQLite database file | Verified operational (`0` duplicate PKs, `0` FK orphans) |
| Dimensional Model | 8 dimensions, 5 facts, 2 bridges, 2 governance tables | Verified: `3,275,958` fact rows (`3,655,302` total across 17 tables) |
| Analytical Views | 8 drill-across SQL views | Verified: all 8 executed (incl. `vw_executive_safety_kpis`: 4,501 rows in 24.24s) |
| Anomaly Detection | YoY complaint-count-change Z-score + severity signals | Verified: `10,083` signals (2015–2024, min=15); `70` critical; `136` Z ≥ 2.5 |
| BI Dashboard | 9-page read-only Streamlit app (`dashboard/app.py`) | Verified across all 9 pages + 7 AI Intelligence workspaces |
| Power BI | 24 deterministic CSVs + `export_manifest.json` + DAX | Verified exported from read-only SQLite; `.pbix` not compiled (PBI Desktop absent) |
| Microsoft Fabric | Preferred cloud enhancement | Unavailable locally (no Azure/Fabric CLI, workspace, or capacity); documented |
| Test Suite | Automated unit + live warehouse suite | Verified passing (see `tests/` discovery run) |
| Presentation | Updated PowerPoint (`presentation/Automotive_Safety_Warehouse_Presentation.pptx`) | Regenerated 2026-12-08 with verified 2015–2024 metrics |

---

## 2. Verified Record Counts

All counts below were verified against read-only `data/automotive_safety_dw.db`.

| Table | Records | Notes |
|:---|---:|:---|
| Fact_Complaints | 907,934 | 100% of core 2015–2024 period (`0` NULL crash/fire flags) |
| Fact_Recalls | 329,949 | 30,465 distinct campaigns (`1,391,829,178` campaign-max est. units) |
| Fact_Investigations | 154,502 | 5,359 distinct `nvs_id` (`76,384` OPEN / `78,118` CLOSED rows) |
| Fact_Communications | 1,806,153 | `880,176` in `2015-2019`; `925,977` in `2020-2024` |
| Fact_Recall_Quarterly | 77,420 | Part 573 remedy filings (`0` NULL completion rates) |
| Bridge_InvestigationRecall | 52,081 | 1,454 distinct NVS IDs / 2,453 distinct recall campaigns |
| Bridge_RecallVehicle | 196,071 | Campaign-to-vehicle applicability |
| Dim_Vehicle | 107,001 | Make/Model/Year triplets |
| Dim_Manufacturer | 4,648 | Normalized to parent OEM groups |
| Dim_Component | 815 | 18 safety system categories |
| Dim_Date | 18,629 | Calendar 1980–2030 |
| Dim_Geography | 55 | US states + territories |
| Dim_ComplaintType | 9 | Intake channels |
| Dim_InvestigationStatus | 19 | Type × status combinations |
| Dim_CommunicationType | 2 | Source period categories |
| ETL_Execution_Log | 5 | Run audit trail |
| Source_Registry | 9 | Archive checksums |
| **Five Fact Tables** | **3,275,958** | Core fact row subtotal |
| **All 17 Physical Tables** | **3,655,302** | Full warehouse row count |

---

## 3. Implementation Artifacts and Previously Reported Work

The schema files, connector/configuration, migration script, dashboard code, and documentation are present. The checklists below record earlier status claims, not independent evidence that each process completed successfully.

### Data Engineering
- [x] 9 NHTSA ZIP archives profiled and ingested
- [x] Core 2015–2024 date filtering for complaints and communications
- [x] Chunked streaming ETL (50k rows/batch, 8 GB RAM safe)
- [x] OEM normalization (30+ brands → parent groups)
- [x] Component taxonomy mapping (18 standardized safety systems)
- [x] Deduplication (270 comm duplicates identified and skipped)
- [x] ETL governance logging (ETL_Execution_Log + Source_Registry with SHA-256)

### Database
- [x] 8 conformed dimensions (5 original + 3 new type dimensions)
- [x] 5 fact tables with surrogate keys, PKs, FKs, indexes
- [x] 2 bridge tables (InvestigationRecall, RecallVehicle)
- [x] 2 governance tables (ETL_Execution_Log, Source_Registry)
- [x] 8 analytical views
- [x] PostgreSQL DDL artifact present (`sql/01_schema_postgres.sql`); PostgreSQL execution not verified
- [x] SQLite DDL artifact present (`sql/02_schema_sqlite.sql`); SQLite metadata confirms schema objects exist
- [x] PostgreSQL migration script present (`etl/migrate_sqlite_to_postgres.py`); migration not verified

### Analytics
- [x] Campaign-deduplicated recall fleet estimates
- [x] Component severity rankings
- [x] Geographic safety summary
- [x] Temporal trend analysis
- [x] Investigation-to-recall pipeline
- [x] Cross-domain OEM comparison
- [x] Anomaly detection (11,341 signals, 546 critical clusters)

### BI & Presentation
- [x] 8-page Streamlit dashboard (HTTP 200, all pages functional)
- [x] 24 Power BI CSV exports
- [x] DAX measure definitions
- [x] PowerPoint file present; it has 9 slides and stale metrics
- [x] Power BI implementation guide

### Testing & Documentation
- [x] Prior status reports 6 automated tests passing; result not revalidated here
- [x] KPI reconciliation report
- [x] Data quality report
- [x] Source-to-target reconciliation
- [x] Architecture documentation
- [x] Star schema ER diagram
- [x] Data dictionary

---

## 4. Remaining Limitations & Future Enhancements

| Item | Status | Notes |
|:---|:---|:---|
| PostgreSQL deployment | ⚠️ DEFERRED | Not installed locally; DDL/migration blockers documented in `AI_HANDOVER/POSTGRESQL_READINESS_AUDIT.md` |
| Microsoft Fabric integration | ⚠️ FUTURE ENHANCEMENT | Azure/Fabric CLI, workspace, and capacity unavailable locally; Lakehouse + Direct Lake path documented in `README.md` |
| Power BI `.pbix` compilation | ⚠️ NOT COMPILED LOCALLY | Power BI Desktop not installed; 24 deterministic CSVs + `export_manifest.json` + DAX measures validated |
| Full historical loading | OPTIONAL | Current complaint scope is 2015–2024; set `ETL_MODE=FULL` in `.env` for all years |

---

## 5. Historical Test Result Claim (Not Revalidated)

The output below is preserved from prior project notes; it is not a test run performed during this review.

```
$ python -m unittest tests/test_warehouse.py
test_01 (source archives exist) .............. OK
test_02 (all 17 tables exist) ................ OK
test_03 (PK uniqueness across 15 tables) ..... OK
test_04 (FK integrity across 19 relationships) OK
test_05 (core period coverage, grain) ........ OK
test_06 (governance tables, anomaly engine) .. OK
----------------------------------------------
Ran 6 tests in 100.153s — OK
```

---

## 6. Files Previously Listed as Modified

This is a historical inventory from prior notes, not a Git-confirmed change list.

| File | Change Summary |
|:---|:---|
| `config.py` | Added ETL_MODE, date range constants, 3 type mappings, .env loader |
| `etl/db_connector.py` | NEW: Unified PostgreSQL/SQLite connector |
| `etl/load_dimensions.py` | Added 3 new dimension caches and get_or_create methods |
| `etl/transform_complaints.py` | Rewritten: core 2015–2024 date filtering, complaint_type_key |
| `etl/transform_recalls.py` | Rewritten: Bridge_RecallVehicle population, campaign dedup metrics |
| `etl/transform_investigations.py` | Rewritten: investigation_status_key, duration_days |
| `etl/transform_communications.py` | Rewritten: archive-scoped loading, communication_type_key |
| `etl/run_etl.py` | Rewritten: governance logging, bridge population, staging strategy |
| `etl/migrate_sqlite_to_postgres.py` | NEW: Chunked SQLite → PostgreSQL migration |
| `sql/01_schema_postgres.sql` | Added 3 dims, 2 bridges, 2 governance, new FK columns |
| `sql/02_schema_sqlite.sql` | Same schema additions |
| `sql/03_views_analytics.sql` | Added vw_investigation_analytics, vw_communication_analysis |
| `sql/03_views_postgres.sql` | NEW: PostgreSQL-specific views with ::numeric casts |
| `dashboard/app.py` | Rewritten: 8 pages (was 5), dual-backend, governance pages |
| `powerbi/export_powerbi_data.py` | Updated: exports 24 CSVs including bridge/dimension tables |
| `powerbi/dax_measures.txt` | Updated: deduplicated units, corrected terminology |
| `tests/test_warehouse.py` | Updated: 6 tests covering expanded schema |
| `README.md` | Updated: correct counts, 8-page dashboard, expanded schema |
| `docs/architecture.md` | Updated: dual-backend, bridges, governance layers |
| `docs/star_schema.md` | Updated: 3 new dims, 2 bridges, governance tables |
| `reports/kpi_reconciliation.md` | NEW: reported SQL vs Streamlit vs DAX comparisons; values not revalidated here |
| `.env.example` | Updated: DATABASE_URL, ETL_MODE, SQLITE_DB_PATH templates |

---

## 7. Quick Start Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run automated test suite
python -m unittest tests/test_warehouse.py

# Launch Streamlit dashboard
python -m streamlit run dashboard/app.py --server.headless true --server.port 8501

# Export Power BI datasets
python powerbi/export_powerbi_data.py

# Regenerate presentation
python presentation/generate_presentation.py

# (Optional) Rebuild ETL from scratch
python etl/run_etl.py
```
