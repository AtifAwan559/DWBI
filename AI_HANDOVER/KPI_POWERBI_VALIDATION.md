# SQLite KPI and Power BI Export Validation

**Validation date:** 2026-12-01  
**Database:** `data/automotive_safety_dw.db` (1,705,021,440 bytes)  
**Method:** SQLite opened with `mode=ro` and `PRAGMA query_only=ON`; no database, ETL, export, existing documentation, or presentation writes were performed.

Evidence labels:

- **VERIFIED** — directly checked against actual data or schema.
- **PARTIALLY VERIFIED** — evidence exists, but validation is incomplete.
- **UNVERIFIED** — not checked.
- **FAILED** — validation was attempted and failed.

## 1. Database integrity and contents

### Integrity checks

| Check | Result | Evidence |
|---|---|---|
| SQLite `PRAGMA quick_check` | **VERIFIED** — `ok` | Read-only check completed in 104.1 seconds. |
| Primary-key duplicates | **VERIFIED** — zero in all 17 tables | For every table, `COUNT(*) = COUNT(DISTINCT primary_key)`. |
| Declared foreign-key orphans | **VERIFIED** — zero across 23 declared foreign keys | `PRAGMA foreign_key_check` returned no rows. This checks only constraints declared in the schema. |
| 2015–2024 complaint scope | **VERIFIED** — 907,934 / 907,934 complaints have dates from 2015 through 2024 | Joined `Fact_Complaints.date_key` to `Dim_Date`; min year 2015, max year 2024. |
| Communication source period | **VERIFIED** — 880,176 rows labeled `2015-2019`, 925,977 labeled `2020-2024` | Grouped `Fact_Communications` by `source_period`; totals sum to 1,806,153. |

`PRAGMA quick_check` is not the same as the more exhaustive `integrity_check`; primary-key distinct counts were checked separately. It does not validate analytical correctness.

### Actual tables and row counts

All counts below were queried directly from the read-only database. `TOTAL` across tables counts all table rows; views are virtual and are not included.

| Category | Table | Rows |
|---|---|---:|
| Dimension | `Dim_Date` | 18,629 |
| Dimension | `Dim_Vehicle` | 107,001 |
| Dimension | `Dim_Manufacturer` | 4,648 |
| Dimension | `Dim_Component` | 815 |
| Dimension | `Dim_Geography` | 55 |
| Dimension | `Dim_ComplaintType` | 9 |
| Dimension | `Dim_InvestigationStatus` | 19 |
| Dimension | `Dim_CommunicationType` | 2 |
| Fact | `Fact_Complaints` | 907,934 |
| Fact | `Fact_Recalls` | 329,949 |
| Fact | `Fact_Investigations` | 154,502 |
| Fact | `Fact_Communications` | 1,806,153 |
| Fact | `Fact_Recall_Quarterly` | 77,420 |
| Bridge | `Bridge_InvestigationRecall` | 52,081 |
| Bridge | `Bridge_RecallVehicle` | 196,071 |
| Governance | `ETL_Execution_Log` | 5 |
| Governance | `Source_Registry` | 9 |
| **TOTAL** | **17 tables** | **3,655,302** |

The five fact tables sum to **3,275,958** rows. That figure, used in earlier project materials as the total warehouse count, excludes 131,178 dimension rows, 248,152 bridge rows, and 14 governance rows. Use “fact-table total” if referring to 3,275,958.

### Actual views

The database contains these eight views:

1. `vw_communication_analysis`
2. `vw_component_severity_rankings`
3. `vw_executive_safety_kpis`
4. `vw_geographic_safety_summary`
5. `vw_investigation_analytics`
6. `vw_investigation_to_recall_pipeline`
7. `vw_recurring_vehicle_defects`
8. `vw_temporal_safety_trends`

## 2. Analytical view validation

All eight definitions were read from `sqlite_master`; all eight query plans were inspected. Seven were executed as `SELECT COUNT(*) FROM view`. The executive KPI view was not executed because its plan scans multiple large fact tables and creates temporary grouping/distinct B-trees.

| View | Exists / SQL readable | Execution | Actual output rows | Notes |
|---|---|---|---:|---|
| `vw_communication_analysis` | **VERIFIED** | **VERIFIED** | 939 | Executed successfully (47.48 sec); matches CSV row count. Full scan and temporary distinct/grouping work. |
| `vw_component_severity_rankings` | **VERIFIED** | **VERIFIED** | 19 | Executed successfully; matches CSV row count. `crash_rate_pct` is crash-flagged complaints divided by complaints, not a vehicle failure rate. |
| `vw_executive_safety_kpis` | **VERIFIED** | **PARTIALLY VERIFIED** | UNVERIFIED | Definition and plan are readable; count query not run due multiple fact-table scans plus temporary B-trees. CSV has 4,501 rows, but this is not an independently verified current view count. |
| `vw_geographic_safety_summary` | **VERIFIED** | **VERIFIED** | 55 | Executed successfully; matches CSV row count. |
| `vw_investigation_analytics` | **VERIFIED** | **VERIFIED** | 19 | Executed successfully; aggregate sums: 154,502 source rows, 5,359 distinct `nvs_id` values, 52,081 rows with a bridge match. |
| `vw_investigation_to_recall_pipeline` | **VERIFIED** | **VERIFIED** | 154,502 | Executed successfully; matches CSV row count. Uses a non-enforced `campno` join and returns unmatched/null campaign rows with zero recall measures via `COALESCE`. |
| `vw_recurring_vehicle_defects` | **VERIFIED** | **VERIFIED** | 92,916 | Executed successfully; matches CSV row count. Counts complaint allegations; “defects” should not be read as confirmed defects. |
| `vw_temporal_safety_trends` | **VERIFIED** | **VERIFIED** | 120 | Executed successfully; matches CSV row count. Definition filters 1995–2026; loaded complaints are all within 2015–2024. |

No SQL errors occurred in the seven executed views. `vw_executive_safety_kpis` execution success and current row count remain **UNVERIFIED**. The report does not infer execution success from a compiled query plan or a previously generated CSV.

## 3. Power BI CSV inventory

All 24 CSVs were read as streams using strict CSV parsing. **No file was empty; no duplicate headers, inconsistent row widths, CSV parse errors, or missing expected columns were found.** Header expectations were compared with the corresponding SQLite table/view metadata or, for anomaly output, the detector’s output columns.

“Full” below means the exporter issues an unfiltered/unlimited `SELECT *` for that table/view. “Filtered” and “row-limited” describe the exporter query, not statistical representativeness. Several row-limited queries have no `ORDER BY`, so their selected rows are not guaranteed to be reproducible or representative.

| CSV | Bytes | Data rows | Columns | Classification / DB comparison | Column names |
|---|---:|---:|---:|---|---|
| `bridge_investigation_recall.csv` | 1,630,263 | 52,081 | 4 | Full table extract; row count matches DB. | `bridge_id, investigation_key, nvs_id, campno` |
| `bridge_recall_vehicle_sample.csv` | 1,486,076 | 50,000 | 5 | First 50,000 rows of 196,071; row-limited, not a full extract. | `bridge_id, campno, vehicle_key, manufacturer_key, component_key` |
| `dim_communication_type.csv` | 300 | 2 | 4 | Full table extract; row count matches DB. | `communication_type_key, source_period, document_category, description` |
| `dim_complaint_type.csv` | 442 | 9 | 3 | Full table extract; row count matches DB. | `complaint_type_key, complaint_type_code, complaint_type_desc` |
| `dim_component.csv` | 78,402 | 815 | 6 | Full table extract; row count matches DB. | `component_key, component_name, system_category, severity_tier, is_safety_critical, created_at` |
| `dim_date.csv` | 715,971 | 11,688 | 11 | Filtered to years 1995–2026; query count independently matches. | `date_key, full_date, year, quarter, quarter_name, month, month_name, month_year, day, day_of_week, is_weekend` |
| `dim_geography.csv` | 2,137 | 55 | 5 | Full table extract; row count matches DB. | `geography_key, state_code, state_name, region, country` |
| `dim_investigation_status.csv` | 610 | 19 | 4 | Full table extract; row count matches DB. | `investigation_status_key, investigation_type_code, investigation_type_name, status` |
| `dim_manufacturer.csv` | 72,260 | 928 | 6 | Filtered to manufacturers referenced by complaints; query count independently matches. | `manufacturer_key, manufacturer_name, normalized_mfr, headquarters_country, is_major_oem, created_at` |
| `dim_vehicle_sample.csv` | 1,252,604 | 18,215 | 7 | Complaint-linked vehicles; limit 50,000 was not reached. Query count independently matches; not the full dimension. | `vehicle_key, make, model, model_year, vehicle_class, is_active, created_at` |
| `fact_communications_sample.csv` | 3,885,486 | 25,000 | 8 | `LIMIT 25000`; partial extract of 1,806,153 rows. | `communication_key, tsb_id, vehicle_key, manufacturer_key, communication_type_key, source_period, summary_text, created_at` |
| `fact_complaints_sample.csv` | 22,722,292 | 50,000 | 22 | `LIMIT 50000`; partial extract of 907,934 rows. | `complaint_key, cmplid, odino, date_key, incident_date_key, vehicle_key, manufacturer_key, component_key, geography_key, crash_flag, fire_flag, injured_count, death_count, speed_mph, mileage, police_reported, medical_attn, towed_flag, complaint_type, complaint_type_key, summary_narrative, created_at` |
| `fact_investigations_sample.csv` | 26,108,080 | 25,000 | 15 | `LIMIT 25000`; partial extract of 154,502 rows. | `investigation_key, nvs_id, campno, open_date_key, close_date_key, vehicle_key, manufacturer_key, component_key, investigation_type, status, investigation_status_key, duration_days, subject, summary, created_at` |
| `fact_quarterly_sample.csv` | 1,510,862 | 25,000 | 8 | `LIMIT 25000`; partial extract of 77,420 rows. | `quarterly_report_key, campno, quarter_str, units_affected, units_remedied, unreachable_count, completion_rate_pct, created_at` |
| `fact_recalls_sample.csv` | 50,569,075 | 50,000 | 16 | `LIMIT 50000`; partial extract of 329,949 rows. | `recall_key, campno, source_record_id, recall_date_key, notif_date_key, vehicle_key, manufacturer_key, component_key, potentially_affected, influenced_by, park_outside_flag, do_not_drive_flag, defect_description, consequence_summary, corrective_action, created_at` |
| `powerbi_communication_analysis.csv` | 72,223 | 939 | 6 | Full view export by exporter query; actual view count independently matches. | `source_period, document_category, manufacturer_group, communication_count, distinct_tsb_count, distinct_vehicles_covered` |
| `powerbi_component_severity.csv` | 1,326 | 19 | 10 | Full view export; actual view count independently matches. | `system_category, severity_tier, complaint_count, crash_count, fire_count, injury_count, fatality_count, crash_rate_pct, fire_rate_pct, affected_vehicle_models` |
| `powerbi_executive_kpis.csv` | 191,074 | 4,501 | 10 | Exporter requests full view; current view execution/count not run. | `manufacturer_group, total_complaints, total_crashes, total_fires, total_injuries, total_deaths, total_recalls, total_recalled_units, total_investigations, total_tsb_communications` |
| `powerbi_geographic_summary.csv` | 2,647 | 55 | 9 | Full view export; actual view count independently matches. | `state_code, state_name, region, total_complaints, crash_count, fire_count, injury_count, death_count, unique_vehicles_reported` |
| `powerbi_investigation_analytics.csv` | 897 | 19 | 7 | Full view export; actual view count independently matches. | `investigation_type_code, investigation_type_name, status, investigation_rows, distinct_investigations, avg_duration_days, matched_to_recall_rows` |
| `powerbi_investigation_pipeline.csv` | 20,133,573 | 154,502 | 14 | Full view export; actual view count independently matches. | `investigation_id, investigation_type, investigation_status, make, model, model_year, system_category, open_date, close_date, resulting_recall_campaign, units_recalled, park_outside_flag, do_not_drive_flag, investigation_subject` |
| `powerbi_recurring_defects.csv` | 4,452,282 | 92,916 | 9 | Full view export; actual view count independently matches. | `make, model, model_year, system_category, total_complaints, crashes_reported, fires_reported, injuries_reported, geographic_spread_states` |
| `powerbi_safety_anomalies.csv` | 3,881,520 | 16,088 | 20 | Derived thresholded detector output, not a full table/view or random sample. The file was parsed; detector results were not regenerated. | `make, model, model_year, system_category, severity_tier, total_complaints, total_crashes, total_fires, total_injuries, total_deaths, affected_states_count, existing_recalls_count, crash_rate_pct, fire_rate_pct, mean, std, complaint_z_score, safety_signal_type, urgency_tier, explainable_rationale` |
| `powerbi_temporal_trends.csv` | 5,036 | 120 | 8 | Full view export; actual view count independently matches. | `year, quarter_name, month_name, month_year, complaint_volume, crash_volume, fire_volume, injury_volume` |

All full dimension extracts, the complete `Bridge_InvestigationRecall` extract, and the seven executed view exports had matching database row counts. For filtered extracts, the filter-derived row counts also matched. Sample-file content values were not compared row-by-row; only structure, parseability, row count, source-table counts, and exporter limits were checked.

## 4. KPI calculations

Table counts refer to all currently loaded rows, without an extra date filter unless stated. All complaint rows are verified to be in 2015–2024; communications are tagged only 2015–2019 and 2020–2024. Recall, investigation, and quarterly rows are not restricted here to 2015–2024.

| # | KPI and exact calculation | Actual result | Comparison with previously reported figure | Evidence / limitation |
|---:|---|---:|---|---|
| 1 | `SELECT COUNT(*) FROM Fact_Complaints;` | **907,934 rows** | **Matches** 907,934. | **VERIFIED.** Every complaint date falls in 2015–2024. |
| 2 | `SELECT COUNT(*) FROM Fact_Recalls;` | **329,949 rows** | **Matches** 329,949. | **VERIFIED.** This is recall rows, not distinct campaigns. |
| 3 | `SELECT COUNT(DISTINCT campno) FROM Fact_Recalls;` | **30,465 campaigns** | **Matches** 30,465. | **VERIFIED.** |
| 4 | `SELECT COUNT(*) FROM Fact_Investigations;` and `SELECT COUNT(DISTINCT nvs_id) FROM Fact_Investigations;` | **154,502 fact rows; 5,359 distinct NVS IDs** | The reported 154,502 matches the **row count**, not the distinct-investigation measure. | **VERIFIED; KPI-definition mismatch.** `dax_measures.txt` defines `Total Investigations = DISTINCTCOUNT(nvs_id)`, which evaluates to 5,359 on the full table. Open/closed rows are 76,384 / 78,118; distinct NVS IDs are 973 / 4,386. Do not compare the row count to that DAX measure. |
| 5 | `SELECT COUNT(*) FROM Fact_Communications;` | **1,806,153 rows** | **Matches** 1,806,153. | **VERIFIED.** Source periods: 880,176 (2015–2019), 925,977 (2020–2024). Power BI fact CSV contains only 25,000 rows. |
| 6 | `SELECT COUNT(*) FROM Fact_Recall_Quarterly;` | **77,420 rows** | **Matches** 77,420. | **VERIFIED.** The CSV is limited to 25,000 rows. |
| 7 | `SELECT COUNT(*) FROM Bridge_InvestigationRecall;` plus `EXISTS (SELECT 1 FROM Fact_Recalls WHERE campno = bridge.campno)` | **52,081 bridge rows; all 52,081 campaign numbers match a recall; 1,454 distinct NVS IDs and 2,453 distinct campaigns** | **Matches** reported 52,081 links, 1,454 investigations, and 2,453 campaigns. | **VERIFIED.** Each bridge row also matches the source fact’s `nvs_id` and `campno`. Campaign matching is data-checked but is not a declared FK. Bridge row count is not distinct-investigation count. |
| 8 | `COUNT(DISTINCT CASE WHEN do_not_drive_flag=1 THEN campno END)` and equivalent for `park_outside_flag`; also `SUM(CASE WHEN flag=1 THEN 1 ELSE 0 END)` | **213 Do-Not-Drive campaigns; 107 Park-Outside campaigns; 2,141 and 1,432 flagged rows** | **Matches** the reported campaign and row counts. | **VERIFIED.** Campaign counts deduplicate repeated recall rows by `campno`. |
| 9 | Join `Fact_Complaints` to `Dim_Component`; filter `system_category='AIR BAGS'`; calculate `COUNT(*)`, `SUM(crash_flag)`, and `100.0*SUM(crash_flag)/COUNT(*)`. | **93,428 complaints; 12,653 crash-flag sum; 13.54%; 13,619 injuries** | **Matches** reported 93,428, 12,653, 13.5%, and 13,619. | **VERIFIED.** All rows are in 2015–2024. This is the share of complaint records with a crash flag, not a vehicle failure rate. |
| 10 | `SELECT SUM(max_units) FROM (SELECT campno, MAX(potentially_affected) AS max_units FROM Fact_Recalls GROUP BY campno);` | **1,391,829,178 units across 30,465 campaigns** | **Matches** reported total. | **VERIFIED.** No campaign spans multiple manufacturer keys in this database, so grouping the current view by manufacturer and campaign yields the same total. This is a campaign-level maximum estimate, not a count of unique vehicles. |

### Investigation campaign-number caveats

`campno` relationships in `Fact_Investigations`, `Bridge_InvestigationRecall`, `Bridge_RecallVehicle`, and `Fact_Recall_Quarterly` are not declared foreign keys. Read-only anti-join checks found:

- **VERIFIED:** 73,680 `Fact_Investigations` rows have a non-null `campno` absent from `Fact_Recalls`; another 28,741 rows have null `campno`. The remaining 52,081 rows match recall campaigns.
- **VERIFIED:** No `Bridge_InvestigationRecall` or `Bridge_RecallVehicle` rows have a `campno` absent from `Fact_Recalls`.
- **VERIFIED:** 16 `Fact_Recall_Quarterly` rows have a `campno` absent from `Fact_Recalls`.

These are not declared-FK violations. They are unmatched values in logical campaign joins and may affect recall-attribution results.

## 5. Confirmed discrepancies and risks

1. **Investigation row count vs case count:** 154,502 is the number of fact rows; only 5,359 distinct `nvs_id` values exist. The existing DAX measure counts distinct IDs, while prior reconciliation material compared it to 154,502. That comparison is invalid.
2. **Recall rows vs recall campaign KPI:** The actual DAX definition `Total Recalls = DISTINCTCOUNT(Fact_Recalls[campno])` measures **30,465 campaigns**, not **329,949 recall rows**. Prior reconciliation text describing a `COUNTROWS` comparison does not match the DAX file.
3. **Sampled fact CSVs are not full KPI inputs:** Complaints/recalls exports have 50,000 rows; investigations/communications/quarterly exports have 25,000 rows. DAX evaluated over those CSV extracts will not produce the full-table totals.
4. **Campaign joins are not enforced:** The declared-FK check passes, but there are 73,680 unmatched non-null investigation `campno` rows and 16 unmatched quarterly campaign rows.
5. **Warehouse total scope:** 3,275,958 is exactly the sum of the five fact tables, not all table rows. All 17 tables contain 3,655,302 rows.
6. **Row-limited CSV reproducibility:** `LIMIT` exports have no `ORDER BY`; their selected rows should not be treated as representative samples or reproducible subsets.
7. **View nomenclature:** `vw_component_severity_rankings.crash_rate_pct` is complaint-level crash-flag incidence. `vw_recurring_vehicle_defects` is based on complaint allegations, not confirmed defects.

## 6. Queries not executed and remaining risks

- **Not executed:** `SELECT COUNT(*) FROM vw_executive_safety_kpis`. Its inspected plan scans `Fact_Complaints`, `Fact_Recalls`, `Fact_Investigations`, and `Fact_Communications`, with temporary B-trees for grouping and distinct aggregation. The plan was judged too costly for this validation. Its 4,501-row CSV is not treated as proof of the current view output count.
- **Not executed:** Any ETL, export generation, anomaly-detection regeneration, unit-test suite, or PostgreSQL migration.
- **Not checked:** CSV cell-level value equivalence for every export; database-to-CSV comparisons are structural and row-count comparisons except where directly noted.
- **Not checked:** The correctness of each reported analytical interpretation beyond the exact SQL calculations above.
- **Not checked:** Exhaustive `PRAGMA integrity_check`; the read-only `quick_check` passed, and PK/FK checks were separately run.

**Recommended next task:** Correct the Power BI KPI definitions/modeling plan so full-table totals are not presented from row-limited CSV extracts, and distinguish investigation source rows from distinct NVS case identifiers. Separately investigate the unmatched campaign-number rows before using them for recall attribution.
