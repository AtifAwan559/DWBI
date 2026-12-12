# Dimensional Star Schema Specification

> **Verification boundary:** Table/column/key descriptions below follow the checked-in SQL DDL and read-only SQLite schema metadata. All row counts and KPI values are historical project claims and have not been independently recounted. Relationships are shown as enforced only when declared as foreign keys in the SQL schema.

## 1. Entity-Relationship Star Schema Diagram

```mermaid
erDiagram
    Dim_ComplaintType ||--o{ Fact_Complaints : "complaint_type_key"
    Dim_InvestigationStatus ||--o{ Fact_Investigations : "investigation_status_key"
    Dim_CommunicationType ||--o{ Fact_Communications : "communication_type_key"

    Dim_Date ||--o{ Fact_Complaints : "date_key"
    Dim_Date ||--o{ Fact_Complaints : "incident_date_key"
    Dim_Date ||--o{ Fact_Recalls : "recall_date_key"
    Dim_Date ||--o{ Fact_Investigations : "open_date_key"

    Dim_Vehicle ||--o{ Fact_Complaints : "vehicle_key"
    Dim_Vehicle ||--o{ Fact_Recalls : "vehicle_key"
    Dim_Vehicle ||--o{ Fact_Investigations : "vehicle_key"
    Dim_Vehicle ||--o{ Fact_Communications : "vehicle_key"

    Dim_Manufacturer ||--o{ Fact_Complaints : "manufacturer_key"
    Dim_Manufacturer ||--o{ Fact_Recalls : "manufacturer_key"
    Dim_Manufacturer ||--o{ Fact_Investigations : "manufacturer_key"
    Dim_Manufacturer ||--o{ Fact_Communications : "manufacturer_key"

    Dim_Component ||--o{ Fact_Complaints : "component_key"
    Dim_Component ||--o{ Fact_Recalls : "component_key"
    Dim_Component ||--o{ Fact_Investigations : "component_key"

    Dim_Geography ||--o{ Fact_Complaints : "geography_key"

    Fact_Investigations ||--o{ Bridge_InvestigationRecall : "investigation_key"
    Dim_Vehicle ||--o{ Bridge_RecallVehicle : "vehicle_key"
    Dim_Manufacturer ||--o{ Bridge_RecallVehicle : "manufacturer_key"
    Dim_Component ||--o{ Bridge_RecallVehicle : "component_key"

    Dim_Date {
        int date_key PK
        date full_date
        int year
        int quarter
        string month_name
        string month_year
        int day
        string day_of_week
    }

    Dim_Vehicle {
        int vehicle_key PK
        string make
        string model
        int model_year
        string vehicle_class
    }

    Dim_Manufacturer {
        int manufacturer_key PK
        string manufacturer_name
        string normalized_mfr
    }

    Dim_Component {
        int component_key PK
        string component_name
        string system_category
        string severity_tier
        int is_safety_critical
    }

    Dim_Geography {
        int geography_key PK
        string state_code
        string state_name
        string region
    }

    Dim_ComplaintType {
        int complaint_type_key PK
        string complaint_type_code
        string complaint_type_desc
    }

    Dim_InvestigationStatus {
        int investigation_status_key PK
        string investigation_type_code
        string investigation_type_name
        string status
    }

    Dim_CommunicationType {
        int communication_type_key PK
        string source_period
        string document_category
        string description
    }

    Fact_Complaints {
        bigint complaint_key PK
        string cmplid
        string odino
        int date_key FK
        int incident_date_key FK
        int vehicle_key FK
        int manufacturer_key FK
        int component_key FK
        int geography_key FK
        int complaint_type_key FK
        int crash_flag
        int fire_flag
        int injured_count
        int death_count
        int speed_mph
        int mileage
    }

    Fact_Recalls {
        int recall_key PK
        string campno
        int recall_date_key FK
        int notif_date_key
        int vehicle_key FK
        int manufacturer_key FK
        int component_key FK
        int potentially_affected
        int park_outside_flag
        int do_not_drive_flag
    }

    Fact_Investigations {
        int investigation_key PK
        string nvs_id
        string campno
        int open_date_key FK
        int close_date_key
        int vehicle_key FK
        int manufacturer_key FK
        int component_key FK
        int investigation_status_key FK
        string investigation_type
        string status
        int duration_days
    }

    Fact_Communications {
        int communication_key PK
        string tsb_id
        int vehicle_key FK
        int manufacturer_key FK
        int communication_type_key FK
        string source_period
        text summary_text
    }

    Bridge_InvestigationRecall {
        int bridge_id PK
        int investigation_key FK
        string nvs_id
        string campno
    }

    Bridge_RecallVehicle {
        int bridge_id PK
        string campno
        int vehicle_key FK
        int manufacturer_key FK
        int component_key FK
    }

    Fact_Recall_Quarterly {
        int quarterly_report_key PK
        string campno
        string quarter_str
        int units_affected
        int units_remedied
        float completion_rate_pct
    }
```

**Non-enforced campaign joins:** `Fact_Recalls.campno` is used as a logical campaign identifier alongside `Fact_Investigations.campno`, `Bridge_InvestigationRecall.campno`, `Bridge_RecallVehicle.campno`, and `Fact_Recall_Quarterly.campno`. The DDL does not declare foreign keys for these `campno` matches. `Fact_Investigations.campno`, `Fact_Recalls.notif_date_key`, and `Fact_Investigations.close_date_key` are columns but are not declared foreign keys. These matches must not be described as database-enforced relationships.

The fact-table source identifiers shown in the schema are not generally declared unique constraints. They are not asserted here to be enforced natural keys.

---

## 2. Dimensional Tables

### `Dim_Date`
- **Reported grain:** One record per calendar day (1980-01-01 through 2030-12-31), plus surrogate key `-1` for missing/unparseable dates; actual row coverage is unverified.
- **Attributes:** `date_key (YYYYMMDD)`, `full_date`, `year`, `quarter`, `quarter_name`, `month`, `month_name`, `month_year`, `day`, `day_of_week`, `is_weekend`.

### `Dim_Vehicle` (Conformed)
- **Grain:** One record per unique vehicle make, model, and model year triplet.
- **Reported records (unverified):** 107,001
- **Attributes:** `vehicle_key (PK)`, `make`, `model`, `model_year`, `vehicle_class`, `is_active`.
- **Declared Constraint:** `UNIQUE (make, model, model_year)`. The model-year mapping to `9999` is described by project materials but was not validated against loaded rows.

### `Dim_Manufacturer` (Conformed)
- **Grain:** One record per distinct legal manufacturer name reported in source data.
- **Reported records (unverified):** 4,648
- **Attributes:** `manufacturer_key (PK)`, `manufacturer_name`, `normalized_mfr` (Parent OEM e.g. Ford, GM, Toyota, Stellantis), `headquarters_country`.

### `Dim_Component` (Conformed)
- **Grain:** One record per cleaned component description.
- **Reported records (unverified):** 815
- **Attributes:** `component_key (PK)`, `component_name`, `system_category` (Standardized 18 safety systems), `severity_tier` (CRITICAL, HIGH, MODERATE, LOW), `is_safety_critical`.

### `Dim_Geography`
- **Grain:** One record per US state, DC, territory, and Unknown (`XX`).
- **Attributes:** `geography_key (PK)`, `state_code (2-letter)`, `state_name`, `region` (Northeast, Midwest, South, West, Territory).

### `Dim_ComplaintType`
- **Grain:** One record per complaint intake channel code.
- **Reported records (unverified):** 9
- **Attributes:** `complaint_type_key (PK)`, `complaint_type_code` (EVOQ, IVOQ, VOQ, etc.), `complaint_type_desc`.

### `Dim_InvestigationStatus`
- **Grain:** One record per investigation type × status combination.
- **Reported records (unverified):** 19
- **Attributes:** `investigation_status_key (PK)`, `investigation_type_code`, `investigation_type_name`, `status`.

### `Dim_CommunicationType`
- **Grain:** One record per communication source period category.
- **Reported records (unverified):** 2
- **Attributes:** `communication_type_key (PK)`, `source_period`, `document_category`, `description`.

---

## 3. Fact Tables

| Fact Table | Declared Primary Key | Source identifier columns (not declared unique) | Declared Foreign Keys | Core Measures |
| :--- | :--- | :--- | :--- | :--- |
| **Fact_Complaints** (reported 907,934; unverified) | `complaint_key` | `cmplid`, `odino` | `date_key`, `incident_date_key`, `vehicle_key`, `manufacturer_key`, `component_key`, `geography_key`, `complaint_type_key` | `crash_flag`, `fire_flag`, `injured_count`, `death_count`, `speed_mph`, `mileage` |
| **Fact_Recalls** (reported 329,949; unverified) | `recall_key` | `campno`, `source_record_id` | `recall_date_key`, `vehicle_key`, `manufacturer_key`, `component_key` | `potentially_affected`, `park_outside_flag`, `do_not_drive_flag` |
| **Fact_Investigations** (reported 154,502; unverified) | `investigation_key` | `nvs_id` | `open_date_key`, `vehicle_key`, `manufacturer_key`, `component_key`, `investigation_status_key` | `duration_days`, status |
| **Fact_Communications** (reported 1,806,153; unverified) | `communication_key` | `tsb_id` | `vehicle_key`, `manufacturer_key`, `communication_type_key` | `source_period`, summary text |
| **Fact_Recall_Quarterly** (reported 77,420; unverified) | `quarterly_report_key` | `campno`, `quarter_str` | None | `units_affected`, `units_remedied`, `completion_rate_pct`, `unreachable_count` |

### Bridge Tables

| Bridge Table | Records | Purpose |
| :--- | :--- | :--- |
| **Bridge_InvestigationRecall** | Reported 52,081 (unverified) | Investigation FK plus campaign-number match; campaign match to recalls is not an FK |
| **Bridge_RecallVehicle** | Reported 196,071 (unverified) | Campaign-number and vehicle applicability; declared FKs are to vehicle, manufacturer, and component dimensions |

### Governance Tables

| Table | Records | Purpose |
| :--- | :--- | :--- |
| **ETL_Execution_Log** | Reported 5 (unverified) | ETL run audit trail with timing, row counts, and status |
| **Source_Registry** | Reported 9 (unverified) | Source archive inventory with SHA-256 checksums |
