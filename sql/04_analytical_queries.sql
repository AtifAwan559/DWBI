-- ==============================================================================
-- AUTOMOTIVE SAFETY INTELLIGENCE DATA WAREHOUSE
-- ANALYTICAL QUERIES & REAL RESULTS VERIFICATION (P2 DELIVERABLE)
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- QUERY 1: TOP 10 HIGH-HAZARD VEHICLE MODELS BY REPORTED CRASHES & INJURIES
-- ------------------------------------------------------------------------------
SELECT 
    dv.make,
    dv.model,
    dv.model_year,
    COUNT(fc.complaint_key) AS total_complaints,
    SUM(fc.crash_flag) AS reported_crashes,
    SUM(fc.fire_flag) AS reported_fires,
    SUM(fc.injured_count) AS reported_injuries,
    SUM(fc.death_count) AS reported_deaths,
    ROUND(CAST(SUM(fc.crash_flag) AS FLOAT) / COUNT(fc.complaint_key) * 100, 2) AS crash_rate_pct
FROM Fact_Complaints fc
JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
WHERE dv.model_year BETWEEN 1990 AND 2026
GROUP BY dv.make, dv.model, dv.model_year
HAVING COUNT(fc.complaint_key) >= 100
ORDER BY reported_crashes DESC, reported_injuries DESC
LIMIT 10;

-- ------------------------------------------------------------------------------
-- QUERY 2: CRITICAL SAFETY COMPONENT BREAKDOWN & CRASH SEVERITY
-- ------------------------------------------------------------------------------
SELECT 
    dc.system_category,
    dc.severity_tier,
    COUNT(fc.complaint_key) AS complaint_volume,
    SUM(fc.crash_flag) AS total_crashes,
    SUM(fc.fire_flag) AS total_fires,
    SUM(fc.injured_count) AS total_injuries,
    ROUND(CAST(SUM(fc.crash_flag) AS FLOAT) / COUNT(fc.complaint_key) * 100, 2) AS crash_rate_pct
FROM Fact_Complaints fc
JOIN Dim_Component dc ON fc.component_key = dc.component_key
GROUP BY dc.system_category, dc.severity_tier
ORDER BY total_crashes DESC;

-- ------------------------------------------------------------------------------
-- QUERY 3: REGULATORY CONVERSION: INVESTIGATIONS THAT TRIGGERED SAFETY RECALLS (DEDUPLICATED)
-- ------------------------------------------------------------------------------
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
    dv.make,
    dv.model,
    dv.model_year,
    dc.system_category,
    fi.campno AS recall_campaign_number,
    fr.potentially_affected AS units_recalled,
    fr.park_outside_flag,
    fr.do_not_drive_flag,
    SUBSTR(fi.subject, 1, 60) AS inquiry_subject
FROM Fact_Investigations fi
JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
JOIN Dim_Component dc ON fi.component_key = dc.component_key
JOIN dedup_recalls fr ON fi.campno = fr.campno
WHERE fi.campno IS NOT NULL AND fi.campno != ''
ORDER BY fr.potentially_affected DESC
LIMIT 15;

-- ------------------------------------------------------------------------------
-- QUERY 4: MANUFACTURER QUALITY MATRIX: CROSS-DOMAIN SAFETY PERFORMANCE (KIMBALL DRILL-ACROSS)
-- ------------------------------------------------------------------------------
SELECT 
    manufacturer_group,
    total_complaints,
    total_crashes,
    total_injuries,
    total_recalls,
    total_recalled_units,
    total_investigations,
    total_tsb_communications
FROM vw_executive_safety_kpis
WHERE manufacturer_group NOT IN ('OTHER', 'UNKNOWN MANUFACTURER')
  AND (total_complaints > 500 OR total_recalls > 20)
ORDER BY total_complaints DESC
LIMIT 10;

-- ------------------------------------------------------------------------------
-- QUERY 5: GEOGRAPHIC RISK MAP: STATES WITH HIGHEST REPORTED SAFETY INCIDENTS
-- ------------------------------------------------------------------------------
SELECT 
    dg.state_code,
    dg.state_name,
    dg.region,
    COUNT(fc.complaint_key) AS total_complaints,
    SUM(fc.crash_flag) AS crash_count,
    SUM(fc.fire_flag) AS fire_count,
    SUM(fc.injured_count) AS injury_count,
    SUM(fc.death_count) AS fatality_count
FROM Fact_Complaints fc
JOIN Dim_Geography dg ON fc.geography_key = dg.geography_key
WHERE dg.state_code != 'XX'
GROUP BY dg.state_code, dg.state_name, dg.region
ORDER BY total_complaints DESC
LIMIT 10;

-- ------------------------------------------------------------------------------
-- QUERY 6: URGENT SAFETY ADVISORIES: DO-NOT-DRIVE & PARK-OUTSIDE RECALLS
-- ------------------------------------------------------------------------------
SELECT 
    fr.campno,
    dm.normalized_mfr AS manufacturer,
    dv.make,
    dv.model,
    dv.model_year,
    dc.system_category,
    fr.potentially_affected AS units_affected,
    fr.park_outside_flag,
    fr.do_not_drive_flag,
    SUBSTR(fr.defect_description, 1, 80) AS defect_brief
FROM Fact_Recalls fr
JOIN Dim_Vehicle dv ON fr.vehicle_key = dv.vehicle_key
JOIN Dim_Manufacturer dm ON fr.manufacturer_key = dm.manufacturer_key
JOIN Dim_Component dc ON fr.component_key = dc.component_key
WHERE fr.park_outside_flag = 1 OR fr.do_not_drive_flag = 1
ORDER BY fr.potentially_affected DESC
LIMIT 15;

-- ------------------------------------------------------------------------------
-- QUERY 7: RECALL COMPLETION & REMEDY PERFORMANCE FROM QUARTERLY REPORTS
-- ------------------------------------------------------------------------------
SELECT 
    fq.campno,
    fq.quarter_str,
    fq.units_affected,
    fq.units_remedied,
    fq.completion_rate_pct,
    fq.unreachable_count
FROM Fact_Recall_Quarterly fq
WHERE fq.units_affected >= 50000
ORDER BY fq.completion_rate_pct ASC
LIMIT 10;
