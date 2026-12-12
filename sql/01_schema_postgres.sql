-- ==============================================================================
-- AUTOMOTIVE SAFETY INTELLIGENCE DATA WAREHOUSE
-- PRODUCTION POSTGRESQL DDL SCHEMA (STAR SCHEMA)
-- ==============================================================================

DROP SCHEMA IF EXISTS safety_dw CASCADE;
CREATE SCHEMA safety_dw;
SET search_path TO safety_dw, public;

-- ==============================================================================
-- DIMENSIONS
-- ==============================================================================

-- 1. Dim_Date
CREATE TABLE Dim_Date (
    date_key INT PRIMARY KEY,                       -- YYYYMMDD (e.g., 20240515, -1 for Unknown)
    full_date DATE,
    year INT NOT NULL,
    quarter INT NOT NULL,
    quarter_name VARCHAR(10) NOT NULL,              -- 'Q1', 'Q2', etc.
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,                -- 'January', 'February'
    month_year VARCHAR(10) NOT NULL,                -- '2024-05'
    day INT NOT NULL,
    day_of_week VARCHAR(15) NOT NULL,
    is_weekend BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX idx_dim_date_year ON Dim_Date(year);
CREATE INDEX idx_dim_date_month_year ON Dim_Date(month_year);

-- 2. Dim_Manufacturer
CREATE TABLE Dim_Manufacturer (
    manufacturer_key SERIAL PRIMARY KEY,
    manufacturer_name VARCHAR(255) NOT NULL,
    normalized_mfr VARCHAR(100) NOT NULL,           -- High-level OEM (FORD, TOYOTA, GM, STELLANTIS, TESLA, etc.)
    headquarters_country VARCHAR(100) DEFAULT 'USA',
    is_major_oem BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_dim_mfr_name UNIQUE (manufacturer_name)
);
CREATE INDEX idx_dim_mfr_normalized ON Dim_Manufacturer(normalized_mfr);

-- 3. Dim_Vehicle
CREATE TABLE Dim_Vehicle (
    vehicle_key SERIAL PRIMARY KEY,
    make VARCHAR(100) NOT NULL,
    model VARCHAR(150) NOT NULL,
    model_year INT NOT NULL,                        -- Model Year (e.g., 2022, 9999 for All/Unknown)
    vehicle_class VARCHAR(50) DEFAULT 'Passenger Vehicle',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_dim_vehicle_triplet UNIQUE (make, model, model_year)
);
CREATE INDEX idx_dim_vehicle_make ON Dim_Vehicle(make);
CREATE INDEX idx_dim_vehicle_make_model ON Dim_Vehicle(make, model);
CREATE INDEX idx_dim_vehicle_year ON Dim_Vehicle(model_year);

-- 4. Dim_Component
CREATE TABLE Dim_Component (
    component_key SERIAL PRIMARY KEY,
    component_name VARCHAR(255) NOT NULL,
    system_category VARCHAR(100) NOT NULL,          -- Categorized System (e.g., AIR BAGS, BRAKES, ELECTRICAL)
    severity_tier VARCHAR(20) DEFAULT 'MODERATE',   -- CRITICAL, HIGH, MODERATE, LOW
    is_safety_critical BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_dim_component_name UNIQUE (component_name)
);
CREATE INDEX idx_dim_component_category ON Dim_Component(system_category);
CREATE INDEX idx_dim_component_severity ON Dim_Component(severity_tier);

-- 5. Dim_Geography
CREATE TABLE Dim_Geography (
    geography_key SERIAL PRIMARY KEY,
    state_code VARCHAR(10) NOT NULL UNIQUE,         -- 2-letter postal code or 'XX'
    state_name VARCHAR(100) NOT NULL,
    region VARCHAR(50) NOT NULL,                    -- Northeast, Midwest, South, West, Territory
    country VARCHAR(50) DEFAULT 'United States'
);
CREATE INDEX idx_dim_geo_region ON Dim_Geography(region);

-- 6. Dim_ComplaintType
CREATE TABLE Dim_ComplaintType (
    complaint_type_key SERIAL PRIMARY KEY,
    complaint_type_code VARCHAR(50) NOT NULL UNIQUE,
    complaint_type_desc VARCHAR(150) NOT NULL
);

-- 7. Dim_InvestigationStatus
CREATE TABLE Dim_InvestigationStatus (
    investigation_status_key SERIAL PRIMARY KEY,
    investigation_type_code VARCHAR(50) NOT NULL,
    investigation_type_name VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT uq_dim_inv_status UNIQUE (investigation_type_code, status)
);

-- 8. Dim_CommunicationType
CREATE TABLE Dim_CommunicationType (
    communication_type_key SERIAL PRIMARY KEY,
    source_period VARCHAR(50) NOT NULL,
    document_category VARCHAR(100) NOT NULL,
    description VARCHAR(255) NOT NULL,
    CONSTRAINT uq_dim_comm_type UNIQUE (source_period, document_category)
);

-- ==============================================================================
-- FACT TABLES
-- ==============================================================================

-- 1. Fact_Complaints
CREATE TABLE Fact_Complaints (
    complaint_key BIGSERIAL PRIMARY KEY,
    cmplid VARCHAR(50) NOT NULL,                    -- NHTSA internal complaint row ID
    odino VARCHAR(50) NOT NULL,                     -- NHTSA ODI Reference Number
    date_key INT NOT NULL REFERENCES Dim_Date(date_key),
    incident_date_key INT REFERENCES Dim_Date(date_key),
    vehicle_key INT NOT NULL REFERENCES Dim_Vehicle(vehicle_key),
    manufacturer_key INT NOT NULL REFERENCES Dim_Manufacturer(manufacturer_key),
    component_key INT NOT NULL REFERENCES Dim_Component(component_key),
    geography_key INT NOT NULL REFERENCES Dim_Geography(geography_key),
    crash_flag INT DEFAULT 0,                       -- 1 = Yes, 0 = No
    fire_flag INT DEFAULT 0,                        -- 1 = Yes, 0 = No
    injured_count INT DEFAULT 0,
    death_count INT DEFAULT 0,
    speed_mph INT,
    mileage INT,
    police_reported INT DEFAULT 0,
    medical_attn INT DEFAULT 0,
    towed_flag INT DEFAULT 0,
    complaint_type VARCHAR(50),
    complaint_type_key INT REFERENCES Dim_ComplaintType(complaint_type_key),
    summary_narrative TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_fact_cmpl_date ON Fact_Complaints(date_key);
CREATE INDEX idx_fact_cmpl_vehicle ON Fact_Complaints(vehicle_key);
CREATE INDEX idx_fact_cmpl_mfr ON Fact_Complaints(manufacturer_key);
CREATE INDEX idx_fact_cmpl_component ON Fact_Complaints(component_key);
CREATE INDEX idx_fact_cmpl_geo ON Fact_Complaints(geography_key);
CREATE INDEX idx_fact_cmpl_odino ON Fact_Complaints(odino);
CREATE INDEX idx_fact_cmpl_severity ON Fact_Complaints(crash_flag, fire_flag, injured_count, death_count);

-- 2. Fact_Recalls
CREATE TABLE Fact_Recalls (
    recall_key SERIAL PRIMARY KEY,
    campno VARCHAR(50) NOT NULL,                    -- NHTSA Campaign Number (e.g. 21V123000)
    source_record_id VARCHAR(50),
    recall_date_key INT NOT NULL REFERENCES Dim_Date(date_key),
    notif_date_key INT REFERENCES Dim_Date(date_key),
    vehicle_key INT NOT NULL REFERENCES Dim_Vehicle(vehicle_key),
    manufacturer_key INT NOT NULL REFERENCES Dim_Manufacturer(manufacturer_key),
    component_key INT NOT NULL REFERENCES Dim_Component(component_key),
    potentially_affected INT DEFAULT 0,
    influenced_by VARCHAR(50),                      -- 'MFR', 'ODI', 'OVSC'
    park_outside_flag INT DEFAULT 0,                -- 1 = Yes, 0 = No
    do_not_drive_flag INT DEFAULT 0,                -- 1 = Yes, 0 = No
    defect_description TEXT,
    consequence_summary TEXT,
    corrective_action TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_fact_rcl_campno ON Fact_Recalls(campno);
CREATE INDEX idx_fact_rcl_date ON Fact_Recalls(recall_date_key);
CREATE INDEX idx_fact_rcl_vehicle ON Fact_Recalls(vehicle_key);
CREATE INDEX idx_fact_rcl_mfr ON Fact_Recalls(manufacturer_key);
CREATE INDEX idx_fact_rcl_component ON Fact_Recalls(component_key);
CREATE INDEX idx_fact_rcl_safety_alerts ON Fact_Recalls(park_outside_flag, do_not_drive_flag);

-- 3. Fact_Investigations
CREATE TABLE Fact_Investigations (
    investigation_key SERIAL PRIMARY KEY,
    nvs_id VARCHAR(50) NOT NULL,                    -- Case Number (e.g. PE21001, EA20002)
    campno VARCHAR(50),                             -- Resulting Recall Campaign No (Direct join to Fact_Recalls)
    open_date_key INT NOT NULL REFERENCES Dim_Date(date_key),
    close_date_key INT REFERENCES Dim_Date(date_key),
    vehicle_key INT NOT NULL REFERENCES Dim_Vehicle(vehicle_key),
    manufacturer_key INT NOT NULL REFERENCES Dim_Manufacturer(manufacturer_key),
    component_key INT NOT NULL REFERENCES Dim_Component(component_key),
    investigation_type VARCHAR(50),                 -- PE, EA, RQ, DP
    status VARCHAR(20) DEFAULT 'CLOSED',            -- OPEN, CLOSED
    investigation_status_key INT REFERENCES Dim_InvestigationStatus(investigation_status_key),
    duration_days INT,
    subject TEXT,
    summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_fact_inv_nvs_id ON Fact_Investigations(nvs_id);
CREATE INDEX idx_fact_inv_campno ON Fact_Investigations(campno);
CREATE INDEX idx_fact_inv_vehicle ON Fact_Investigations(vehicle_key);
CREATE INDEX idx_fact_inv_component ON Fact_Investigations(component_key);

-- 4. Fact_Communications (TSBs & Manufacturer Bulletins)
CREATE TABLE Fact_Communications (
    communication_key SERIAL PRIMARY KEY,
    tsb_id VARCHAR(50) NOT NULL,
    vehicle_key INT NOT NULL REFERENCES Dim_Vehicle(vehicle_key),
    manufacturer_key INT NOT NULL REFERENCES Dim_Manufacturer(manufacturer_key),
    communication_type_key INT REFERENCES Dim_CommunicationType(communication_type_key),
    source_period VARCHAR(50),
    summary_text TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_fact_comm_tsb_id ON Fact_Communications(tsb_id);
CREATE INDEX idx_fact_comm_vehicle ON Fact_Communications(vehicle_key);
CREATE INDEX idx_fact_comm_mfr ON Fact_Communications(manufacturer_key);

-- 5. Fact_Recall_Quarterly (Recall Completion Tracking)
CREATE TABLE Fact_Recall_Quarterly (
    quarterly_report_key SERIAL PRIMARY KEY,
    campno VARCHAR(50) NOT NULL,
    quarter_str VARCHAR(20) NOT NULL,               -- e.g. '2023-1'
    units_affected INT DEFAULT 0,
    units_remedied INT DEFAULT 0,
    unreachable_count INT DEFAULT 0,
    completion_rate_pct NUMERIC(5,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_fact_rcl_qtr_campno ON Fact_Recall_Quarterly(campno);

-- ==============================================================================
-- BRIDGE & GOVERNANCE TABLES
-- ==============================================================================

CREATE TABLE Bridge_RecallVehicle (
    bridge_id SERIAL PRIMARY KEY,
    campno VARCHAR(50) NOT NULL,
    vehicle_key INT NOT NULL REFERENCES Dim_Vehicle(vehicle_key),
    manufacturer_key INT NOT NULL REFERENCES Dim_Manufacturer(manufacturer_key),
    component_key INT NOT NULL REFERENCES Dim_Component(component_key)
);
CREATE INDEX idx_bridge_rv_campno ON Bridge_RecallVehicle(campno);
CREATE INDEX idx_bridge_rv_vehicle ON Bridge_RecallVehicle(vehicle_key);

CREATE TABLE Bridge_InvestigationRecall (
    bridge_id SERIAL PRIMARY KEY,
    investigation_key INT NOT NULL REFERENCES Fact_Investigations(investigation_key),
    nvs_id VARCHAR(50) NOT NULL,
    campno VARCHAR(50) NOT NULL
);
CREATE INDEX idx_bridge_ir_campno ON Bridge_InvestigationRecall(campno);
CREATE INDEX idx_bridge_ir_inv ON Bridge_InvestigationRecall(investigation_key);

CREATE TABLE ETL_Execution_Log (
    execution_id SERIAL PRIMARY KEY,
    run_id VARCHAR(50) NOT NULL,
    dataset_name VARCHAR(100) NOT NULL,
    source_filename VARCHAR(255) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    rows_extracted INT DEFAULT 0,
    rows_accepted INT DEFAULT 0,
    rows_rejected INT DEFAULT 0,
    duplicate_rows INT DEFAULT 0,
    rows_loaded INT DEFAULT 0,
    duration_seconds NUMERIC(10,2) DEFAULT 0.0,
    status VARCHAR(30) NOT NULL,
    error_details TEXT
);

CREATE TABLE Source_Registry (
    source_id SERIAL PRIMARY KEY,
    dataset_name VARCHAR(100) NOT NULL UNIQUE,
    original_filename VARCHAR(255) NOT NULL,
    source_url TEXT NOT NULL,
    retrieval_date VARCHAR(50) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    sha256_checksum VARCHAR(64) NOT NULL,
    source_period VARCHAR(50) NOT NULL,
    data_dictionary_ref VARCHAR(255) NOT NULL,
    processing_status VARCHAR(50) NOT NULL
);
