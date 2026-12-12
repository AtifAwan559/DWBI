-- ==============================================================================
-- AUTOMOTIVE SAFETY INTELLIGENCE DATA WAREHOUSE
-- OPTIMIZED ANALYTICAL VIEWS FOR CROSS-SOURCE INTELLIGENCE & BI (AUDITED & REPAIRED)
-- Built using Kimball Drill-Across CTEs to avoid multi-fact fan-out traps
-- ==============================================================================

-- 1. View: Executive Safety Overview by Manufacturer Group (Audited & Deduplicated)
DROP VIEW IF EXISTS vw_executive_safety_kpis;
CREATE VIEW vw_executive_safety_kpis AS
WITH cmpl_agg AS (
    SELECT 
        manufacturer_key, 
        COUNT(*) AS total_complaints, 
        SUM(crash_flag) AS total_crashes, 
        SUM(fire_flag) AS total_fires, 
        SUM(injured_count) AS total_injuries, 
        SUM(death_count) AS total_deaths
    FROM Fact_Complaints 
    GROUP BY manufacturer_key
),
rcl_camp_agg AS (
    -- Deduplicate campaign units per campaign to prevent multi-model duplication
    SELECT 
        manufacturer_key,
        campno,
        MAX(potentially_affected) AS campaign_units
    FROM Fact_Recalls
    GROUP BY manufacturer_key, campno
),
rcl_agg AS (
    SELECT 
        manufacturer_key, 
        COUNT(DISTINCT campno) AS total_recalls, 
        COALESCE(SUM(campaign_units), 0) AS total_recalled_units
    FROM rcl_camp_agg 
    GROUP BY manufacturer_key
),
inv_agg AS (
    SELECT 
        manufacturer_key, 
        COUNT(DISTINCT nvs_id) AS total_investigations
    FROM Fact_Investigations 
    GROUP BY manufacturer_key
),
comm_agg AS (
    SELECT 
        manufacturer_key, 
        COUNT(*) AS total_tsb_communications
    FROM Fact_Communications 
    GROUP BY manufacturer_key
)
SELECT 
    dm.normalized_mfr AS manufacturer_group,
    COALESCE(SUM(c.total_complaints), 0) AS total_complaints,
    SUM(c.total_crashes) AS total_crashes,
    SUM(c.total_fires) AS total_fires,
    SUM(c.total_injuries) AS total_injuries,
    SUM(c.total_deaths) AS total_deaths,
    COALESCE(SUM(r.total_recalls), 0) AS total_recalls,
    COALESCE(SUM(r.total_recalled_units), 0) AS total_recalled_units,
    COALESCE(SUM(i.total_investigations), 0) AS total_investigations,
    COALESCE(SUM(m.total_tsb_communications), 0) AS total_tsb_communications
FROM Dim_Manufacturer dm
LEFT JOIN cmpl_agg c ON dm.manufacturer_key = c.manufacturer_key
LEFT JOIN rcl_agg r ON dm.manufacturer_key = r.manufacturer_key
LEFT JOIN inv_agg i ON dm.manufacturer_key = i.manufacturer_key
LEFT JOIN comm_agg m ON dm.manufacturer_key = m.manufacturer_key
GROUP BY dm.normalized_mfr;

-- 2. View: High Severity Component Failure Ranking
DROP VIEW IF EXISTS vw_component_severity_rankings;
CREATE VIEW vw_component_severity_rankings AS
SELECT 
    dc.system_category,
    dc.severity_tier,
    COUNT(fc.complaint_key) AS complaint_count,
    SUM(fc.crash_flag) AS crash_count,
    SUM(fc.fire_flag) AS fire_count,
    SUM(fc.injured_count) AS injury_count,
    SUM(fc.death_count) AS fatality_count,
    ROUND((SUM(fc.crash_flag)::numeric / NULLIF(COUNT(fc.complaint_key), 0)) * 100, 2) AS crash_rate_pct,
    ROUND((SUM(fc.fire_flag)::numeric / NULLIF(COUNT(fc.complaint_key), 0)) * 100, 2) AS fire_rate_pct,
    COUNT(DISTINCT fc.vehicle_key) AS affected_vehicle_models
FROM Dim_Component dc
JOIN Fact_Complaints fc ON dc.component_key = fc.component_key
GROUP BY dc.system_category, dc.severity_tier;

-- 3. View: Cross-Domain Investigation to Recall Pipeline (Audited: Deduplicated Campaigns)
DROP VIEW IF EXISTS vw_investigation_to_recall_pipeline;
CREATE VIEW vw_investigation_to_recall_pipeline AS
WITH dedup_recalls AS (
    SELECT 
        campno,
        MAX(potentially_affected) AS potentially_affected,
        MAX(park_outside_flag) AS park_outside_flag,
        MAX(do_not_drive_flag) AS do_not_drive_flag
    FROM Fact_Recalls
    GROUP BY campno
)
SELECT 
    fi.nvs_id AS investigation_id,
    fi.investigation_type,
    fi.status AS investigation_status,
    dv.make,
    dv.model,
    dv.model_year,
    dc.system_category,
    dd_open.full_date AS open_date,
    dd_close.full_date AS close_date,
    fi.campno AS resulting_recall_campaign,
    COALESCE(fr.potentially_affected, 0) AS units_recalled,
    COALESCE(fr.park_outside_flag, 0) AS park_outside_flag,
    COALESCE(fr.do_not_drive_flag, 0) AS do_not_drive_flag,
    fi.subject AS investigation_subject
FROM Fact_Investigations fi
JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
JOIN Dim_Component dc ON fi.component_key = dc.component_key
JOIN Dim_Date dd_open ON fi.open_date_key = dd_open.date_key
LEFT JOIN Dim_Date dd_close ON fi.close_date_key = dd_close.date_key
LEFT JOIN dedup_recalls fr ON fi.campno = fr.campno;

-- 4. View: Recurring Vehicle Safety Hotspots
DROP VIEW IF EXISTS vw_recurring_vehicle_defects;
CREATE VIEW vw_recurring_vehicle_defects AS
SELECT 
    dv.make,
    dv.model,
    dv.model_year,
    dc.system_category,
    COUNT(fc.complaint_key) AS total_complaints,
    SUM(fc.crash_flag) AS crashes_reported,
    SUM(fc.fire_flag) AS fires_reported,
    SUM(fc.injured_count) AS injuries_reported,
    COUNT(DISTINCT fc.geography_key) AS geographic_spread_states
FROM Dim_Vehicle dv
JOIN Fact_Complaints fc ON dv.vehicle_key = fc.vehicle_key
JOIN Dim_Component dc ON fc.component_key = dc.component_key
GROUP BY dv.make, dv.model, dv.model_year, dc.system_category;

-- 5. View: Geographic Heatmap of Safety Incidents
DROP VIEW IF EXISTS vw_geographic_safety_summary;
CREATE VIEW vw_geographic_safety_summary AS
SELECT 
    dg.state_code,
    dg.state_name,
    dg.region,
    COUNT(fc.complaint_key) AS total_complaints,
    SUM(fc.crash_flag) AS crash_count,
    SUM(fc.fire_flag) AS fire_count,
    SUM(fc.injured_count) AS injury_count,
    SUM(fc.death_count) AS death_count,
    COUNT(DISTINCT fc.vehicle_key) AS unique_vehicles_reported
FROM Dim_Geography dg
JOIN Fact_Complaints fc ON dg.geography_key = fc.geography_key
GROUP BY dg.state_code, dg.state_name, dg.region;

-- 6. View: Temporal Safety Trends (Yearly / Monthly)
DROP VIEW IF EXISTS vw_temporal_safety_trends;
CREATE VIEW vw_temporal_safety_trends AS
SELECT 
    dd.year,
    dd.quarter_name,
    dd.month_name,
    dd.month_year,
    COUNT(fc.complaint_key) AS complaint_volume,
    SUM(fc.crash_flag) AS crash_volume,
    SUM(fc.fire_flag) AS fire_volume,
    SUM(fc.injured_count) AS injury_volume
FROM Dim_Date dd
JOIN Fact_Complaints fc ON dd.date_key = fc.date_key
WHERE dd.year >= 1995 AND dd.year <= 2026
GROUP BY dd.year, dd.quarter_name, dd.month_name, dd.month_year;

-- 7. View: Investigation Status, Duration & Recall Linkage Summary
DROP VIEW IF EXISTS vw_investigation_analytics;
CREATE VIEW vw_investigation_analytics AS
SELECT
    dis.investigation_type_code,
    dis.investigation_type_name,
    dis.status,
    COUNT(fi.investigation_key) AS investigation_rows,
    COUNT(DISTINCT fi.nvs_id) AS distinct_investigations,
    ROUND(AVG(fi.duration_days)::numeric, 1) AS avg_duration_days,
    SUM(CASE WHEN EXISTS (SELECT 1 FROM Bridge_InvestigationRecall bir WHERE bir.investigation_key = fi.investigation_key) THEN 1 ELSE 0 END) AS matched_to_recall_rows
FROM Fact_Investigations fi
JOIN Dim_InvestigationStatus dis ON fi.investigation_status_key = dis.investigation_status_key
GROUP BY dis.investigation_type_code, dis.investigation_type_name, dis.status;

-- 8. View: Manufacturer Communications Summary by Period & OEM
DROP VIEW IF EXISTS vw_communication_analysis;
CREATE VIEW vw_communication_analysis AS
SELECT
    dct.source_period,
    dct.document_category,
    dm.normalized_mfr AS manufacturer_group,
    COUNT(fc.communication_key) AS communication_count,
    COUNT(DISTINCT fc.tsb_id) AS distinct_tsb_count,
    COUNT(DISTINCT fc.vehicle_key) AS distinct_vehicles_covered
FROM Fact_Communications fc
JOIN Dim_CommunicationType dct ON fc.communication_type_key = dct.communication_type_key
JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
GROUP BY dct.source_period, dct.document_category, dm.normalized_mfr;
