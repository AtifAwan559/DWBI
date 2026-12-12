# Automotive Safety Intelligence Data Warehouse: Architecture & Design

## 1. System Architecture Overview

The **Automotive Safety Intelligence Data Warehouse** is designed to integrate five heterogeneous regulatory data streams from the National Highway Traffic Safety Administration (NHTSA) Office of Defects Investigation (ODI). Project materials report processing over 3.8 million raw records; that total and end-to-end processing result have not been independently verified.

> **Verification boundary:** Raw-record, table-row, and analytical counts shown here are historical project claims and were not independently recounted. ETL and analytics source files are present, but their stated behavior, output, and performance were not executed or benchmarked in this review. SQLite schema metadata confirms 17 tables and 8 views. The PostgreSQL DDL and migration script are implementation artifacts; PostgreSQL deployment and migration have not been verified. SQLite is the default backend in `config.py`. The diagram summarizes the documented target/design, not independently tested runtime behavior.

```mermaid
flowchart TD
    subgraph Raw_Sources ["Raw NHTSA Regulatory Sources (Zip Archives)"]
        S1["FLAT_CMPL.zip<br/>(2.27M Consumer Complaints)"]
        S2["FLAT_RCL_POST_2010.zip & PRE_2010.zip<br/>(330K Modern & Historical Recalls)"]
        S3["FLAT_INV.zip<br/>(154K Defect Investigations)"]
        S4["MFR_COMMS (2015-2026)<br/>(1.14M Manufacturer TSBs)"]
        S5["FLAT_RCL_Qrtly_Rpts.zip<br/>(77K Recall Completion Filings)"]
    end

    subgraph ETL_Pipeline ["Data Engineering & Stream-Chunking ETL Pipeline"]
        E1["NHTSAExtractor<br/>(Zero-Disk Zip Streaming)"]
        E2["Chunk Processor (50k rows/batch)<br/>(Memory Protection: < 8 GB RAM)"]
        E3["Standardization & DQ Engine<br/>(OEM Normalization, Component Taxonomy, Dates)"]
        E4["Dimension Manager<br/>(In-Memory Surrogate Key Resolution)"]
        E5["Reconciliation Auditor<br/>(Referential Integrity & Orphan Checks)"]
    end

    subgraph Warehouse_Core ["SQLite-Default Schema (PostgreSQL DDL Available; Deployment Unverified)"]
        D1["Dim_Date (18,629 Days)"]
        D2["Dim_Vehicle (107,001 Triplets)"]
        D3["Dim_Manufacturer (4,648 Entities)"]
        D4["Dim_Component (815 Taxonomies)"]
        D5["Dim_Geography (55 Jurisdictions)"]
        D6["Dim_ComplaintType (9 Channels)"]
        D7["Dim_InvestigationStatus (19 Types)"]
        D8["Dim_CommunicationType (2 Periods)"]

        F1["Fact_Complaints (907,934 Records)"]
        F2["Fact_Recalls (329,949 Records)"]
        F3["Fact_Investigations (154,502 Records)"]
        F4["Fact_Communications (1,806,153 Records)"]
        F5["Fact_Recall_Quarterly (77,420 Records)"]

        BR1["Bridge_InvestigationRecall (52,081 Links)"]
        BR2["Bridge_RecallVehicle (196,071 Links)"]

        GOV1["ETL_Execution_Log (Audit Trail)"]
        GOV2["Source_Registry (SHA-256 Checksums)"]
    end

    subgraph Analytical_Layer ["Analytical Intelligence & Early-Warning"]
        A1["Drill-Across Analytical Views<br/>(Avoids Multi-Fact Fan-Out)"]
        A2["Explainable Anomaly Detector<br/>(Z-Score Spikes & Unaddressed Hazard Flags)"]
        A3["Regulatory Conversion Pipeline<br/>(Inquiry to Recall Tracking)"]
    end

    subgraph BI_Presentation ["Business Intelligence Dashboards"]
        B1["Interactive Streamlit Cockpit<br/>(Local Real-Time Analytics on :8501)"]
        B2["Power BI 4-Page Blueprint<br/>(Curated CSV Exports & DAX Measures)"]
        B3["University Slide Deck (PPTX)<br/>(Presentation Deliverable)"]
    end

    Raw_Sources --> E1 --> E2 --> E3 --> E4 --> Warehouse_Core
    Warehouse_Core --> E5
    Warehouse_Core --> Analytical_Layer --> BI_Presentation
```

---

## 2. Component Layers

### Layer 1: Data Ingestion & Streaming Extractor (`etl/extract.py`)
- Extractor code is present; streaming behavior and performance claims below were not exercised in this review.
- Reads compressed flat files directly from `.zip` archives via in-memory binary streams (`io.BytesIO` / `ZipFile.open()`).
- Eliminates disk exhaustion and minimizes uncompressed I/O overhead.
- Yields chunked `pandas.DataFrame` objects (50,000 rows per slice) to protect system memory.

### Layer 2: Cleansing, Normalization, and Surrogate Key Resolution (`etl/load_dimensions.py`)
- Dimension-loading code is present; cache performance and resulting data quality were not measured in this review.
- **8 Conformed Dimensions:** Date, Vehicle, Manufacturer, Component, Geography, ComplaintType, InvestigationStatus, CommunicationType.
- **In-Memory Caching:** Sub-millisecond surrogate key resolution via hash maps for all 8 dimensions.
- **Data Hygiene:** Standardizes binary flags, sanitizes numeric strings, parses non-standard date formats.

### Layer 3: SQLite-Default Warehouse with PostgreSQL Artifacts (`sql/`, `etl/db_connector.py`)
- **PostgreSQL DDL (`01_schema_postgres.sql`):** Defines 8 dimensions, 5 facts, 2 bridges, and 2 governance tables. It has not been executed against a PostgreSQL server in the evidence reviewed.
- **SQLite DDL (`02_schema_sqlite.sql`):** Defines the local schema. The configured default database path is `data/automotive_safety_dw.db`.
- **Connector (`etl/db_connector.py`):** Selects PostgreSQL when `DATABASE_URL` begins with `postgresql`; otherwise it uses SQLite. PostgreSQL connectivity has not been verified.
- **Migration Script (`etl/migrate_sqlite_to_postgres.py`):** A chunked migration implementation is present; its execution and reconciliation have not been verified.
- **Analytical Views (`03_views_analytics.sql`):** 8 view objects exist in the SQLite database; query semantics and fan-out behavior were not validated in this review.

### Layer 4: Bridge Tables & Cross-Source Intelligence
- **`Bridge_InvestigationRecall`:** Stores `bridge_id` (primary key), `investigation_key` (foreign key to `Fact_Investigations`), `nvs_id`, and `campno`. The campaign-number match to recalls is not an enforced foreign key.
- **`Bridge_RecallVehicle`:** Stores `bridge_id` (primary key), `campno`, and foreign keys to `Dim_Vehicle`, `Dim_Manufacturer`, and `Dim_Component`. It has no `recall_key` and no enforced foreign key to `Fact_Recalls`.
- **`Fact_Recall_Quarterly.campno`** likewise has no declared foreign key. Reported bridge row counts and integrity-test results have not been revalidated.

### Layer 5: Governance & Reproducibility
- **`ETL_Execution_Log`:** Schema for recording run timing, row counts, and status; its contents were not validated.
- **`Source_Registry`:** Schema for source archive inventory and SHA-256 checksums; recorded values were not validated.

### Layer 6: Early-Warning Anomaly Detection Engine (`analytics/anomaly_detection.py`)
- Code is present for Z-score velocity and unaddressed-cluster analysis; outputs and thresholds were not independently exercised.
- Prior project materials report explainable signal output; counts and rationales remain unverified.

### Layer 7: BI Analytics & Presentation (`dashboard/`, `powerbi/`, `presentation/`)
- The Streamlit code defines 8 pages; current server availability was not checked.
- Power BI CSV exports, DAX measures, and an implementation guide are present; cross-tool result parity is not independently verified.
- An existing 9-slide PowerPoint deck is present, but its metrics are stale relative to current project documentation.
