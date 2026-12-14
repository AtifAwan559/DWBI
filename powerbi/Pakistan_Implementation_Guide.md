# Pakistan Power BI implementation

Run `python -m pakistan.export`. Import the full CSVs in `data/pakistan/exports/`; row counts and checksums are in `export_manifest.json`. No Power BI Desktop file is generated in this Linux environment.

## Model

Import Dim_Period, Dim_Geography, Dim_Vehicle and Source_Registry. Create one-to-many, single-direction relationships from their keys to each applicable fact. Import **vw_accidents instead of Fact_Accidents** for the default safety report, so historical source editions cannot double-count observations. Do not also import joined detail views as competing facts.

Keep source dates and periods as text/explicit keys during import; set source_row to text. Sales and accidents use different period grains. For the cross-domain page use `vw_national_fiscal_context` as its own aggregate table, or reproduce its fiscal grouping before relating the results. Do not join calendar-year sales to fiscal-year accidents.

The default listing page must select exactly one source_key. The registration page must select exactly one geography_level and either Total or individual vehicle categories. Rescue snapshots and published ratios use separate visuals. Never connect vehicle model filters to accident facts.

## Measures

```dax
Reported Sales =
CALCULATE(SUM(Fact_Market[units]), Fact_Market[measure] = "Sales")

Reported Production =
CALCULATE(SUM(Fact_Market[units]), Fact_Market[measure] = "Production")

Listing Records = COUNTROWS(Fact_Listings)

Median Asking Price PKR = MEDIAN(Fact_Listings[asking_price_pkr])

Reported Accidents =
IF(HASONEVALUE(Dim_Geography[geography_key]), SUM(vw_accidents[accidents]), BLANK())

Fatal Accident Share =
IF(HASONEVALUE(Dim_Geography[geography_key]),
   DIVIDE(SUM(vw_accidents[fatal_accidents]), SUM(vw_accidents[accidents])), BLANK())

Persons Killed =
IF(HASONEVALUE(Dim_Geography[geography_key]), SUM(vw_accidents[killed]), BLANK())
```

Format Fatal Accident Share as a percentage; do not multiply that DAX measure by 100. Use geography slicers from Dim_Geography, not the text column in the view, for these guarded measures. Empty input stays blank, not zero.

## Suggested report pages

1. Market: calendar-month trend by category, production/sales, reported model groups.
2. Listings: historical asking-price distributions, selected source, make, registration city, model year.
3. Safety: one region, fiscal year, fatalities/injuries, fatal/nonfatal split.
4. Regional context: Punjab registrations, published 2011/2019 ratios, separate Rescue cumulative activity.
5. Sources and quality: source URL, retrieval time, licenses, source coverage and quality issue counts.

Validate KPI totals against the Streamlit pages for identical source/period/geography filters before presenting the Power BI report. These DAX formulas are supplied for implementation; they have not been executed in Power BI Desktop.
