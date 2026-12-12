# Streamlit Dashboard Technical Audit

**Audit date:** 2026-12-01  
**Scope:** Read-only source review of the Streamlit dashboard, its directly imported project modules, SQL view definitions, and the prior KPI validation report. No application, ETL, migration, SQL, database, or export code was run.

## Evidence labels and overall assessment

- **VERIFIED** — directly confirmed by source inspection or safe local process/listener inspection.
- **PARTIALLY VERIFIED** — evidence exists, but an important part remains untested.
- **UNVERIFIED** — insufficient evidence.
- **FAILED** — a reproducible defect or incorrect result was confirmed.

**Overall dashboard assessment: PARTIALLY VERIFIED.** The eight navigation pages, query definitions, aggregation grain, filters, and connection behavior are identifiable from source. The app was not running, so no HTTP health check, browser rendering, or page-level runtime behavior could be tested. The expensive executive view was not executed in the previous database audit and was not executed here.

The strongest confirmed concerns are inconsistent application of the Executive page's year filter, reliance on the unexecuted executive KPI view, a SQLite connection configured as read-write, and anomaly signals described as “velocity” despite using cumulative complaint counts without a time window.

## 1. Architecture and page inventory

### Application structure

- The dashboard consists of one Python page module, `dashboard/app.py`; no other dashboard Python pages or `st.tabs` calls were found.
- Navigation is a sidebar `st.radio` with eight page choices. Streamlit columns are used for layout; they are not separate pages or tabs.
- `app.py` imports `config`, `etl.db_connector.get_connection` / `get_backend_status`, and `analytics.anomaly_detection.SafetyAnomalyDetector`, plus pandas, Plotly Express, and Streamlit. The imported project modules were inspected. No additional project Python modules are imported by those modules, apart from `config` being imported by the connector and detector.
- Configuration defaults to SQLite at `data/automotive_safety_dw.db`; `DATABASE_URL` may override that default. The project configuration file `.env` was absent at audit time. The active runtime backend was not verified because the app was not running.
- `get_db()` caches the connection as a Streamlit resource. `query_df()` uses `pandas.read_sql_query` and a five-minute `st.cache_data` TTL. User-entered values in SQL filters are passed through bound parameters; dynamically assembled SQL fragments are selected from fixed code paths.
- `get_backend_status()` is called, but its result (`backend_info`) is not used in the page code.
- The SQLite connector uses ordinary `sqlite3.connect`, not a read-only URI, and executes `PRAGMA journal_mode = WAL`. Thus the dashboard is not configured for read-only database access. This audit did not execute the connector or verify whether starting the app changes the database or creates WAL sidecar files.
- The configuration module creates configured directories at import time. The dashboard was not imported or started during this audit.

### Page inventory and data lineage

| Page | Displayed components and metric lineage | Filter behavior and scope |
|---|---|---|
| **1. Executive Intelligence Dashboard** | KPI cards: complaints, crash-flagged complaint rows and incidence, injuries/deaths, recall campaigns and estimated units, distinct NVS investigation IDs and open investigation rows, and communications. Sources: `Fact_Complaints` + `Dim_Date`; `Fact_Recalls` + recall date; `Fact_Investigations` + open date; unfiltered `Fact_Communications`. Charts: OEM complaints/crashes from `vw_executive_safety_kpis`, component complaints from `vw_component_severity_rankings`, annual complaint/crash trend from `Fact_Complaints`, annual distinct campaigns from `Fact_Recalls`. | Year range (1995–2026; default 2015–2024) filters complaint cards/trend, recall cards/trend, and investigation cards. It does **not** filter the communications card or either view-backed chart. |
| **2. Complaint Intelligence** | Component/severity table from `vw_component_severity_rankings`; top-state chart from `vw_geographic_safety_summary`; intake channel chart from `Fact_Complaints` + `Dim_ComplaintType`; complaint record table from complaints joined to vehicle, component, date, and geography dimensions. | Make, component system, and narrative/ODINO search apply only to the 50-row complaint record table. They do not filter the rankings, geography, or intake-channel chart. No date or geography selector is provided. “Paginated Top 50” is not paginated; the query returns one limited result set. |
| **3. Recall Intelligence** | Distinct campaign, Do-Not-Drive campaign, and Park-Outside campaign cards from `Fact_Recalls`; campaign table grouped by campaign and normalized manufacturer; quarterly remedy rows from `Fact_Recall_Quarterly`. | Campaign search applies only to the campaign table. KPI cards and quarterly table are unfiltered. No date, component, or geography filter is provided. Quarterly rows are filtered to `units_affected >= 50000`, ordered by completion percentage, and limited to 25. |
| **4. Investigation Intelligence** | Summary table and charts from `vw_investigation_analytics`; record explorer from `Fact_Investigations`, vehicle/component dimensions, and an `EXISTS` test on `Bridge_InvestigationRecall`. | Linkage radio filters only the 50-row record explorer. The view and charts remain unfiltered. No date, manufacturer, or vehicle filter is provided. |
| **5. Manufacturer Communications** | Period/OEM bar chart aggregates `communication_count` from `vw_communication_analysis` by manufacturer group and source period; detail table reads `Fact_Communications` joined to `Dim_Vehicle`. | The chart has no interactive filter. Keyword and optional make filters apply only to the detail table, which returns up to 50 rows without an `ORDER BY`. There is no source-period/date selector. |
| **6. Cross-Domain Intelligence** | OEM comparison table from `vw_executive_safety_kpis`; linked investigation/campaign rows from `Bridge_InvestigationRecall` joined to investigations and vehicles. | No interactive filters. The executive view is requested in full before the top-20 limit. The bridge table shows direct links, not causal relationships; the page's co-occurrence disclaimer is appropriate. |
| **7. ETL & Data Quality Monitoring** | Latest 25 `ETL_Execution_Log` entries ordered by execution ID; all `Source_Registry` entries, with a shortened checksum. | No interactive filters. Data is query-cached for up to five minutes, so “Live” is not guaranteed to mean current on every rerun. |
| **8. Early-Warning Anomaly Signals** | `SafetyAnomalyDetector.detect_safety_signals(min_complaints=15)` aggregates complaint counts, crash/fire/injury/death sums and distinct geography by make/model/model-year/system/severity; it joins distinct campaign counts from recalls, calculates rates and a z-score, then classifies signals. Displays three counts and up to 100 signal rows. | The minimum complaint threshold is hardcoded; there is no user date, manufacturer, vehicle, or component filter. Detector queries are not wrapped by `query_df` caching. |

No separate report/presentation figures are hardcoded as dashboard KPIs in the inspected source; displayed values are queried or calculated at runtime. The visual appearance and actual displayed values were not inspected.

## 2. Filter, error, and empty-data behavior

- **Date:** The Executive year-range filter is applied only to the complaint, recall, and investigation KPI/trend SQL listed above. It is not propagated to the communications KPI, OEM KPI view, or component severity view. Therefore the page can display metrics with different periods under one selected range. Complaints in the validated warehouse cover 2015–2024; a selectable 1995–2026 range includes years outside the loaded complaint period.
- **Manufacturer / vehicle / component / geography:** These are not global filters. Complaint make/component/search filters affect only the complaint record table. Recall search affects only its campaign table. Communications make/keyword filters affect only its detail table. Geography is displayed as an aggregate but cannot be selected as a filter.
- **Investigation linkage:** The bridge-based filter is applied to the explorer only. The audit report found 52,081 bridged investigation rows and 73,680 non-null unmatched campaign values plus 28,741 null campaign values in `Fact_Investigations`. The UI's “Unmatched / No Recall” label combines absent bridge links and missing/unmatched campaign references.
- **SQL parameterization:** User-entered make, component, keyword, and campaign values are passed as parameters. The interpolated conditions themselves are fixed application-authored fragments, not user-provided SQL.
- **Errors:** Only the sidebar warehouse status query is wrapped in an exception handler. Errors in page queries or anomaly detection propagate to Streamlit rather than producing a page-specific explanation or fallback. No errors were induced during this audit.
- **Empty/NULL values:** No systematic runtime test of empty results or NULL data was performed. The anomaly detector explicitly returns a columnless empty DataFrame when no clusters meet its threshold; the page then immediately indexes `urgency_tier` and other columns, which would raise a `KeyError` on that path (**VERIFIED by source trace; not runtime-triggered**). `Fact_Recall_Quarterly.completion_rate_pct` is nullable in the schema and is sorted ascending; SQLite places NULL values first in ascending order. Whether any current rows have a NULL completion percentage was not checked.
- **Caching:** All `query_df` calls can be stale for up to five minutes, including the sidebar counts and ETL/source displays labeled “Live.” The anomaly detector bypasses this cache and can repeat its broad aggregations on Streamlit reruns.

## 3. Analytical correctness findings

### Recall campaigns, advisories, and affected units

- **VERIFIED (SQL logic):** The advisory KPI query uses `COUNT(DISTINCT campno)` and conditional distinct campaign counts for `do_not_drive_flag` and `park_outside_flag`. This deduplicates repeated recall rows at campaign grain. The prior KPI report independently verified 30,465 distinct campaigns, 213 Do-Not-Drive campaigns, and 107 Park-Outside campaigns across all recall rows; the Page 3 KPI definitions match those calculations.
- **VERIFIED (SQL logic):** Campaign estimates in Page 1 group recall rows by campaign and use `MAX(potentially_affected)` before summing. The campaign table also uses `MAX` for estimated units. This avoids summing repeated campaign estimates across rows, but remains a source estimate, not a count of unique vehicles. Page 1 applies a recall-date filter, so its selected-period result is not directly comparable to the prior report's all-row total.
- **PARTIALLY VERIFIED:** The campaign table groups by `campno` and normalized manufacturer. The prior audit found no campaign spanning multiple manufacturer keys in the database, which reduces split campaign rows for the current data. “Applicable Models” is `COUNT(DISTINCT vehicle_key)`; the schema defines a vehicle key uniquely by make, model, **and model year**, so the label is more accurately model-year configurations. `MAX(defect_description)` selects a lexical maximum, not necessarily a representative description.
- **PARTIALLY VERIFIED:** Quarterly completion rows are displayed at source row grain, not deduplicated campaign grain. NULL completion values sort before numeric values in ascending SQLite order; actual NULL presence was not checked. No campaign or period filter applies to this table.

### Investigations and direct recall matching

- **VERIFIED (SQL logic and prior data evidence):** The Executive investigation KPI uses `COUNT(DISTINCT nvs_id)` and counts open source rows separately; the card explicitly labels the latter “Open Rows.” This correctly distinguishes cases from rows, but the year filter applies to each fact row's open date, so the result is a date-filtered case count rather than the all-period 5,359 distinct NVS IDs in the KPI validation report.
- **VERIFIED (SQL logic):** `vw_investigation_analytics` exposes both `investigation_rows` and `distinct_investigations`. The chart plots `investigation_rows` while its title says “Investigations by Type & Status”; it therefore visualizes source rows, not distinct cases. The prior report counted 154,502 source rows and 5,359 distinct NVS IDs across the table.
- **FAILED (label/query mismatch confirmed in source):** The duration chart is titled “Average Closed Investigation Duration,” but the view calculates `AVG(fi.duration_days)` without filtering to closed investigations. The chart removes NULL averages, not non-closed statuses. Whether open rows currently have non-NULL duration values was not queried, but the SQL does not support the title's “Closed” restriction.
- **VERIFIED (SQL logic):** The explorer's direct-link filter uses bridge membership by `investigation_key`, rather than treating an arbitrary campaign number as a foreign key. Prior validation confirmed all bridge campaign numbers matched a recall campaign and all bridge rows corresponded to their source investigation. The user-facing “Unmatched / No Recall” grouping still combines null and non-matching campaign references.

### Complaints and safety incidence

- **VERIFIED (SQL logic and prior data evidence):** Complaint crash incidence is computed as crash-flagged complaint rows divided by complaint rows, not as vehicle failure rate. The Page 1 denominator is the complaint count in the selected complaint-date range. The Page 2 component view also calculates crash flags divided by complaint rows; its “Crash Incidence %” label is appropriate.
- **VERIFIED (SQL grain):** `vw_component_severity_rankings` groups by both `system_category` and `severity_tier`; `affected_vehicle_models` is a distinct count of `vehicle_key`, which the schema defines at make/model/model-year grain. Thus the field counts model-year configurations, not model names alone.
- **PARTIALLY VERIFIED:** The Executive component pie selects top rows from the category/severity-grain view but labels slices only by `system_category`. If a category has multiple severity tiers, it can appear as multiple slices rather than one category-level total. The current category duplication was not queried.
- **VERIFIED (prior data report):** The warehouse has 93,428 airbag complaints, 12,653 crash-flagged complaint rows, and 13.54% incidence, with 13,619 injuries. The dashboard does not display this airbag-specific KPI or filter the shown complaint KPI to airbag reports; it displays all-system complaint metrics. The component ranking can display the airbag group, but its output was not recomputed during this audit.

### Communications, periods, and cross-domain aggregation

- **VERIFIED (SQL logic and prior data evidence):** Page 1 counts all `Fact_Communications` without applying the year slider. The prior report verified 1,806,153 rows across source periods 2015–2019 and 2020–2024. The communications page groups the validated `vw_communication_analysis` counts by manufacturer and source period; its detail search returns rows, not distinct TSBs.
- **PARTIALLY VERIFIED:** The executive view's SQL separately aggregates complaints, recalls, investigations, and communications before joining by manufacturer key, avoiding direct fact-to-fact join multiplication. Recall campaigns are deduplicated with `MAX(potentially_affected)` per manufacturer/campaign. However, the prior audit deliberately did not execute this view because its plan scans multiple large facts and uses temporary grouping/distinct operations. Its execution, output rows, and dashboard-facing values remain unverified.
- **VERIFIED (SQL logic):** Page 6's linked table uses bridge campaign values and describes vehicle-level cross-domain comparisons as co-occurrence, not causation. It has no explicit order before `LIMIT 50`, so which linked rows appear can vary by query plan/data changes.
- **UNVERIFIED:** No current dashboard query results were collected, so displayed totals under a selected range and the executive view output were not reconciled against the report's database KPI values.

### Anomaly signal interpretation

- **FAILED (calculation/label mismatch confirmed in source):** The detector groups complaint records by make/model/model-year/system/severity and sums all loaded complaint counts. It does not group by complaint date or calculate a time-window rate. The page's “Velocity Spikes” label therefore describes a cumulative volume z-score, not a measured complaint velocity.
- **VERIFIED (SQL/Python logic):** The category mean and standard deviation are calculated only after the query has removed clusters below `min_complaints=15`. This truncates the baseline population used for z-scores and can change which clusters qualify as statistical anomalies. No independent statistical validation was run.
- **VERIFIED (label/branch logic):** “Velocity Spikes (Z >= 2.5)” counts only rows whose assigned tier is `HIGH ANOMALY`. A high-severity cluster meeting the earlier `CRITICAL / UNADDRESSED` branch is excluded from that KPI even if its z-score is at least 2.5. The label therefore does not literally count every row with z-score >= 2.5.
- **VERIFIED (guardrail):** The page warns that signals are not confirmed defects. The detector's “unaddressed” classification is based on its defined crash/fire/injury thresholds and absence of a matching campaign in its aggregate; it is not proof that no remedy or other safety action exists.

## 4. Runtime verification

- **VERIFIED:** No Streamlit process or listening TCP port owned by a Streamlit process was detected, including on the default port 8501.
- **Not performed:** No HTTP health request was sent because no running app was detected. No new Streamlit process was started, in accordance with the instruction.
- **Not performed:** No browser-based or visual inspection. Consequently, no claim is made that any page rendered successfully or that charts/tables look correct.
- **Not performed:** No import, syntax execution, app launch, database query, ETL, migration, package install, or write operation. The connector's startup behavior and the app's query execution remain untested.

## 5. Comparison with `KPI_POWERBI_VALIDATION.md`

The dashboard SQL was compared with the checked definitions and results in the prior KPI report:

| KPI/report finding | Dashboard comparison |
|---|---|
| 907,934 complaint rows; all complaint dates 2015–2024 | Page 1 uses the same complaint row grain and date dimension, but a user-selected range can be narrower or outside the loaded complaint period. |
| 329,949 recall rows; 30,465 distinct campaigns | Page 3 campaign card correctly uses distinct campaign numbers. Page 1 additionally filters by recall date. |
| 213 Do-Not-Drive and 107 Park-Outside campaigns | Page 3 uses matching distinct campaign logic; values are across all recall rows, without a date filter. |
| 154,502 investigation rows; 5,359 distinct NVS IDs | Page 1 correctly uses distinct NVS IDs for its “Investigations” KPI and separately labels open rows. Page 4 chart uses row counts and should not be read as distinct cases. |
| 1,806,153 communications across source periods 2015–2019 and 2020–2024 | Page 1 counts all communication rows and ignores its year slider; the communications page uses source-period groups. |
| 93,428 airbag complaints; 12,653 crash flags; 13.54% incidence | The dashboard's metric denominator is all complaints in the selected period, not the airbag subset. No airbag-specific KPI is displayed. |
| Campaign-level affected units: sum of per-campaign maximum estimates | Page 1 and Page 3 use a per-campaign maximum before aggregation/display. Page 1's date filter makes its total a different scope from the report's all-period result. |
| Executive KPI view not executed due cost | Pages 1 and 6 query this view. The previous report's limitation therefore also limits verification of these dashboard components. |

## 6. Prioritized issues

### CRITICAL

None confirmed by this read-only source audit.

### HIGH

1. **[VERIFIED — code inspection] SQLite connection is not read-only.** `get_connection()` opens the configured SQLite file with ordinary read-write `sqlite3.connect` and sets WAL mode. Dashboard startup could alter database journal state or create sidecar files. No such change was attempted or observed in this audit.
2. **[PARTIALLY VERIFIED — source plus prior query-plan review] Executive KPI view is an unverified runtime dependency.** Pages 1 and 6 query `vw_executive_safety_kpis`; the previous audit did not execute it because of potentially expensive scans and temporary aggregation. Dashboard render time and query success are unknown.
3. **[VERIFIED — SQL inspection] Executive period filter is inconsistent.** The selected year range does not apply to communications or view-backed OEM/component charts, so one page presents mixed-period metrics under a single period selector.
4. **[FAILED — calculation/label mismatch] Anomaly “velocity” claims are not time-based.** The detector uses cumulative complaint volume, a truncated baseline, and tier-based counts rather than a time-window velocity metric.

### MEDIUM

1. **[FAILED — SQL/title mismatch] Average closed duration chart is not restricted to closed cases.** The source view averages all non-NULL durations and the page filters only NULL results.
2. **[VERIFIED — source trace] Empty anomaly result crashes the page.** The detector returns a columnless DataFrame, after which the page indexes absent columns.
3. **[VERIFIED — SQL grain] Investigation chart labels rows as investigations.** It plots `investigation_rows`, not `distinct_investigations`; the warehouse has substantially more source rows than distinct NVS IDs.
4. **[VERIFIED — SQL/schema grain] “Applicable Models” and “Affected Vehicle Models” count vehicle keys.** Vehicle keys represent make/model/model-year combinations, not model names alone.
5. **[VERIFIED — source inspection] Complaint filters are local to the record explorer.** Rankings, geography, and intake-channel charts ignore the make/component/search filters shown beside them.
6. **[PARTIALLY VERIFIED] Category pie uses category/severity rows but category-only labels.** Multiple severity rows may yield duplicate category slices; actual duplicate categories were not queried.
7. **[VERIFIED — source inspection] “Live” displays can be cached for up to five minutes.** The ETL/source and sidebar totals use the generic cached query function; anomaly computations, conversely, are uncached and may repeat broad scans on reruns.
8. **[PARTIALLY VERIFIED] Quarterly completion ordering can put NULL values first.** The schema permits NULL completion percentages; current NULL prevalence was not checked.

### LOW

1. **[VERIFIED — source inspection] “Paginated Top 50” is a single `LIMIT 50` query.** No pagination controls are implemented.
2. **[VERIFIED — source inspection] Several detail queries use `LIMIT` without `ORDER BY`.** The specific 50 communication/bridge rows and potentially tied complaint records are not stable or explicitly sorted.
3. **[VERIFIED — source inspection] Campaign defect text uses `MAX(defect_description)`.** This is a lexical maximum, not a selected canonical description.
4. **[VERIFIED — source inspection] Non-sidebar database errors are not caught.** Query failures are surfaced by Streamlit's default error behavior rather than page-specific handling.

## 7. Final assessment and scope confirmation

**Final status: PARTIALLY VERIFIED.** Source-level page inventory, query lineage, filter placement, and several aggregation definitions were verified. The dashboard's live behavior, visual rendering, current query results, and execution of the executive KPI view remain unverified.

The only file created for this audit is `AI_HANDOVER/STREAMLIT_VALIDATION.md`. No existing project files were modified. The SQLite database, ETL, SQL schemas, Power BI exports, existing documentation, and presentation were not modified. No app process was started. Any fixes, database read-only connection changes, query optimization, or dashboard runtime testing require separate user approval.
