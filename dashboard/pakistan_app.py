"""Pakistan automotive market and road-safety dashboard."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import plotly.express as px
import streamlit as st
from pakistan.build import DB, LISTING_SOURCES
from pakistan import queries as q

PAGES = [
    "Overview",
    "Vehicle market",
    "Used-car listings",
    "Rawalpindi crash causes",
    "Road safety",
    "Regional context",
    "Owner reviews",
    "Market & safety context",
    "Sources & quality",
    "Synthetic safety scenarios",
]
COLORS = ["#137c66", "#2563a8", "#d99432", "#975db3", "#d65d5d", "#62837b"]


def fmt(value, decimals=0):
    return "N/A" if value is None or pd.isna(value) else f"{value:,.{decimals}f}"


def chart(fig):
    fig.update_layout(
        font_family="sans-serif",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=15, r=15, t=40, b=20),
        legend_title_text="",
        height=390,
        legend=dict(orientation="h", y=1.12, x=0),
    )
    if fig.layout.xaxis.title.text == "Fiscal year":
        # Labels such as 2012-13 are fiscal years, not invalid calendar months.
        fig.update_xaxes(type="category", tickangle=-35)
    st.plotly_chart(fig, use_container_width=True)


def table(frame, name):
    st.dataframe(frame, use_container_width=True, hide_index=True)
    st.download_button(
        "Download these records",
        frame.to_csv(index=False),
        name + ".csv",
        "text/csv",
        key=name,
    )


def metrics(items):
    for column, (label, value) in zip(st.columns(len(items)), items):
        column.metric(label, value)


def overview():
    log = q.query(
        "SELECT * FROM ETL_Execution_Log ORDER BY completed_at DESC LIMIT 1"
    ).iloc[0]
    latest = q.query(
        "SELECT * FROM vw_accidents WHERE region='Pakistan' ORDER BY year DESC LIMIT 1"
    ).iloc[0]
    metrics(
        [
            ("Warehouse fact records", fmt(log.fact_rows)),
            (
                "Source resources",
                fmt(q.query("SELECT COUNT(*) n FROM Source_Registry").iloc[0, 0]),
            ),
            ("National accidents", fmt(latest.accidents)),
            (
                "Listing records",
                fmt(q.query("SELECT COUNT(*) n FROM Fact_Listings").iloc[0, 0]),
            ),
        ]
    )
    st.caption(
        f"The accident headline covers FY {latest.fiscal_year} and uses the national series only. Listing records are historical asking-price observations, not completed sales."
    )
    a, b = st.columns(2)
    with a:
        st.subheader("Passenger-car market")
        frame = q.query(
            "SELECT period_key,measure,SUM(units) units FROM vw_market_monthly WHERE category='PASSENGER CARS' GROUP BY 1,2 ORDER BY 1"
        )
        chart(
            px.line(
                frame,
                x="period_key",
                y="units",
                color="measure",
                color_discrete_sequence=COLORS,
                labels={"period_key": "Month", "units": "Reported units"},
            )
        )
    with b:
        st.subheader("National road-safety trend")
        frame = q.accidents("Pakistan")
        chart(
            px.line(
                frame,
                x="fiscal_year",
                y=["accidents", "killed", "injured"],
                color_discrete_sequence=COLORS,
                labels={"fiscal_year": "Fiscal year", "value": "Reported count"},
            )
        )
    st.subheader("Coverage and interpretation")
    st.markdown(
        "**Market:** official PAMA workbook, July 2007–June 2026. **Accidents:** historical republication plus the official PBS annual table. **Registrations:** Punjab stock up to 2021. **Listings and reviews:** historical public datasets; collection dates are unavailable where the sources omit them."
    )
    st.info(
        "Use the market and safety pages together for context. The data does not link individual listings or car models to accidents."
    )


def vehicle_market():
    categories = q.query(
        "SELECT DISTINCT category FROM vw_market_monthly ORDER BY 1"
    ).category.tolist()
    category = st.selectbox(
        "Vehicle category", categories, index=categories.index("PASSENGER CARS")
    )
    years = st.slider("Calendar years", 2007, 2026, (2007, 2026))
    frame = q.market(*years, category=category)
    metrics(
        [
            (
                "Reported sales units",
                fmt(q.observed_sum(frame.loc[frame.measure == "Sales", "units"])),
            ),
            (
                "Reported production units",
                fmt(q.observed_sum(frame.loc[frame.measure == "Production", "units"])),
            ),
            ("Months present", fmt(frame.period_key.nunique())),
            ("Unreported monthly values", fmt(frame.units.isna().sum())),
        ]
    )
    st.caption(
        "PAMA reporting coverage, not the entire Pakistani vehicle market. Dashes and blank cells remain unreported. Combined model groups remain combined."
    )
    trend = frame.groupby(["period_key", "measure"], as_index=False).units.sum(
        min_count=1
    )
    chart(
        px.line(
            trend,
            x="period_key",
            y="units",
            color="measure",
            color_discrete_sequence=COLORS,
            labels={"period_key": "Month", "units": "Units"},
        )
    )
    leaders = (
        frame[frame.measure == "Sales"]
        .groupby("model", as_index=False)
        .units.sum(min_count=1)
        .sort_values("units", ascending=False)
        .head(15)
    )
    chart(
        px.bar(
            leaders,
            x="units",
            y="model",
            orientation="h",
            color_discrete_sequence=COLORS,
            labels={"model": "Reported model / group", "units": "Sales units"},
        )
    )
    table(frame, "market_filtered")


def used_listings():
    names = {
        LISTING_SOURCES[0]: "Used-car dataset · observation date unavailable",
        LISTING_SOURCES[1]: "Detailed listings · source update dates",
    }
    source = st.selectbox("Listing dataset", LISTING_SOURCES, format_func=names.get)
    makes = q.query(
        "SELECT DISTINCT make FROM vw_listings WHERE source_key=? ORDER BY 1", (source,)
    ).make.tolist()
    make = st.selectbox("Make", ["All makes"] + makes)
    frame = q.listings(source, None if make == "All makes" else make)
    metrics(
        [
            ("Listing records", fmt(len(frame))),
            ("Median asking price (PKR)", fmt(frame.asking_price_pkr.median())),
            ("Median mileage (km)", fmt(frame.mileage_km.median())),
            ("Missing asking price", fmt(frame.asking_price_pkr.isna().sum())),
        ]
    )
    st.caption(
        "Historical listings. Registration city is not necessarily seller location. Model year is not the listing date. Exact repeated content is excluded; cross-source identity cannot be verified, so sources are analyzed separately."
    )
    valid = frame.dropna(subset=["asking_price_pkr"])
    if not valid.empty:
        chart(
            px.histogram(
                valid,
                x="asking_price_pkr",
                nbins=50,
                color_discrete_sequence=COLORS,
                labels={"asking_price_pkr": "Asking price (PKR)"},
                log_y=True,
            )
        )
        grouped = (
            valid.groupby("make")
            .asking_price_pkr.agg(["median", "count"])
            .reset_index()
            .sort_values("count", ascending=False)
            .head(12)
        )
        chart(
            px.bar(
                grouped,
                x="make",
                y="median",
                color_discrete_sequence=COLORS,
                hover_data=["count"],
                labels={"median": "Median asking price (PKR)", "make": "Make"},
            )
        )
    table(
        frame[
            [
                "source_row",
                "title",
                "make",
                "model",
                "model_year",
                "registered_city",
                "asking_price_pkr",
                "mileage_km",
                "fuel",
                "transmission",
                "updated_date",
            ]
        ],
        "listings_filtered",
    )


def rawalpindi_calls():
    from pakistan.rawalpindi import VEHICLES

    st.caption("Rawalpindi district · January 2020 to July 2023. Each emergency number and call timestamp pair counts once. The 2023 data cover seven months.")
    calls = q.query("SELECT * FROM vw_rawalpindi_calls")
    a, b, c = st.columns(3)
    year = a.selectbox("Year", ["All", *sorted(calls.year.unique())])
    cause = b.selectbox("Reported cause", ["All", *sorted(calls.cause.unique())])
    vehicle = c.selectbox("Vehicle involved", ["All", *VEHICLES.values()])
    if year != "All":
        calls = calls[calls.year == year]
    if cause != "All":
        calls = calls[calls.cause == cause]
    if vehicle != "All":
        calls = calls[calls[vehicle.lower()] > 0]
    metrics([("Emergency calls", fmt(len(calls))), ("Patient records", fmt(calls.patient_rows.sum())),
             ("Calls involving cars", fmt((calls.cars > 0).sum())),
             ("Calls with a fatal record", fmt(calls.any_fatal.sum()))])
    st.caption("A call can involve several vehicle types. The records do not identify which vehicle had a fault or its make and model. A single fatal record flags the whole call.")
    if calls.empty:
        st.info("No calls match this selection.")
        return
    left, right = st.columns(2)
    with left:
        counts = calls.groupby("cause").size().reset_index(name="Calls").sort_values("Calls")
        chart(px.bar(counts, x="Calls", y="cause", orientation="h", text_auto=True,
                     title="Reported causes", labels={"cause": ""}))
    with right:
        months = calls.groupby("period_key").size().reset_index(name="Calls")
        chart(px.line(months, x="period_key", y="Calls", markers=True,
                      title="Calls by month", labels={"period_key": "Month"}))
    st.subheader("Patient outcomes")
    patients = q.query("""SELECT emergency_number,call_time,injury_type,patient_status
                           FROM Fact_Rawalpindi""").merge(
        calls[["emergency_number","call_time"]], validate="many_to_one")
    table(patients.groupby(["injury_type","patient_status"], dropna=False).size()
          .reset_index(name="Patient rows").sort_values("Patient rows", ascending=False),
          "rawalpindi_patient_outcomes")
    st.subheader("Emergency call details")
    table(calls, "rawalpindi_calls")


def road_safety():
    regions = q.query(
        "SELECT DISTINCT region FROM vw_accidents ORDER BY 1"
    ).region.tolist()
    region = st.selectbox(
        "Reporting geography", regions, index=regions.index("Pakistan")
    )
    frame = q.accidents(region)
    available = frame.fiscal_year.tolist()
    selected = st.multiselect("Fiscal years", available, default=available)
    frame = frame[frame.fiscal_year.isin(selected)]
    metrics(
        [
            ("Reported accidents", fmt(q.observed_sum(frame.accidents))),
            ("Persons killed", fmt(q.observed_sum(frame.killed))),
            ("Persons injured", fmt(q.observed_sum(frame.injured))),
            (
                "Fatal accident share",
                fmt(q.fatal_share(frame), 1) + "%"
                if q.fatal_share(frame) is not None
                else "N/A",
            ),
        ]
    )
    st.caption(
        "Fiscal years run July–June. Police-reported counts are not estimates of all crashes. National totals and provinces are never added together. PBS includes Islamabad from FY 2012–13."
    )
    if not frame.empty:
        chart(
            px.bar(
                frame,
                x="fiscal_year",
                y=["fatal_accidents", "nonfatal_accidents"],
                color_discrete_sequence=COLORS,
                labels={"fiscal_year": "Fiscal year", "value": "Accidents"},
            )
        )
    st.info(
        "Some source totals do not equal fatal + nonfatal counts. Original values are preserved and discrepancies are listed under Sources & quality."
    )
    table(
        frame[
            [
                "region",
                "fiscal_year",
                "accidents",
                "fatal_accidents",
                "nonfatal_accidents",
                "killed",
                "injured",
                "vehicles_involved",
                "source_key",
            ]
        ],
        "accidents_filtered",
    )


def regional_context():
    tab1, tab2, tab3 = st.tabs(
        ["Vehicle registrations", "Published district indicators", "Rescue 1122"]
    )
    with tab1:
        st.caption(
            "Punjab registration stock up to 2021. Districts, divisions and the provincial total are separate levels. Registration stock is not annual vehicle sales."
        )
        frame = q.query(
            "SELECT * FROM vw_registration_stock WHERE geography_level='district'"
        )
        cats = sorted(frame.category.unique())
        category = st.selectbox(
            "Registration category", cats, index=cats.index("Total")
        )
        frame = frame[frame.category == category].sort_values(
            "registered_vehicles", ascending=False
        )
        chart(
            px.bar(
                frame,
                x="region",
                y="registered_vehicles",
                color_discrete_sequence=COLORS,
                labels={
                    "registered_vehicles": "Registered vehicles",
                    "region": "District",
                },
            )
        )
        table(
            frame[["region", "category", "registered_vehicles", "reporting_period"]],
            "registrations_districts",
        )
    with tab2:
        st.caption(
            "Published ratios for 2011 and 2019. These ratios are displayed as published, never summed or recomputed with the unrelated 2021 registration stock."
        )
        frame = q.query(
            "SELECT g.name district,p.year,f.indicator,f.value FROM Fact_District_Indicators f JOIN Dim_Geography g USING(geography_key) JOIN Dim_Period p USING(period_key)"
        )
        indicator = st.selectbox(
            "Published indicator", sorted(frame.indicator.unique())
        )
        frame = frame[frame.indicator == indicator]
        chart(
            px.bar(
                frame,
                x="district",
                y="value",
                color=frame.year.astype(str),
                barmode="group",
                color_discrete_sequence=COLORS,
                labels={"value": indicator, "color": "Year"},
            )
        )
        table(frame, "district_indicators")
    with tab3:
        frame = q.query(
            "SELECT g.name district,p.label reporting_period,f.road_accidents,f.emergency_calls,f.patients_rescued FROM Fact_Rescue_Snapshot f JOIN Dim_Geography g USING(geography_key) JOIN Dim_Period p USING(period_key) ORDER BY road_accidents DESC"
        )
        st.caption(
            "Cumulative operational totals: "
            + str(frame.reporting_period.iloc[0])
            + ". These overlap other accident reporting systems and are not added to PBS counts."
        )
        chart(
            px.bar(
                frame, x="district", y="road_accidents", color_discrete_sequence=COLORS
            )
        )
        table(frame, "rescue_cumulative")


def reviews():
    frame = q.query(
        "SELECT v.make,v.model,v.model_year,f.style,f.comfort,f.fuel_economy,f.performance,f.value_for_money,f.review_text FROM Fact_Reviews f JOIN Dim_Vehicle v USING(vehicle_key)"
    )
    make = st.selectbox("Reviewed make", ["All makes"] + sorted(frame.make.unique()))
    if make != "All makes":
        frame = frame[frame.make == make]
    st.caption(
        "Self-selected owner ratings on a 1–5 scale. These are opinions, not verified safety complaints or defect rates. Source collection dates are unavailable."
    )
    scores = (
        frame[["style", "comfort", "fuel_economy", "performance", "value_for_money"]]
        .mean()
        .reset_index()
    )
    scores.columns = ["Rating", "Mean score"]
    chart(
        px.bar(
            scores,
            x="Rating",
            y="Mean score",
            range_y=[0, 5],
            color_discrete_sequence=COLORS,
        )
    )
    table(frame, "owner_reviews")


def context():
    st.caption(
        "National context aligned to July–June fiscal years. No model-level accident linkage or causal claim is made. Sales are a flow; they are not the vehicle fleet denominator."
    )
    frame = q.query("SELECT * FROM vw_national_fiscal_context ORDER BY year")
    metrics(
        [
            ("Fiscal years compared", fmt(len(frame))),
            ("Years with 12 sales months", fmt((frame.sales_months == 12).sum())),
        ]
    )
    a, b = st.columns(2)
    with a:
        chart(
            px.line(
                frame,
                x="fiscal_year",
                y="sales_units",
                markers=True,
                color_discrete_sequence=COLORS,
                labels={
                    "sales_units": "PAMA reported sales",
                    "fiscal_year": "Fiscal year",
                },
            )
        )
    with b:
        chart(
            px.line(
                frame,
                x="fiscal_year",
                y="accidents",
                markers=True,
                color_discrete_sequence=[COLORS[1]],
                labels={
                    "accidents": "PBS reported accidents",
                    "fiscal_year": "Fiscal year",
                },
            )
        )
    st.info(
        "Accidents per registered vehicle is unavailable: the loaded registration stock and accident series do not provide matching annual exposure periods. Sales-month coverage does not guarantee that every manufacturer reported."
    )
    table(frame, "national_fiscal_context")


def sources_quality():
    report = json.loads(
        q.query(
            "SELECT validation_json FROM ETL_Execution_Log ORDER BY completed_at DESC LIMIT 1"
        ).iloc[0, 0]
    )
    metrics(
        [
            ("Foreign-key orphans", fmt(report["foreign_key_orphans"])),
            ("Duplicate market grains", fmt(report["duplicate_market_grains"])),
            ("Recorded quality issues", fmt(sum(report["issues_by_type"].values()))),
        ]
    )
    st.subheader("Dataset provenance")
    st.caption(
        "Download timestamps describe retrieval, not the original observation date. Missing source licenses remain explicitly unspecified. The republished PAMA resource is archived for comparison; market facts use the official workbook."
    )
    table(
        q.query(
            "SELECT title,source_url,publisher_url,license,downloaded_at,raw_rows,sha256 FROM Source_Registry"
        ),
        "source_registry",
    )
    st.subheader("Coverage by fact table")
    table(
        pd.DataFrame(
            [{"Fact table": k, "Rows": v} for k, v in report["counts"].items()]
        ),
        "fact_counts",
    )
    st.subheader("Quality findings")
    table(
        q.query(
            "SELECT issue_type,COUNT(*) records FROM Data_Quality_Issues GROUP BY issue_type"
        ),
        "quality_summary",
    )
    with st.expander("Inspect all recorded issues"):
        table(
            q.query(
                "SELECT source_key,source_row,issue_type,details FROM Data_Quality_Issues"
            ),
            "quality_details",
        )


def synthetic_scenarios():
    st.warning("SYNTHETIC DEMONSTRATION — These are generated scenarios, not actual crashes. No model safety ranking or causal conclusion is supported.")
    st.caption("Real historical Pakistan listing profiles and advertised features are referenced. Fatal/nonfatal scenario outcomes are sampled using the latest internally consistent PBS national accident mix. Faults and vehicle links remain arbitrary and independent; these are not estimated vehicle risks. Missing features mean unknown, not absent.")
    basis = q.query("SELECT c.*,a.fiscal_year,a.source_key FROM Scenario_Calibration c JOIN vw_accidents a USING(accident_key)")
    st.subheader("Observed basis for the simulation")
    table(basis, "scenario_calibration")
    st.caption("Only fatal/nonfatal proportions are calibrated. The inconsistent 2022–23 source total is excluded. No minor/serious injury split is invented.")
    with st.expander("Real owner-review topic evidence"):
        st.caption("Keyword matches include praise, complaints and negation. These are topic mentions, not verified defects. They are not used as crash probabilities or matched to individual crash scenarios.")
        table(q.query("SELECT * FROM vw_review_topic_evidence ORDER BY review_key,topic"), "owner_review_topic_evidence")
    frame = q.query("SELECT * FROM vw_synthetic_vehicle_safety ORDER BY scenario_id")
    faults = st.multiselect("Simulated mechanical fault", sorted(frame.mechanical_fault.unique()))
    if faults:
        frame = frame[frame.mechanical_fault.isin(faults)]
    metrics([
        ("Synthetic scenarios", fmt(len(frame))),
        ("Referenced listing profiles", fmt(frame.listing_key.nunique())),
        ("Median reference asking price (PKR)", fmt(frame.reference_asking_price_pkr.median())),
    ])
    if frame.empty:
        st.info("No scenarios match these filters.")
        return
    counts = frame.groupby(["mechanical_fault", "severity"]).size().reset_index(name="scenarios")
    chart(px.bar(counts, x="mechanical_fault", y="scenarios", color="severity",
                 title="Generated outcomes by assigned fault — synthetic only"))
    st.caption("Price describes the historical market profile, not accident damage, insurance loss or the value of an actual crashed vehicle.")
    table(frame, "SYNTHETIC_vehicle_safety_scenarios")


def main():
    st.set_page_config(
        page_title="Pakistan Automotive Intelligence", page_icon="🇵🇰", layout="wide"
    )
    st.markdown(
        """<style>
      .stApp {background:#f5f7f6} [data-testid="stSidebar"] {background:#e7eeeb}
      h1,h2,h3 {color:#153e35} [data-testid="stMetric"] {background:white;padding:18px;border-radius:10px;border-top:3px solid #137c66}
      .block-container {padding-top:2rem;max-width:1500px}
    </style>""",
        unsafe_allow_html=True,
    )
    st.sidebar.title("Pakistan\nAutomotive Intelligence")
    st.sidebar.caption("Market · Road safety · Regional context")
    page = st.sidebar.radio("Workspace", PAGES)
    st.sidebar.divider()
    st.sidebar.caption(
        "Historical public datasets. Filters apply within each workspace."
    )
    if not DB.exists():
        st.title("Pakistan Automotive Intelligence")
        st.info("Build the warehouse first: python -m pakistan.run")
        st.stop()
    st.title(page)
    st.caption("PAKISTAN AUTOMOTIVE MARKET & ROAD SAFETY INTELLIGENCE")
    dict(
        zip(
            PAGES,
            [
                overview,
                vehicle_market,
                used_listings,
                rawalpindi_calls,
                road_safety,
                regional_context,
                reviews,
                context,
                sources_quality,
                synthetic_scenarios,
            ],
        )
    )[page]()
    st.divider()
    st.caption(
        "Sources: PAMA · Pakistan Bureau of Statistics · Punjab Bureau of Statistics · Rescue 1122 · Open Data Pakistan. Read-only warehouse access."
    )


if __name__ == "__main__":
    main()
