-- ==============================================================================
-- AUTOMOTIVE SAFETY INTELLIGENCE DATA WAREHOUSE
-- WORKING DEMONSTRATION DDL SCHEMA (SQLITE IMPLEMENTATION)
-- Note: Fully mirrors the PostgreSQL Star Schema for portable demonstration
-- ==============================================================================

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

-- 1. Dim_Date
DROP TABLE IF EXISTS Dim_Date;
CREATE TABLE Dim_Date (
    date_key INTEGER PRIMARY KEY,                   -- YYYYMMDD (-1 for Unknown)
    full_date TEXT,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    quarter_name TEXT NOT NULL,
    month INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    month_year TEXT NOT NULL,
    day INTEGER NOT NULL,
    day_of_week TEXT NOT NULL,
    is_weekend INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_dim_date_year ON Dim_Date(year);
CREATE INDEX IF NOT EXISTS idx_dim_date_month_year ON Dim_Date(month_year);

-- 2. Dim_Manufacturer
DROP TABLE IF EXISTS Dim_Manufacturer;
CREATE TABLE Dim_Manufacturer (
    manufacturer_key INTEGER PRIMARY KEY AUTOINCREMENT,
    manufacturer_name TEXT NOT NULL UNIQUE,
    normalized_mfr TEXT NOT NULL,
    headquarters_country TEXT DEFAULT 'USA',
    is_major_oem INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_dim_mfr_normalized ON Dim_Manufacturer(normalized_mfr);

-- 3. Dim_Vehicle
DROP TABLE IF EXISTS Dim_Vehicle;
CREATE TABLE Dim_Vehicle (
    vehicle_key INTEGER PRIMARY KEY AUTOINCREMENT,
    make TEXT NOT NULL,
    model TEXT NOT NULL,
    model_year INTEGER NOT NULL,
    vehicle_class TEXT DEFAULT 'Passenger Vehicle',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_dim_vehicle UNIQUE (make, model, model_year)
);
CREATE INDEX IF NOT EXISTS idx_dim_vehicle_make ON Dim_Vehicle(make);
CREATE INDEX IF NOT EXISTS idx_dim_vehicle_make_model ON Dim_Vehicle(make, model);
CREATE INDEX IF NOT EXISTS idx_dim_vehicle_year ON Dim_Vehicle(model_year);

-- 4. Dim_Component
DROP TABLE IF EXISTS Dim_Component;
CREATE TABLE Dim_Component (
    component_key INTEGER PRIMARY KEY AUTOINCREMENT,
    component_name TEXT NOT NULL UNIQUE,
    system_category TEXT NOT NULL,
    severity_tier TEXT DEFAULT 'MODERATE',
    is_safety_critical INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_dim_component_category ON Dim_Component(system_category);
CREATE INDEX IF NOT EXISTS idx_dim_component_severity ON Dim_Component(severity_tier);

-- 5. Dim_Geography
DROP TABLE IF EXISTS Dim_Geography;
CREATE TABLE Dim_Geography (
    geography_key INTEGER PRIMARY KEY AUTOINCREMENT,
    state_code TEXT NOT NULL UNIQUE,
    state_name TEXT NOT NULL,
    region TEXT NOT NULL,
    country TEXT DEFAULT 'United States'
);
CREATE INDEX IF NOT EXISTS idx_dim_geo_region ON Dim_Geography(region);

-- 6. Dim_ComplaintType
DROP TABLE IF EXISTS Dim_ComplaintType;
CREATE TABLE Dim_ComplaintType (
    complaint_type_key INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_type_code TEXT NOT NULL UNIQUE,
    complaint_type_desc TEXT NOT NULL
);

-- 7. Dim_InvestigationStatus
DROP TABLE IF EXISTS Dim_InvestigationStatus;
CREATE TABLE Dim_InvestigationStatus (
    investigation_status_key INTEGER PRIMARY KEY AUTOINCREMENT,
    investigation_type_code TEXT NOT NULL,
    investigation_type_name TEXT NOT NULL,
    status TEXT NOT NULL,
    CONSTRAINT uq_dim_inv_status UNIQUE (investigation_type_code, status)
);

-- 8. Dim_CommunicationType
DROP TABLE IF EXISTS Dim_CommunicationType;
CREATE TABLE Dim_CommunicationType (
    communication_type_key INTEGER PRIMARY KEY AUTOINCREMENT,
    source_period TEXT NOT NULL,
    document_category TEXT NOT NULL,
    description TEXT NOT NULL,
    CONSTRAINT uq_dim_comm_type UNIQUE (source_period, document_category)
);

-- 6. Fact_Complaints
DROP TABLE IF EXISTS Fact_Complaints;
CREATE TABLE Fact_Complaints (
    complaint_key INTEGER PRIMARY KEY AUTOINCREMENT,
    cmplid TEXT NOT NULL,
    odino TEXT NOT NULL,
    date_key INTEGER NOT NULL,
    incident_date_key INTEGER,
    vehicle_key INTEGER NOT NULL,
    manufacturer_key INTEGER NOT NULL,
    component_key INTEGER NOT NULL,
    geography_key INTEGER NOT NULL,
    crash_flag INTEGER DEFAULT 0,
    fire_flag INTEGER DEFAULT 0,
    injured_count INTEGER DEFAULT 0,
    death_count INTEGER DEFAULT 0,
    speed_mph INTEGER,
    mileage INTEGER,
    police_reported INTEGER DEFAULT 0,
    medical_attn INTEGER DEFAULT 0,
    towed_flag INTEGER DEFAULT 0,
    complaint_type TEXT,
    complaint_type_key INTEGER,
    summary_narrative TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (incident_date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (vehicle_key) REFERENCES Dim_Vehicle(vehicle_key),
    FOREIGN KEY (manufacturer_key) REFERENCES Dim_Manufacturer(manufacturer_key),
    FOREIGN KEY (component_key) REFERENCES Dim_Component(component_key),
    FOREIGN KEY (geography_key) REFERENCES Dim_Geography(geography_key),
    FOREIGN KEY (complaint_type_key) REFERENCES Dim_ComplaintType(complaint_type_key)
);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_date ON Fact_Complaints(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_vehicle ON Fact_Complaints(vehicle_key);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_mfr ON Fact_Complaints(manufacturer_key);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_comp ON Fact_Complaints(component_key);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_geo ON Fact_Complaints(geography_key);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_odino ON Fact_Complaints(odino);
CREATE INDEX IF NOT EXISTS idx_fact_cmpl_severity ON Fact_Complaints(crash_flag, fire_flag, injured_count, death_count);

-- 7. Fact_Recalls
DROP TABLE IF EXISTS Fact_Recalls;
CREATE TABLE Fact_Recalls (
    recall_key INTEGER PRIMARY KEY AUTOINCREMENT,
    campno TEXT NOT NULL,
    source_record_id TEXT,
    recall_date_key INTEGER NOT NULL,
    notif_date_key INTEGER,
    vehicle_key INTEGER NOT NULL,
    manufacturer_key INTEGER NOT NULL,
    component_key INTEGER NOT NULL,
    potentially_affected INTEGER DEFAULT 0,
    influenced_by TEXT,
    park_outside_flag INTEGER DEFAULT 0,
    do_not_drive_flag INTEGER DEFAULT 0,
    defect_description TEXT,
    consequence_summary TEXT,
    corrective_action TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (recall_date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (vehicle_key) REFERENCES Dim_Vehicle(vehicle_key),
    FOREIGN KEY (manufacturer_key) REFERENCES Dim_Manufacturer(manufacturer_key),
    FOREIGN KEY (component_key) REFERENCES Dim_Component(component_key)
);
CREATE INDEX IF NOT EXISTS idx_fact_rcl_campno ON Fact_Recalls(campno);
CREATE INDEX IF NOT EXISTS idx_fact_rcl_date ON Fact_Recalls(recall_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_rcl_vehicle ON Fact_Recalls(vehicle_key);
CREATE INDEX IF NOT EXISTS idx_fact_rcl_mfr ON Fact_Recalls(manufacturer_key);
CREATE INDEX IF NOT EXISTS idx_fact_rcl_comp ON Fact_Recalls(component_key);

-- 8. Fact_Investigations
DROP TABLE IF EXISTS Fact_Investigations;
CREATE TABLE Fact_Investigations (
    investigation_key INTEGER PRIMARY KEY AUTOINCREMENT,
    nvs_id TEXT NOT NULL,
    campno TEXT,
    open_date_key INTEGER NOT NULL,
    close_date_key INTEGER,
    vehicle_key INTEGER NOT NULL,
    manufacturer_key INTEGER NOT NULL,
    component_key INTEGER NOT NULL,
    investigation_type TEXT,
    status TEXT DEFAULT 'CLOSED',
    investigation_status_key INTEGER,
    duration_days INTEGER,
    subject TEXT,
    summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (open_date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (vehicle_key) REFERENCES Dim_Vehicle(vehicle_key),
    FOREIGN KEY (manufacturer_key) REFERENCES Dim_Manufacturer(manufacturer_key),
    FOREIGN KEY (component_key) REFERENCES Dim_Component(component_key),
    FOREIGN KEY (investigation_status_key) REFERENCES Dim_InvestigationStatus(investigation_status_key)
);
CREATE INDEX IF NOT EXISTS idx_fact_inv_nvs ON Fact_Investigations(nvs_id);
CREATE INDEX IF NOT EXISTS idx_fact_inv_campno ON Fact_Investigations(campno);
CREATE INDEX IF NOT EXISTS idx_fact_inv_vehicle ON Fact_Investigations(vehicle_key);

-- 9. Fact_Communications
DROP TABLE IF EXISTS Fact_Communications;
CREATE TABLE Fact_Communications (
    communication_key INTEGER PRIMARY KEY AUTOINCREMENT,
    tsb_id TEXT NOT NULL,
    vehicle_key INTEGER NOT NULL,
    manufacturer_key INTEGER NOT NULL,
    communication_type_key INTEGER,
    source_period TEXT,
    summary_text TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (vehicle_key) REFERENCES Dim_Vehicle(vehicle_key),
    FOREIGN KEY (manufacturer_key) REFERENCES Dim_Manufacturer(manufacturer_key),
    FOREIGN KEY (communication_type_key) REFERENCES Dim_CommunicationType(communication_type_key)
);
CREATE INDEX IF NOT EXISTS idx_fact_comm_tsb ON Fact_Communications(tsb_id);
CREATE INDEX IF NOT EXISTS idx_fact_comm_veh ON Fact_Communications(vehicle_key);

-- 10. Fact_Recall_Quarterly
DROP TABLE IF EXISTS Fact_Recall_Quarterly;
CREATE TABLE Fact_Recall_Quarterly (
    quarterly_report_key INTEGER PRIMARY KEY AUTOINCREMENT,
    campno TEXT NOT NULL,
    quarter_str TEXT NOT NULL,
    units_affected INTEGER DEFAULT 0,
    units_remedied INTEGER DEFAULT 0,
    unreachable_count INTEGER DEFAULT 0,
    completion_rate_pct REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_fact_qtr_campno ON Fact_Recall_Quarterly(campno);

-- 11. Bridge_RecallVehicle (Many-to-many campaign-to-vehicle applicability)
DROP TABLE IF EXISTS Bridge_RecallVehicle;
CREATE TABLE Bridge_RecallVehicle (
    bridge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    campno TEXT NOT NULL,
    vehicle_key INTEGER NOT NULL,
    manufacturer_key INTEGER NOT NULL,
    component_key INTEGER NOT NULL,
    FOREIGN KEY (vehicle_key) REFERENCES Dim_Vehicle(vehicle_key),
    FOREIGN KEY (manufacturer_key) REFERENCES Dim_Manufacturer(manufacturer_key),
    FOREIGN KEY (component_key) REFERENCES Dim_Component(component_key)
);
CREATE INDEX IF NOT EXISTS idx_bridge_rv_campno ON Bridge_RecallVehicle(campno);
CREATE INDEX IF NOT EXISTS idx_bridge_rv_veh ON Bridge_RecallVehicle(vehicle_key);

-- 12. Bridge_InvestigationRecall (Verified investigation-to-recall links)
DROP TABLE IF EXISTS Bridge_InvestigationRecall;
CREATE TABLE Bridge_InvestigationRecall (
    bridge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    investigation_key INTEGER NOT NULL,
    nvs_id TEXT NOT NULL,
    campno TEXT NOT NULL,
    FOREIGN KEY (investigation_key) REFERENCES Fact_Investigations(investigation_key)
);
CREATE INDEX IF NOT EXISTS idx_bridge_ir_campno ON Bridge_InvestigationRecall(campno);
CREATE INDEX IF NOT EXISTS idx_bridge_ir_inv ON Bridge_InvestigationRecall(investigation_key);

-- 13. ETL_Execution_Log (Auditability & Monitoring)
DROP TABLE IF EXISTS ETL_Execution_Log;
CREATE TABLE ETL_Execution_Log (
    execution_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    dataset_name TEXT NOT NULL,
    source_filename TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT,
    rows_extracted INTEGER DEFAULT 0,
    rows_accepted INTEGER DEFAULT 0,
    rows_rejected INTEGER DEFAULT 0,
    duplicate_rows INTEGER DEFAULT 0,
    rows_loaded INTEGER DEFAULT 0,
    duration_seconds REAL DEFAULT 0.0,
    status TEXT NOT NULL,
    error_details TEXT
);

-- 14. Source_Registry (Data Governance & Traceability)
DROP TABLE IF EXISTS Source_Registry;
CREATE TABLE Source_Registry (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_name TEXT NOT NULL UNIQUE,
    original_filename TEXT NOT NULL,
    source_url TEXT NOT NULL,
    retrieval_date TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    sha256_checksum TEXT NOT NULL,
    source_period TEXT NOT NULL,
    data_dictionary_ref TEXT NOT NULL,
    processing_status TEXT NOT NULL
);
