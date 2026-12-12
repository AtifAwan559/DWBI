# Power BI Implementation Guide: Automotive Safety Intelligence Dashboard

**Project Authority:** University Proposal Specification  
**Architecture:** Dimensional Star Schema on NHTSA Safety Intelligence Data Warehouse  
**Target Tool:** Microsoft Power BI Desktop / Power BI Service  
**Data Directory:** `powerbi/exported_views/`

---

## 1. Dimensional Model & Relationship Topology

Import the curated CSV files located in `powerbi/exported_views/` into Power BI Desktop via **Get Data -> Text/CSV**. Check `export_manifest.json` for each file's exact scope:
- **Full analytical views** (`powerbi_executive_kpis.csv`, `powerbi_component_severity.csv`, `powerbi_geographic_summary.csv`, `powerbi_temporal_trends.csv`, `powerbi_recurring_defects.csv`, `powerbi_investigation_pipeline.csv`, `powerbi_investigation_analytics.csv`, `powerbi_communication_analysis.csv`) contain complete aggregated query outputs across the loaded warehouse and should be used for top-level Power BI KPI visuals.
- **Fact/sample CSVs** (`fact_complaints_sample.csv` [50k], `fact_recalls_sample.csv` [50k], `fact_investigations_sample.csv` [25k], `fact_communications_sample.csv` [25k], `fact_quarterly_sample.csv` [25k]) are deterministic row-limited extracts for schema modeling/prototyping and must **not** be summed as full-warehouse totals.

### Star Schema Relationships:
```
Dim_Date (1) ----------< (*) Fact_Complaints (date_key -> date_key)
Dim_Date (1) ----------< (*) Fact_Recalls (date_key -> recall_date_key)
Dim_Date (1) ----------< (*) Fact_Investigations (date_key -> open_date_key)

Dim_Vehicle (1) -------< (*) Fact_Complaints (vehicle_key -> vehicle_key)
Dim_Vehicle (1) -------< (*) Fact_Recalls (vehicle_key -> vehicle_key)
Dim_Vehicle (1) -------< (*) Fact_Investigations (vehicle_key -> vehicle_key)
Dim_Vehicle (1) -------< (*) Fact_Communications (vehicle_key -> vehicle_key)

Dim_Manufacturer (1) --< (*) Fact_Complaints (manufacturer_key -> manufacturer_key)
Dim_Manufacturer (1) --< (*) Fact_Recalls (manufacturer_key -> manufacturer_key)
Dim_Manufacturer (1) --< (*) Fact_Investigations (manufacturer_key -> manufacturer_key)
Dim_Manufacturer (1) --< (*) Fact_Communications (manufacturer_key -> manufacturer_key)

Dim_Component (1) -----< (*) Fact_Complaints (component_key -> component_key)
Dim_Component (1) -----< (*) Fact_Recalls (component_key -> component_key)
Dim_Component (1) -----< (*) Fact_Investigations (component_key -> component_key)

Dim_Geography (1) -----< (*) Fact_Complaints (geography_key -> geography_key)

Dim_ComplaintType (1) --< (*) Fact_Complaints (complaint_type_key -> complaint_type_key)
Dim_InvestigationStatus (1) --< (*) Fact_Investigations (investigation_status_key -> investigation_status_key)
Dim_CommunicationType (1) --< (*) Fact_Communications (communication_type_key -> communication_type_key)

-- Logical / Bridge Joins (campaign numbers repeat in Fact_Recalls, so model via a distinct Campaign bridge/dimension or Many-to-Many rather than Fact_Recalls on the 1-side):
Fact_Investigations (1) --< (*) Bridge_InvestigationRecall (investigation_key -> investigation_key)
Dim_Campaign_Bridge (1) --< (*) Fact_Recalls / Fact_Investigations / Fact_Recall_Quarterly (campno)
```

---

## 2. Four-Page Dashboard Implementation Blueprint

> **Academic Note:** Consumer complaints are field allegations, not confirmed defects, and complaint proportions are not vehicle failure rates. Affected recall unit figures are campaign-level maximum estimates, not unique vehicle counts.

### Page 1: Automotive Safety Command Center (Executive Overview)
- **Header:** Automotive Safety Intelligence Command Center — Executive KPI Cockpit
- **Slicers (Top Ribbon):**
  - Calendar Year Range (`Dim_Date[year]`, complaint coverage 2015–2024)
  - Manufacturer Group (`Dim_Manufacturer[normalized_mfr]`)
  - Vehicle Make (`Dim_Vehicle[make]`)
- **Top Metric Cards (KPI Ribbon — verified full-warehouse totals):**
  1. `Total Complaints`: **907,934** (core 2015–2024 period)
  2. `Crash-Flagged Reports`: **47,206** (`5.2%` complaint crash incidence)
  3. `Reported Injuries & Fatalities`: **41,041** Injuries, **2,494** Deaths
  4. `Distinct Recall Campaigns`: **30,465** campaigns (~1,391.8M campaign-max estimated units across **329,949** recall rows)
  5. `Distinct Investigation Cases`: **5,359** distinct NVS IDs (**154,502** investigation rows; **973** distinct OPEN NVS IDs)
  6. `Manufacturer Communications`: **1,806,153** TSB rows across source periods `2015-2019` and `2020-2024`
- **Visual 1 (Main Left):** Clustered Bar Chart: Top OEM Groups — Complaints vs Crash-Flagged Reports (`powerbi_executive_kpis.csv`).
- **Visual 2 (Main Right):** Donut Chart: Incidents by Safety System Category & Severity (`powerbi_component_severity.csv`).
- **Visual 3 (Bottom Left):** Line Chart: Annual Complaint & Crash-Flagged Report Trend (`powerbi_temporal_trends.csv`).
- **Visual 4 (Bottom Right):** Filled Map / Choropleth: Complaint Volume & Crash Density by US State (`powerbi_geographic_summary.csv`).

---

### Page 2: Complaint and Component Intelligence
- **Focus:** Granular consumer report analytics, component severity classification, and defect hotspot discovery.
- **Slicers:** System Category, Severity Tier (Critical, High, Moderate), Vehicle Make.
- **Visual 1 (Top Bar Chart):** Component Failure Severity Ranking sorted by Crash Rate % and Total Injuries.
- **Visual 2 (Scatter Plot):** Component Risk Matrix — X-Axis: Complaint Volume, Y-Axis: Crash Rate %, Bubble Size: Total Injuries.
- **Visual 3 (Matrix Table):** Recurring Vehicle Safety Hotspots — Columns: Make, Model, Model Year, Component, Total Complaints, Crashes, Fires, Injuries. Conditional formatting highlighting > 15% crash rate.
- **Visual 4 (Alert Card):** Early-Warning Anomaly Signals Table (`powerbi_safety_anomalies.csv`) with `safety_signal_type`, `urgency_tier`, and `explainable_rationale`.

---

### Page 3: Recall and Investigation Intelligence
- **Focus:** Regulatory enforcement lifecycle from field defect investigation to official recall remedies.
- **Slicers:** Investigation Status (Open vs Closed), Investigation Type (PE, EA, RQ), Safety Advisory Flag (Do Not Drive, Park Outside).
- **Visual 1 (Waterfall / Funnel):** Regulatory Lifecycle Funnel:
  1. Consumer Complaints -> 2. Defect Inquiries Opened -> 3. Engineering Analyses -> 4. Recalls Influenced by ODI -> 5. Final Remedies Completed.
- **Visual 2 (High-Hazard Table):** Urgent Safety Campaigns (Do Not Drive / Park Outside Fire Risks) with Campaign No, Make, Model, Defect Summary, Affected Fleet.
- **Visual 3 (Gauge / Gauge Chart):** Part 573 Recall Remedy Completion Rate % vs NHTSA Target (Target: 80%).
- **Visual 4 (Investigation Table):** Investigation-to-Recall Conversion Grid (`powerbi_investigation_pipeline.csv`) linking `nvs_id` to `campno` and resulting remedy.

---

### Page 4: Manufacturer Communication Intelligence (TSBs)
- **Focus:** Manufacturer Technical Service Bulletins, dealer advisories, and OEM quality responses.
- **Slicers:** Vehicle Make, Model Year Range, TSB Issue Period.
- **Visual 1 (Bar Chart):** Manufacturer Communication Volume by OEM (Ford, GM, Stellantis, Toyota, Tesla).
- **Visual 2 (Word Cloud / Bar Chart):** Most Frequent Technical Issue Keywords in TSB Summaries (e.g., *Transmission, Software, Sensor, Brake, Noise, Leak*).
- **Visual 3 (Cross-Domain Matrix):** Vehicles with Complaints AND Manufacturer Bulletins — Correlating field reports with internal manufacturer repair instructions.
- **Visual 4 (Detailed Table):** TSB Explorer — TSB ID, Make, Model, Model Year, Concise Repair Summary.

---

## 3. Power BI Color Palette & Theme
- **Background:** Clean White / Light Gray (`#F8F9FA`)
- **Primary Safety Alert (Critical):** Crimson Red (`#D90429` / `#EF233C`)
- **High Hazard / Warning:** Safety Amber / Orange (`#F77F00` / `#FCBF49`)
- **Regulatory / Verified:** Deep Navy Blue (`#003049` / `#1D3557`)
- **Accent / Metric Card:** Cool Slate (`#457B9D`)
- **Success / Completed:** Forest Green (`#2A9D8F`)
