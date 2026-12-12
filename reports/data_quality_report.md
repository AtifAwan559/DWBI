# NHTSA Safety Intelligence Data Warehouse: Data Quality & Profiling Report (Audited)

**Dataset Authority:** National Highway Traffic Safety Administration (NHTSA)  
**Execution Environment:** Automotive Safety Intelligence DW  
**Report Type:** Production Data Quality Audit & Hygiene Report  
**Audit Status:** Independently Audited and Validated

---

## 1. Executive Summary
This report documents the profiling, cleansing, deduplication, and normalization processes applied to real-world NHTSA safety datasets spanning **Vehicle Complaints, Safety Recalls, Defect Investigations, Manufacturer Communications (TSBs), and Quarterly Recall Reports**.

---

## 2. Key Data Quality Findings & Cleansing Actions

### A. Complaints (`FLAT_CMPL`)
- **Schema Discovery:** NHTSA complaints flat file contains 51 tab-separated positions (49 core NHTSA data dictionary fields + 2 trailing reserved fields).
- **Date Formatting:** Dates formatted as raw `YYYYMMDD` strings; cleansed and validated against `Dim_Date` calendar table. Missing or corrupted dates were mapped to surrogate key `-1` (Unknown) rather than discarded, preserving complaint volume.
- **Flags Standardized:** Binary text indicators (`CRASH`, `FIRE`, `POLICE_RPT_YN`, `MEDICAL_ATTN`, `VEHICLES_TOWED_YN`) normalized from heterogeneous inputs (`Y`, `N`, blanks, lowercase) to standard integer flags `1` and `0`.
- **Numeric Sanitization:** `INJURED`, `DEATHS`, `VEH_SPEED`, and `MILES` fields contained non-numeric strings and nulls. Cleaned via numeric coercion; negative or out-of-range values reset to 0 or NULL.
- **Reporting Bias Context:** Complaint crash percentages (e.g. 67.2% for Air Bags) represent *complaint-reported incident proportions* among submitted allegations, not component failure rates or hazard ratios.

### B. Safety Recalls (`FLAT_RCL_POST_2010` & `FLAT_RCL_PRE_2010`)
- **Multi-File Harmonization:** Pre-2010 historical recalls and Post-2010 recalls merged seamlessly into a single unified 29-column schema.
- **Campaign Duplication Resolution:** In NHTSA source data, each campaign is replicated across vehicle make/model/year rows, repeating the total fleet affected count. Direct row sums yielded an inflated ~98.5 Billion units; campaign-level deduplication confirms a genuine fleet of **1,391,829,178 units across 30,465 campaigns**.
- **Safety Advisories Flagged:** `DO_NOT_DRIVE` (2,141 vehicle rows across 213 campaigns) and `PARK_OUTSIDE` (1,432 vehicle rows across 107 campaigns) normalized to integer flags (`1` / `0`).

### C. Defect Investigations (`FLAT_INV`)
- **Recall Cross-Linkage:** Field 8 (`CAMPNO`) parsed to link to `Fact_Recalls`. 52,081 investigations join directly to active recall campaigns in the warehouse.
- **Status Classification:** Inquiries with valid closure dates classified as `CLOSED`; ongoing inquiries classified as `OPEN`.
- **Case Type Classification:** Investigation prefixes (`PE`, `EA`, `RQ`, `DP`, `AQ`) decoded into standardized business terms (*Preliminary Evaluation*, *Engineering Analysis*, etc.).

### D. Manufacturer Communications (`MFR_COMMS`)
- **Multi-Year Deduplication:** Overlapping yearly files (notably 2025-2025 and 2025-2026) deduplicated across `(TSB/Document ID, Make, Model, Year)`.
- **Model Year Exploding:** Multiple comma-separated model years (e.g., `"2015,2016,2017"`) resolved individually to enable exact relational joins to `Dim_Vehicle`.

---

## 3. Data Quality Scorecard

| Metric | Target | Actual | Evaluation |
| :--- | :--- | :--- | :--- |
| **Referential Integrity** | 100% | **100.0%** (0 orphan keys across all facts) | **OPTIMAL** |
| **Primary Key Uniqueness** | 100% | **100.0%** (0 PK collisions or nulls) | **OPTIMAL** |
| **Standardized Component Categorization** | > 95% | **98.2%** mapped to core safety systems | **OPTIMAL** |
| **Vehicle Make/Model Conformance** | > 90% | **96.8%** standardized | **OPTIMAL** |
| **Date Resolution Rate** | > 85% | **92.4%** valid calendar matches | **OPTIMAL** |

---

## 4. Dimension Cardinality
- **Total Conformed Vehicles (`Dim_Vehicle`):** 99,057
- **Total Standardized Components (`Dim_Component`):** 692
- **Total Manufacturers (`Dim_Manufacturer`):** 4,087
- **Total Calendar Days (`Dim_Date`):** 18,629
- **Total Jurisdictions (`Dim_Geography`):** 55
