"""
Automotive Safety Intelligence Data Warehouse - Interactive BI Dashboard
Built with Streamlit & Plotly | Supports PostgreSQL & SQLite backends
"""

import sys
from pathlib import Path
from typing import List, Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from analytics.ai_service import AIService, AnalysisFilters
from etl.db_connector import get_connection, get_backend_status
from analytics.anomaly_detection import SafetyAnomalyDetector
from dashboard.ui_components import (
    ADMINLTE_PALETTE,
    apply_adminlte_chart_style,
    get_page_breadcrumbs,
    inject_adminlte_css,
    render_card_header,
    render_content_header,
    render_footer,
    render_info_box,
    render_kpi_grid,
    render_sidebar_brand,
    render_sidebar_navigation,
    render_sidebar_snapshot,
    render_small_box,
    render_top_navbar,
)
from analytics.dashboard_queries import (
    closed_investigation_durations,
    communication_record_explorer,
    communication_source_periods,
    communication_summary,
    component_severity_metrics,
    complaint_coverage_overlap,
    complaint_crash_incidence_percent,
    complaint_record_explorer,
    format_binary_observation,
    format_nullable_count,
    format_observed_sum,
    executive_complaint_metrics,
    executive_complaint_trend_metrics,
    executive_investigation_metrics,
    executive_manufacturer_metrics,
    executive_recall_metrics,
    investigation_record_explorer,
    investigation_summary_metrics,
    quarterly_recall_kpis,
    quarterly_recall_summary,
    recall_campaign_summary,
)

st.set_page_config(
    page_title="Automotive Quality Intelligence",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)

CHART_COLORS = ADMINLTE_PALETTE


def render_page_header(title: str, subtitle: str, page_id: str = "") -> None:
    crumbs = get_page_breadcrumbs(page_id or title)
    render_content_header(title, subtitle, crumbs)


def render_chart(fig, height: int = 360, legend_position: str = "top") -> None:
    apply_adminlte_chart_style(fig, height=height, legend_position=legend_position)


def complaint_scope_filter(
    year_range: tuple, make: str, component_system: str
) -> tuple:
    filters = ["dd.year BETWEEN ? AND ?"]
    params = [year_range[0], year_range[1]]
    if make != "ALL MAKES":
        filters.append("dv.make = ?")
        params.append(make)
    if component_system != "ALL SYSTEMS":
        filters.append("dc.system_category = ?")
        params.append(component_system)
    return " AND ".join(filters), tuple(params)


@st.cache_resource
def get_db():
    conn, backend = get_connection(read_only=True)
    return conn, backend


conn, active_backend = get_db()
backend_info = get_backend_status()


@st.cache_data(ttl=300)
def query_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn, params=params if params else None)


@st.cache_resource
def get_ai_service() -> AIService:
    return AIService.open_readonly(config.SQLITE_DB_PATH)


@st.cache_data(ttl=300)
def executive_manufacturer_df(start_year: int, end_year: int) -> pd.DataFrame:
    return executive_manufacturer_metrics(conn, start_year, end_year)


@st.cache_data(ttl=300)
def executive_complaint_df(start_year: int, end_year: int) -> pd.DataFrame:
    return executive_complaint_metrics(conn, start_year, end_year)


@st.cache_data(ttl=300)
def executive_complaint_trend_df(start_year: int, end_year: int) -> pd.DataFrame:
    return executive_complaint_trend_metrics(conn, start_year, end_year)


@st.cache_data(ttl=300)
def executive_investigation_df(start_year: int, end_year: int) -> pd.DataFrame:
    return executive_investigation_metrics(conn, start_year, end_year)


@st.cache_data(ttl=300)
def executive_recall_df(start_year: int, end_year: int) -> pd.DataFrame:
    return executive_recall_metrics(conn, start_year, end_year)


@st.cache_data(ttl=300)
def component_severity_df(start_year: int, end_year: int) -> pd.DataFrame:
    return component_severity_metrics(conn, start_year, end_year)


@st.cache_data(ttl=300)
def investigation_summary_df() -> pd.DataFrame:
    return investigation_summary_metrics(conn)


@st.cache_data(ttl=300)
def recall_campaign_summary_df(search_term: str) -> pd.DataFrame:
    return recall_campaign_summary(conn, search_term)


@st.cache_data(ttl=300)
def complaint_record_explorer_df(
    make: Optional[str],
    component_system: Optional[str],
    search_term: str,
    start_year: int,
    end_year: int,
) -> pd.DataFrame:
    return complaint_record_explorer(
        conn, make, component_system, search_term, start_year, end_year
    )


@st.cache_data(ttl=300)
def investigation_record_explorer_df(linkage_filter: str) -> pd.DataFrame:
    return investigation_record_explorer(conn, linkage_filter)


@st.cache_data(ttl=300)
def communication_source_periods_df() -> List[str]:
    return communication_source_periods(conn)


@st.cache_data(ttl=300)
def communication_summary_df(source_period: Optional[str]) -> pd.DataFrame:
    return communication_summary(conn, source_period)


@st.cache_data(ttl=300)
def communication_record_explorer_df(
    search_term: str, make: str, source_period: Optional[str]
) -> pd.DataFrame:
    return communication_record_explorer(conn, search_term, make, source_period)


@st.cache_data(ttl=300)
def closed_investigation_duration_df() -> pd.DataFrame:
    return closed_investigation_durations(conn)


@st.cache_data(ttl=300)
def quarterly_recall_kpis_df(search_campno: str, min_units: int) -> pd.DataFrame:
    return quarterly_recall_kpis(conn, search_campno, min_units)


@st.cache_data(ttl=300)
def quarterly_recall_summary_df(search_campno: str, min_units: int, limit: int = 100) -> pd.DataFrame:
    return quarterly_recall_summary(conn, search_campno, min_units, limit)


@st.cache_data(ttl=300)
def detect_anomalies_cached(
    min_complaints: int = 15,
    make: Optional[str] = None,
    system_category: Optional[str] = None,
) -> pd.DataFrame:
    return SafetyAnomalyDetector(conn).detect_safety_signals(
        min_complaints=min_complaints,
        make=make,
        system_category=system_category,
    )


@st.cache_data(ttl=300)
def ai_insights_cached(
    start_year: int,
    end_year: int,
    manufacturer: Optional[str],
    make: Optional[str],
    model: Optional[str],
    component: Optional[str],
):
    f = AnalysisFilters(start_year, end_year, manufacturer, make, model, component)
    return get_ai_service().evidence_based_insights(f)


@st.cache_data(ttl=300)
def ai_taxonomy_groups_cached(
    start_year: int,
    end_year: int,
    manufacturer: Optional[str],
    make: Optional[str],
    model: Optional[str],
    component: Optional[str],
) -> pd.DataFrame:
    f = AnalysisFilters(start_year, end_year, manufacturer, make, model, component)
    return get_ai_service().complaint_taxonomy_groups(f)


@st.cache_data(ttl=300)
def ai_anomalies_cached(
    start_year: int,
    end_year: int,
    manufacturer: Optional[str],
    make: Optional[str],
    model: Optional[str],
    component: Optional[str],
    min_complaints: int = 15,
) -> pd.DataFrame:
    f = AnalysisFilters(start_year, end_year, manufacturer, make, model, component)
    return get_ai_service().detect_anomalies(f, min_complaints=min_complaints)


@st.cache_data(ttl=300)
def ai_forecast_cached(
    start_year: int,
    end_year: int,
    manufacturer: Optional[str],
    make: Optional[str],
    model: Optional[str],
    component: Optional[str],
    horizon: int = 2,
):
    f = AnalysisFilters(start_year, end_year, manufacturer, make, model, component)
    return get_ai_service().forecast_complaints(f, horizon=horizon)


inject_adminlte_css()

# AdminLTE Sidebar Brand, Expandable Navigation & Warehouse Snapshot
render_sidebar_brand()
page = render_sidebar_navigation("Executive Overview")

scope_label = "Core 2015–2024" if config.ETL_MODE == "CORE_2015_2024" else config.ETL_MODE

st.sidebar.markdown("---")
st.sidebar.markdown("### Warehouse Snapshot (5m Cache)")
try:
    live_counts = query_df("""
        SELECT
            (SELECT COUNT(*) FROM Fact_Complaints) AS cmpl,
            (SELECT COUNT(DISTINCT campno) FROM Fact_Recalls) AS rcl_camp,
            (SELECT COUNT(*) FROM Fact_Investigations) AS inv,
            (SELECT COUNT(*) FROM Fact_Communications) AS comm
    """).iloc[0]
    render_sidebar_snapshot(
        backend_name=active_backend,
        scope_label=scope_label,
        complaints=int(live_counts["cmpl"]),
        recall_campaigns=int(live_counts["rcl_camp"]),
        investigations=int(live_counts["inv"]),
        communications=int(live_counts["comm"]),
    )
    st.sidebar.caption(
        "Fact-table counts include all loaded periods and do not follow the Executive year range."
    )
except Exception as exc:
    st.sidebar.error(f"DB Status Error: {exc}")

st.sidebar.caption(
    "Academic Note: Consumer complaints are field allegations, not confirmed defects. "
    "Complaint counts are not vehicle failure rates."
)

# AdminLTE Top Navbar across all pages
render_top_navbar(page, active_backend, scope_label)

# ==============================================================================
# PAGE 1: EXECUTIVE OVERVIEW
# ==============================================================================
if page == "Executive Overview":
    render_page_header(
        "Executive Overview",
        "Documented complaint coverage: 2015–2024 | NHTSA complaints, recalls, "
        "investigations and manufacturer communications",
        page,
    )

    yr_col1, yr_col2 = st.columns([2, 3])
    with yr_col1:
        if st.button("Reset year range", key="reset_executive_year_range"):
            st.session_state["executive_year_range"] = (2015, 2024)
        year_range = st.slider(
            "Filter Calendar Year Range:",
            1995,
            2026,
            (2015, 2024),
            key="executive_year_range",
        )
    y_start, y_end = year_range
    complaint_overlap = complaint_coverage_overlap(y_start, y_end)
    st.caption(
        "Selected years filter complaint metrics and charts by complaint date, recall "
        "metrics and charts by recall date, and distinct NVS investigation/open-row "
        "metrics by investigation open date. The communications KPI covers all loaded "
        "source periods, not selected calendar years. Recall affected-unit figures are "
        "selected-year campaign-level estimates, not counts of unique vehicles."
    )

    if complaint_overlap is None:
        cmpl_stats = None
        st.info(
            f"Complaint coverage is documented for 2015–2024. The selected period "
            f"{y_start}–{y_end} does not overlap that coverage; complaint KPIs and "
            "charts are unavailable, not zero."
        )
    else:
        cmpl_stats = executive_complaint_df(y_start, y_end).iloc[0]
        if complaint_overlap != year_range:
            st.info(
                f"The selected period is {y_start}–{y_end}; complaint coverage is "
                f"documented for 2015–2024. Complaint results include selected years "
                f"within that coverage ({complaint_overlap[0]}–{complaint_overlap[1]}). "
                "The documentation does not establish that each year is complete."
            )
        else:
            st.caption(
                "Complaint coverage is documented for 2015–2024; this does not establish "
                "that every year is complete."
            )
        if int(cmpl_stats["total_complaints"]) == 0:
            st.info(
                "No complaint records were returned for the selected years; complaint "
                "counts and incidence are unavailable rather than zero."
            )

    rcl_stats = executive_recall_df(y_start, y_end).iloc[0]
    inv_stats = executive_investigation_df(y_start, y_end).iloc[0]

    comm_stats = query_df("SELECT COUNT(*) AS total_comm FROM Fact_Communications").iloc[0]

    complaint_data_available = (
        cmpl_stats is not None and int(cmpl_stats["total_complaints"]) > 0
    )
    if cmpl_stats is not None and complaint_data_available:
        complaint_rows = int(cmpl_stats["total_complaints"])
        if any(
            int(cmpl_stats[column]) < complaint_rows
            for column in (
                "crash_observations",
                "injury_observations",
                "death_observations",
            )
        ):
            st.caption(
                "Some complaint metric values are NULL. Sums include recorded "
                "non-NULL observations only; missing values remain unknown. Crash "
                "incidence keeps all complaint rows in its denominator."
            )

    if cmpl_stats is not None and complaint_data_available:
        crash_pct = complaint_crash_incidence_percent(cmpl_stats)
        crash_card = (
            {
                "title": "Crash-Flagged Reports",
                "value": "N/A",
                "subtitle": "No recorded crash-flag observations",
                "variant": "danger",
                "icon": "💥",
            }
            if crash_pct is None
            else {
                "title": "Crash-Flagged Reports",
                "value": f"{int(cmpl_stats['total_crashes']):,}",
                "subtitle": f"{crash_pct}% Complaint Crash Incidence",
                "variant": "danger",
                "icon": "💥",
            }
        )
        injury_total = format_observed_sum(
            cmpl_stats["total_injuries"], int(cmpl_stats["injury_observations"])
        )
        death_total = format_observed_sum(
            cmpl_stats["total_deaths"], int(cmpl_stats["death_observations"])
        )
        cmpl_cards = [
            {
                "title": "Complaint Records",
                "value": f"{int(cmpl_stats['total_complaints']):,}",
                "subtitle": f"Documented coverage ({y_start}–{y_end})",
                "variant": "primary",
                "icon": "📝",
            },
            crash_card,
            {
                "title": "Reported Injuries",
                "value": injury_total,
                "subtitle": f"{death_total} Reported Deaths (non-NULL sums)",
                "variant": "warning",
                "icon": "🏥",
            },
        ]
    else:
        cmpl_cards = [
            {"title": "Complaint Records", "value": "N/A", "subtitle": "Outside 2015–2024 coverage", "variant": "secondary", "icon": "📝"},
            {"title": "Crash-Flagged Reports", "value": "N/A", "subtitle": "No qualifying complaint records", "variant": "secondary", "icon": "💥"},
            {"title": "Reported Injuries", "value": "N/A", "subtitle": "No qualifying complaint records", "variant": "secondary", "icon": "🏥"},
        ]

    render_kpi_grid(cmpl_cards, style="small_box")
    render_kpi_grid(
        [
            {
                "title": "Distinct Recall Campaigns",
                "value": f"{int(rcl_stats['campaigns']):,}",
                "subtitle": f"{rcl_stats['fleet_units'] / 1e6:.1f}M Campaign-Max Est. Units",
                "variant": "success",
                "icon": "📋",
            },
            {
                "title": "Distinct Investigation Cases",
                "value": f"{int(inv_stats['total_inv']):,}",
                "subtitle": f"{int(inv_stats['open_inv']):,} Open Source Rows (NVS IDs)",
                "variant": "info",
                "icon": "🔍",
            },
            {
                "title": "Manufacturer Communications",
                "value": f"{int(comm_stats['total_comm']):,}",
                "subtitle": "All loaded source periods (2015–2024)",
                "variant": "secondary",
                "icon": "📡",
            },
        ],
        style="small_box",
    )

    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        render_card_header(
            f"Top 10 OEM Groups: Complaints vs Crash-Flagged Reports ({y_start}–{y_end})",
            tag="Dim_Manufacturer",
            variant="primary",
        )
        if complaint_data_available:
            mfr_df = executive_manufacturer_df(y_start, y_end)
            fig_mfr = px.bar(
                mfr_df, x="manufacturer_group", y=["total_complaints", "total_crashes"],
                barmode="group",
                color_discrete_sequence=CHART_COLORS[:2],
            )
            fig_mfr.update_layout(xaxis_tickangle=-30)
            render_chart(fig_mfr)
            mfr_display = mfr_df[
                [
                    "manufacturer_group",
                    "total_complaints",
                    "total_crashes",
                    "crash_observations",
                ]
            ].copy()
            mfr_display["total_crashes"] = [
                format_observed_sum(total, int(observations))
                for total, observations in zip(
                    mfr_display["total_crashes"],
                    mfr_display["crash_observations"],
                )
            ]
            st.caption(
                "The chart shows observed crash-flag sums; N/A in this table means "
                "no crash-flag observations were recorded."
            )
            st.dataframe(
                mfr_display.drop(columns=["crash_observations"]).rename(
                    columns={
                        "manufacturer_group": "Manufacturer Group",
                        "total_complaints": "Complaint Records",
                        "total_crashes": "Crash-Flagged Reports",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No qualifying complaint records; the OEM complaint chart is unavailable.")

    with col2:
        render_card_header(
            f"Top 10 Component-System / Severity Groups ({y_start}–{y_end})",
            tag="Dim_Component",
            variant="danger",
        )
        if complaint_data_available:
            comp_df = component_severity_df(y_start, y_end)
            if comp_df.empty:
                st.info(
                    "No component/severity complaint data is available for the selected "
                    "period; the component chart is unavailable."
                )
            else:
                fig_comp = px.pie(
                    comp_df,
                    values="complaint_count",
                    names="component_label",
                    hover_data=["system_category", "severity_tier", "crash_count"],
                    labels={
                        "component_label": "Component System / Severity",
                        "complaint_count": "Complaint Records",
                        "crash_count": "Crash-Flagged Reports",
                    },
                    hole=0.48,
                )
                fig_comp.update_traces(
                    domain={"x": [0.05, 0.95], "y": [0.08, 0.96]},
                    textposition="inside",
                    texttemplate="%{percent:.1%}",
                    hovertemplate=(
                        "%{label}<br>Complaint records: %{value:,}"
                        "<br>Share: %{percent:.1%}<extra></extra>"
                    ),
                )
                render_chart(fig_comp, height=480, legend_position="bottom")
        else:
            st.info("No qualifying complaint records; the component chart is unavailable.")

    col3, col4 = st.columns(2)
    with col3:
        render_card_header(
            f"Annual Complaint & Crash-Flagged Report Trend ({y_start}–{y_end})",
            tag="Fact_Complaints",
            variant="info",
        )
        if complaint_data_available:
            trend_df = executive_complaint_trend_df(y_start, y_end)
            fig_trend = px.line(
                trend_df, x="year", y=["complaints", "crashes"],
                markers=True,
                color_discrete_sequence=CHART_COLORS[:2],
            )
            render_chart(fig_trend)
        else:
            st.info("No qualifying complaint records; the complaint trend is unavailable.")

    with col4:
        render_card_header(
            f"Annual Recall Campaigns ({y_start}–{y_end})",
            tag="Fact_Recalls",
            variant="success",
        )
        rcl_trend = query_df("""
            SELECT dd.year, COUNT(DISTINCT fr.campno) AS recall_campaigns
            FROM Fact_Recalls fr
            JOIN Dim_Date dd ON fr.recall_date_key = dd.date_key
            WHERE dd.year BETWEEN ? AND ?
            GROUP BY dd.year
            ORDER BY dd.year
        """, (y_start, y_end))
        fig_rcl = px.bar(
            rcl_trend, x="year", y="recall_campaigns",
            color_discrete_sequence=CHART_COLORS[:1],
        )
        if rcl_trend.empty:
            st.info("No recall campaigns are available for the selected years.")
        else:
            render_chart(fig_rcl)

# ==============================================================================
# PAGE 2: VEHICLE COMPLAINTS
# ==============================================================================
elif page == "Vehicle Complaints":
    render_page_header(
        "Vehicle Complaints",
        "Complaint trends, reported severity, geography and searchable source records",
        page,
    )
    st.caption(
        "Complaint records are consumer allegations; they do not independently "
        "confirm manufacturing defects."
    )

    c1, c2, c3, c4 = st.columns([1.2, 1, 1, 1.4])
    if c1.button("Reset complaint filters", key="reset_complaint_filters"):
        st.session_state["complaint_year_range"] = (2015, 2024)
        st.session_state["complaint_make"] = "ALL MAKES"
        st.session_state["complaint_component"] = "ALL SYSTEMS"
        st.session_state["complaint_search"] = ""
    year_range = c1.slider(
        "Complaint year range",
        min_value=2015,
        max_value=2024,
        value=(2015, 2024),
        key="complaint_year_range",
    )
    makes = query_df("SELECT DISTINCT make FROM Dim_Vehicle ORDER BY make")["make"].tolist()
    selected_make = c2.selectbox(
        "Filter by Make:",
        ["ALL MAKES"] + [m for m in makes if m and m != "UNKNOWN"],
        key="complaint_make",
    )
    systems = query_df("SELECT DISTINCT system_category FROM Dim_Component ORDER BY system_category")["system_category"].tolist()
    selected_comp = c3.selectbox(
        "Filter by Component System:",
        ["ALL SYSTEMS"] + systems,
        key="complaint_component",
    )
    search_kw = c4.text_input(
        "Search Narrative / ODINO:", "", key="complaint_search"
    )
    c1.caption(
        f"Selected scope: {year_range[0]}–{year_range[1]} | "
        f"{selected_make} | {selected_comp}"
    )
    complaint_where, complaint_params = complaint_scope_filter(
        year_range, selected_make, selected_comp
    )
    st.caption(
        "Year, make, and component filters apply to the complaint charts and record "
        "explorer. Search applies only to the explorer. These records are allegations, "
        "not confirmed defects; NULL hazard flags remain unknown."
    )

    monthly_df = query_df(f"""
        SELECT dd.month_year, COUNT(fc.complaint_key) AS complaints,
               SUM(fc.crash_flag) AS crash_flags,
               COUNT(*) AS complaint_rows,
               SUM(CASE WHEN fc.crash_flag = 1 THEN 1 ELSE 0 END) AS crash_yes,
               SUM(CASE WHEN fc.crash_flag = 0 THEN 1 ELSE 0 END) AS crash_no,
               SUM(CASE WHEN fc.crash_flag IS NULL THEN 1 ELSE 0 END) AS crash_unknown,
               SUM(CASE WHEN fc.crash_flag IS NOT NULL AND fc.crash_flag NOT IN (0, 1)
                        THEN 1 ELSE 0 END) AS crash_unexpected,
               SUM(CASE WHEN fc.fire_flag = 1 THEN 1 ELSE 0 END) AS fire_yes,
               SUM(CASE WHEN fc.fire_flag = 0 THEN 1 ELSE 0 END) AS fire_no,
               SUM(CASE WHEN fc.fire_flag IS NULL THEN 1 ELSE 0 END) AS fire_unknown,
               SUM(CASE WHEN fc.fire_flag IS NOT NULL AND fc.fire_flag NOT IN (0, 1)
                        THEN 1 ELSE 0 END) AS fire_unexpected
        FROM Fact_Complaints fc
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
        JOIN Dim_Component dc ON fc.component_key = dc.component_key
        WHERE {complaint_where}
        GROUP BY dd.month_year
        ORDER BY dd.month_year
    """, complaint_params)
    component_df = query_df(f"""
        SELECT dc.system_category AS "System Category",
               dc.severity_tier AS "Severity",
               COUNT(fc.complaint_key) AS "Complaints",
               SUM(fc.crash_flag) AS "Crash Reports",
               SUM(fc.fire_flag) AS "Fire Reports",
               SUM(fc.injured_count) AS "Injuries",
               SUM(fc.death_count) AS "Deaths"
        FROM Fact_Complaints fc
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
        JOIN Dim_Component dc ON fc.component_key = dc.component_key
        WHERE {complaint_where}
        GROUP BY dc.system_category, dc.severity_tier
        ORDER BY "Complaints" DESC
    """, complaint_params)
    manufacturer_df = query_df(f"""
        SELECT dm.normalized_mfr AS manufacturer_group,
               COUNT(fc.complaint_key) AS complaints
        FROM Fact_Complaints fc
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
        JOIN Dim_Component dc ON fc.component_key = dc.component_key
        JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
        WHERE {complaint_where}
        GROUP BY dm.normalized_mfr
        ORDER BY complaints DESC
        LIMIT 12
    """, complaint_params)
    model_df = query_df(f"""
        SELECT dv.make, dv.model, dv.model_year,
               COUNT(fc.complaint_key) AS complaints
        FROM Fact_Complaints fc
        JOIN Dim_Date dd ON fc.date_key = dd.date_key
        JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
        JOIN Dim_Component dc ON fc.component_key = dc.component_key
        WHERE {complaint_where}
        GROUP BY dv.make, dv.model, dv.model_year
        ORDER BY complaints DESC
        LIMIT 12
    """, complaint_params)
    hazard_columns = [
        "complaint_rows",
        "crash_yes",
        "crash_no",
        "crash_unknown",
        "crash_unexpected",
        "fire_yes",
        "fire_no",
        "fire_unknown",
        "fire_unexpected",
    ]
    if monthly_df.empty:
        hazard_df = pd.Series({column: 0 for column in hazard_columns})
    else:
        hazard_df = monthly_df[hazard_columns].sum()

    chart_row_1 = st.columns(2)
    with chart_row_1[0]:
        if monthly_df.empty:
            st.info("No monthly complaint records match this filter scope.")
        else:
            render_chart(
                px.line(
                    monthly_df,
                    x="month_year",
                    y=["complaints", "crash_flags"],
                    markers=True,
                    title="Monthly Complaint Records and Observed Crash-Flag Sum",
                    labels={
                        "month_year": "Month",
                        "value": "Records / Flag Sum",
                        "variable": "Measure",
                    },
                )
            )
    with chart_row_1[1]:
        if manufacturer_df.empty:
            st.info("No manufacturer complaint results match this filter scope.")
        else:
            render_chart(
                px.bar(
                    manufacturer_df.sort_values("complaints"),
                    x="complaints",
                    y="manufacturer_group",
                    orientation="h",
                    title="Top Manufacturer Groups by Complaint Records",
                    labels={
                        "complaints": "Complaint Records",
                        "manufacturer_group": "Manufacturer Group",
                    },
                )
            )

    chart_row_2 = st.columns(2)
    with chart_row_2[0]:
        if model_df.empty:
            st.info("No make/model complaint results match this filter scope.")
        else:
            model_df["vehicle_label"] = (
                model_df["make"]
                + " "
                + model_df["model"]
                + " ("
                + model_df["model_year"].astype(str)
                + ")"
            )
            render_chart(
                px.bar(
                    model_df.sort_values("complaints"),
                    x="complaints",
                    y="vehicle_label",
                    orientation="h",
                    title="Top Make / Model / Model-Year Complaint Records",
                    labels={
                        "complaints": "Complaint Records",
                        "vehicle_label": "Vehicle Configuration",
                    },
                )
            )
    with chart_row_2[1]:
        if component_df.empty:
            st.info("No component/severity complaint data matches this filter scope.")
        else:
            render_chart(
                px.bar(
                    component_df.sort_values("Complaints"),
                    x="Complaints",
                    y="System Category",
                    color="Severity",
                    orientation="h",
                    barmode="group",
                    title="Complaint Records by Component System and Severity Tier",
                    hover_data=["Crash Reports", "Fire Reports", "Injuries", "Deaths"],
                )
            )
            with st.expander("Component metric detail"):
                st.dataframe(component_df, use_container_width=True, hide_index=True)

    if int(hazard_df["complaint_rows"]) == 0:
        st.info("Hazard-flag distributions are unavailable for an empty complaint result.")
    else:
        crash_chart, fire_chart = st.columns(2)
        crash_parts = pd.DataFrame(
            {
                "Observation": [
                    "Yes", "No", "Unknown", "Unexpected"
                ],
                "Complaint records": [
                    int(hazard_df["crash_yes"]),
                    int(hazard_df["crash_no"]),
                    int(hazard_df["crash_unknown"]),
                    int(hazard_df["crash_unexpected"]),
                ],
            }
        )
        fire_parts = pd.DataFrame(
            {
                "Observation": [
                    "Yes", "No", "Unknown", "Unexpected"
                ],
                "Complaint records": [
                    int(hazard_df["fire_yes"]),
                    int(hazard_df["fire_no"]),
                    int(hazard_df["fire_unknown"]),
                    int(hazard_df["fire_unexpected"]),
                ],
            }
        )
        flag_detail_rows = []
        complaint_rows = int(hazard_df["complaint_rows"])
        for flag_name, parts in (("Crash", crash_parts), ("Fire", fire_parts)):
            for _, row in parts.iterrows():
                count = int(row["Complaint records"])
                flag_detail_rows.append(
                    {
                        "Flag": flag_name,
                        "Response": row["Observation"],
                        "Complaint Records": count,
                        "Share of Complaint Records": (
                            f"{count / complaint_rows * 100:.1f}%"
                        ),
                    }
                )
        with crash_chart:
            crash_figure = px.pie(
                crash_parts.loc[crash_parts["Complaint records"] > 0],
                names="Observation",
                values="Complaint records",
                hole=0.55,
                title="Crash flag status",
            )
            crash_figure.update_traces(
                domain={"x": [0.05, 0.95], "y": [0.22, 0.92]},
                textposition="inside",
                texttemplate="%{percent:.1%}",
                hovertemplate=(
                    "%{label}<br>Complaint records: %{value:,}"
                    "<br>Share: %{percent:.1%}<extra></extra>"
                ),
            )
            crash_figure.update_layout(
                legend={
                    "orientation": "h",
                    "x": 0.5,
                    "xanchor": "center",
                    "y": 0.02,
                    "yanchor": "bottom",
                    "font": {"size": 10},
                },
                height=280,
            )
            render_chart(crash_figure, height=280)
        with fire_chart:
            fire_figure = px.pie(
                fire_parts.loc[fire_parts["Complaint records"] > 0],
                names="Observation",
                values="Complaint records",
                hole=0.55,
                title="Fire flag status",
            )
            fire_figure.update_traces(
                domain={"x": [0.05, 0.95], "y": [0.22, 0.92]},
                textposition="inside",
                texttemplate="%{percent:.1%}",
                hovertemplate=(
                    "%{label}<br>Complaint records: %{value:,}"
                    "<br>Share: %{percent:.1%}<extra></extra>"
                ),
            )
            fire_figure.update_layout(
                legend={
                    "orientation": "h",
                    "x": 0.5,
                    "xanchor": "center",
                    "y": 0.02,
                    "yanchor": "bottom",
                    "font": {"size": 10},
                },
                height=280,
            )
            render_chart(fire_figure, height=280)
        st.caption(
            "Zero-count responses are omitted from the rings; expand the exact-count "
            "table to see every response category."
        )
        with st.expander("Exact flag counts, including zero-count responses"):
            st.dataframe(
                pd.DataFrame(flag_detail_rows),
                use_container_width=True,
                hide_index=True,
            )

    if st.checkbox(
        "Show geography and intake-channel charts",
        value=True,
        key="complaint_secondary_charts_presentation",
    ):
        st.caption(
            "These charts are enabled by default for presentations; turn them off "
            "if you need a faster, lighter complaint view."
        )
        geo_df = query_df(f"""
            SELECT dg.state_code, dg.state_name,
                   COUNT(fc.complaint_key) AS total_complaints,
                   SUM(fc.crash_flag) AS crash_count
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            JOIN Dim_Geography dg ON fc.geography_key = dg.geography_key
            WHERE {complaint_where} AND dg.state_code != 'XX'
            GROUP BY dg.state_code, dg.state_name
            ORDER BY total_complaints DESC
            LIMIT 15
        """, complaint_params)
        channel_df = query_df(f"""
            SELECT dct.complaint_type_code AS channel,
                   COUNT(fc.complaint_key) AS complaints
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            JOIN Dim_ComplaintType dct
                ON fc.complaint_type_key = dct.complaint_type_key
            WHERE {complaint_where}
            GROUP BY dct.complaint_type_code
            ORDER BY complaints DESC
        """, complaint_params)
        geo_chart, channel_chart = st.columns(2)
        with geo_chart:
            if geo_df.empty:
                st.info("No complaint geography is available for this filter scope.")
            else:
                render_chart(
                    px.bar(
                        geo_df.sort_values("total_complaints"),
                        x="total_complaints",
                        y="state_code",
                        orientation="h",
                        color="crash_count",
                        title="Top States by Complaint Records",
                        labels={
                            "total_complaints": "Complaint Records",
                            "state_code": "State",
                            "crash_count": "Observed Crash-Flag Sum",
                        },
                    )
                )
        with channel_chart:
            if channel_df.empty:
                st.info("No intake-channel data is available for this filter scope.")
            else:
                render_chart(
                    px.bar(
                        channel_df.sort_values("complaints"),
                        x="complaints",
                        y="channel",
                        orientation="h",
                        title="Complaint Records by Intake Channel",
                        labels={"complaints": "Complaint Records", "channel": "Source"},
                    )
                )

    st.subheader("Searchable Complaint Records (Paginated Top 50)")
    records_df = complaint_record_explorer_df(
        None if selected_make == "ALL MAKES" else selected_make,
        None if selected_comp == "ALL SYSTEMS" else selected_comp,
        search_kw,
        year_range[0],
        year_range[1],
    )
    if records_df.empty:
        st.info("No complaint records match the selected record-explorer filters.")
    else:
        display_records = records_df.copy()
        display_records["Crash"] = display_records["Crash"].map(
            format_binary_observation
        )
        display_records["Fire"] = display_records["Fire"].map(
            format_binary_observation
        )
        display_records["Injuries"] = display_records["Injuries"].map(
            format_nullable_count
        )
        display_records["Deaths"] = display_records["Deaths"].map(
            format_nullable_count
        )
        display_records["Vehicle"] = display_records.apply(
            lambda row: (
                f"{row['Make']} {row['Model']} "
                f"({int(row['Year']) if pd.notna(row['Year']) else 'Year unknown'})"
            ),
            axis=1,
        )
        st.caption(
            "No means the flag was recorded as 0; Yes means it was recorded as 1; "
            "Unknown means the source flag was NULL. N/A means a count was not recorded."
        )
        st.dataframe(
            display_records[
                ["Date", "Vehicle", "Component", "Crash", "Fire", "Injuries", "Deaths"]
            ],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Date": st.column_config.TextColumn("Report date", width="small"),
                "Vehicle": st.column_config.TextColumn("Vehicle", width="medium"),
                "Component": st.column_config.TextColumn(
                    "Component system", width="medium"
                ),
                "Crash": st.column_config.TextColumn("Crash flag", width="small"),
                "Fire": st.column_config.TextColumn("Fire flag", width="small"),
                "Injuries": st.column_config.TextColumn("Injuries", width="small"),
                "Deaths": st.column_config.TextColumn("Deaths", width="small"),
            },
        )
        record_options = list(range(len(display_records)))
        if (
            st.session_state.get("complaint_detail_record_index", 0)
            not in record_options
        ):
            st.session_state["complaint_detail_record_index"] = 0
        selected_record_index = st.selectbox(
            "Select a complaint to view its full source details",
            record_options,
            format_func=lambda index: (
                f"{index + 1:02d} | {display_records.iloc[index]['ODINO']} | "
                f"{display_records.iloc[index]['Date']} | "
                f"{display_records.iloc[index]['Vehicle']}"
            ),
            key="complaint_detail_record_index",
        )
        selected_record = display_records.iloc[selected_record_index]
        detail_columns = st.columns(4)
        for column, label, value in zip(
            detail_columns,
            ("ODINO", "State", "Crash flag", "Fire flag"),
            (
                selected_record["ODINO"],
                selected_record["State"],
                selected_record["Crash"],
                selected_record["Fire"],
            ),
        ):
            column.metric(label, str(value) if pd.notna(value) else "N/A")
        st.markdown("**Complaint narrative**")
        narrative = selected_record["Narrative"]
        if pd.isna(narrative) or not str(narrative).strip():
            st.info("No narrative text was recorded for this complaint.")
        else:
            st.write(str(narrative))

# ==============================================================================
# PAGE 3: VEHICLE RECALLS
# ==============================================================================
elif page == "Vehicle Recalls":
    render_page_header(
        "Vehicle Recalls",
        "Campaign-level affected-unit estimates, urgent advisories and safety campaigns",
        page,
    )

    adv_stats = query_df("""
        SELECT
            COUNT(DISTINCT campno) AS total_campaigns,
            COUNT(DISTINCT CASE WHEN do_not_drive_flag = 1 THEN campno END) AS dnd_campaigns,
            COUNT(DISTINCT CASE WHEN park_outside_flag = 1 THEN campno END) AS po_campaigns
        FROM Fact_Recalls
    """).iloc[0]
    render_kpi_grid(
        [
            {"title": "Distinct Recall Campaigns", "value": f"{int(adv_stats['total_campaigns']):,}", "subtitle": "All loaded campaigns", "variant": "primary", "icon": "📋"},
            {"title": "Do-Not-Drive Campaigns", "value": f"{int(adv_stats['dnd_campaigns']):,}", "subtitle": "Urgent stop-driving advisories", "variant": "danger", "icon": "🛑"},
            {"title": "Park-Outside Campaigns", "value": f"{int(adv_stats['po_campaigns']):,}", "subtitle": "Thermal / fire risk advisories", "variant": "warning", "icon": "🔥"},
        ],
        style="info_box",
    )

    search_camp = st.text_input("Search Recall Campaign (CAMPNO, Make, or Recall Description):", "")
    st.caption(
        "Campaign search filters only the campaign summary table below; the advisory "
        "cards, chart results, and quarterly remedy table are not affected by that "
        "search. The recall-year selector below filters recall charts only."
    )
    st.subheader("Recall Campaigns & Urgent Safety Advisories")
    urgent_df = recall_campaign_summary_df(search_camp)
    if urgent_df.empty:
        st.info("No recall campaigns match the campaign search.")
    else:
        st.dataframe(urgent_df, use_container_width=True, hide_index=True)

    if st.button("Reset recall chart years", key="reset_recall_year_range"):
        st.session_state["recall_year_range"] = (2015, 2024)
    recall_year_range = st.slider(
        "Recall chart year range",
        min_value=1995,
        max_value=2026,
        value=(2015, 2024),
        key="recall_year_range",
    )
    st.caption(
        "The recall-year selector filters the charts below. Advisory cards and the "
        "searchable campaign table show all loaded periods. Affected units are "
        "campaign-level estimates, not unique vehicles."
    )
    recall_oem_df = query_df("""
        WITH campaign_estimates AS (
            SELECT fr.manufacturer_key, fr.campno,
                   MAX(fr.potentially_affected) AS affected_units
            FROM Fact_Recalls fr
            JOIN Dim_Date dd ON fr.recall_date_key = dd.date_key
            WHERE dd.year BETWEEN ? AND ?
            GROUP BY fr.manufacturer_key, fr.campno
        )
        SELECT dm.normalized_mfr AS manufacturer_group,
               COUNT(*) AS campaigns,
               SUM(ce.affected_units) AS affected_units_estimate
        FROM campaign_estimates ce
        JOIN Dim_Manufacturer dm ON ce.manufacturer_key = dm.manufacturer_key
        GROUP BY dm.normalized_mfr
        ORDER BY campaigns DESC
        LIMIT 12
    """, recall_year_range)
    recall_component_df = query_df("""
        SELECT dc.system_category,
               COUNT(DISTINCT fr.campno) AS campaigns
        FROM Fact_Recalls fr
        JOIN Dim_Date dd ON fr.recall_date_key = dd.date_key
        JOIN Dim_Component dc ON fr.component_key = dc.component_key
        WHERE dd.year BETWEEN ? AND ?
        GROUP BY dc.system_category
        ORDER BY campaigns DESC
        LIMIT 12
    """, recall_year_range)
    recall_trend_df = query_df("""
        SELECT dd.year, COUNT(DISTINCT fr.campno) AS campaigns
        FROM Fact_Recalls fr
        JOIN Dim_Date dd ON fr.recall_date_key = dd.date_key
        WHERE dd.year BETWEEN ? AND ?
        GROUP BY dd.year
        ORDER BY dd.year
    """, recall_year_range)
    recall_charts = st.columns(2)
    with recall_charts[0]:
        if recall_oem_df.empty:
            st.info("No recall campaigns match this chart year range.")
        else:
            render_chart(
                px.bar(
                    recall_oem_df.sort_values("campaigns"),
                    x="campaigns",
                    y="manufacturer_group",
                    orientation="h",
                    title="Distinct Recall Campaigns by Manufacturer",
                    labels={
                        "campaigns": "Campaigns",
                        "manufacturer_group": "Manufacturer Group",
                    },
                )
            )
    with recall_charts[1]:
        if recall_trend_df.empty:
            st.info("No annual recall activity matches this chart year range.")
        else:
            render_chart(
                px.line(
                    recall_trend_df,
                    x="year",
                    y="campaigns",
                    markers=True,
                    title="Recall Campaigns by Recall Year",
                    labels={"year": "Recall Year", "campaigns": "Distinct Campaigns"},
                )
            )
    recall_charts_2 = st.columns(2)
    with recall_charts_2[0]:
        if recall_oem_df.empty or recall_oem_df["affected_units_estimate"].isna().all():
            st.info("Affected-unit estimates are unavailable for this chart year range.")
        else:
            render_chart(
                px.bar(
                    recall_oem_df.dropna(subset=["affected_units_estimate"]).sort_values(
                        "affected_units_estimate"
                    ),
                    x="affected_units_estimate",
                    y="manufacturer_group",
                    orientation="h",
                    title="Potentially Affected Units by Manufacturer (Estimate)",
                    labels={
                        "affected_units_estimate": "Campaign-Level Estimate",
                        "manufacturer_group": "Manufacturer Group",
                    },
                )
            )
    with recall_charts_2[1]:
        if recall_component_df.empty:
            st.info("No recall component categories match this chart year range.")
        else:
            st.caption(
                "A campaign may cover multiple component categories and can appear "
                "in more than one bar."
            )
            render_chart(
                px.bar(
                    recall_component_df.sort_values("campaigns"),
                    x="campaigns",
                    y="system_category",
                    orientation="h",
                    title="Recall Campaigns by Component Category",
                    labels={
                        "campaigns": "Distinct Campaigns in Category",
                        "system_category": "Component Category",
                    },
                )
            )

    st.subheader("Part 573 Quarterly Remedy Completion Progress")
    quarterly_trend_df = query_df("""
        SELECT quarter_str, COUNT(*) AS report_rows,
               AVG(completion_rate_pct) AS avg_report_completion_pct
        FROM Fact_Recall_Quarterly
        GROUP BY quarter_str
        ORDER BY quarter_str
    """)
    if quarterly_trend_df.empty:
        st.info("No quarterly recall remedy reports are available.")
    else:
        st.caption(
            "Quarterly completion is the average reported campaign-row rate. "
            "Reports across quarters are not summed as unique vehicles."
        )
        render_chart(
            px.line(
                quarterly_trend_df,
                x="quarter_str",
                y="avg_report_completion_pct",
                markers=True,
                title="Average Reported Remedy Completion by Quarter",
                labels={
                    "quarter_str": "Report Quarter",
                    "avg_report_completion_pct": "Average Completion (%)",
                },
            )
        )
    qtr_df = query_df("""
        SELECT campno AS "Campaign No", quarter_str AS "Quarter",
               units_affected AS "Units Affected", units_remedied AS "Remedied",
               completion_rate_pct AS "Completion %", unreachable_count AS "Unreachable"
        FROM Fact_Recall_Quarterly
        WHERE units_affected >= 50000
        ORDER BY completion_rate_pct ASC
        LIMIT 25
    """)
    st.dataframe(qtr_df, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 4: DEFECT INVESTIGATIONS
# ==============================================================================
elif page == "Defect Investigations":
    render_page_header(
        "Defect Investigations",
        "ODI inquiry types, status, duration safeguards and verified recall linkages",
        page,
    )

    inv_summary = investigation_summary_df()
    st.subheader("Investigation Summary: Source Rows and Distinct Cases")
    st.caption(
        "Distinct NVS IDs are counted within each investigation type/status group; "
        "an ID may appear in more than one status."
    )
    st.dataframe(inv_summary, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        investigation_rows_fig = px.bar(
            inv_summary,
            x="investigation_type_name",
            y="Investigation Source Rows",
            color="status",
            hover_data=["Distinct NVS IDs (within type/status)"],
            labels={
                "investigation_type_name": "Investigation Type",
                "Investigation Source Rows": "Investigation Source Rows",
                "Distinct NVS IDs (within type/status)": (
                    "Distinct NVS IDs (within Type/Status)"
                ),
                "status": "Status",
            },
            title="Investigation Source Rows by Type and Status",
        )
        render_chart(investigation_rows_fig)
    with c2:
        dur_df = closed_investigation_duration_df()
        if dur_df.empty:
            st.info("No closed investigations with valid opening and closing dates are available.")
        else:
            render_chart(
                px.bar(
                    dur_df,
                    x="investigation_type_name",
                    y="avg_duration_days",
                    title="Average Closed Investigation Duration (Days)",
                )
            )
    investigation_trend_df = query_df("""
        SELECT dd.year,
               COUNT(fi.investigation_key) AS investigation_source_rows,
               COUNT(DISTINCT fi.nvs_id) AS distinct_nvs_ids
        FROM Fact_Investigations fi
        JOIN Dim_Date dd ON fi.open_date_key = dd.date_key
        GROUP BY dd.year
        ORDER BY dd.year
    """)
    if investigation_trend_df.empty:
        st.info("No investigation opening-date trend is available.")
    else:
        render_chart(
            px.line(
                investigation_trend_df,
                x="year",
                y=["investigation_source_rows", "distinct_nvs_ids"],
                markers=True,
                title="Investigation Activity by Opening Year — Rows vs Distinct NVS IDs",
                labels={
                    "year": "Opening Year",
                    "value": "Count",
                    "variable": "Grain",
                },
            )
        )

    st.subheader("Investigation Record Explorer (With Recall Linkage Indicator)")
    link_filter = st.radio("Filter by Recall Linkage:", ["All", "Directly Linked to Fact_Recalls", "Unmatched / No Recall"], horizontal=True)
    st.caption(
        "Recall-linkage selection filters only the record explorer below; the "
        "investigation summary, duration chart, and opening-year trend remain unfiltered."
    )
    inv_exp = investigation_record_explorer_df(link_filter)
    if inv_exp.empty:
        st.info("No investigations match the selected recall-linkage filter.")
    else:
        st.dataframe(inv_exp, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 5: MANUFACTURER COMMUNICATIONS
# ==============================================================================
elif page == "Manufacturer Communications":
    render_page_header(
        "Manufacturer Communications",
        "Technical service bulletins and source-period-aware manufacturer communications",
        page,
    )

    source_periods = communication_source_periods_df()
    period_selection = st.selectbox(
        "Filter by Communication Source Period (not event date):",
        ["All Source Periods"] + source_periods,
    )
    selected_source_period = (
        None if period_selection == "All Source Periods" else period_selection
    )
    st.caption(
        "The exact stored source-period selection filters this communications chart "
        "and detail table; it is not an event-date filter. The Executive communications "
        "KPI remains an all-loaded-period total. Make and keyword filters below affect "
        "only the detail table."
    )
    comm_sum = communication_summary_df(selected_source_period)
    if selected_source_period is None:
        category_sql = """
            SELECT document_category, SUM(communication_count) AS communications
            FROM vw_communication_analysis
            GROUP BY document_category
            ORDER BY communications DESC
        """
        category_params = ()
    else:
        category_sql = """
            SELECT document_category, SUM(communication_count) AS communications
            FROM vw_communication_analysis
            WHERE source_period = ?
            GROUP BY document_category
            ORDER BY communications DESC
        """
        category_params = (selected_source_period,)
    communication_category_df = query_df(category_sql, category_params)
    if comm_sum.empty:
        st.info("No communication records are available for the selected source period.")
    else:
        comm_charts = st.columns(2)
        with comm_charts[0]:
            render_chart(
                px.bar(
                    comm_sum.sort_values("bulletins"),
                    x="bulletins",
                    y="manufacturer_group",
                    color="source_period",
                    orientation="h",
                    title="Communications by Manufacturer and Source Period",
                    labels={
                        "bulletins": "Communication Rows",
                        "manufacturer_group": "Manufacturer Group",
                    },
                )
            )
        with comm_charts[1]:
            if communication_category_df.empty:
                st.info("No communication categories are available for this period.")
            else:
                render_chart(
                    px.bar(
                        communication_category_df.sort_values("communications"),
                        x="communications",
                        y="document_category",
                        orientation="h",
                        title="Communications by Document Category",
                        labels={
                            "communications": "Communication Rows",
                            "document_category": "Document Category",
                        },
                    )
                )
    st.caption(
        "Communication source periods are archive labels, not event dates; a "
        "monthly or event-date trend is not supported by this warehouse dimension."
    )

    c1, c2 = st.columns(2)
    kw = c1.text_input("Search TSB Summary Keyword:", "brake")
    make_f = c2.text_input("Filter Make (optional):", "")
    tsb_df = communication_record_explorer_df(kw, make_f, selected_source_period)
    if tsb_df.empty:
        st.info("No communications match the selected source period, make, and keyword.")
    else:
        st.dataframe(tsb_df, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 6: QUARTERLY RECALL REPORTS
# ==============================================================================
elif page == "Quarterly Recall Reports":
    render_page_header(
        "Quarterly Recall Reports",
        "Part 573 quarterly recall remedy completion monitoring across campaigns",
        page,
    )
    st.caption(
        "Each row reports periodic Part 573 completion figures for a campaign and reporting quarter. "
        "Quarterly counts represent snapshot filings and must not be summed across quarters as unique vehicles."
    )

    f1, f2 = st.columns([2, 1])
    q_search = f1.text_input("Filter by Campaign No (CAMPNO):", "", key="qtr_campno_filter")
    q_min_units = f2.selectbox(
        "Minimum Units Affected:",
        [0, 10000, 50000, 100000, 500000],
        index=2,
        key="qtr_min_units_filter",
    )

    q_kpi = quarterly_recall_kpis_df(q_search, q_min_units).iloc[0]
    avg_pct = q_kpi["avg_completion_pct"]
    hi_rows = int(q_kpi["high_volume_rows"]) if pd.notna(q_kpi["high_volume_rows"]) else 0
    render_kpi_grid(
        [
            {"title": "Quarterly Filings", "value": f"{int(q_kpi['report_rows']):,}", "subtitle": "Matching Part 573 rows", "variant": "primary", "icon": "📄"},
            {"title": "Distinct Campaigns", "value": f"{int(q_kpi['distinct_campaigns']):,}", "subtitle": "Monitored recall campaigns", "variant": "info", "icon": "📋"},
            {"title": "Avg Completion %", "value": f"{avg_pct:.1f}%" if pd.notna(avg_pct) else "N/A", "subtitle": "Mean reported filing rate", "variant": "success", "icon": "📈"},
            {"title": "Large Filings (>=100k)", "value": f"{hi_rows:,}", "subtitle": "High-fleet quarterly rows", "variant": "warning", "icon": "⚠️"},
        ],
        style="info_box",
    )

    q_trend = query_df("""
        SELECT quarter_str, COUNT(*) AS report_rows,
               AVG(completion_rate_pct) AS avg_report_completion_pct
        FROM Fact_Recall_Quarterly
        GROUP BY quarter_str
        ORDER BY quarter_str
    """)
    q_rows = quarterly_recall_summary_df(q_search, q_min_units, limit=100)

    qcol1, qcol2 = st.columns(2)
    with qcol1:
        render_card_header("Average Reported Remedy Completion by Quarter", tag="Fact_Recall_Quarterly", variant="primary")
        if q_trend.empty:
            st.info("No quarterly recall remedy reports are available.")
        else:
            render_chart(
                px.line(
                    q_trend,
                    x="quarter_str",
                    y="avg_report_completion_pct",
                    markers=True,
                    labels={"quarter_str": "Report Quarter", "avg_report_completion_pct": "Average Completion (%)"},
                )
            )
    with qcol2:
        render_card_header("Completion Rate Distribution (Filtered Filings)", tag="Part 573 Snapshot", variant="info")
        if q_rows.empty:
            st.info("No quarterly filings match the current filters.")
        else:
            render_chart(
                px.histogram(
                    q_rows,
                    x="Completion %",
                    nbins=20,
                    labels={"Completion %": "Remedy Completion (%)", "count": "Filings"},
                )
            )

    render_card_header("Filtered Part 573 Quarterly Recall Remedy Filings (Lowest Completion First)", tag="Top 100", variant="warning")
    if q_rows.empty:
        st.info("No quarterly recall filings match the selected campaign/unit filters.")
    else:
        st.dataframe(q_rows, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 7: CROSS-DOMAIN INTELLIGENCE
# ==============================================================================
elif page == "Cross-Domain Intelligence":
    render_page_header(
        "Cross-Domain Intelligence",
        "Separate verified investigation-to-recall links from aggregated domain co-occurrence",
        page,
    )

    st.info(
        "**Traceability Rule:** `Investigations -> Recalls` uses verified `CAMPNO` links in `Bridge_InvestigationRecall`. "
        "Vehicle-level comparisons across Complaints, Recalls, and TSBs represent **aggregated domain co-occurrence** on `(Make, Model, Year)` — not causal proof."
    )

    oem_matrix = query_df("""
        SELECT manufacturer_group AS "OEM Group", total_complaints AS "Complaints",
               total_recalls AS "Recall Campaign Counts (summed by Manufacturer Key)",
               total_recalled_units AS "Potentially Affected Units (Estimate)",
               total_investigations AS "Summed Distinct NVS IDs (by Manufacturer Key)",
               total_tsb_communications AS "TSB Communications"
        FROM vw_executive_safety_kpis
        WHERE manufacturer_group NOT IN ('OTHER', 'UNKNOWN MANUFACTURER')
        ORDER BY total_complaints DESC
        LIMIT 20
    """)
    crash_aggregates = query_df("""
        SELECT dm.normalized_mfr AS "OEM Group",
               SUM(fc.crash_flag) AS "Crash Reports"
        FROM Fact_Complaints fc
        JOIN Dim_Manufacturer dm
            ON fc.manufacturer_key = dm.manufacturer_key
        GROUP BY dm.normalized_mfr
    """)
    oem_matrix = oem_matrix.merge(crash_aggregates, on="OEM Group", how="left")
    oem_matrix["Crash Reports"] = oem_matrix["Crash Reports"].map(
        format_nullable_count
    )
    st.caption(
        "Crash totals are aggregated directly from complaint flags so an all-NULL "
        "manufacturer group remains N/A; other domain totals come from the stored "
        "executive analytics view."
    )
    st.subheader("1. Aggregated OEM Comparison Across All 4 Domains")
    st.dataframe(oem_matrix, use_container_width=True, hide_index=True)

    st.subheader("2. Directly Linked Investigation-to-Recall Pipeline (Bridge_InvestigationRecall)")
    linked_df = query_df("""
        SELECT bir.nvs_id AS "Investigation ID", bir.campno AS "Recall Campaign",
               dv.make AS "Make", dv.model AS "Model", dv.model_year AS "Year",
               fi.investigation_type AS "Inquiry Type", fi.status AS "Status"
        FROM Bridge_InvestigationRecall bir
        JOIN Fact_Investigations fi ON bir.investigation_key = fi.investigation_key
        JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
        ORDER BY fi.open_date_key DESC, bir.bridge_id
        LIMIT 50
    """)
    st.dataframe(linked_df, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 8: ETL & DATA QUALITY MONITORING
# ==============================================================================
elif page == "ETL & Data Quality":
    render_page_header(
        "ETL & Data Quality",
        "Execution metadata and source governance records from the loaded warehouse",
        page,
    )

    log_df = query_df("""
        SELECT run_id AS "Run ID", dataset_name AS "Dataset", source_filename AS "Source",
               rows_extracted AS "Extracted", rows_accepted AS "Accepted",
               rows_rejected AS "Rejected", duplicate_rows AS "Duplicates",
               rows_loaded AS "Loaded", duration_seconds AS "Duration (s)", status AS "Status"
        FROM ETL_Execution_Log
        ORDER BY execution_id DESC
        LIMIT 25
    """)
    src_df = query_df("""
        SELECT dataset_name AS "Dataset", original_filename AS "Archive",
               file_size_bytes AS "Size (Bytes)", source_period AS "Period",
               processing_status AS "Status", SUBSTR(sha256_checksum, 1, 16) || '...' AS "SHA-256"
        FROM Source_Registry
    """)

    ok_cnt = int((log_df["Status"] == "SUCCESS").sum()) if not log_df.empty else 0
    render_kpi_grid(
        [
            {"title": "ETL Execution Records", "value": f"{len(log_df):,}", "subtitle": "Latest pipeline runs logged", "variant": "primary", "icon": "🛠️"},
            {"title": "Successful Domain Runs", "value": f"{ok_cnt:,}", "subtitle": "Verified SUCCESS status", "variant": "success", "icon": "✅"},
            {"title": "Registered Archives", "value": f"{len(src_df):,}", "subtitle": "SHA-256 checksum lineage", "variant": "info", "icon": "🔐"},
        ],
        style="info_box",
    )

    render_card_header("1. Latest ETL Execution Log", tag="ETL_Execution_Log", variant="primary")
    st.dataframe(log_df, use_container_width=True, hide_index=True)

    render_card_header("2. Source Governance Registry (SHA-256 Checksums)", tag="Source_Registry", variant="info")
    st.dataframe(src_df, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 9: ANOMALY ANALYSIS
# ==============================================================================
elif page == "Anomaly Analysis":
    render_page_header(
        "Anomaly Analysis",
        "Statistical field-reporting signals for engineering review, not confirmed defects",
        page,
    )
    st.warning("Statistical signals flag elevated field reporting for engineering review; they are NOT confirmed defects.")

    ac1, ac2, ac3 = st.columns(3)
    makes_anom = query_df("SELECT DISTINCT make FROM Dim_Vehicle WHERE make IS NOT NULL ORDER BY make")["make"].tolist()
    sel_anom_make = ac1.selectbox("Filter Make (optional):", ["ALL MAKES"] + [m for m in makes_anom if m != "UNKNOWN"], key="anom_make_filter")
    comps_anom = query_df("SELECT DISTINCT system_category FROM Dim_Component WHERE system_category IS NOT NULL ORDER BY system_category")["system_category"].tolist()
    sel_anom_comp = ac2.selectbox("Filter Component System (optional):", ["ALL SYSTEMS"] + comps_anom, key="anom_comp_filter")
    min_cmpl_anom = ac3.selectbox("Minimum Annual Complaints:", [15, 10, 25, 50, 100], index=0, key="anom_min_filter")

    anomalies_df = detect_anomalies_cached(
        min_complaints=int(min_cmpl_anom),
        make=None if sel_anom_make == "ALL MAKES" else sel_anom_make,
        system_category=None if sel_anom_comp == "ALL SYSTEMS" else sel_anom_comp,
    )
    if anomalies_df.empty:
        st.info(
            "No complaint clusters meet the minimum threshold, or no comparable "
            "previous complaint year is available."
        )
    else:
        crit_cnt = int((anomalies_df["urgency_tier"] == "CRITICAL / UNADDRESSED").sum())
        z_cnt = int(anomalies_df["complaint_z_score"].ge(2.5).fillna(False).sum())
        render_kpi_grid(
            [
                {"title": "Period Signals", "value": f"{len(anomalies_df):,}", "subtitle": f"Min complaints >= {min_cmpl_anom}", "variant": "primary", "icon": "⚡"},
                {"title": "Critical Unaddressed Clusters", "value": f"{crit_cnt:,}", "subtitle": "High severity without recall on record", "variant": "danger", "icon": "🚨"},
                {"title": "YoY Complaint Spikes (Z >= 2.5)", "value": f"{z_cnt:,}", "subtitle": "Annual change >= 2.5 SD above mean", "variant": "warning", "icon": "📊"},
            ],
            style="small_box",
        )
        st.caption(
            "Annual complaint-count change is the difference from the prior calendar year. "
            "A zero prior-year count has no percentage change; a globally missing prior "
            "year is marked as unavailable."
        )
        positive_signals = anomalies_df[
            anomalies_df["complaint_change"].notna()
            & anomalies_df["complaint_change"].gt(0)
        ].nlargest(15, "complaint_z_score")
        render_card_header("Highest Positive Year-over-Year Complaint-Change Signals", tag="SafetyAnomalyDetector", variant="danger")
        if positive_signals.empty:
            st.info("No positive complaint-count changes have a score to chart.")
        else:
            positive_signals = positive_signals.copy()
            positive_signals["vehicle_component"] = (
                positive_signals["make"].fillna("Unknown")
                + " "
                + positive_signals["model"].fillna("Unknown")
                + " · "
                + positive_signals["system_category"].fillna("Unknown").str.slice(0, 10)
                + " · "
                + positive_signals["complaint_year"].astype(str)
            ).str.slice(0, 28)
            render_chart(
                px.bar(
                    positive_signals.sort_values("complaint_z_score"),
                    x="complaint_z_score",
                    y="vehicle_component",
                    color="urgency_tier",
                    orientation="h",
                    labels={
                        "complaint_z_score": "Z-score",
                        "vehicle_component": "",
                        "urgency_tier": "Tier",
                    },
                    hover_data=["system_category", "complaint_change", "previous_period_complaints"],
                ),
                height=460,
            )
        render_card_header("Top 100 Statistical Anomaly Signals", tag="Explained Signals", variant="primary")
        st.dataframe(
            anomalies_df[
                [
                    "make",
                    "model",
                    "model_year",
                    "system_category",
                    "complaint_year",
                    "total_complaints",
                    "previous_period_complaints",
                    "complaint_change",
                    "complaint_change_pct",
                    "velocity_status",
                    "complaint_z_score",
                    "urgency_tier",
                    "explainable_rationale",
                ]
            ].head(100),
            use_container_width=True,
            hide_index=True,
        )

# ==============================================================================
# PAGE 10: AI INTELLIGENCE
# ==============================================================================
elif page == "AI Intelligence":
    render_page_header(
        "AI Intelligence",
        "Warehouse-connected analysis with explicit model availability and evidence provenance",
        page,
    )
    ai_service = get_ai_service()
    capabilities = ai_service.capability_status()
    st.dataframe(capabilities, use_container_width=True, hide_index=True)
    st.caption(
        "No trained classifier or unsupervised clustering model is present. Source "
        "component labels are not predictions. The forecast is a simple baseline, not "
        "a trained time-series model."
    )

    filter_columns = st.columns(4)
    start_year, end_year = filter_columns[0].select_slider(
        "Complaint years",
        options=list(range(2015, 2025)),
        value=(2015, 2024),
        key="ai_year_range",
    )
    manufacturer_text = filter_columns[1].text_input(
        "Manufacturer group (exact)", key="ai_manufacturer"
    )
    make_text = filter_columns[2].text_input("Make (exact)", key="ai_make")
    model_text = filter_columns[3].text_input("Model (exact)", key="ai_model")
    components = query_df(
        "SELECT DISTINCT system_category FROM Dim_Component "
        "WHERE system_category IS NOT NULL ORDER BY system_category"
    )["system_category"].tolist()
    selected_component = st.selectbox(
        "Component system",
        ["All components"] + components,
        key="ai_component",
    )
    filters = AnalysisFilters(
        start_year=int(start_year),
        end_year=int(end_year),
        manufacturer=manufacturer_text.strip().upper() or None,
        make=make_text.strip().upper() or None,
        model=model_text.strip().upper() or None,
        component=(
            None if selected_component == "All components" else selected_component
        ),
    )
    st.caption(
        f"Shared analysis scope: {filters.start_year}–{filters.end_year} | "
        f"manufacturer={filters.manufacturer or 'all'} | make={filters.make or 'all'} | "
        f"model={filters.model or 'all'} | component={filters.component or 'all'}"
    )

    workspace = st.selectbox(
        "AI workspace",
        [
            "Evidence insights",
            "Complaint classification",
            "Complaint groups",
            "Anomaly signals",
            "Trend forecast",
            "Cross-domain analysis",
            "Ask a question",
        ],
        key="ai_workspace",
    )

    if workspace == "Evidence insights":
        insights = ai_insights_cached(
            filters.start_year, filters.end_year,
            filters.manufacturer, filters.make, filters.model, filters.component,
        )
        for insight in insights:
            st.markdown(f"**{insight['text']}**")
            st.caption(
                f"Evidence: {insight['evidence']} | Limitation: {insight['limitation']}"
            )

    elif workspace == "Complaint classification":
        records = ai_service.complaint_records(filters, limit=100)
        if records.empty:
            st.info("No complaint records match the selected filters.")
        else:
            labels = records.apply(
                lambda row: (
                    f"{row['odino'] or row['cmplid']} | {row['make']} "
                    f"{row['model']} {row['model_year']} | "
                    f"{str(row['summary_narrative'] or '')[:90]} "
                    f"[key {int(row['complaint_key'])}]"
                ),
                axis=1,
            ).tolist()
            selected_label = st.selectbox(
                "Select a complaint record",
                labels,
                key="ai_complaint_record",
            )
            selected_row = records.iloc[labels.index(selected_label)]
            st.write(
                {
                    "complaint_key": int(selected_row["complaint_key"]),
                    "CMPLID": selected_row["cmplid"],
                    "ODINO": selected_row["odino"],
                    "date": selected_row["complaint_date"],
                    "vehicle": (
                        f"{selected_row['make']} {selected_row['model']} "
                        f"{selected_row['model_year']}"
                    ),
                    "observed_source_component": selected_row["source_component"],
                    "observed_source_severity": selected_row["source_severity"],
                    "narrative": selected_row["summary_narrative"],
                }
            )
        classification = ai_service.complaint_classification_status()
        st.warning(classification["reason"])
        st.metric("Model prediction confidence", "Unavailable")

    elif workspace == "Complaint groups":
        groups = ai_taxonomy_groups_cached(
            filters.start_year, filters.end_year,
            filters.manufacturer, filters.make, filters.model, filters.component,
        )
        if groups.empty:
            st.info("No complaint groups match the selected filters.")
        else:
            st.info(
                "Groups below use the warehouse's existing component/severity taxonomy. "
                "Dominant terms and examples come from a bounded recent narrative sample; "
                "these are not unsupervised model clusters."
            )
            st.dataframe(
                groups[
                    [
                        "system_category",
                        "severity_tier",
                        "complaint_count",
                        "sampled_records",
                        "dominant_terms",
                    ]
                ],
                use_container_width=True,
                hide_index=True,
            )
            selected_group = st.selectbox(
                "Inspect representative examples",
                groups["system_category"].tolist(),
                key="ai_group_detail",
            )
            group_row = groups[
                groups["system_category"] == selected_group
            ].iloc[0]
            st.write(group_row["representative_examples"])

    elif workspace == "Anomaly signals":
        signals = ai_anomalies_cached(
            filters.start_year, filters.end_year,
            filters.manufacturer, filters.make, filters.model, filters.component,
            min_complaints=15,
        )
        if signals.empty:
            st.info("No anomaly signals matched the selected filters.")
        else:
            st.caption(
                "Scores compare annual complaint-count changes with the selected-scope "
                "component baseline. They are review signals, not confirmed defects or "
                "risk estimates."
            )
            st.metric("Returned annual signals", f"{len(signals):,}")
            scored = signals[signals["complaint_z_score"].notna()].copy()
            if not scored.empty:
                fig = px.scatter(
                    scored,
                    x="complaint_year",
                    y="complaint_change",
                    color="urgency_tier",
                    size="total_complaints",
                    hover_data=[
                        "make",
                        "model",
                        "system_category",
                        "previous_period_complaints",
                        "complaint_z_score",
                    ],
                    title="Observed year-over-year complaint-count changes",
                    labels={
                        "complaint_year": "Complaint year",
                        "complaint_change": "Change in complaint records",
                    },
                )
                render_chart(fig)
            st.dataframe(
                signals[
                    [
                        "make",
                        "model",
                        "model_year",
                        "system_category",
                        "complaint_year",
                        "total_complaints",
                        "previous_period_complaints",
                        "complaint_change",
                        "complaint_z_score",
                        "urgency_tier",
                        "explainable_rationale",
                    ]
                ].head(100),
                use_container_width=True,
                hide_index=True,
            )

    elif workspace == "Trend forecast":
        result = ai_forecast_cached(
            filters.start_year, filters.end_year,
            filters.manufacturer, filters.make, filters.model, filters.component,
            horizon=2,
        )
        if not result["available"]:
            st.info(result["reason"])
        else:
            st.caption(
                f"Baseline: {result['model_name']} v{result['model_version']}. "
                f"{result['interval_method']} The latest loaded complaint year is "
                f"{filters.end_year}; projected years may be historical relative to "
                "today and are not refreshed observed data."
            )
            metrics = result["metrics"]
            metric_columns = st.columns(4)
            metric_columns[0].metric(
                "Rolling-origin periods", f"{metrics['backtest_periods']:,}"
            )
            metric_columns[1].metric("MAE", f"{metrics['mae']:,.1f}")
            metric_columns[2].metric("RMSE", f"{metrics['rmse']:,.1f}")
            metric_columns[3].metric("sMAPE", f"{metrics['smape_pct']:.1f}%")
            historical = result["historical"].assign(series="Observed")
            forecast = result["forecast"].rename(
                columns={"forecast": "complaint_count"}
            ).assign(series="Persistence forecast")
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=historical["year"],
                    y=historical["complaint_count"],
                    mode="lines+markers",
                    name="Observed complaints",
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=forecast["year"],
                    y=forecast["complaint_count"],
                    mode="lines+markers",
                    name="Persistence baseline",
                    error_y={
                        "type": "data",
                        "symmetric": False,
                        "array": (
                            forecast["upper_90_empirical"]
                            - forecast["complaint_count"]
                        ),
                        "arrayminus": (
                            forecast["complaint_count"]
                            - forecast["lower_90_empirical"]
                        ),
                    },
                )
            )
            fig.update_layout(
                title="Annual complaint history and baseline projection",
                xaxis_title="Year",
                yaxis_title="Complaint records",
            )
            render_chart(fig)

    elif workspace == "Cross-domain analysis":
        st.caption(
            "Confirmed links below use Bridge_InvestigationRecall and a campaign-number "
            "match. Other domain overlaps are dimensional co-occurrence, not causation. "
            "Communications have archive-period labels, not event dates or component keys."
        )
        direct_links = ai_service.direct_investigation_recall_links(filters)
        st.subheader("Identifier-backed investigation-to-recall links")
        if direct_links.empty:
            st.info("No confirmed bridge-backed links match these filters.")
        else:
            st.dataframe(direct_links, use_container_width=True, hide_index=True)
        st.subheader("Recall applications matching selected dimensions")
        recall_rows = ai_service.available_recalls(filters)
        st.dataframe(recall_rows, use_container_width=True, hide_index=True)
        st.subheader("Investigation activity (source rows vs distinct cases)")
        investigation_rows = ai_service.model_investigation_summary(filters)
        st.dataframe(
            investigation_rows, use_container_width=True, hide_index=True
        )
        st.subheader("Manufacturer communications by source period")
        communication_rows = ai_service.communication_context(filters)
        st.dataframe(
            communication_rows, use_container_width=True, hide_index=True
        )
        st.caption(
            "Recall and investigation rows follow their own stored date fields. "
            "Communications are not filtered by the selected year range."
        )

    elif workspace == "Ask a question":
        with st.form("ai_safe_question_form"):
            question = st.text_input(
                "Ask about the selected warehouse scope",
                placeholder="Which components show increasing complaint activity?",
            )
            submit_question = st.form_submit_button("Analyze")
        if submit_question:
            response = ai_service.answer_question(question, filters)
            if response["supported"]:
                st.markdown(f"**{response['answer']}**")
                st.caption(response["limitation"])
                evidence = response["evidence"]
                if isinstance(evidence, pd.DataFrame) and not evidence.empty:
                    st.dataframe(
                        evidence, use_container_width=True, hide_index=True
                    )
            else:
                st.info(response["answer"])
                st.caption(response["limitation"])

# ==============================================================================
# PAGE 11: FORECASTING
# ==============================================================================
elif page == "Forecasting":
    render_page_header(
        "Forecasting",
        "Backtested persistence baseline with rolling-origin accuracy & empirical error bands",
        page,
    )
    st.info(
        "Methodology Note: This view runs AIService's validated Last-Observation Persistence Baseline "
        "(backtested over rolling annual windows) rather than an unvalidated deep time-series model. "
        "Error bands represent the 90th percentile of rolling-origin absolute errors."
    )

    fc1, fc2, fc3, fc4 = st.columns([1.2, 1.3, 1.3, 0.8])
    fc_years = fc1.select_slider(
        "Years:",
        options=list(range(2015, 2025)),
        value=(2015, 2024),
        key="fc_year_range",
    )
    fc_mfrs = query_df(
        "SELECT DISTINCT normalized_mfr FROM Dim_Manufacturer WHERE normalized_mfr IS NOT NULL ORDER BY normalized_mfr"
    )["normalized_mfr"].tolist()
    fc_mfr = fc2.selectbox("Manufacturer:", ["All"] + fc_mfrs, key="fc_mfr")
    fc_comps = query_df(
        "SELECT DISTINCT system_category FROM Dim_Component WHERE system_category IS NOT NULL ORDER BY system_category"
    )["system_category"].tolist()
    fc_comp = fc3.selectbox("Component:", ["All"] + fc_comps, key="fc_comp")
    fc_horizon = fc4.selectbox("Horizon (Yrs):", [1, 2, 3], index=1, key="fc_horizon")

    fc_result = ai_forecast_cached(
        int(fc_years[0]),
        int(fc_years[1]),
        None if fc_mfr == "All" else fc_mfr,
        None,
        None,
        None if fc_comp == "All" else fc_comp,
        horizon=int(fc_horizon),
    )

    if not fc_result["available"]:
        st.info(fc_result["reason"])
    else:
        metrics = fc_result["metrics"]
        render_kpi_grid(
            [
                {"title": "Backtest Periods", "value": f"{metrics['backtest_periods']:,}", "subtitle": "Rolling annual steps", "variant": "primary", "icon": "🔁"},
                {"title": "MAE", "value": f"{metrics['mae']:,.1f}", "subtitle": "Mean Absolute Error", "variant": "info", "icon": "📏"},
                {"title": "RMSE", "value": f"{metrics['rmse']:,.1f}", "subtitle": "Root Mean Squared Error", "variant": "warning", "icon": "📐"},
                {"title": "sMAPE", "value": f"{metrics['smape_pct']:.1f}%", "subtitle": "Symmetric Mean Abs % Error", "variant": "success", "icon": "🎯"},
            ],
            style="info_box",
        )

        historical = fc_result["historical"].assign(series="Observed")
        forecast = fc_result["forecast"].rename(columns={"forecast": "complaint_count"}).assign(series="Persistence forecast")

        render_card_header(
            f"Annual Complaint History & {fc_horizon}-Year Persistence Projection",
            tag=f"{fc_result['model_name']} v{fc_result['model_version']}",
            variant="primary",
        )
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=historical["year"],
                y=historical["complaint_count"],
                mode="lines+markers",
                name="Observed complaints",
                line={"color": CHART_COLORS[0], "width": 3},
            )
        )
        fig.add_trace(
            go.Scatter(
                x=forecast["year"],
                y=forecast["complaint_count"],
                mode="lines+markers",
                name="Persistence baseline",
                line={"color": CHART_COLORS[1], "width": 3, "dash": "dash"},
                error_y={
                    "type": "data",
                    "symmetric": False,
                    "array": forecast["upper_90_empirical"] - forecast["complaint_count"],
                    "arrayminus": forecast["complaint_count"] - forecast["lower_90_empirical"],
                },
            )
        )
        fig.update_layout(xaxis_title="Year", yaxis_title="Complaint Records")
        render_chart(fig)

        render_card_header("Forecast Values & Empirical 90% Error Bounds", tag="Projected Baseline", variant="info")
        st.dataframe(fc_result["forecast"], use_container_width=True, hide_index=True)

render_footer(active_backend)
