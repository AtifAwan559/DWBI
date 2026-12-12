"""
Reusable AdminLTE 4-inspired UI components and styling for Streamlit.
Built with native Streamlit layout primitives and scoped Bootstrap-aligned CSS.
Design inspired by AdminLTE v4 (MIT License: https://github.com/ColorlibHQ/AdminLTE).
"""

from html import escape
from typing import Dict, List, Optional, Sequence, Tuple
import streamlit as st
import plotly.graph_objects as go


ADMINLTE_PALETTE = [
    "#0d6efd",  # Primary Blue
    "#dc3545",  # Danger Red
    "#198754",  # Success Green
    "#fd7e14",  # Warning Orange
    "#0dcaf0",  # Info Cyan
    "#6f42c1",  # Purple
]

VARIANT_COLORS: Dict[str, Tuple[str, str]] = {
    "primary": ("#0d6efd", "#ffffff"),
    "danger": ("#dc3545", "#ffffff"),
    "warning": ("#ffc107", "#212529"),
    "success": ("#198754", "#ffffff"),
    "info": ("#0dcaf0", "#212529"),
    "secondary": ("#6c757d", "#ffffff"),
    "indigo": ("#6610f2", "#ffffff"),
}

SIDEBAR_GROUPS: List[Dict[str, object]] = [
    {
        "group": "Core & Regulatory Domains",
        "key": "nav_grp_core",
        "default_expanded": True,
        "items": [
            {"id": "Executive Overview", "icon": "📊", "crumb": ("Home", "Overview", "Executive Overview")},
            {"id": "Vehicle Complaints", "icon": "⚠️", "crumb": ("Home", "Safety Domains", "Vehicle Complaints")},
            {"id": "Vehicle Recalls", "icon": "📋", "crumb": ("Home", "Safety Domains", "Vehicle Recalls")},
            {"id": "Defect Investigations", "icon": "🔍", "crumb": ("Home", "Safety Domains", "Defect Investigations")},
            {"id": "Manufacturer Communications", "icon": "📡", "crumb": ("Home", "Safety Domains", "Manufacturer Communications")},
            {"id": "Quarterly Recall Reports", "icon": "📈", "crumb": ("Home", "Safety Domains", "Quarterly Recall Reports")},
        ],
    },
    {
        "group": "Cross-Domain & Governance",
        "key": "nav_grp_gov",
        "default_expanded": True,
        "items": [
            {"id": "Cross-Domain Intelligence", "icon": "🔗", "crumb": ("Home", "Governance", "Cross-Domain Intelligence")},
            {"id": "ETL & Data Quality", "icon": "🛠️", "crumb": ("Home", "Governance", "ETL & Data Quality")},
        ],
    },
    {
        "group": "AI & Predictive Analytics",
        "key": "nav_grp_ai",
        "default_expanded": True,
        "items": [
            {"id": "AI Intelligence", "icon": "🧠", "crumb": ("Home", "Analytics", "AI Intelligence")},
            {"id": "Anomaly Analysis", "icon": "⚡", "crumb": ("Home", "Analytics", "Anomaly Analysis")},
            {"id": "Forecasting", "icon": "📉", "crumb": ("Home", "Analytics", "Forecasting")},
        ],
    },
]


def get_page_breadcrumbs(page_id: str) -> Tuple[str, ...]:
    """Return breadcrumb tuple for a registered page ID."""
    for grp in SIDEBAR_GROUPS:
        for item in grp["items"]:
            if item["id"] == page_id:
                return tuple(item["crumb"])
    return ("Home", "Dashboard", page_id)


def inject_adminlte_css() -> None:
    """Inject clean AdminLTE 4-inspired layout CSS compatible with Streamlit."""
    st.markdown(
        """
        <style>
            :root {
                --aqi-bg: #f4f6f9;
                --aqi-card-bg: #ffffff;
                --aqi-border: #dee2e6;
                --aqi-sidebar-bg: #343a40;
                --aqi-sidebar-hover: #494e53;
                --aqi-sidebar-text: #c2c7d0;
                --aqi-primary: #0d6efd;
                --aqi-text: #212529;
                --aqi-muted: #6c757d;
            }

            .stApp {
                background-color: var(--aqi-bg);
                color: var(--aqi-text);
                font-family: "Source Sans 3", "Segoe UI", system-ui, -apple-system, sans-serif;
            }

            [data-testid="stHeader"] {
                background-color: #ffffff;
                border-bottom: 1px solid var(--aqi-border);
            }

            .block-container {
                max-width: 1580px;
                padding-top: 3.4rem;
                padding-bottom: 2.2rem;
                padding-left: 1.5rem;
                padding-right: 1.5rem;
            }

            /* Dark Slate AdminLTE Sidebar */
            [data-testid="stSidebar"] {
                background-color: var(--aqi-sidebar-bg);
                border-right: 1px solid #2b3035;
            }
            [data-testid="stSidebar"] * {
                color: var(--aqi-sidebar-text);
            }
            [data-testid="stSidebar"] h1,
            [data-testid="stSidebar"] h2,
            [data-testid="stSidebar"] h3,
            [data-testid="stSidebar"] strong {
                color: #ffffff;
            }
            [data-testid="stSidebar"] hr {
                border-color: #4b545c;
                margin: 0.65rem 0;
            }
            [data-testid="stSidebar"] [data-testid="stExpander"] {
                background-color: #2c3136;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 0.375rem;
                margin-bottom: 0.5rem;
                overflow: hidden;
            }
            [data-testid="stSidebar"] [data-testid="stExpander"] summary,
            [data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
                background-color: #252a2e !important;
                color: #e9ecef !important;
                font-size: 0.76rem;
                font-weight: 700;
                letter-spacing: 0.04em;
                text-transform: uppercase;
            }
            [data-testid="stSidebar"] [data-testid="stExpander"] summary svg {
                fill: #c2c7d0 !important;
                color: #c2c7d0 !important;
            }
            [data-testid="stSidebar"] .stButton > button {
                justify-content: flex-start;
                text-align: left;
                border-radius: 0.32rem;
                padding: 0.42rem 0.65rem;
                font-size: 0.86rem;
                font-weight: 500;
                border: none;
                margin-bottom: 0.15rem;
                transition: background-color 0.15s ease, color 0.15s ease;
            }
            [data-testid="stSidebar"] .stButton > button[kind="secondary"] {
                background-color: transparent;
                color: #c2c7d0;
            }
            [data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
                background-color: var(--aqi-sidebar-hover);
                color: #ffffff;
            }
            [data-testid="stSidebar"] .stButton > button[kind="primary"] {
                background-color: var(--aqi-primary);
                color: #ffffff;
                font-weight: 600;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25);
            }
            [data-testid="stSidebar"] [data-testid="stAlert"] {
                background-color: #2c3136;
                border: 1px solid #4b545c;
                color: #e9ecef;
            }

            .aqi-sidebar-snapshot {
                background-color: #252a2e;
                border: 1px solid #4b545c;
                border-radius: 0.375rem;
                padding: 0.7rem 0.85rem;
                font-size: 0.82rem;
                line-height: 1.5;
                color: #e9ecef;
                margin-bottom: 0.5rem;
            }
            .aqi-sidebar-snapshot .snap-row {
                display: flex;
                justify-content: space-between;
                gap: 0.5rem;
                border-bottom: 1px solid rgba(255, 255, 255, 0.06);
                padding: 0.15rem 0;
            }
            .aqi-sidebar-snapshot .snap-row:last-child {
                border-bottom: none;
            }
            .aqi-sidebar-snapshot .snap-k { color: #adb5bd; font-weight: 500; }
            .aqi-sidebar-snapshot .snap-v { color: #ffffff; font-weight: 700; }

            /* Brand Header inside Sidebar */
            .aqi-brand-box {
                display: flex;
                align-items: center;
                gap: 0.65rem;
                padding: 0.35rem 0.25rem 0.75rem 0.25rem;
                border-bottom: 1px solid #4b545c;
                margin-bottom: 0.75rem;
            }
            .aqi-brand-mark {
                width: 34px;
                height: 34px;
                border-radius: 8px;
                background: linear-gradient(135deg, #0d6efd, #0a58ca);
                color: #ffffff;
                font-weight: 800;
                font-size: 0.9rem;
                display: flex;
                align-items: center;
                justify-content: center;
                flex-shrink: 0;
                box-shadow: 0 2px 6px rgba(13, 110, 253, 0.35);
            }
            .aqi-brand-title {
                color: #ffffff;
                font-size: 0.95rem;
                font-weight: 700;
                line-height: 1.15;
            }
            .aqi-brand-sub {
                color: #9aa5b1;
                font-size: 0.72rem;
            }

            /* Top AdminLTE Navbar Strip */
            .aqi-navbar {
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-radius: 0.375rem;
                padding: 0.55rem 1rem;
                margin-bottom: 0.85rem;
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                justify-content: space-between;
                gap: 0.75rem;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
            }
            .aqi-navbar-left {
                display: flex;
                align-items: center;
                gap: 0.75rem;
                font-size: 0.9rem;
                font-weight: 600;
                color: #343a40;
            }
            .aqi-navbar-right {
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                gap: 0.45rem;
            }
            .aqi-badge {
                display: inline-block;
                padding: 0.2rem 0.55rem;
                border-radius: 999px;
                font-size: 0.74rem;
                font-weight: 600;
                line-height: 1.25;
            }
            .aqi-badge-primary { background: #e7f1ff; color: #0a58ca; border: 1px solid #b6d4fe; }
            .aqi-badge-success { background: #d1e7dd; color: #0f5132; border: 1px solid #badbcc; }
            .aqi-badge-secondary { background: #e9ecef; color: #495057; border: 1px solid #dee2e6; }
            .aqi-badge-warning { background: #fff3cd; color: #664d03; border: 1px solid #ffecb5; }

            /* Content Header + Breadcrumbs */
            .aqi-content-header {
                display: flex;
                flex-wrap: wrap;
                align-items: flex-end;
                justify-content: space-between;
                gap: 0.75rem;
                margin-bottom: 1rem;
                padding-bottom: 0.55rem;
                border-bottom: 1px solid var(--aqi-border);
            }
            .aqi-page-title {
                margin: 0;
                font-size: 1.55rem;
                font-weight: 700;
                color: #212529;
                line-height: 1.2;
            }
            .aqi-page-subtitle {
                margin-top: 0.2rem;
                font-size: 0.88rem;
                color: var(--aqi-muted);
            }
            .aqi-breadcrumbs {
                font-size: 0.82rem;
                color: var(--aqi-muted);
                white-space: nowrap;
            }
            .aqi-breadcrumbs .crumb-active {
                color: #0d6efd;
                font-weight: 600;
            }

            /* Responsive AdminLTE KPI Grid (prevents narrow-column word wrapping) */
            .aqi-kpi-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
                gap: 0.85rem;
                margin-bottom: 0.9rem;
                align-items: stretch;
            }
            .aqi-kpi-grid-3 {
                grid-template-columns: repeat(auto-fit, minmax(270px, 1fr));
            }

            /* AdminLTE Small Box & Info Box KPI Cards */
            .aqi-small-box {
                border-radius: 0.4rem;
                padding: 0.95rem 1.05rem 0.75rem 1.05rem;
                position: relative;
                overflow: hidden;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
                min-height: 118px;
                height: 100%;
                display: flex;
                flex-direction: column;
                justify-content: space-between;
                word-break: normal;
                overflow-wrap: break-word;
            }
            .aqi-small-box-top {
                display: flex;
                align-items: flex-start;
                justify-content: space-between;
                gap: 0.5rem;
            }
            .aqi-small-box-value {
                font-size: 1.65rem;
                font-weight: 800;
                line-height: 1.15;
                margin-bottom: 0.2rem;
                white-space: nowrap;
            }
            .aqi-small-box-label {
                font-size: 0.86rem;
                font-weight: 600;
                opacity: 0.95;
            }
            .aqi-small-box-icon {
                font-size: 1.9rem;
                opacity: 0.28;
                line-height: 1;
                flex-shrink: 0;
            }
            .aqi-small-box-foot {
                margin-top: 0.5rem;
                padding-top: 0.35rem;
                border-top: 1px solid rgba(255, 255, 255, 0.22);
                font-size: 0.76rem;
                font-weight: 500;
                opacity: 0.92;
            }

            .aqi-info-box {
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-radius: 0.4rem;
                padding: 0.8rem 0.95rem;
                height: 100%;
                display: flex;
                align-items: center;
                gap: 0.8rem;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
                word-break: normal;
                overflow-wrap: break-word;
            }
            .aqi-info-icon {
                width: 44px;
                height: 44px;
                border-radius: 0.375rem;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 1.25rem;
                flex-shrink: 0;
            }
            .aqi-info-body {
                min-width: 0;
                flex: 1;
            }
            .aqi-info-label {
                font-size: 0.76rem;
                font-weight: 600;
                color: var(--aqi-muted);
                text-transform: uppercase;
                letter-spacing: 0.02em;
            }
            .aqi-info-number {
                font-size: 1.35rem;
                font-weight: 700;
                color: var(--aqi-text);
                line-height: 1.25;
                white-space: nowrap;
            }
            .aqi-info-note {
                font-size: 0.75rem;
                color: var(--aqi-muted);
            }

            /* AdminLTE Card Header & Outline Containers */
            .aqi-card-header {
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-top-width: 3px;
                border-radius: 0.375rem 0.375rem 0 0;
                padding: 0.55rem 0.9rem;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 0.5rem;
                margin-top: 0.35rem;
            }
            .aqi-card-title {
                font-size: 0.95rem;
                font-weight: 700;
                color: #212529;
            }
            .aqi-card-tag {
                font-size: 0.72rem;
                font-weight: 600;
                color: #495057;
                background: #f1f3f5;
                border: 1px solid #dee2e6;
                padding: 0.12rem 0.45rem;
                border-radius: 999px;
            }

            /* Native Streamlit Metrics, Charts, DataFrames inside AdminLTE Cards */
            [data-testid="stMetric"] {
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-top: 3px solid var(--aqi-primary);
                border-radius: 0.375rem;
                padding: 0.85rem 1rem;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
            }
            [data-testid="stPlotlyChart"] {
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-radius: 0.375rem;
                padding: 0.4rem;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
            }
            [data-testid="stDataFrame"], [data-testid="stTable"] {
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-radius: 0.375rem;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
            }

            .aqi-footer {
                margin-top: 2rem;
                padding: 0.75rem 1rem;
                background-color: #ffffff;
                border: 1px solid var(--aqi-border);
                border-radius: 0.375rem;
                display: flex;
                flex-wrap: wrap;
                justify-content: space-between;
                gap: 0.5rem;
                font-size: 0.78rem;
                color: var(--aqi-muted);
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_snapshot(
    backend_name: str,
    scope_label: str,
    complaints: int,
    recall_campaigns: int,
    investigations: int,
    communications: int,
) -> None:
    """Render high-contrast AdminLTE sidebar warehouse snapshot card."""
    st.sidebar.markdown(
        f"""
        <div class="aqi-sidebar-snapshot">
            <div class="snap-row"><span class="snap-k">Backend</span><span class="snap-v">{escape(backend_name.upper())} (RO)</span></div>
            <div class="snap-row"><span class="snap-k">ETL Scope</span><span class="snap-v">{escape(scope_label)}</span></div>
            <div class="snap-row"><span class="snap-k">Complaints</span><span class="snap-v">{complaints:,}</span></div>
            <div class="snap-row"><span class="snap-k">Recall Campaigns</span><span class="snap-v">{recall_campaigns:,}</span></div>
            <div class="snap-row"><span class="snap-k">Investigations</span><span class="snap-v">{investigations:,}</span></div>
            <div class="snap-row"><span class="snap-k">Communications</span><span class="snap-v">{communications:,}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    """Render AdminLTE sidebar brand header."""
    st.sidebar.markdown(
        """
        <div class="aqi-brand-box">
            <div class="aqi-brand-mark">AQ</div>
            <div>
                <div class="aqi-brand-title">Automotive Quality Intelligence</div>
                <div class="aqi-brand-sub">NHTSA Safety Data Warehouse</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _set_active_page(page_id: str) -> None:
    st.session_state["active_page"] = page_id


def render_sidebar_navigation(active_page: str) -> str:
    """Render expandable AdminLTE treeview navigation in the sidebar with instant active state."""
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = active_page

    current = st.session_state["active_page"]
    for grp in SIDEBAR_GROUPS:
        item_ids = [it["id"] for it in grp["items"]]
        expanded = bool(grp["default_expanded"]) or (current in item_ids)
        with st.sidebar.expander(str(grp["group"]), expanded=expanded):
            for item in grp["items"]:
                page_id = str(item["id"])
                is_active = current == page_id
                label = f"{item['icon']}  {page_id}"
                st.button(
                    label,
                    key=f"nav_btn_{page_id}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                    on_click=_set_active_page,
                    args=(page_id,),
                )
    return st.session_state["active_page"]


def render_top_navbar(
    active_page: str, backend_name: str, scope_label: str
) -> None:
    """Render AdminLTE top navigation bar with live warehouse status pills."""
    st.markdown(
        f"""
        <div class="aqi-navbar">
            <div class="aqi-navbar-left">
                <span>Automotive Quality Intelligence</span>
                <span class="aqi-badge aqi-badge-secondary">{escape(active_page)}</span>
            </div>
            <div class="aqi-navbar-right">
                <span class="aqi-badge aqi-badge-success">{escape(backend_name.upper())} READ-ONLY</span>
                <span class="aqi-badge aqi-badge-primary">Scope: {escape(scope_label)}</span>
                <span class="aqi-badge aqi-badge-warning">5m Query Cache</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_content_header(
    title: str, subtitle: str, breadcrumbs: Sequence[str]
) -> None:
    """Render AdminLTE page title and breadcrumb navigation trail."""
    parts = [escape(b) for b in breadcrumbs]
    if len(parts) > 1:
        crumb_html = (
            " / ".join(parts[:-1])
            + f' / <span class="crumb-active">{parts[-1]}</span>'
        )
    else:
        crumb_html = f'<span class="crumb-active">{parts[0]}</span>' if parts else ""
    st.markdown(
        f"""
        <div class="aqi-content-header">
            <div>
                <h1 class="aqi-page-title">{escape(title)}</h1>
                <div class="aqi-page-subtitle">{escape(subtitle)}</div>
            </div>
            <div class="aqi-breadcrumbs">{crumb_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _small_box_html(
    title: str,
    value: str,
    subtitle: str,
    variant: str = "primary",
    icon: str = "📊",
) -> str:
    bg, fg = VARIANT_COLORS.get(variant, VARIANT_COLORS["primary"])
    border_foot = "rgba(0,0,0,0.12)" if fg == "#212529" else "rgba(255,255,255,0.22)"
    return (
        f'<div class="aqi-small-box" style="background-color:{bg};color:{fg};">'
        f'  <div class="aqi-small-box-top">'
        f'    <div>'
        f'      <div class="aqi-small-box-value">{escape(value)}</div>'
        f'      <div class="aqi-small-box-label">{escape(title)}</div>'
        f'    </div>'
        f'    <div class="aqi-small-box-icon">{escape(icon)}</div>'
        f'  </div>'
        f'  <div class="aqi-small-box-foot" style="border-top-color:{border_foot};">{escape(subtitle)}</div>'
        f'</div>'
    )


def _info_box_html(
    label: str,
    value: str,
    note: str = "",
    variant: str = "primary",
    icon: str = "📌",
) -> str:
    bg, fg = VARIANT_COLORS.get(variant, VARIANT_COLORS["primary"])
    note_html = f'<div class="aqi-info-note">{escape(note)}</div>' if note else ""
    return (
        f'<div class="aqi-info-box">'
        f'  <div class="aqi-info-icon" style="background-color:{bg};color:{fg};">{escape(icon)}</div>'
        f'  <div class="aqi-info-body">'
        f'    <div class="aqi-info-label">{escape(label)}</div>'
        f'    <div class="aqi-info-number">{escape(value)}</div>'
        f'    {note_html}'
        f'  </div>'
        f'</div>'
    )


def render_small_box(
    title: str,
    value: str,
    subtitle: str,
    variant: str = "primary",
    icon: str = "📊",
) -> None:
    """Render an AdminLTE small-box KPI tile."""
    st.markdown(_small_box_html(title, value, subtitle, variant, icon), unsafe_allow_html=True)


def render_info_box(
    label: str,
    value: str,
    note: str = "",
    variant: str = "primary",
    icon: str = "📌",
) -> None:
    """Render an AdminLTE horizontal info-box widget."""
    st.markdown(_info_box_html(label, value, note, variant, icon), unsafe_allow_html=True)


def render_kpi_grid(cards: List[Dict[str, str]], style: str = "info_box") -> None:
    """Render equal-height, responsive CSS Grid KPI cards (small_box or info_box)."""
    grid_cls = "aqi-kpi-grid aqi-kpi-grid-3" if len(cards) == 3 else "aqi-kpi-grid"
    items_html = []
    for c in cards:
        if style == "small_box":
            items_html.append(
                _small_box_html(
                    title=c["title"],
                    value=c["value"],
                    subtitle=c.get("subtitle", ""),
                    variant=c.get("variant", "primary"),
                    icon=c.get("icon", "📊"),
                )
            )
        else:
            items_html.append(
                _info_box_html(
                    label=c["title"],
                    value=c["value"],
                    note=c.get("subtitle", ""),
                    variant=c.get("variant", "primary"),
                    icon=c.get("icon", "📌"),
                )
            )
    st.markdown(f'<div class="{grid_cls}">{"".join(items_html)}</div>', unsafe_allow_html=True)


def render_card_header(
    title: str, tag: Optional[str] = None, variant: str = "primary"
) -> None:
    """Render an AdminLTE card-outline header strip above charts or tables."""
    accent, _ = VARIANT_COLORS.get(variant, VARIANT_COLORS["primary"])
    tag_html = f'<span class="aqi-card-tag">{escape(tag)}</span>' if tag else ""
    st.markdown(
        f"""
        <div class="aqi-card-header" style="border-top-color:{accent};">
            <div class="aqi-card-title">{escape(title)}</div>
            {tag_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_adminlte_chart_style(
    fig: go.Figure, height: int = 360, legend_position: str = "top"
) -> None:
    """Apply clean AdminLTE light-theme Plotly styling with non-clipping margins and legends."""
    legend_cfg = (
        {
            "orientation": "h",
            "x": 0.5,
            "xanchor": "center",
            "y": -0.15,
            "yanchor": "top",
            "font": {"size": 10, "family": "Arial, sans-serif"},
            "bgcolor": "rgba(255,255,255,0.92)",
        }
        if legend_position == "bottom"
        else {
            "orientation": "h",
            "x": 0.0,
            "xanchor": "left",
            "y": 1.05,
            "yanchor": "bottom",
            "font": {"size": 11, "family": "Arial, sans-serif"},
            "bgcolor": "rgba(255,255,255,0.92)",
        }
    )
    bottom_margin = 100 if legend_position == "bottom" else 36
    fig.update_layout(
        template="plotly_white",
        height=height,
        colorway=ADMINLTE_PALETTE,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": "Arial, sans-serif", "size": 12, "color": "#212529"},
        title={"font": {"size": 14, "family": "Arial, sans-serif", "color": "#212529"}},
        margin={"l": 24, "r": 36, "t": 62, "b": bottom_margin},
        hoverlabel={"bgcolor": "#212529", "font_color": "#ffffff"},
        legend=legend_cfg if fig.layout.legend.to_plotly_json() == {} else fig.layout.legend,
    )
    fig.update_xaxes(showgrid=False, linecolor="#dee2e6", zerolinecolor="#dee2e6", automargin=True)
    fig.update_yaxes(gridcolor="#edf0f3", linecolor="#dee2e6", zerolinecolor="#dee2e6", automargin=True)
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displaylogo": False, "responsive": True},
    )


def render_footer(backend_name: str) -> None:
    """Render AdminLTE footer with MIT attribution notice."""
    st.markdown(
        f"""
        <div class="aqi-footer">
            <span><strong>Automotive Quality Intelligence</strong> · NHTSA Safety Data Warehouse ({escape(backend_name.upper())} Read-Only)</span>
            <span>Dashboard styling inspired by AdminLTE 4 (MIT License)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
