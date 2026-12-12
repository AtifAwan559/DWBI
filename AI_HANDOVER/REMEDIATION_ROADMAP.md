# Remediation Roadmap

**Project:** Automotive Product Quality and Safety Intelligence Data Warehouse  
**Planning date:** 2026-12-01  
**Planning basis:** `KPI_POWERBI_VALIDATION.md`, `STREAMLIT_VALIDATION.md`, `POSTGRESQL_READINESS_AUDIT.md`, plus inspection of the referenced schemas, views, dashboard, connector, ETL, tests, Power BI assets, and presentation generator.

## 1. Executive summary

The safest near-term objective is a reliable, demonstrable SQLite-backed project. SQLite is the configured and validated warehouse; it contains 17 tables and 8 views, passed `quick_check`, and has verified KPI results. This is a credible academic baseline if the dashboard, exports, documentation, and presentation are brought into line with those results and limitations.

PostgreSQL is a separate, gated workstream—not a shortcut for the current backend. Do not execute the present PostgreSQL DDL or migration script against a useful target. The DDL drops `safety_dw` with `CASCADE`, migration has an integer-to-boolean conversion blocker in its first table, and ETL still rebuilds a SQLite file. PostgreSQL should be considered only after non-destructive schema/migration work, backend support, and disposable-environment tests are complete.

The first implementation task should establish one canonical KPI contract and correct the stale KPI reconciliation claims. It should use only measured values in the KPI audit, distinguish fact rows from distinct entities, and establish fixture tests before dashboard or presentation changes.

### Operating principles

1. Keep the current SQLite database intact; no ETL rebuild is needed to address the roadmap's first tasks.
2. Do not treat source allegations as confirmed defects, campaign estimates as unique vehicles, campaign-number joins as enforced foreign keys, or row-limited CSVs as full extracts.
3. Keep source-code fixes, disposable-database tests, and an eventual production migration as separate approvals and operations.
4. Preserve verified existing calculations unless a focused parity test demonstrates a defect. In particular, the DAX distinct-campaign and distinct-NVS-ID definitions currently match the audited grains.
5. Do not publish historical figures from old reports or slides unless they match the validation evidence and declared scope.

## 2. Consolidated issue register

Each issue appears once here; task specifications reference issue IDs rather than restating the same issue as separate work.

| ID | Consolidated problem and evidence | Affected files/modules | Severity | Status | Consequence if unresolved |
|---|---|---|---|---|---|
| **I01** | **Metric grains and warehouse-total scope are inconsistent in older reconciliation/status materials.** The current audit verified 3,275,958 rows across the five fact tables but 3,655,302 across all 17 tables; 329,949 recall rows are not 30,465 campaigns; 154,502 investigation rows are not 5,359 distinct NVS IDs. The current DAX uses distinct campaign/NVS definitions, while older reconciliation text used row-count comparisons. | `reports/kpi_reconciliation.md`, `PROJECT_STATUS.md`, `README.md`, `powerbi/dax_measures.txt`, `tests/test_warehouse.py` | HIGH | **CONFIRMED** | KPIs and warehouse totals can be presented with the wrong grain or compared across unlike measures. |
| **I02** | **Campaign attribution has real unmatched/null values and the pipeline obscures them.** Audited counts: 73,680 non-null unmatched investigation campaign values, 28,741 null investigation campaign values, 16 unmatched quarterly campaign values; all 52,081 bridge rows match source investigation data and recall campaigns. Campaign values are not declared FKs. The investigation pipeline uses `COALESCE` to show zero recall measures for missing matches. | `etl/transform_investigations.py`, `etl/run_etl.py`, `etl/reconciliation.py`, `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql`, `reports/kpi_reconciliation.md` | HIGH | **CONFIRMED** | Users may interpret absent/unmatched attribution as a verified zero or causal link; later enforcement could reject valid source rows. |
| **I03** | **Executive KPI view execution and current output remain unverified.** Seven views executed successfully; the executive view was not executed because its plan scans multiple facts and uses temporary grouping/distinct operations. Its 4,501-row CSV does not prove current view output. | `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql`, `dashboard/app.py`, `powerbi/export_powerbi_data.py` | HIGH | **PARTIALLY VERIFIED** | The Executive and Cross-Domain pages and executive export may be slow, fail, or differ from prior CSV values. |
| **I04** | **Power BI CSV extracts mix full, filtered, derived, and limited data; cell-level parity was not checked.** Fact extracts are limited to 25,000/50,000 rows, several `LIMIT` queries have no `ORDER BY`, and the anomaly CSV was parsed but not regenerated. Structural parsing passed, but values were not compared row by row. | `powerbi/export_powerbi_data.py`, `powerbi/exported_views/`, `powerbi/dax_measures.txt`, `AI_HANDOVER/KPI_POWERBI_VALIDATION.md` | HIGH | **CONFIRMED limits; value parity UNVERIFIED** | Power BI measures on partial facts can undercount; sample selection can be unstable and mistaken for representative data. |
| **I05** | **Some analytics labels can overstate what is measured.** The campaign-unit calculation is a sum of per-campaign maximum estimates, not unique vehicles. Component crash incidence is complaint-record incidence; recurring “defects” are allegations. | `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql`, `dashboard/app.py`, `powerbi/dax_measures.txt`, `powerbi/PowerBI_Implementation_Guide.md` | MEDIUM | **CONFIRMED calculation; interpretation limits documented** | Users may interpret complaint proportions as failure rates or estimates as actual unique vehicles. |
| **I06** | **Dashboard filters do not consistently control the visible metrics.** The Executive year selector filters some facts but not communications or view-backed OEM/component charts. Complaint filters only affect the record explorer; other page filters affect only selected detail tables. The selector includes years outside the validated complaint period. | `dashboard/app.py`, `sql/03_views_analytics.sql` | HIGH | **CONFIRMED by source inspection** | One screen can juxtapose mismatched scopes and users may believe a filter applies to all components. |
| **I07** | **Investigation summary labels do not always match their aggregation.** The chart plots `investigation_rows` while saying “Investigations”; the duration view averages all non-NULL durations without restricting to closed cases although the chart title says “Closed.” | `dashboard/app.py`, `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql` | MEDIUM | **CONFIRMED SQL/label mismatch; contribution by open rows unqueried** | Investigation counts and average durations can be misunderstood as distinct cases and closed-only durations. |
| **I08** | **Some vehicle/component counts and detail tables use a different grain or arbitrary representative row.** `COUNT(DISTINCT vehicle_key)` counts make/model/model-year configurations; the component pie selects category/severity rows but labels slices by category alone; recall description uses lexical `MAX`; several top-50 queries have no deterministic order; “Paginated Top 50” is a single `LIMIT`. | `dashboard/app.py`, `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql`, `sql/02_schema_sqlite.sql` | MEDIUM | **CONFIRMED grain/query; duplicate pie categories PARTIALLY VERIFIED** | Counts and charts can imply model names or unique categories when they represent configurations or category/severity groups; displayed detail rows may vary. |
| **I09** | **The anomaly detector is not a time-velocity calculation and its z-score baseline is threshold-truncated.** It groups cumulative complaint counts without a complaint-date window; the baseline is calculated after filtering clusters below `min_complaints=15`. The “Z >= 2.5” card counts only the `HIGH ANOMALY` tier, excluding earlier critical classifications. | `analytics/anomaly_detection.py`, `dashboard/app.py`, `powerbi/export_powerbi_data.py`, `presentation/generate_presentation.py` | HIGH | **CONFIRMED by code inspection** | Statistical outputs can be presented as complaint acceleration or exact threshold counts when neither is what the calculation returns. |
| **I10** | **An empty anomaly result can crash the dashboard.** The detector returns a columnless empty DataFrame, then the page indexes columns such as `urgency_tier`. | `analytics/anomaly_detection.py`, `dashboard/app.py` | MEDIUM | **CONFIRMED conditional code path; not runtime-triggered** | A valid empty result becomes a page exception instead of a clear empty state. |
| **I11** | **Dashboard query failures and freshness/performance are not handled consistently.** Only the sidebar status query catches errors; `query_df` caches for five minutes despite “Live” labels; the broad anomaly queries are uncached and can repeat on reruns. | `dashboard/app.py`, `analytics/anomaly_detection.py`, `etl/db_connector.py` | MEDIUM | **CONFIRMED by code; runtime impact UNVERIFIED** | Users can see stale “live” values, opaque page failures, or repeated expensive queries. |
| **I12** | **Dashboard/report connections are not explicitly read-only.** SQLite uses ordinary `sqlite3.connect` and sets WAL mode; that setting can change journal state. | `etl/db_connector.py`, `dashboard/app.py`, `powerbi/export_powerbi_data.py`, `analytics/create_views.py` | HIGH | **CONFIRMED by source; whether startup changes files was not tested** | A read-focused dashboard/export process can have write-capable access and alter SQLite journal state. |
| **I13** | **PostgreSQL DDL/migration can destroy target data.** PostgreSQL DDL begins with `DROP SCHEMA IF EXISTS safety_dw CASCADE`; the migration executes and commits it without target identity checks, confirmation, or backup. | `sql/01_schema_postgres.sql`, `etl/migrate_sqlite_to_postgres.py` | CRITICAL | **CONFIRMED by source; never executed** | Existing objects/data in `safety_dw` can be irreversibly removed, including on an unintended target. |
| **I14** | **SQLite-to-PostgreSQL type conversion is incomplete.** Four boolean dimensions are SQLite integer 0/1 but PostgreSQL BOOLEAN; migration passes values unchanged and starts with `Dim_Date`. PostgreSQL also imposes text lengths, fixed numeric types/precision, and typed date/timestamps not profiled against the source. | `sql/01_schema_postgres.sql`, `sql/02_schema_sqlite.sql`, `etl/migrate_sqlite_to_postgres.py`, `etl/load_dimensions.py` | HIGH | **BOOLEAN blocker CONFIRMED; other conversion risks PARTIALLY VERIFIED** | Migration is expected to fail on its first table; other values may fail or round/truncate after schema creation. |
| **I15** | **Migration is not atomic, resumable, or sufficiently validated.** It commits DDL and each table independently, has no exception rollback/finally, no resume ledger, and prints completion even if a table count status is `FAIL`. No explicit post-copy PK/FK/campaign/view-value validation runs. | `etl/migrate_sqlite_to_postgres.py`, `etl/reconciliation.py`, `analytics/create_views.py` | HIGH | **CONFIRMED by source; behavior not executed** | Interrupted/failed runs can leave a partial target and report success; reruns drop and recreate the schema instead of safely resuming. |
| **I16** | **No local PostgreSQL deployment path is ready.** No server executable/service/process/default listener or Python driver was detected. Requirements omit psycopg; `.env.example` contains a SQLite URL template; project docs do not specify a PostgreSQL database name/role/connection policy. | `requirements.txt`, `.env.example`, `config.py`, `etl/db_connector.py`, `README.md`, `docs/architecture.md` | HIGH | **CONFIRMED for inspected local environment; remote PG UNVERIFIED** | PostgreSQL DDL, migration, performance, and consumer behavior cannot currently be exercised safely. |
| **I17** | **The ETL pipeline is SQLite-specific despite the dual-backend connector.** `run_etl.py` directly creates a SQLite staging file, applies SQLite DDL/PRAGMAs, and swaps the SQLite database. Loader/transforms use `?`, `INSERT OR IGNORE/REPLACE`, and SQLite connection APIs. | `etl/run_etl.py`, `etl/load_dimensions.py`, `etl/transform_complaints.py`, `etl/transform_recalls.py`, `etl/transform_investigations.py`, `etl/transform_communications.py`, `etl/transform_quarterly.py`, `etl/reconciliation.py` | HIGH | **CONFIRMED by source** | Setting `DATABASE_URL` to PostgreSQL will not move ETL writes; SQLite and PostgreSQL can diverge. |
| **I18** | **PostgreSQL consumer connections do not consistently resolve schema or use a supported SQL/driver path.** DDL creates `safety_dw`, but normal connector sessions do not set `search_path`; dashboard/anomaly queries use `?`; pandas is called with raw DBAPI connections; migration only requires psycopg2 while the connector separately supports psycopg. | `etl/db_connector.py`, `dashboard/app.py`, `analytics/anomaly_detection.py`, `analytics/create_views.py`, `analytics/test_queries.py`, `powerbi/export_powerbi_data.py`, `etl/migrate_sqlite_to_postgres.py`, `requirements.txt` | HIGH | **CONFIRMED code gaps; runtime behavior UNVERIFIED** | PostgreSQL queries may fail on missing relations, bind syntax, driver absence, or unsupported pandas connection use. |
| **I19** | **Power BI model guidance and refresh model are inconsistent with the schema/data.** Guide uses `Fact_Recalls.date_key` rather than `recall_date_key`, places repeated `Fact_Recalls.campno` on a one-side relationship, and suggests direct ODBC without verified configuration. Existing CSVs are static and include limited facts. | `powerbi/PowerBI_Implementation_Guide.md`, `powerbi/export_powerbi_data.py`, `powerbi/exported_views/`, `powerbi/dax_measures.txt` | MEDIUM | **CONFIRMED guide/query structure; actual Power BI Desktop model UNVERIFIED** | Relationships can be invalid/many-to-many and exports may be stale or undercount full facts. |
| **I20** | **Project docs and presentation retain contradictory, stale, or unsupported claims.** `reports/FINAL_INDEPENDENT_AUDIT.md` calls the project production-ready and says PostgreSQL DDL executes directly; README/status historically present 3,275,958 as total warehouse rows; the slide generator has older complaint/communications counts and 67.2% airbag incidence language that conflicts with the latest KPI audit. | `reports/FINAL_INDEPENDENT_AUDIT.md`, `README.md`, `PROJECT_STATUS.md`, `docs/architecture.md`, `docs/star_schema.md`, `reports/kpi_reconciliation.md`, `powerbi/PowerBI_Implementation_Guide.md`, `presentation/generate_presentation.py`, `.pptx` | MEDIUM | **CONFIRMED discrepancies; final rendering not inspected** | Reviewers may receive false readiness, scope, or KPI claims and lose confidence in the project. |
| **I21** | **Test and runtime evidence is incomplete for current behavior.** Existing six-test suite uses threshold assertions and direct SQLite behavior; historical 6/6 result was not rerun. Audits did not run dashboard pages visually or execute the executive view; exhaustive `integrity_check` and all CSV cell-level parity remain unverified. | `tests/test_warehouse.py`, dashboard/analytics tests to add, both audit reports | MEDIUM | **CONFIRMED coverage/evidence gaps; outcomes UNVERIFIED** | Regressions and cross-backend failures may pass the current narrow checks or remain undiscovered. |

## 3. Dependency map

```text
T01 KPI contract ──┬──> T02 campaign-link semantics
                   ├──> T03 dashboard metric grain/labels
                   ├──> T04 filter/scope behavior
                   ├──> T13 Power BI contract
                   └──> T16 documentation/presentation

T14 SQLite test harness ──> T02, T03, T04, T05, T06

T07 non-destructive PostgreSQL DDL ──> T08 schema/type mapping ──> T09 migration safety
T06 read-only access ──> T10 connection/backend configuration
T08 + T09 + T10 ──> T11 PostgreSQL ETL support
T10 ──> T12 PostgreSQL analytics/dashboard consumers
T11 + T12 ──> T13 Power BI export/model validation
T09 + T10 + T11 + T12 + T14 + approved PostgreSQL test environment ──> T15 PostgreSQL integration
T01–T06 + T13 + T14/T15 evidence ──> T16 docs and slides
T15 + explicit deployment approval + verified backup/rollback ──> T17 migration/cutover operation
```

T03–T06 are SQLite-testable and can proceed while PostgreSQL is unavailable. T07–T10 can be implemented and unit-tested without a PostgreSQL installation, but schema execution/conversion integration must wait for an isolated PostgreSQL instance. T11, T12, and T15 require PostgreSQL integration testing before they can be accepted as supported. T17 is a database operation, not a code task.

## 4. Ordered implementation phases

### A. Data correctness and KPI integrity

**A1. Establish canonical KPI semantics (T01).** Define row/campaign/case grains, period scope, and exact calculations from validated evidence. Preserve correct DAX definitions; correct conflicting reconciliation claims.

**A2. Make campaign linkage explicit (T02).** Retain matched, unmatched, and null states separately. Do not invent campaign links or add campaign foreign keys without approved data reconciliation.

### B. Streamlit dashboard defects

**B1. Correct displayed grains and labels (T03).** Align investigation charts/duration, vehicle-key labels, and component pie aggregation with their actual query grain.

**B2. Correct filter and period scope (T04).** Make applied filters visible and consistent, or explicitly label components that use a different period. Do not imply the year selector filters all cards/charts when it does not.

**B3. Make anomaly interpretation defensible (T05).** At minimum, rename cumulative-volume z-scores so they are not called velocity; calculate threshold counts from the exact predicate and handle empty output. A true time-velocity feature requires a separately approved time-window definition.

**B4. Make read/report behavior safe and failures legible (T06).** Separate read-only dashboard/export access from write paths, address stale “Live” labels/cache behavior, and provide explicit user-facing errors without broad silent catches.

### C. PostgreSQL schema and migration compatibility

**C1. Remove destructive schema behavior (T07).** The DDL/migration must never drop an existing `safety_dw` schema implicitly.

**C2. Align types and define explicit mappings (T08).** Resolve booleans, dates/timestamps, fixed widths, numeric precision, IDs, and NULL conversion. Keep campaign numbers as non-enforced links unless separately approved.

**C3. Make migration failure-safe and verifiable (T09).** Add safe target checks, consistent transaction/staging strategy, reliable failure status, and complete post-load reconciliation.

### D. ETL database abstraction and backend support

**D1. Define explicit backend/connection profiles (T10).** Use supported driver/dependency management, explicit schema resolution, safe role separation, and SQLAlchemy connections where appropriate.

**D2. Port ETL deliberately (T11).** Replace direct SQLite staging/file-swap behavior and SQLite-only SQL with a tested backend-aware loading strategy while preserving the existing SQLite path.

**D3. Port analytics and dashboard consumers (T12).** Use the supported connection/parameter model and ensure every connection resolves the target schema. Do not count the connector branch alone as PostgreSQL support.

### E. Power BI export consistency

**E1. Stabilize export contracts (T13).** Identify every export as full, filtered, derived, or limited; ensure deterministic ordering where subsets are intended and avoid using samples for full-table totals.

**E2. Repair the Power BI model.** Correct date-column and campaign cardinality guidance, refresh data only after source validation, and compare DAX/CSV results against canonical KPI definitions.

### F. Testing and end-to-end validation

**F1. Add focused SQLite regression tests early (T14).** Use small fixtures for grain, campaign deduplication, filters, empty results, NULLs, and export schemas. Keep tests independent of the production-sized database where possible.

**F2. Add disposable PostgreSQL integration and end-to-end tests (T15).** Test DDL, conversion, migration, sequence behavior, declared FKs, all views, consumer SQL, and export parity only after approval and provisioning of a test database.

### G. Presentation and project documentation

**G1. Refresh documentation and presentation last (T16).** Replace only claims supported by tests/reports, identify SQLite as the verified backend until PostgreSQL acceptance, and regenerate slides from verified definitions and values.

**G2. Separate operational cutover (T17).** Migration to an approved target requires explicit user approval, a restorable source backup, a maintenance plan, validation, and rollback. It is not part of source-code implementation or this planning task.

## 5. Detailed task specifications

### T01 — Canonical KPI contract and reconciliation

- **Objective:** Make the audited metric grain, filters, formulas, and terminology the single reference for code reviews and academic claims.
- **Likely files:** `reports/kpi_reconciliation.md`; add `tests/test_kpi_contracts.py`. Change `powerbi/dax_measures.txt` only if a focused parity test shows its current formula differs from the validated contract.
- **Required implementation:** Distinguish 3,275,958 fact rows from 3,655,302 total table rows; recall rows from distinct campaigns; investigation rows from distinct NVS IDs; source-period scope; complaint-level crash incidence; campaign-level maximum-unit estimate; and advisory campaign counts from flagged-row counts. Label all other historical values unverified.
- **Acceptance criteria:** Every listed KPI has an explicit numerator, denominator/grain, filter period, and source. No report equates the above row/entity grains. Verified values are quoted only with the audit's stated scope; values not checked remain unverified.
- **Tests needed:** Fixture tests for distinct `campno`, distinct `nvs_id`, per-campaign `MAX(potentially_affected)`, advisory campaigns versus flagged rows, and complaint crash incidence denominator.
- **Risks:** Avoid changing already-correct DAX definitions just to make stale reports agree.
- **Dependencies:** None; should precede dashboard, Power BI, and presentation changes.
- **Database/installation:** No database writes or PostgreSQL installation. Optional read-only SQLite checks only; fixture tests should not require production data.
- **Change class:** Documentation and tests; no data operation.

### T02 — Preserve campaign-link state and auditability

- **Objective:** Make direct matches, unmatched non-null references, and missing campaign numbers distinguishable without creating unsupported relationships.
- **Likely files:** `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql`, `etl/run_etl.py`, `etl/reconciliation.py`, `reports/kpi_reconciliation.md`; add `tests/test_campaign_linkage.py`.
- **Required implementation:** Expose match state in the investigation-to-recall analytics contract rather than making an unmatched campaign indistinguishable from zero affected units. Retain the bridge's investigation-key FK only; do not add `campno` FKs or synthesize links. Record separate counts for matched, unmatched, and null source campaign values.
- **Acceptance criteria:** Synthetic tests cover matched, unmatched, and null campaign cases; they produce distinct, truthful outputs. The pipeline does not multiply investigation rows. Existing bridge matches and known unmatched counts are accounted for when read-only baseline validation is approved.
- **Tests needed:** SQLite fixture SQL tests and a read-only reconciliation query against the existing warehouse; PostgreSQL view parity later in T15.
- **Risks:** Changing `COALESCE`/view columns affects Streamlit, CSV headers, and DAX; coordinate T03/T13 and document backward-incompatible output changes.
- **Dependencies:** T01; T14 fixture harness.
- **Database/installation:** Read-only SQLite baseline query may be used. No database writes or PostgreSQL installation for the source change.
- **Change class:** SQL/ETL/report code and tests; no ETL execution.

### T03 — Correct dashboard aggregation grain and labels

- **Objective:** Ensure dashboard visuals say what their queries measure.
- **Likely files:** `dashboard/app.py`, `sql/03_views_analytics.sql`, `sql/03_views_postgres.sql`; add `tests/test_dashboard_queries.py`.
- **Required implementation:** Plot/label investigation rows versus distinct NVS cases explicitly; make the duration chart either closed-only or rename it to match the actual aggregation; label distinct vehicle keys as make/model/model-year configurations; aggregate the component pie to category grain or label category/severity slices; describe affected units as estimates; avoid treating allegation-based “defects” as confirmed.
- **Acceptance criteria:** For fixture data with repeated NVS IDs, multiple statuses, multiple model years, and categories with multiple severity tiers, displayed labels and aggregation agree. A closed-only chart excludes non-closed cases if that title remains.
- **Tests needed:** Focused SQL/plot-input tests; no screenshot assertion until runtime testing is available.
- **Risks:** Avoid accidentally changing underlying KPI definitions while fixing presentation grain.
- **Dependencies:** T01, T14; T02 if linkage output columns change.
- **Database/installation:** SQLite fixtures; no write access or PostgreSQL required.
- **Change class:** Dashboard/view code and tests.

### T04 — Make dashboard filters and date scope explicit

- **Objective:** Prevent users from assuming filters apply to widgets that do not use them.
- **Likely files:** `dashboard/app.py`, possibly `sql/03_views_analytics.sql`; add/update `tests/test_dashboard_queries.py`.
- **Required implementation:** Define the period behavior for every Executive metric/chart. Apply the selected period to comparable datasets where valid; for communications, either map supported source periods deliberately or label it as all-source-period and outside the date filter. Make page-local filters' scope clear or apply them consistently. Remove unsupported years from the complaint selector or visibly indicate no complaint data there.
- **Acceptance criteria:** A filter-to-query matrix is testable; changing a filter changes every component described as filtered and leaves explicitly unfiltered components clearly marked. Empty/out-of-scope periods render a clear zero/empty state.
- **Tests needed:** Query parameter tests for selected year bounds, make, component, search, campaign, source period, and linkage selection.
- **Risks:** Communications use coarse source-period labels rather than an event date; do not imply precise year filtering where the data cannot support it.
- **Dependencies:** T01, T14.
- **Database/installation:** SQLite fixtures; no database writes or PostgreSQL required.
- **Change class:** Dashboard/view code and tests.

### T04.2 — Complete NULL-Safe Executive Aggregation — IMPLEMENTED

- Executive manufacturer crash totals now retain nullable `SUM` results and expose non-NULL observation counts; the dashboard formats unobserved values as `N/A`, while preserving measured zero and positive totals.
- The SQLite and PostgreSQL executive views preserve nullable crash, fire, injury, and death sums. The Cross-Domain crash column formats NULL as `N/A`.
- **Verification:** 15 dashboard-query tests, 9 dashboard-correctness tests, and 5 KPI-contract tests passed; the requested Python compilation passed. An in-memory test executed the current SQLite executive view definition, and the changed aggregate expressions were confirmed equivalent in the PostgreSQL view source.
- **Limitations:** No Streamlit runtime/visual test or PostgreSQL execution was performed. The project is untracked under the home-level Git root, so a baseline diff is unavailable.

### T05 — Correct anomaly methodology claims and empty results

- **Objective:** Make anomaly calculations, metric labels, and empty-data behavior internally consistent.
- **Likely files:** `analytics/anomaly_detection.py`, `dashboard/app.py`; add `tests/test_anomaly_detection.py`.
- **Required implementation:** For the minimal safe release, describe the current output as cumulative complaint-volume signals, not velocity. Compute/report the z-score threshold count from the score predicate itself, independently of urgency-tier assignment. Include below-threshold groups in the baseline if retaining a z-score comparison, or document and test another justified baseline. Return a stable empty result schema and render an explicit no-signals message.
- **Acceptance criteria:** No UI or slide calls the existing cross-sectional score “velocity”; `Z >= 2.5` matches the exact score predicate; empty data does not raise; critical/high tiers and score counts are separately interpretable. A true temporal velocity feature is not added without a defined time window and review.
- **Tests needed:** Empty frame, one-category/singleton baseline, zero standard deviation, threshold boundary, critical-plus-high-score overlap, and known synthetic groups.
- **Risks:** A baseline change can change signal counts substantially; do not carry old counts forward as expected results.
- **Dependencies:** T01, T14.
- **Database/installation:** Synthetic tests; a later approved read-only data run may be needed for new aggregate counts. No PostgreSQL required for SQLite remediation.
- **Change class:** Analytics/dashboard code and tests; no detector regeneration during this roadmap task.

### T06 — Separate read-only dashboard/export access and improve runtime failure handling

- **Objective:** Prevent read-focused consumers from requiring a write-capable SQLite connection and make stale/error states explicit.
- **Likely files:** `etl/db_connector.py`, `dashboard/app.py`, `powerbi/export_powerbi_data.py`; add connector tests.
- **Required implementation:** Provide an explicit read-only connection path for dashboard/export/reporting, avoid changing `journal_mode` on that path, and keep DDL/ETL writers on separately named write connections. Surface database failures with a concise user-visible error and logged context; do not silently substitute empty or stale results. Align the five-minute cache with “Live” labels or show a last-refresh indicator. Assess query plans before caching/optimizing broad anomaly and executive queries.
- **Acceptance criteria:** Read-only clients cannot write in tests; connection startup does not alter SQLite schema/journal settings; writer-only tools retain required access; database errors are visible; freshness labels describe actual cache behavior.
- **Tests needed:** Read-only insert rejection, writer connection success on a temporary fixture DB, error-path tests, cache freshness tests, and no broad live-table scans in unit tests.
- **Risks:** A global read-only connector would break view creation and ETL. Preserve a clear separation between readers and writers.
- **Dependencies:** T14; coordinate API design with T10.
- **Database/installation:** SQLite temporary test database; no production DB write. No PostgreSQL installation.
- **Change class:** Connector/dashboard/export source and tests.

### T07 — Remove destructive PostgreSQL schema setup

- **Objective:** Make schema setup incapable of silently deleting an existing target schema.
- **Likely files:** `sql/01_schema_postgres.sql`, `etl/migrate_sqlite_to_postgres.py`; add schema-safety tests.
- **Required implementation:** Remove implicit `DROP SCHEMA ... CASCADE`; require an explicitly isolated empty target or a versioned, reviewed migration. Add target identity checks and fail closed if the target is not the expected disposable environment.
- **Acceptance criteria:** Static checks reject destructive broad drops; applying setup to an existing fixture schema preserves unrelated objects/data; repeated setup is controlled and documented.
- **Tests needed:** Static DDL scan plus execution against an isolated disposable PostgreSQL database only after approval.
- **Risks:** Replacing destructive reset with unsafe `IF NOT EXISTS` can hide schema drift; use explicit versioning and preflight checks.
- **Dependencies:** None for source change; T14 for test harness. Must precede T08/T09 execution.
- **Database/installation:** No production database. PostgreSQL installation/test DB required only for integration acceptance.
- **Change class:** SQL/migration code; test execution is a separate disposable DB operation.

### T08 — Define PostgreSQL type and value mappings

- **Objective:** Make SQLite values insertable into PostgreSQL without silent corruption or runtime type errors.
- **Likely files:** `sql/01_schema_postgres.sql`, `sql/02_schema_sqlite.sql` only if a reviewed cross-schema contract requires changes, `etl/migrate_sqlite_to_postgres.py`; add `tests/test_migration_conversion.py`.
- **Required implementation:** Explicitly map 0/1/NULL integer flags to PostgreSQL boolean/NULL for all four boolean columns; profile and handle date/timestamp text, bounded VARCHARs, numeric widths/scale, NULLs, and integer ranges. Preserve key values and current FK declarations; do not add campaign FKs.
- **Acceptance criteria:** Mapping tests cover true/false/NULL, valid/invalid dates, max text lengths, numeric precision/overflow, and key values. All transformations are explicit, logged, and fail before target writes on unsupported values.
- **Tests needed:** Unit conversion tests and target-type insertion tests on an isolated PostgreSQL instance.
- **Risks:** Truncating text, rounding numeric measures, or converting invalid dates silently is unacceptable; reject or quarantine with counts rather than coerce without a documented rule.
- **Dependencies:** T07; T14.
- **Database/installation:** Unit tests need no PostgreSQL; insertion tests require an approved disposable PostgreSQL database.
- **Change class:** Schema/migration code and tests.

### T09 — Make migration atomic, resumable or safely restartable, and verifiable

- **Objective:** Ensure failures cannot be reported as success or leave an ambiguous target.
- **Likely files:** `etl/migrate_sqlite_to_postgres.py`; optionally add `etl/migration_validation.py` and `tests/test_migration.py`.
- **Required implementation:** Use consistent source snapshot access, an isolated staging schema/database, explicit transactions/rollback, cleanup in `finally`, clear failure propagation, and a documented safe restart strategy. Validate every table's source/target count, PK uniqueness, declared FKs, campaign anti-joins, sequence next values, and all views. Do not treat view creation alone as analytical validation.
- **Acceptance criteria:** Injected failures leave either a clean target or clearly marked staging target; reruns do not drop pre-existing data; any failed check produces a nonzero failure result; all 17 tables and 8 views are accounted for.
- **Tests needed:** Failure injection during DDL, mid-batch, and view creation; successful disposable migration; post-load reconciliation and sequence-generated insert tests.
- **Risks:** A single very large transaction may consume resources; staging is safer than exposing partial production data. Migration remains gated from production.
- **Dependencies:** T07, T08, T14.
- **Database/installation:** Requires a disposable PostgreSQL database for integration/failure tests; source SQLite access must be read-only and consistent. No live migration.
- **Change class:** Migration code/tests; database operation only against disposable test target.

### T10 — Make backend configuration and connections explicit

- **Objective:** Provide a supported, testable connection boundary for SQLite and PostgreSQL consumers.
- **Likely files:** `config.py`, `etl/db_connector.py`, `requirements.txt`, `.env.example`; add connector tests.
- **Required implementation:** Distinguish backend selection, target schema, and SQLite path without exposing secrets. Use a supported SQLAlchemy engine/connection with a chosen PostgreSQL driver; define per-role reader/writer behavior and schema resolution for every connection. Keep SQLite defaults and document PostgreSQL setup without credentials. Avoid import-time side effects where practical.
- **Acceptance criteria:** SQLite remains the default; invalid/unavailable PostgreSQL configuration fails clearly rather than silently selecting SQLite; `safety_dw` resolution is explicit; read-only and writer roles are distinct; secrets never appear in logs.
- **Tests needed:** Configuration parsing with redacted fixtures; SQLite connector tests; PostgreSQL connection/schema tests after environment approval.
- **Risks:** Adding the driver changes dependencies and requires installation review; do not put real connection strings in source or checked-in templates.
- **Dependencies:** T06 for reader/writer API; T07/T08 for target schema contract.
- **Database/installation:** SQLite tests need no installation. PostgreSQL driver installation and disposable server require explicit approval.
- **Change class:** Configuration/connector/dependency source changes; no database migration.

### T11 — Add a deliberate PostgreSQL ETL path

- **Objective:** Ensure configured ETL writes to the selected backend rather than rebuilding SQLite regardless of `DATABASE_URL`.
- **Likely files:** `etl/run_etl.py`, `etl/load_dimensions.py`, `etl/transform_complaints.py`, `etl/transform_recalls.py`, `etl/transform_investigations.py`, `etl/transform_communications.py`, `etl/transform_quarterly.py`, `etl/reconciliation.py`, and backend-specific schema/view application code.
- **Required implementation:** Replace direct SQLite staging/file swap for PostgreSQL with an explicit load strategy; adapt placeholders and upsert semantics; preserve chunked processing, bridge semantics, logging, and reconciliation. Keep the existing SQLite behavior working until parity tests pass.
- **Acceptance criteria:** Backend selection is honored by ETL; SQLite regression behavior is preserved; PostgreSQL load uses expected order, bounded batches, correct generated keys, consistent transactions, and no file unlink/move operations on PostgreSQL.
- **Tests needed:** Unit tests for transformed rows and upserts; SQLite staging integration; disposable PostgreSQL load test for each fact/dimension/bridge; failure rollback tests.
- **Risks:** Broad ETL rewrite can change data semantics. Port one load path at a time and compare against canonical KPI contracts; do not rerun production ETL as a test.
- **Dependencies:** T07–T10; T14.
- **Database/installation:** SQLite tests can run in fixtures. PostgreSQL integration requires approved installation/test database. No production ETL run in this task.
- **Change class:** ETL source/tests; target loading is separate from source implementation.

### T12 — Port analytics, Streamlit, and export queries to supported PostgreSQL connections

- **Objective:** Make all query consumers use consistent schema resolution and parameter binding while preserving SQLite results.
- **Likely files:** `dashboard/app.py`, `analytics/anomaly_detection.py`, `analytics/create_views.py`, `analytics/test_queries.py`, `powerbi/export_powerbi_data.py`, `etl/db_connector.py`.
- **Required implementation:** Use SQLAlchemy-supported `read_sql_query` connections and bound parameters; ensure every connection selects/qualifies `safety_dw`; keep read-only clients separate from the view-creation writer. Test PostgreSQL-specific view SQL independently.
- **Acceptance criteria:** No user-supplied values are interpolated as SQL; all parameterized queries execute on both supported backends; all eight views resolve; dashboard/export reads use read-only roles.
- **Tests needed:** Query tests for each page/filter, anomaly threshold binding, view-creation tests in disposable schemas, exporter smoke test to temporary output directory.
- **Risks:** Pandas/driver API differences and PostgreSQL case folding can cause subtle failures; test exact supported versions and avoid relying on developer search paths.
- **Dependencies:** T03–T06, T08, T10; T14.
- **Database/installation:** SQLite fixture tests require no PostgreSQL. PostgreSQL query tests require an approved disposable instance.
- **Change class:** Consumer source/tests; no production schema operation.

### T13 — Stabilize Power BI export and model contracts

- **Objective:** Make exports deterministic, clearly scoped, and consistent with database facts and DAX.
- **Likely files:** `powerbi/export_powerbi_data.py`, `powerbi/dax_measures.txt`, `powerbi/PowerBI_Implementation_Guide.md`, export tests.
- **Required implementation:** Inventory each export's full/filtered/derived/limited status in metadata or documentation; add deterministic ordering for intentional limits; prevent sample extracts from being described as full fact inputs; correct date and campaign relationship guidance; compare campaign-grain measures and distinct investigation measures to T01.
- **Acceptance criteria:** Export schema/header contracts are tested; row counts are independently reconciled; full and sample exports are unmistakably identified; the guide uses `recall_date_key` and does not place repeated campaign fact keys on the one side of a relationship.
- **Tests needed:** SQLite exporter tests using a temporary output directory, CSV parser/schema checks, limited-export determinism test, DAX formula review. Actual Power BI Desktop/ODBC validation is separate if available.
- **Risks:** Do not regenerate or overwrite the existing CSVs during development; use temporary test output until explicitly approved.
- **Dependencies:** T01, T02, T10, T12, T14.
- **Database/installation:** SQLite read-only source may be used for final reconciliations; no DB writes. PostgreSQL export parity requires T15 and a disposable/approved PG source. Power BI Desktop availability is unverified.
- **Change class:** Export/docs/tests; generation is a separate file operation.

### T14 — Build focused SQLite regression tests

- **Objective:** Replace reliance on historical test claims with small, reproducible tests for confirmed behavior and edge cases.
- **Likely files:** `tests/test_warehouse.py`; add focused `tests/test_kpi_contracts.py`, `tests/test_campaign_linkage.py`, `tests/test_dashboard_queries.py`, `tests/test_anomaly_detection.py`, and converter tests as needed.
- **Required implementation:** Use in-memory or temporary SQLite fixtures for KPI grain, campaign joins, parameter filters, NULLs, empty results, view grain, and export headers. Keep expensive real-warehouse checks opt-in and read-only; do not embed historical counts as assertions unless tied to the audited database snapshot and scope.
- **Acceptance criteria:** Tests run without ETL, live database writes, external packages beyond declared project dependencies, or the full-size warehouse; every confirmed issue has at least one focused regression test.
- **Tests needed:** Unit suite plus an optional read-only baseline validation command with documented cost and expected output.
- **Risks:** Existing `test_warehouse.py` invokes the anomaly detector and has broad database expectations; split fast fixture tests from large-data integration tests rather than making routine tests expensive.
- **Dependencies:** T01 starts the contracts; other feature tests can be added alongside T02–T13.
- **Database/installation:** No PostgreSQL installation; no production DB write. Optional validation uses read-only SQLite access.
- **Change class:** Tests only.

### T15 — PostgreSQL integration and end-to-end validation

- **Objective:** Demonstrate actual PostgreSQL support rather than infer it from DDL or connector code.
- **Likely files:** Add PostgreSQL integration test configuration/workflow and extend migration/consumer tests.
- **Required implementation:** On an approved disposable PostgreSQL instance, create the schema safely, migrate a controlled fixture and then a validated source snapshot, run constraints/views, and exercise ETL, analytics, dashboard queries, and export paths.
- **Acceptance criteria:** All 17 table counts, PK uniqueness, declared FKs, explicit campaign-link reconciliation, sequence behavior, and eight view outputs pass; KPI results match T01; all Streamlit query pages and export schemas work with the PostgreSQL role. Performance of the executive view is measured within an agreed bound.
- **Tests needed:** Disposable DB integration suite, migration interruption test, all-view smoke tests, dashboard query tests, export parity tests, and approved browser/runtime smoke checks.
- **Risks:** Prior audit rated the executive view potentially expensive; inspect plans and establish resource limits before running it. Never use an unknown/production database for tests.
- **Dependencies:** T07–T14 plus PostgreSQL environment and driver approval.
- **Database/installation:** **Requires PostgreSQL installation/provisioning and writes to a disposable database.** No production DB access.
- **Change class:** Test/environment operation; no production cutover.

### T16 — Refresh project documentation and presentation from verified evidence

- **Objective:** Make the academic deliverable consistent with the final tested SQLite or PostgreSQL implementation.
- **Likely files:** `README.md`, `PROJECT_STATUS.md`, `docs/architecture.md`, `docs/star_schema.md`, `docs/data_dictionary.md`, `reports/kpi_reconciliation.md`, `reports/FINAL_INDEPENDENT_AUDIT.md`, `powerbi/PowerBI_Implementation_Guide.md`, `presentation/generate_presentation.py`, and the generated `.pptx`.
- **Required implementation:** Correct warehouse-total scope, KPI grains, period coverage, campaign-link limitations, dashboard page/filter behavior, Power BI model cardinalities, and PostgreSQL status. Replace unsupported presentation values with only approved, verified results; remove claims of causal attribution, confirmed defects, verified production readiness, or velocity if not supported.
- **Acceptance criteria:** Every number in docs/slides maps to a tested query/calculation and stated scope. SQLite remains explicitly the verified backend until T15 passes. PostgreSQL remains marked unverified/not ready if integration is not completed. Generated deck opens and slide count/content match the source.
- **Tests needed:** Documentation link/path check; automated search/review for stale values and terms; render or inspect the generated PowerPoint after approval.
- **Risks:** Do not rewrite or regenerate the deck from unverified values. Keep older findings as history only when clearly labeled.
- **Dependencies:** T01–T05, T13, T14; T15 only for claims about PostgreSQL.
- **Database/installation:** No DB required for editing; values must derive from verified reports. Presentation generation may require the existing `python-pptx` dependency.
- **Change class:** Documentation/presentation; no database operation.

### T17 — Approved PostgreSQL migration and cutover (separate operational gate)

- **Objective:** Move primary operation only after code and validation tasks prove parity.
- **Likely files:** No source change should be bundled into the operation; use the approved, versioned schema and migration tooling delivered by T07–T11.
- **Required operation:** Obtain explicit approval, establish a restorable SQLite backup, identify an isolated target by database/schema/role, migrate a consistent snapshot, compare all validation outputs, coordinate write freeze, switch configuration, run a post-cutover health/KPI check, and retain rollback.
- **Acceptance criteria:** Signed-off reconciliation for all tables/views/KPIs and consumer smoke tests; tested rollback restores SQLite as operational source without data loss.
- **Tests needed:** Preflight, migration rehearsal, cutover checklist, rollback rehearsal, post-cutover smoke and KPI tests.
- **Risks:** This is the only task that can replace the primary backend; stop on any mismatch or failed validation.
- **Dependencies:** T15 fully passed; explicit owner approval; verified backup/restore and maintenance window.
- **Database/installation:** **Requires approved PostgreSQL target and writes to the production-designated database.** This is not authorized by the roadmap request.
- **Change class:** Operational database migration/cutover, separate from source-code changes.

## 6. Testing strategy

### Fast, safe checks on current SQLite

- Unit tests use small temporary/in-memory SQLite fixtures; no test mutates `data/automotive_safety_dw.db`.
- Test metric grain and filters directly: row counts versus distinct campaigns/cases; `MAX` per campaign; advisory campaigns versus flagged rows; complaint-level incidence denominator; matched/unmatched/null campaign output.
- Test Streamlit query construction and returned columns without launching a process that uses the production connector.
- Test anomaly empty/NULL/threshold behavior with synthetic input.
- Test CSV contracts in a temporary directory. Do not overwrite the current 24 exports during development.
- Existing real-data validation remains read-only. The executive view is not run until its query plan/cost is reviewed and a safe runtime bound is agreed.

### PostgreSQL tests after approval

- Use a disposable local/CI database with no production credentials/data.
- Verify schema creation cannot drop unrelated data; execute each conversion with 0/1/NULL values, maximum text lengths, dates, and numerics.
- Exercise migration success, injected failure, rollback/restart, row counts, constraints, sequence advancement, and all eight views.
- Test every connection path with the intended schema and reader/writer role; test all bound parameters on PostgreSQL.
- Compare SQLite and PostgreSQL query results for the canonical KPI contract, including explicit date/source periods and campaign-link exceptions.

### End-to-end and academic demonstration

- Only after source tasks pass, start Streamlit under an approved test environment and inspect all eight pages in a browser. HTTP 200 alone is not visual or analytical verification.
- Verify the selected filters change the intended widgets; inspect empty/error states; check large queries under measured limits.
- Generate Power BI exports only to a temporary directory first; compare schema, deterministic subset behavior, and applicable full-extract counts.
- Regenerate the slide deck only after final values and terminology are signed off.

## 7. Risks and safeguards

1. **Protect the existing warehouse:** No task should run the ETL rebuild or migration against the current SQLite DB. Keep an independently verified backup before any later approved write operation.
2. **Protect PostgreSQL targets:** No PostgreSQL DDL/migration until T07–T09 pass in an isolated disposable database. Never rely on a human remembering a `DROP SCHEMA` warning.
3. **Avoid false KPI parity:** Compare same grain and same period. Do not compare all-time recall rows with selected-period campaigns, investigation rows with distinct NVS cases, or sampled CSVs with full-table totals.
4. **Do not invent campaign links:** Keep unmatched and null `campno` states explicit; campaign matching is not a declared FK.
5. **Control performance:** Avoid repeated full-fact scans during UI reruns; inspect `EXPLAIN`/plans before large view execution; do not use the 1.7 GB warehouse for routine unit tests.
6. **Keep roles separate:** Dashboard and export roles should be read-only; ETL/migration roles should have least privilege and only the target access required.
7. **Protect credentials:** Keep real connection values in approved secret storage, never in source, test fixtures, logs, audit reports, or screenshots.
8. **Separate code from operations:** Schema/migration code changes do not authorize a database migration. T17 requires explicit approval after all preceding acceptance criteria pass.

## 8. Recommended first implementation task

Start with **T01 — Canonical KPI contract and reconciliation**. It is bounded, does not require PostgreSQL, does not write to the database, and prevents downstream dashboard, Power BI, and slide edits from preserving the known row/campaign/case mismatches. Add fixture tests for the critical grains at the same time. Then proceed to T02 and the SQLite regression harness before changing dashboard behavior.

## 9. Planning boundary

This roadmap is a plan only. No source, SQL, database, Power BI export, audit report, or presentation file was changed to produce it. PostgreSQL remains **NOT READY** until the destructive DDL, type mapping, migration safety, ETL support, consumer compatibility, and disposable PostgreSQL integration checks are completed and approved.
