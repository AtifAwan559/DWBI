"""Queries for dashboard metrics that require page-specific time scopes."""

import sqlite3
from typing import List, Optional, Tuple

import pandas as pd


COMPLAINT_DATA_COVERAGE = (2015, 2024)


def complaint_coverage_overlap(
    start_year: int, end_year: int
) -> Optional[Tuple[int, int]]:
    """Return the overlap with documented complaint coverage, if any."""
    coverage_start, coverage_end = COMPLAINT_DATA_COVERAGE
    overlap_start = max(start_year, coverage_start)
    overlap_end = min(end_year, coverage_end)
    if overlap_start > overlap_end:
        return None
    return overlap_start, overlap_end


def _complaint_year_bounds(start_year: int, end_year: int) -> Tuple[int, int]:
    overlap = complaint_coverage_overlap(start_year, end_year)
    if overlap is None:
        coverage_start, coverage_end = COMPLAINT_DATA_COVERAGE
        return coverage_end + 1, coverage_start - 1
    return overlap


def executive_complaint_metrics(
    conn: sqlite3.Connection, start_year: int, end_year: int
) -> pd.DataFrame:
    """Return complaint-record metrics within the selected complaint years."""
    start_year, end_year = _complaint_year_bounds(start_year, end_year)
    query = """
        SELECT
            COUNT(*) AS total_complaints,
            SUM(fc.crash_flag) AS total_crashes,
            COUNT(fc.crash_flag) AS crash_observations,
            SUM(fc.fire_flag) AS total_fires,
            COUNT(fc.fire_flag) AS fire_observations,
            SUM(fc.injured_count) AS total_injuries,
            COUNT(fc.injured_count) AS injury_observations,
            SUM(fc.death_count) AS total_deaths,
            COUNT(fc.death_count) AS death_observations
        FROM Fact_Complaints fc
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        WHERE dd.year BETWEEN ? AND ?
    """
    return pd.read_sql_query(query, conn, params=(start_year, end_year))


def complaint_crash_incidence_percent(metrics: pd.Series) -> Optional[float]:
    """Return complaint-row crash incidence only when its numerator is observed."""
    complaint_rows = int(metrics["total_complaints"])
    crash_observations = int(metrics["crash_observations"])
    crash_total = metrics["total_crashes"]
    if (
        complaint_rows == 0
        or crash_observations == 0
        or pd.isna(crash_total)
    ):
        return None
    return round(float(crash_total) / complaint_rows * 100, 1)


def format_observed_sum(value: Optional[float], observation_count: int) -> str:
    """Format an aggregate without presenting an unobserved sum as zero."""
    if observation_count == 0:
        return "N/A"
    return format_nullable_count(value)


def format_nullable_count(value: Optional[float]) -> str:
    """Format a nullable count without converting missing values to zero."""
    if value is None or pd.isna(value):
        return "N/A"
    return f"{int(value):,}"


def format_binary_observation(value: object) -> str:
    """Format binary source flags without confusing NULL with a negative response."""
    if value is None or pd.isna(value):
        return "Unknown"
    if value == 1:
        return "Yes"
    if value == 0:
        return "No"
    return f"Unexpected ({value})"


def executive_complaint_trend_metrics(
    conn: sqlite3.Connection, start_year: int, end_year: int
) -> pd.DataFrame:
    """Return annual complaint and crash-flag counts within documented coverage."""
    start_year, end_year = _complaint_year_bounds(start_year, end_year)
    query = """
        SELECT dd.year, COUNT(fc.complaint_key) AS complaints,
               SUM(fc.crash_flag) AS crashes
        FROM Fact_Complaints fc
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        WHERE dd.year BETWEEN ? AND ?
        GROUP BY dd.year
        ORDER BY dd.year
    """
    return pd.read_sql_query(query, conn, params=(start_year, end_year))


def executive_manufacturer_metrics(
    conn: sqlite3.Connection, start_year: int, end_year: int
) -> pd.DataFrame:
    """Return complaint and observed crash-flag totals for selected years."""
    start_year, end_year = _complaint_year_bounds(start_year, end_year)
    query = """
        WITH complaint_metrics AS (
            SELECT
                fc.manufacturer_key,
                COUNT(*) AS total_complaints,
                SUM(fc.crash_flag) AS total_crashes,
                COUNT(fc.crash_flag) AS crash_observations
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            WHERE dd.year BETWEEN ? AND ?
            GROUP BY fc.manufacturer_key
        )
        SELECT
            dm.normalized_mfr AS manufacturer_group,
            COALESCE(SUM(c.total_complaints), 0) AS total_complaints,
            SUM(c.total_crashes) AS total_crashes,
            COALESCE(SUM(c.crash_observations), 0) AS crash_observations
        FROM Dim_Manufacturer dm
        LEFT JOIN complaint_metrics c ON dm.manufacturer_key = c.manufacturer_key
        WHERE dm.normalized_mfr NOT IN ('OTHER', 'UNKNOWN MANUFACTURER')
        GROUP BY dm.normalized_mfr
        ORDER BY total_complaints DESC
        LIMIT 10
    """
    return pd.read_sql_query(query, conn, params=(start_year, end_year))


def executive_investigation_metrics(
    conn: sqlite3.Connection, start_year: int, end_year: int
) -> pd.DataFrame:
    """Return distinct NVS IDs and open source rows by investigation open year."""
    query = """
        SELECT
            COUNT(DISTINCT fi.nvs_id) AS total_inv,
            COALESCE(SUM(CASE WHEN fi.status = 'OPEN' THEN 1 ELSE 0 END), 0)
                AS open_inv
        FROM Fact_Investigations fi
        JOIN Dim_Date dd ON fi.open_date_key = dd.date_key
        WHERE dd.year BETWEEN ? AND ?
    """
    return pd.read_sql_query(query, conn, params=(start_year, end_year))


def executive_recall_metrics(
    conn: sqlite3.Connection, start_year: int, end_year: int
) -> pd.DataFrame:
    """Return distinct campaigns and summed per-campaign estimates for the selected years."""
    query = """
        SELECT
            COUNT(campno) AS campaigns,
            COALESCE(SUM(max_aff), 0) AS fleet_units
        FROM (
            SELECT fr.campno, MAX(fr.potentially_affected) AS max_aff
            FROM Fact_Recalls fr
            JOIN Dim_Date dd ON fr.recall_date_key = dd.date_key
            WHERE dd.year BETWEEN ? AND ?
            GROUP BY fr.campno
        ) sub
    """
    return pd.read_sql_query(query, conn, params=(start_year, end_year))


def component_severity_metrics(
    conn: sqlite3.Connection, start_year: int, end_year: int
) -> pd.DataFrame:
    """Return category/severity complaint counts within the selected years."""
    start_year, end_year = _complaint_year_bounds(start_year, end_year)
    query = """
        SELECT
            dc.system_category,
            dc.severity_tier,
            COUNT(fc.complaint_key) AS complaint_count,
            SUM(fc.crash_flag) AS crash_count
        FROM Dim_Component dc
        JOIN Fact_Complaints fc ON dc.component_key = fc.component_key
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        WHERE dd.year BETWEEN ? AND ?
        GROUP BY dc.system_category, dc.severity_tier
        ORDER BY complaint_count DESC
        LIMIT 10
    """
    result = pd.read_sql_query(query, conn, params=(start_year, end_year))
    result["component_label"] = (
        result["system_category"].fillna("Unknown").astype(str)
        + " / "
        + result["severity_tier"].fillna("Unspecified").astype(str)
    )
    return result


def investigation_summary_metrics(conn: sqlite3.Connection) -> pd.DataFrame:
    """Return investigation rows and distinct NVS IDs with their grains explicit."""
    query = """
        SELECT
            investigation_type_code,
            investigation_type_name,
            status,
            investigation_rows AS "Investigation Source Rows",
            distinct_investigations AS "Distinct NVS IDs (within type/status)",
            avg_duration_days,
            matched_to_recall_rows
        FROM vw_investigation_analytics
        ORDER BY investigation_rows DESC
    """
    return pd.read_sql_query(query, conn)


def recall_campaign_summary(
    conn: sqlite3.Connection, search_term: str = ""
) -> pd.DataFrame:
    """Return campaign-level estimates and distinct vehicle configurations."""
    where_clause = ""
    params = ()
    if search_term.strip():
        where_clause = """
            WHERE fr.campno LIKE ?
               OR dv.make LIKE ?
               OR fr.defect_description LIKE ?
        """
        pattern = f"%{search_term.strip().upper()}%"
        params = (pattern, pattern, pattern)

    query = f"""
        SELECT
            fr.campno AS "Campaign No",
            dm.normalized_mfr AS "OEM Group",
            MAX(fr.potentially_affected)
                AS "Potentially Affected Units (Estimate)",
            COUNT(DISTINCT fr.vehicle_key)
                AS "Distinct Make/Model/Model-Year Configurations",
            MAX(fr.do_not_drive_flag) AS "Do Not Drive",
            MAX(fr.park_outside_flag) AS "Park Outside",
            SUBSTR(MAX(fr.defect_description), 1, 140) AS "Recall Description"
        FROM Fact_Recalls fr
        JOIN Dim_Vehicle dv ON fr.vehicle_key = dv.vehicle_key
        JOIN Dim_Manufacturer dm ON fr.manufacturer_key = dm.manufacturer_key
        {where_clause}
        GROUP BY fr.campno, dm.normalized_mfr
        ORDER BY MAX(fr.potentially_affected) DESC
        LIMIT 30
    """
    return pd.read_sql_query(query, conn, params=params)


def complaint_record_explorer(
    conn: sqlite3.Connection,
    make: Optional[str] = None,
    component_system: Optional[str] = None,
    search_term: str = "",
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
) -> pd.DataFrame:
    """Return complaint rows filtered by the selected page-local controls."""
    if (start_year is None) != (end_year is None):
        raise ValueError("Both start_year and end_year must be provided together.")

    filters = []
    params = []
    if make:
        filters.append("dv.make = ?")
        params.append(make)
    if component_system:
        filters.append("dc.system_category = ?")
        params.append(component_system)
    if search_term.strip():
        filters.append("(fc.summary_narrative LIKE ? OR fc.odino LIKE ?)")
        pattern = f"%{search_term.strip()}%"
        params.extend((pattern, pattern))
    if start_year is not None and end_year is not None:
        filters.append("dd.year BETWEEN ? AND ?")
        params.extend((start_year, end_year))

    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
    query = f"""
        SELECT fc.odino AS "ODINO", dd.full_date AS "Date",
               dv.make AS "Make", dv.model AS "Model",
               dv.model_year AS "Year", dc.system_category AS "Component",
               dg.state_code AS "State", fc.crash_flag AS "Crash",
               fc.fire_flag AS "Fire", fc.injured_count AS "Injuries",
               fc.death_count AS "Deaths",
               fc.summary_narrative AS "Narrative"
        FROM Fact_Complaints fc
        JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
        JOIN Dim_Component dc ON fc.component_key = dc.component_key
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        JOIN Dim_Geography dg ON fc.geography_key = dg.geography_key
        {where_clause}
        ORDER BY fc.date_key DESC
        LIMIT 50
    """
    return pd.read_sql_query(query, conn, params=tuple(params))


def closed_investigation_durations(conn: sqlite3.Connection) -> pd.DataFrame:
    """Return durations only for investigations with valid, ordered closure dates."""
    query = """
        SELECT
            dis.investigation_type_name,
            AVG(fi.duration_days) AS avg_duration_days
        FROM Fact_Investigations fi
        JOIN Dim_InvestigationStatus dis
            ON fi.investigation_status_key = dis.investigation_status_key
        JOIN Dim_Date open_date ON fi.open_date_key = open_date.date_key
        JOIN Dim_Date close_date ON fi.close_date_key = close_date.date_key
        WHERE fi.status = 'CLOSED'
          AND dis.status = 'CLOSED'
          AND fi.open_date_key > 0
          AND fi.close_date_key > 0
          AND julianday(open_date.full_date) IS NOT NULL
          AND julianday(close_date.full_date) IS NOT NULL
          AND fi.duration_days IS NOT NULL
          AND fi.duration_days >= 0
          AND fi.duration_days = CAST(
              julianday(close_date.full_date) - julianday(open_date.full_date)
              AS INTEGER
          )
        GROUP BY dis.investigation_type_name
        ORDER BY dis.investigation_type_name
    """
    return pd.read_sql_query(query, conn)


def investigation_record_explorer(
    conn: sqlite3.Connection, linkage_filter: str = "All"
) -> pd.DataFrame:
    """Return investigation explorer rows for the selected recall-linkage scope."""
    linkage_conditions = {
        "All": "",
        "Directly Linked to Fact_Recalls": (
            "WHERE EXISTS (SELECT 1 FROM Bridge_InvestigationRecall bir "
            "WHERE bir.investigation_key = fi.investigation_key)"
        ),
        "Unmatched / No Recall": (
            "WHERE NOT EXISTS (SELECT 1 FROM Bridge_InvestigationRecall bir "
            "WHERE bir.investigation_key = fi.investigation_key)"
        ),
    }
    if linkage_filter not in linkage_conditions:
        raise ValueError(f"Unsupported investigation linkage filter: {linkage_filter}")

    query = f"""
        SELECT fi.nvs_id AS "NVS ID", fi.investigation_type AS "Type",
               fi.status AS "Status", dv.make AS "Make", dv.model AS "Model",
               dv.model_year AS "Year", dc.system_category AS "System",
               fi.duration_days AS "Duration (Days)", fi.campno AS "Campaign Ref",
               SUBSTR(fi.subject, 1, 90) AS "Subject"
        FROM Fact_Investigations fi
        JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
        JOIN Dim_Component dc ON fi.component_key = dc.component_key
        {linkage_conditions[linkage_filter]}
        ORDER BY fi.open_date_key DESC
        LIMIT 50
    """
    return pd.read_sql_query(query, conn)


def communication_source_periods(conn: sqlite3.Connection) -> List[str]:
    """Return the exact stored communication source-period labels."""
    query = """
        SELECT DISTINCT source_period
        FROM Dim_CommunicationType
        WHERE source_period IS NOT NULL
        ORDER BY source_period
    """
    return pd.read_sql_query(query, conn)["source_period"].tolist()


def communication_summary(
    conn: sqlite3.Connection, source_period: Optional[str] = None
) -> pd.DataFrame:
    """Return communication counts, optionally for one exact stored source period."""
    where_clause = "WHERE source_period = ?" if source_period is not None else ""
    params = (source_period,) if source_period is not None else ()
    query = f"""
        SELECT manufacturer_group, SUM(communication_count) AS bulletins, source_period
        FROM vw_communication_analysis
        {where_clause}
        GROUP BY manufacturer_group, source_period
        ORDER BY bulletins DESC
        LIMIT 20
    """
    return pd.read_sql_query(query, conn, params=params)


def communication_record_explorer(
    conn: sqlite3.Connection,
    search_term: str = "brake",
    make: str = "",
    source_period: Optional[str] = None,
) -> pd.DataFrame:
    """Return communication detail rows for the selected table-local filters."""
    filters = ["fc.summary_text LIKE ?"]
    params = [f"%{search_term.strip()}%"]
    if make.strip():
        filters.append("dv.make LIKE ?")
        params.append(f"%{make.strip().upper()}%")
    if source_period is not None:
        filters.append("dct.source_period = ?")
        params.append(source_period)

    query = f"""
        SELECT fc.tsb_id AS "TSB ID", dct.source_period AS "Source Period",
               dv.make AS "Make", dv.model AS "Model",
               dv.model_year AS "Year", fc.summary_text AS "Summary"
        FROM Fact_Communications fc
        JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
        JOIN Dim_CommunicationType dct
            ON fc.communication_type_key = dct.communication_type_key
        WHERE {' AND '.join(filters)}
        ORDER BY fc.communication_key DESC
        LIMIT 50
    """
    return pd.read_sql_query(query, conn, params=tuple(params))


def quarterly_recall_kpis(
    conn: sqlite3.Connection, search_campno: str = "", min_units: int = 0
) -> pd.DataFrame:
    """Return Part 573 quarterly filing metrics at report-row grain."""
    filters = ["units_affected >= ?"]
    params: list = [int(min_units)]
    if search_campno.strip():
        filters.append("campno LIKE ?")
        params.append(f"%{search_campno.strip().upper()}%")
    where_sql = f"WHERE {' AND '.join(filters)}"
    query = f"""
        SELECT
            COUNT(*) AS report_rows,
            COUNT(DISTINCT campno) AS distinct_campaigns,
            ROUND(AVG(completion_rate_pct), 1) AS avg_completion_pct,
            SUM(CASE WHEN units_affected >= 100000 THEN 1 ELSE 0 END) AS high_volume_rows
        FROM Fact_Recall_Quarterly
        {where_sql}
    """
    return pd.read_sql_query(query, conn, params=tuple(params))


def quarterly_recall_summary(
    conn: sqlite3.Connection,
    search_campno: str = "",
    min_units: int = 0,
    limit: int = 100,
) -> pd.DataFrame:
    """Return deterministically ordered Part 573 quarterly recall filings."""
    filters = ["units_affected >= ?"]
    params: list = [int(min_units)]
    if search_campno.strip():
        filters.append("campno LIKE ?")
        params.append(f"%{search_campno.strip().upper()}%")
    params.append(int(limit))
    query = f"""
        SELECT campno AS "Campaign No",
               quarter_str AS "Quarter",
               units_affected AS "Units Affected",
               units_remedied AS "Remedied",
               completion_rate_pct AS "Completion %",
               unreachable_count AS "Unreachable"
        FROM Fact_Recall_Quarterly
        WHERE {' AND '.join(filters)}
        ORDER BY completion_rate_pct ASC, campno ASC, quarter_str ASC
        LIMIT ?
    """
    return pd.read_sql_query(query, conn, params=tuple(params))
