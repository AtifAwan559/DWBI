# KPI Reconciliation: Verified SQLite Baseline

**Validation date:** 2026-12-01  
**Warehouse:** `data/automotive_safety_dw.db`  
**Core complaint period:** 2015–2024 (`ETL_MODE=CORE_2015_2024`)  
**Evidence source:** `AI_HANDOVER/KPI_POWERBI_VALIDATION.md`, which reports read-only SQLite checks and inspected the current DAX definitions in `powerbi/dax_measures.txt`.

## Evidence and scope

- **VERIFIED** means the calculation was executed against the SQLite warehouse or the relevant schema/query was directly inspected as stated.
- **PARTIALLY VERIFIED** means some evidence exists, but an execution or comparison is incomplete.
- **UNVERIFIED** means the value or claim was not checked. Prior claims are not made authoritative by repetition here.
- **FAILED** means a validation was attempted and failed.

The database was opened read-only for the cited validation. No ETL, database writes, exports, or tests were run for that validation. All 907,934 complaint rows are dated 2015–2024. Communications have two source-period labels (2015–2019 and 2020–2024), not precise event dates. Recall, investigation, and quarterly counts below are all currently loaded rows with no additional date filter; do not imply that these counts are restricted to 2015–2024.

## 1. Warehouse row-count context

The five fact tables contain **3,275,958 rows** in total. All 17 physical tables contain **3,655,302 rows**. These are table-row totals, not business-event or unique-entity measures.

| Table | Rows | Status |
|---|---:|---|
| `Fact_Complaints` | 907,934 | VERIFIED |
| `Fact_Recalls` | 329,949 | VERIFIED |
| `Fact_Investigations` | 154,502 | VERIFIED |
| `Fact_Communications` | 1,806,153 | VERIFIED |
| `Fact_Recall_Quarterly` | 77,420 | VERIFIED |
| **Five fact tables** | **3,275,958** | **VERIFIED** |
| **All 17 tables** | **3,655,302** | **VERIFIED** |

Do not call 3,275,958 the total warehouse row count: it excludes dimensions, bridge tables, and governance tables.

## 2. Core KPI definitions and results

### 2.1 Complaint fact rows

- **Business meaning:** Number of complaint records loaded to the warehouse; not a count of unique vehicles or verified defects.
- **Calculation:** `SELECT COUNT(*) FROM Fact_Complaints;`
- **Numerator:** 907,934 complaint rows.
- **Denominator:** Not applicable.
- **Aggregation grain:** One `Fact_Complaints` row.
- **Period and filters:** No query date filter. Validation confirmed every loaded complaint date is in 2015–2024.
- **Result/status:** **907,934 — VERIFIED.**
- **Evidence/limitation:** Direct read-only row count and date-key join to `Dim_Date`.

### 2.2 Recall fact rows (not distinct campaigns)

- **Business meaning:** Number of rows in the recall fact table. A campaign may have multiple fact rows for different covered vehicle applications.
- **Calculation:** `SELECT COUNT(*) FROM Fact_Recalls;`
- **Numerator:** 329,949 recall fact rows.
- **Denominator:** Not applicable.
- **Aggregation grain:** One `Fact_Recalls` row; repeated `campno` values are expected.
- **Period and filters:** All loaded recall rows; no additional date filter.
- **Result/status:** **329,949 — VERIFIED as rows only.**
- **Evidence/limitation:** Direct read-only row count. This value is not a distinct campaign count.

### 2.3 Distinct recall campaigns

- **Business meaning:** Number of unique non-NULL campaign numbers represented in the recall fact table.
- **Calculation:** `SELECT COUNT(DISTINCT campno) FROM Fact_Recalls;`
- **Numerator:** 30,465 distinct campaign numbers.
- **Denominator:** Not applicable.
- **Aggregation grain:** One distinct `campno`, irrespective of the number of recall rows or vehicle applications.
- **Period and filters:** All loaded recall campaigns; no additional date filter.
- **Result/status:** **30,465 — VERIFIED.**
- **Evidence/limitation:** Direct read-only distinct count. Do not equate 329,949 recall rows with 329,949 campaigns.

### 2.4 Investigation fact rows

- **Business meaning:** Number of investigation records in the fact table, not a count of distinct NVS case identifiers.
- **Calculation:** `SELECT COUNT(*) FROM Fact_Investigations;`
- **Numerator:** 154,502 investigation rows.
- **Denominator:** Not applicable.
- **Aggregation grain:** One `Fact_Investigations` row.
- **Period and filters:** All loaded investigation rows; no additional date filter.
- **Result/status:** **154,502 — VERIFIED as rows only.**
- **Evidence/limitation:** Direct read-only row count. This is not the result of the DAX `Total Investigations` measure.

### 2.5 Distinct investigation identifiers (NVS IDs)

- **Business meaning:** Number of distinct NVS identifiers used as the case-level counting key in the current warehouse measure.
- **Calculation:** `SELECT COUNT(DISTINCT nvs_id) FROM Fact_Investigations;`
- **Numerator:** 5,359 distinct NVS IDs.
- **Denominator:** Not applicable.
- **Aggregation grain:** One distinct `nvs_id`; multiple fact rows may share an identifier.
- **Period and filters:** All loaded investigations; no additional date filter.
- **Result/status:** **5,359 — VERIFIED.**
- **Evidence/limitation:** Direct read-only distinct count. `Total Investigations` in the current DAX uses `DISTINCTCOUNT(Fact_Investigations[nvs_id])`; comparing it to the 154,502 row count is a grain mismatch.

### 2.6 Distinct open and closed investigation identifiers

- **Business meaning:** Distinct NVS identifiers among fact rows labelled OPEN or CLOSED.
- **Calculation:** `COUNT(DISTINCT nvs_id)` grouped by status.
- **Numerator:** 973 distinct OPEN NVS IDs; 4,386 distinct CLOSED NVS IDs.
- **Denominator:** Not applicable.
- **Aggregation grain:** Distinct NVS ID within each status group.
- **Period and filters:** All loaded investigation rows, grouped by the stored status; no date filter.
- **Result/status:** **973 OPEN and 4,386 CLOSED — VERIFIED as distinct status-group counts.**
- **Evidence/limitation:** The same identifier could appear in more than one status group; do not add these counts without validating cross-status overlap. Separately, the row counts are 76,384 OPEN and 78,118 CLOSED.

### 2.7 Communication fact rows and source periods

- **Business meaning:** Number of manufacturer communication records, with source-period coverage shown by the stored period label.
- **Calculation:** `SELECT COUNT(*) FROM Fact_Communications;`; for period coverage, group by `source_period`.
- **Numerator:** 1,806,153 communication rows; 880,176 labelled `2015-2019`; 925,977 labelled `2020-2024`.
- **Denominator:** Not applicable.
- **Aggregation grain:** One `Fact_Communications` row.
- **Period and filters:** All loaded rows; period groups are source-period labels, not an event-date filter.
- **Result/status:** **All three counts — VERIFIED.**
- **Evidence/limitation:** Direct read-only counts. The Power BI communications fact CSV contains only 25,000 rows and is not a full-table KPI input.

### 2.8 Quarterly recall report rows

- **Business meaning:** Number of quarterly recall-remedy report records.
- **Calculation:** `SELECT COUNT(*) FROM Fact_Recall_Quarterly;`
- **Numerator:** 77,420 rows.
- **Denominator:** Not applicable.
- **Aggregation grain:** One quarterly report row.
- **Period and filters:** All loaded rows; no additional date filter.
- **Result/status:** **77,420 — VERIFIED.**
- **Evidence/limitation:** Direct read-only row count. The corresponding Power BI CSV contains 25,000 rows and is not a full-table KPI input.

### 2.9 Investigation-to-recall bridge rows and linked identifiers

- **Business meaning:** Bridge rows represent stored investigation-to-campaign links; separate distinct counts describe the NVS IDs and campaigns present in that bridge.
- **Calculation:** `COUNT(*)`, `COUNT(DISTINCT nvs_id)`, and `COUNT(DISTINCT campno)` from `Bridge_InvestigationRecall`; validate each row's investigation key and campaign match separately.
- **Numerator:** 52,081 bridge rows; 1,454 distinct NVS IDs; 2,453 distinct campaign numbers.
- **Denominator:** Not applicable.
- **Aggregation grain:** Bridge row, distinct NVS ID, or distinct `campno`, as named.
- **Period and filters:** All bridge rows; no additional date filter.
- **Result/status:** **All stated counts — VERIFIED.**
- **Evidence/limitation:** Every bridge row matched its investigation fact and a recall campaign in the read-only checks. `investigation_key` is a declared FK; `campno` is not. A campaign-number match is not proof of causal attribution.

## 3. Safety advisory campaign KPIs

### 3.1 Do-Not-Drive campaigns and flagged rows

- **Business meaning:** Campaigns with at least one recall row flagged Do-Not-Drive; the row count is reported separately.
- **Calculation:** Campaigns: `COUNT(DISTINCT CASE WHEN do_not_drive_flag = 1 THEN campno END)`. Rows: `SUM(CASE WHEN do_not_drive_flag = 1 THEN 1 ELSE 0 END)`.
- **Numerator:** 213 distinct campaigns; 2,141 flagged recall rows.
- **Denominator:** Not applicable.
- **Aggregation grain:** Campaign count is distinct `campno`; flagged-row count is `Fact_Recalls` rows.
- **Period and filters:** All loaded recall rows; flag equals 1; no additional date filter.
- **Result/status:** **213 campaigns and 2,141 rows — VERIFIED.**
- **Evidence/limitation:** The 2,141 row count must not be reported as a campaign count.

### 3.2 Park-Outside campaigns and flagged rows

- **Business meaning:** Campaigns with at least one recall row flagged Park-Outside; the row count is reported separately.
- **Calculation:** Campaigns: `COUNT(DISTINCT CASE WHEN park_outside_flag = 1 THEN campno END)`. Rows: `SUM(CASE WHEN park_outside_flag = 1 THEN 1 ELSE 0 END)`.
- **Numerator:** 107 distinct campaigns; 1,432 flagged recall rows.
- **Denominator:** Not applicable.
- **Aggregation grain:** Campaign count is distinct `campno`; flagged-row count is `Fact_Recalls` rows.
- **Period and filters:** All loaded recall rows; flag equals 1; no additional date filter.
- **Result/status:** **107 campaigns and 1,432 rows — VERIFIED.**
- **Evidence/limitation:** The 1,432 row count must not be reported as a campaign count. Do not add the two campaign counts to infer unique urgent campaigns because overlap was not reported.

## 4. Complaint-level crash incidence

### Airbag complaint crash incidence

- **Business meaning:** Share of AIR BAGS complaint records with a crash flag. This describes complaint records, not vehicle failure probability, defect probability, or fleet risk.
- **Calculation:** Join `Fact_Complaints` to `Dim_Component` on `component_key`; filter `system_category = 'AIR BAGS'`; calculate `100.0 * SUM(crash_flag) / NULLIF(COUNT(*), 0)`.
- **Numerator:** `SUM(crash_flag) = 12,653` crash-flagged complaint records.
- **Denominator:** `COUNT(*) = 93,428` AIR BAGS complaint records.
- **Aggregation grain:** Complaint record. `SUM(crash_flag)` counts flag values; `COUNT(*)` counts all filtered complaint rows.
- **Period and filters:** AIR BAGS component category; all loaded complaint rows, all independently verified to fall in 2015–2024.
- **Result/status:** **13.54% — VERIFIED** (12,653 / 93,428, rounded to two decimal places).
- **Evidence/limitation:** Direct read-only calculation. This is not a vehicle failure rate, failure probability, or fleet risk measure. A NULL crash flag, if present, contributes nothing to `SUM` but its complaint row remains in `COUNT(*)`.

The general DAX measure `Complaint Crash Incidence %` divides total complaint crash flags by total complaint rows. Its formula was inspected, but an all-component numeric result was not reported in the validation audit and remains **UNVERIFIED**. It is not interchangeable with the AIR BAGS-filtered result above.

## 5. Campaign-level affected-unit estimate

- **Business meaning:** Sum of the maximum `potentially_affected` estimate recorded for each campaign. It is not a count of unique vehicles.
- **Calculation:**

  ```sql
  SELECT SUM(campaign_units)
  FROM (
      SELECT campno, MAX(potentially_affected) AS campaign_units
      FROM Fact_Recalls
      GROUP BY campno
  );
  ```

- **Numerator:** Sum of one maximum affected-unit estimate per campaign: 1,391,829,178.
- **Denominator:** Not applicable.
- **Aggregation grain:** One maximum estimate per distinct campaign, summed across 30,465 campaigns.
- **Period and filters:** All loaded recall campaigns; no additional date filter.
- **Result/status:** **1,391,829,178 estimated affected units — VERIFIED.**
- **Evidence/limitation:** Executed against the read-only warehouse. The current DAX `Total Units Recalled` uses `SUMX(VALUES(campno), CALCULATE(MAX(potentially_affected)))`, which follows the campaign-level maximum approach. The value is an estimate, not a count of distinct vehicles.

## 6. DAX measure reconciliation

The current DAX file was inspected. These definitions establish intended measure grain; they do not imply that every DAX visual or connected Power BI model was executed.

| DAX measure | Current logic | Reconciliation |
|---|---|---|
| `Total Complaints` | `COUNTROWS(Fact_Complaints)` | Grain agrees with 907,934 complaint rows. |
| `Total Recalls` | `DISTINCTCOUNT(Fact_Recalls[campno])` | Grain agrees with 30,465 campaigns, not 329,949 rows. |
| `Total Investigations` | `DISTINCTCOUNT(Fact_Investigations[nvs_id])` | Grain agrees with 5,359 distinct NVS IDs, not 154,502 rows. |
| `Total Communications` | `COUNTROWS(Fact_Communications)` | Grain agrees with 1,806,153 communication rows; sample CSV is insufficient for this total. |
| `Total Units Recalled` | Sum of per-campaign maximum `potentially_affected` | Formula matches the verified campaign-level estimate definition. |
| `Do Not Drive Campaigns` / `Park Outside Campaigns` | Distinct campaign count with the respective flag | Formula grain agrees with the verified campaign counts. |
| `Complaint Crash Incidence %` | Sum of crash flags divided by complaint rows | Formula is complaint-record incidence. The unfiltered all-component numeric output was not validated. |
| `Fire Rate %`, `Injury Rate %`, `Total Crashes Reported`, `Total Fires Reported`, `Total Injuries Reported`, `Total Fatalities Reported`, `Active Investigations`, `Linked Investigations`, `Average Investigation Duration (Days)`, `Distinct TSBs`, `Urgent Safety Advisories`, `Recall Completion Rate %`, `High Severity Anomaly Flag` | Definitions are present in `dax_measures.txt` | Values and/or parity with a live Power BI model were not all executed; treat numeric outputs as **UNVERIFIED** unless explicitly validated above. |

The broad advisory union `Urgent Safety Advisories` was not independently counted. Do-Not-Drive and Park-Outside campaign sets may overlap; their counts must not be added to produce a unique urgent-campaign total without calculating the union.

## 7. Analytical view status

All eight view definitions were readable from SQLite metadata. Seven views were executed as row counts; the executive view was not executed due to its potentially expensive plan.

| View | Output rows | Status |
|---|---:|---|
| `vw_communication_analysis` | 939 | VERIFIED |
| `vw_component_severity_rankings` | 19 | VERIFIED |
| `vw_executive_safety_kpis` | 4,501 | VERIFIED (executed 2026-12-08 in 24.24s; matches CSV) |
| `vw_geographic_safety_summary` | 55 | VERIFIED |
| `vw_investigation_analytics` | 19 | VERIFIED |
| `vw_investigation_to_recall_pipeline` | 154,502 | VERIFIED |
| `vw_recurring_vehicle_defects` | 92,916 | VERIFIED |
| `vw_temporal_safety_trends` | 120 | VERIFIED |

All eight view outputs match the CSV row counts in `powerbi/exported_views/`. `vw_component_severity_rankings.crash_rate_pct` is complaint-level crash-flag incidence. `vw_recurring_vehicle_defects` counts complaint allegations, not confirmed defects.

## 8. Power BI CSV scope and reconciliation

All 24 CSVs were regenerated on 2026-12-08 from a read-only SQLite connection (`export_manifest.json` records each file's exact scope and row count) with deterministic `ORDER BY` clauses on all `LIMIT` queries. None is empty, malformed, or schema-mismatched.

| Export type | Current evidence |
|---|---|
| Full table/view exports | All 8 analytical views (including `vw_executive_safety_kpis`, 4,501 rows), full dimensions (`Dim_Component` 815, `Dim_Geography` 55, `Dim_ComplaintType` 9, `Dim_InvestigationStatus` 19, `Dim_CommunicationType` 2), and `Bridge_InvestigationRecall` (52,081 rows) match database source counts. |
| Filtered dimension exports | `dim_date.csv` (11,688 rows, 1995–2026), `dim_manufacturer.csv` (928 complaint-linked rows), and `dim_vehicle_sample.csv` (18,215 complaint-linked rows) match their filtered database queries. |
| Deterministic row-limited fact/bridge extracts | Complaints and recalls are deterministically ordered and limited to 50,000 rows (`ORDER BY complaint_key`/`recall_key`); investigations, communications, and quarterly reports to 25,000 rows; recall-vehicle bridge to 50,000 rows. These are schema-modeling extracts, not full KPI inputs. |
| Anomaly export | Regenerated from `SafetyAnomalyDetector.detect_safety_signals(min_complaints=10)`: **17,034 rows**, **25 columns** matching `ANOMALY_RESULT_COLUMNS` (annual complaint-count change & Z-score signals). |

Do not treat row-limited sample CSVs (`*_sample.csv`) as inputs for full-warehouse totals; use full aggregated views (`powerbi_executive_kpis.csv`, `powerbi_component_severity.csv`, `powerbi_temporal_trends.csv`, `powerbi_geographic_summary.csv`) for summary visuals.

## 9. Campaign matching and integrity limitations

`campno` relationships in investigations, bridges, recalls, and quarterly reports are logical joins, not declared foreign keys. Read-only anti-join checks found:

- **73,680** investigation rows with a non-NULL campaign number absent from `Fact_Recalls`, plus **28,741** rows with NULL `campno`.
- **52,081** investigation-to-recall bridge rows; each bridge row matched the investigation source row and a recall campaign.
- **16** quarterly-report rows with a campaign number absent from `Fact_Recalls`.
- No unmatched campaign numbers in either bridge table.

These are not declared-FK violations. An unmatched/null campaign must not be interpreted as a verified no-recall outcome, and a campaign-number match does not establish causal attribution.

## 10. Verified updates & remaining validation boundaries

Added verification results as of 2026-12-08:

1. `vw_executive_safety_kpis` was executed directly against the read-only SQLite database (**4,501 rows** in 24.24s), matching `powerbi_executive_kpis.csv`.
2. `powerbi_safety_anomalies.csv` was regenerated from current `SafetyAnomalyDetector(min_complaints=10)` (**17,034 rows**, **25 columns**). With `min_complaints=15` and `start_year=2015, end_year=2024`, the detector returns **10,083 rows** (`70` CRITICAL / UNADDRESSED, `130` HIGH ANOMALY, `136` rows with `complaint_z_score >= 2.5`).
3. NULL prevalence checks confirmed **0 NULLs** in `Fact_Recall_Quarterly.completion_rate_pct` (77,420 rows) and **0 NULLs** in `Fact_Complaints.crash_flag` / `fire_flag` (907,934 rows).
4. `AIService` persistence forecast baseline across 2015–2024 returned 9 rolling-origin backtest periods (`MAE = 10,618.6`, `RMSE = 12,350.7`, `sMAPE = 11.98%`).

Remaining boundaries:

1. Actual Power BI Desktop `.pbix` rendering and DAX execution inside Power BI Desktop remain unverified (Power BI Desktop is not installed on this machine).
2. PostgreSQL deployment and Microsoft Fabric cloud integration remain unverified/deferred (local PG/Fabric access unavailable).
3. Attribution to ETL run ID `RUN-20261201-004017-2F663B` is carried from warehouse `ETL_Execution_Log`.

The validation audit reports SQLite `quick_check` as `ok`, zero duplicate primary keys across 17 tables, and zero orphan records across 23 declared foreign keys. It did not run exhaustive `PRAGMA integrity_check`; logical campaign anti-joins are reported separately above.

## 11. Validation boundary

This report reconciles existing read-only validation evidence; it does not represent a new database run. No ETL, PostgreSQL migration, export generation, or DAX execution was performed for this update. Future KPI changes should use the same named grain, filters, and evidence status, and should not substitute row counts for distinct-entity measures.
