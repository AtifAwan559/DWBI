# Automotive Safety Intelligence Data Warehouse: Comprehensive Data Dictionary

This document details every table, column, data type, description, and source mapping in the **Automotive Safety Intelligence Data Warehouse**.

---

## 1. Conformed Dimensions

### Table: `Dim_Date`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `date_key` | INT (PK) | No | Integer calendar key (format: `YYYYMMDD`, `-1` for unknown/missing). | Generated sequence / parsed date |
| `full_date` | DATE | Yes | ISO standard calendar date (`YYYY-MM-DD`). | Derived from `date_key` |
| `year` | INT | No | 4-digit calendar year (e.g. 2024). | Extracted year |
| `quarter` | INT | No | Calendar quarter (1, 2, 3, or 4). | Derived quarter |
| `quarter_name` | VARCHAR(10)| No | Quarter string label (e.g. 'Q1', 'Q2'). | String format |
| `month` | INT | No | Calendar month index (1 to 12). | Extracted month |
| `month_name` | VARCHAR(20)| No | Full English month name (e.g. 'January'). | String format |
| `month_year` | VARCHAR(10)| No | Year-month formatted label (`YYYY-MM`). | String format |
| `day` | INT | No | Day of the month (1 to 31). | Extracted day |
| `day_of_week` | VARCHAR(15)| No | Day of the week name (e.g. 'Monday'). | String format |
| `is_weekend` | BOOLEAN/INT| No | Flag: 1 if Saturday or Sunday, else 0. | Calculated |

### Table: `Dim_Vehicle`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `vehicle_key` | INT (PK) | No | Surrogate primary key for vehicle triplet. | Auto-increment sequence |
| `make` | VARCHAR(100)| No | Standardized uppercase vehicle make (e.g. FORD, TOYOTA). | `MAKETXT` / `Make` |
| `model` | VARCHAR(150)| No | Standardized vehicle model name (e.g. EXPLORER, CAMRY).| `MODELTXT` / `Model` |
| `model_year` | INT | No | 4-digit vehicle model year (`9999` for unknown). | `YEARTXT` / `Model Year` |
| `vehicle_class` | VARCHAR(50) | Yes | High-level vehicle classification (Passenger, Commercial). | Reference taxonomy |
| `is_active` | BOOLEAN/INT| No | Active tracking status. | Default 1 |

### Table: `Dim_Manufacturer`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `manufacturer_key`| INT (PK)| No | Surrogate primary key for manufacturer entity. | Auto-increment sequence |
| `manufacturer_name`| VARCHAR(255)| No | Raw manufacturer legal name as reported in source file. | `MFR_NAME` / `MFGTXT` |
| `normalized_mfr` | VARCHAR(100)| No | Standardized parent automotive group (FORD, GM, TOYOTA). | OEM mapping rule |
| `headquarters_country`| VARCHAR(100)| Yes | Primary country of incorporation/origin. | Reference mapping |

### Table: `Dim_Component`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `component_key` | INT (PK) | No | Surrogate primary key for component taxonomy. | Auto-increment sequence |
| `component_name` | VARCHAR(255)| No | Specific component string description. | `COMPDESC` / `COMPNAME` |
| `system_category` | VARCHAR(100)| No | Standardized 18 safety systems (AIR BAGS, BRAKES, etc.). | System categorization rule |
| `severity_tier` | VARCHAR(20) | No | Severity classification: CRITICAL, HIGH, MODERATE, LOW. | Safety hazard tier |
| `is_safety_critical`| BOOLEAN/INT| No | Flag: 1 if failure directly risks vehicle control/occupant.| System rule |

### Table: `Dim_Geography`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `geography_key` | INT (PK) | No | Surrogate primary key for jurisdiction. | Auto-increment sequence |
| `state_code` | VARCHAR(10) | No | 2-letter US postal code or territory (e.g. CA, NY, XX). | `STATE` |
| `state_name` | VARCHAR(100)| No | Full English state name (e.g. California). | State reference map |
| `region` | VARCHAR(50) | No | US Census Geographic Region (Northeast, Midwest, etc.). | Regional taxonomy |

---

## 2. Fact Tables

### Table: `Fact_Complaints`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `complaint_key` | BIGINT (PK) | No | Surrogate primary key. | Sequence |
| `cmplid` | VARCHAR(50) | No | NHTSA internal complaint row identifier. | `FLAT_CMPL[0]` (`CMPLID`) |
| `odino` | VARCHAR(50) | No | Office of Defects Investigation tracking reference number.| `FLAT_CMPL[1]` (`ODINO`) |
| `date_key` | INT (FK) | No | Date complaint was logged by NHTSA. | `FLAT_CMPL[16]` (`LDATE`/`DATEA`) |
| `incident_date_key`| INT (FK) | Yes | Date failure incident occurred. | `FLAT_CMPL[7]` (`FAILDATE`) |
| `vehicle_key` | INT (FK) | No | Foreign key linking to `Dim_Vehicle`. | Resolved key |
| `manufacturer_key`| INT (FK) | No | Foreign key linking to `Dim_Manufacturer`. | Resolved key |
| `component_key` | INT (FK) | No | Foreign key linking to `Dim_Component`. | Resolved key |
| `geography_key` | INT (FK) | No | Foreign key linking to `Dim_Geography`. | Resolved key |
| `crash_flag` | INT | No | 1 if crash occurred, else 0. | `FLAT_CMPL[6]` (`CRASH`) |
| `fire_flag` | INT | No | 1 if fire occurred, else 0. | `FLAT_CMPL[8]` (`FIRE`) |
| `injured_count` | INT | No | Total injuries reported in incident. | `FLAT_CMPL[9]` (`INJURED`) |
| `death_count` | INT | No | Total fatalities reported in incident. | `FLAT_CMPL[10]` (`DEATHS`) |
| `speed_mph` | INT | Yes | Vehicle speed in MPH at incident. | `FLAT_CMPL[31]` (`VEH_SPEED`) |
| `mileage` | INT | Yes | Odometer mileage at time of failure. | `FLAT_CMPL[17]` (`MILES`) |
| `police_reported` | INT | No | 1 if police report filed, else 0. | `FLAT_CMPL[21]` (`POLICE_RPT_YN`) |
| `medical_attn` | INT | No | 1 if medical attention was required, else 0. | `FLAT_CMPL[47]` (`MEDICAL_ATTN`) |
| `towed_flag` | INT | No | 1 if vehicle required towing, else 0. | `FLAT_CMPL[48]` (`VEHICLES_TOWED_YN`) |
| `summary_narrative`| TEXT | Yes | First 400 characters of consumer defect narrative. | `FLAT_CMPL[19]` (`CDESCR`) |

### Table: `Fact_Recalls`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `recall_key` | INT (PK) | No | Surrogate primary key. | Sequence |
| `campno` | VARCHAR(50) | No | NHTSA Official Campaign Number (e.g. 21V123000). | `FLAT_RCL[1]` (`CAMPNO`) |
| `recall_date_key` | INT (FK) | No | Part 573 report received date. | `FLAT_RCL[15]` (`RCDATE`) |
| `notif_date_key` | INT (FK) | Yes | Owner notification date. | `FLAT_RCL[12]` (`ODCDAT`) |
| `vehicle_key` | INT (FK) | No | Foreign key linking to `Dim_Vehicle`. | Resolved key |
| `manufacturer_key`| INT (FK) | No | Foreign key linking to `Dim_Manufacturer`. | Resolved key |
| `component_key` | INT (FK) | No | Foreign key linking to `Dim_Component`. | Resolved key |
| `potentially_affected`| INT | No | Total vehicles or equipment units affected by recall. | `FLAT_RCL[11]` (`POTAFF`) |
| `influenced_by` | VARCHAR(50) | Yes | Initiator: MFR (voluntary) or ODI (investigation-prompted). | `FLAT_RCL[13]` (`INFLUENCED_BY`) |
| `park_outside_flag`| INT | No | 1 if safety hazard mandates parking outside (fire risk). | `FLAT_RCL[28]` (`PARK_OUTSIDE`) |
| `do_not_drive_flag` | INT | No | 1 if hazard requires stopping driving immediately. | `FLAT_RCL[27]` (`DO_NOT_DRIVE`) |
| `defect_description`| TEXT | Yes | Technical description of the defect or noncompliance. | `FLAT_RCL[19]` (`DESC_DEFECT`) |
| `consequence_summary`| TEXT | Yes | Safety consequence summary. | `FLAT_RCL[20]` (`CONSEQ_DEFECT`) |
| `corrective_action` | TEXT | Yes | Manufacturer remedy and dealer repair plan. | `FLAT_RCL[21]` (`CORRECTIVE_ACTION`) |

### Table: `Fact_Investigations`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `investigation_key`| INT (PK) | No | Surrogate primary key. | Sequence |
| `nvs_id` | VARCHAR(50) | No | Defect Investigation Case Number (PE21001, EA20002). | `FLAT_INV[0]` (`NVS_ID`) |
| `campno` | VARCHAR(50) | Yes | Resulting recall campaign number (if inquiry led to recall). | `FLAT_INV[8]` (`CAMPNO`) |
| `open_date_key` | INT (FK) | No | Date investigation was opened. | `FLAT_INV[6]` (`OPENDATE`) |
| `close_date_key` | INT (FK) | Yes | Date investigation was closed (`-1` if still open). | `FLAT_INV[7]` (`CLOSEDATE`) |
| `vehicle_key` | INT (FK) | No | Foreign key linking to `Dim_Vehicle`. | Resolved key |
| `manufacturer_key`| INT (FK) | No | Foreign key linking to `Dim_Manufacturer`. | Resolved key |
| `component_key` | INT (FK) | No | Foreign key linking to `Dim_Component`. | Resolved key |
| `investigation_type`| VARCHAR(50)| Yes | Full inquiry type (Preliminary Evaluation, Engineering Analysis).| Derived from prefix |
| `status` | VARCHAR(20) | No | 'OPEN' or 'CLOSED'. | Evaluated from close date |
| `subject` | TEXT | Yes | Official subject of the defect inquiry. | `FLAT_INV[9]` (`SUBJECT`) |
| `summary` | TEXT | Yes | Detailed investigative summary. | `FLAT_INV[10]` (`SUMMARY`) |

### Table: `Fact_Communications`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `communication_key`| INT (PK) | No | Surrogate primary key. | Sequence |
| `tsb_id` | VARCHAR(50) | No | Manufacturer Technical Service Bulletin / Document ID. | `MFR_COMMS[0]` (`TSB/Document ID`)|
| `vehicle_key` | INT (FK) | No | Foreign key linking to `Dim_Vehicle`. | Resolved key |
| `manufacturer_key`| INT (FK) | No | Foreign key linking to `Dim_Manufacturer`. | Resolved key |
| `summary_text` | TEXT | Yes | Concise technical summary and repair instructions. | `MFR_COMMS[4]` (`Concise Summary`)|

### Table: `Fact_Recall_Quarterly`
| Column Name | Data Type | Nullable | Description | Source Mapping |
| :--- | :--- | :--- | :--- | :--- |
| `quarterly_report_key`| INT (PK)| No | Surrogate primary key. | Sequence |
| `campno` | VARCHAR(50) | No | NHTSA Recall Campaign Number. | `FLAT_RCL_Qrtly_Rpts[1]` (`CAMPNO`) |
| `quarter_str` | VARCHAR(20) | No | Reporting quarter string (e.g. '2023-1', '2024-2'). | `FLAT_RCL_Qrtly_Rpts[7]` (`QUARTER_STR`)|
| `units_affected` | INT | No | Total units subject to the recall campaign. | `FLAT_RCL_Qrtly_Rpts[8]` (`UNITS_AFFECTED`)|
| `units_remedied` | INT | No | Cumulative units successfully repaired / remedied. | `FLAT_RCL_Qrtly_Rpts[9]` (`UNITS_REMEDIED`)|
| `unreachable_count`| INT | No | Units where owner notification could not be delivered. | `FLAT_RCL_Qrtly_Rpts[10]` (`UNREACHABLE`)|
| `completion_rate_pct`| NUMERIC/REAL| Yes | Remedy completion percentage: `(remedied / affected) * 100`. | Calculated metric |
