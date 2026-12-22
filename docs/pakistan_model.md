# Pakistan warehouse model and KPI contracts

## Architecture

```mermaid
flowchart LR
    A[Official PAMA XLSX] --> D[Cached sources and SHA-256 manifest]
    B[PBS PDF and Rescue HTML] --> D
    C[Open Data Pakistan CKAN API] --> D
    D --> E[Python normalization and staging SQLite]
    E --> F[Source reconciliation and integrity gates]
    F --> G[Atomic warehouse publication]
    G --> H[Read-only Streamlit dashboard]
    G --> I[Full Power BI CSV exports]
```

Seven fact tables share three dimensions where compatible. `Source_Registry` is a provenance dimension linked to every fact. Facts are not joined at record level across unrelated domains.

| Table | Business grain | Dimensions | Important fields |
|---|---|---|---|
| Fact_Market | Original reported model/group, month, measure, category and classification | Period, Vehicle, Source | units; measure is Sales or Production; source_row is original sheet/cell |
| Fact_Listings | Retained source listing row | Vehicle, registration Geography, observed Period if present, Source | asking_price_pkr, mileage_km, engine_cc, fuel, transmission, content_hash |
| Fact_Reviews | Source review row | Vehicle, Source | Five nullable 1–5 ratings and review_text |
| Fact_Accidents | Region, fiscal year, source edition | Period, Geography, Source | accidents, fatal/nonfatal accidents, killed, injured, vehicles_involved, is_canonical |
| Fact_Registrations | Region/level, category, reporting year, source | Period, Geography, Source | registered_vehicles; stock, not a flow |
| Fact_District_Indicators | District, year, published ratio | Period, Geography, Source | indicator, value; non-additive |
| Fact_Rescue_Snapshot | District, cumulative reporting window, source | Period, Geography, Source | road_accidents, emergency_calls, patients_rescued |

`Dim_Period` explicitly distinguishes calendar months, fiscal years, calendar years, cumulative snapshots and unknown dates. Fiscal years start in July. The year column is the fiscal start year for fiscal periods. The registration source is labeled “up to 2021”; its year period is an organizing key, not proof of a precisely dated fleet census.

`Dim_Geography` separates country, province, territory, division, district and registration city. Identical text at different levels does not imply identical analytical meaning. Punjab province totals, division totals and district counts must never all be summed together.

`Dim_Vehicle` retains published model/group text and model year where available. Market facts use model_year=-1 because the workbook reports sales periods, not vehicle model years. A combined PAMA group such as Civic & City is never split into invented model volumes. Make is normalized from source labels; manufacturer/model classifications are not a verified VIN master.

## Analytical views

- `vw_market_monthly`: atomic monthly model/group measures, without source subtotals.
- `vw_listings`: listing details with vehicle and registration-city labels.
- `vw_accidents`: one canonical source edition per geography/fiscal period. The official PBS annual PDF wins over a republished historical row.
- `vw_registration_stock`: registration records with explicit geographic level.
- `vw_national_fiscal_context`: aggregate market facts to the fiscal year first, then join to the national accident series. No regional or model accident allocation.

## KPI rules

1. **Reported sales/production:** sum observed monthly units within one measure. Subtotals in `Market_Source_Totals` are controls, never extra facts. Missing source dashes remain NULL. A sum of observed values does not establish full market coverage.
2. **Asking prices:** use numeric PKR; one lac/lakh is 100,000 and one crore is 10,000,000. Missing, call-for-price and nonpositive entries remain NULL. These are asking prices, not transactions or current valuations.
3. **Listing counts:** count retained source rows, not unique physical vehicles. Exact repeated source content is excluded with an audit entry; identical advertisements may still represent different real cars. Sources remain selectable separately.
4. **Dates:** original listing update date is used where supplied. Download time and vehicle model year never substitute for observation date. Undated rows belong to UNKNOWN.
5. **Accidents:** select the canonical view and one geography. Country counts must not be added to provinces. FY footnote markers are removed from period identity while source files retain the original annotation.
6. **Fatal accident share:** sum fatal accidents / sum total accidents for the same selected rows, times 100. Do not average row percentages. This differs from deaths per accident and from fatality risk per vehicle.
7. **Registrations:** choose one geographic level and either Total or disjoint vehicle categories. Do not add Total to its categories or sum stock over time.
8. **Published district ratios:** show their exact indicator and source year. Never sum ratios or recompute them using unmatched 2021 vehicle stock.
9. **Rescue activity:** cumulative operational counts are separate from police accident counts. Overlapping cumulative snapshots cannot be summed.
10. **Owner reviews:** ratings reflect self-selected opinions; they do not establish defects, safety incidents, or a representative satisfaction survey.

## Quality and reproducibility

Every source has a URL, local snapshot, retrieval timestamp, license description and SHA-256 checksum. CKAN pagination checks the total and uniqueness of source IDs. API republications are labeled separately from primary publishers.

The official PAMA workbook includes 19 fiscal-year sheets. The loader discovers monthly column positions, preserves original sheet/cell references, excludes total rows from facts, and validates monthly category totals. It fails if those controls disagree or a required domain is empty. Schema/grain/integrity checks block publication. Recognized source inconsistencies are recorded rather than silently “corrected.”

Refresh uses a temporary SQLite file in the target filesystem followed by `os.replace`. Existing reader connections may finish against their original file; new queries open the current warehouse read-only. Success audit records are stored in each published build. Failed runs leave terminal errors and preserve the existing warehouse; the project does not maintain a separate durable failed-run history.

Exact snapshot reproduction requires the downloaded files and manifest. Refreshing remote URLs may retrieve revised data. The full-refresh approach does not retain slowly changing dimension history; source revisions should be archived separately when required.

## Known coverage limits

- PAMA covers its reported vehicle/model groups, not every sale or import in Pakistan.
- PBS primary annual data in this installed source ends at FY 2022–23. Source revisions in other publications may differ.
- Listing datasets are historical and lack stable cross-source IDs; one source has no observation dates.
- Safety facts have no model, component, recall-campaign or VIN linkage.
- PBS, registration, and Rescue reporting periods are not interchangeable. No unsupported per-vehicle accident risk metric is exposed.
- Several source reuse licenses are unspecified. Downloading them does not establish redistribution rights; retain provenance and attribution.

## Synthetic vehicle-safety teaching layer

Problem statement: Develop a Pakistan automotive data warehouse integrating vehicle market information and road accident data, supplemented with explicitly labelled synthetic scenarios to demonstrate analysis of vehicle characteristics, estimated prices, mechanical faults and accident severity.

`Listing_Features` preserves Feature_1–Feature_16 values from the real source listings. These are seller-advertised claims, not verified equipment specifications. Missing features are unknown, never a verified absence.

`Synthetic_Crash_Scenarios` contains 10,000 reproducible scenarios referencing real priced listing profiles. Version `pbs-severity-v2`, seed 20261215, samples profiles and five fault categories independently and uniformly. Severity is now Fatal or Nonfatal, sampled using the latest internally consistent canonical Pakistan national accident record: PBS FY2021–22, 4,331 fatal and 5,659 nonfatal out of 9,990 reported crashes. The implied fatal share is about 43.35% of those reported crashes, NOT the probability that a vehicle crashes. FY2022–23 is excluded from calibration because its component counts do not equal its published total. `Scenario_Calibration` preserves the source accident key, counts, probability and method. No unsupported minor/serious injury split is generated. This aggregate all-cause distribution is a teaching baseline, not an estimate specific to mechanical-fault accidents.

`Review_Topic_Evidence` and `vw_review_topic_evidence` extract braking, tyre, steering, engine and safety-equipment mentions from real Pakistan owner reviews. Each match retains its review key, original sentence, vehicle description, source row and source URL. Simple keyword extraction includes positive, negative and negated mentions; sentiment and truth are unknown. This is qualitative evidence for inspecting reported experiences, not a defect-rate dataset. Reviews do not set fault probabilities or link real vehicles to crashes. No actual crash date, location or victim is invented. Repeated profiles represent scenarios, not repeated real crashes.

`vw_synthetic_vehicle_safety` joins those scenarios to real make/model/year, mileage, fuel, transmission, engine capacity, historical asking price and advertised features. It retains source keys and explicit field provenance. The reference price is neither a transaction price nor a crashed vehicle valuation. The dashboard exposes this view only in **Synthetic safety scenarios**, with labelled downloads. Official accident views, real fact counts and national KPIs exclude it. This supports warehouse joins, filters and demonstration queries, not causal claims, safety rankings or validated predictive models.

Rebuild: `.venv/bin/python -m pakistan.run --offline`. Exports include `Synthetic_Crash_Scenarios.csv`, `Listing_Features.csv` and `vw_synthetic_vehicle_safety.csv`. Run `.venv/bin/python -m pakistan.bundle` to refresh the distributable snapshot.

## Rawalpindi crash causes

Fact_Rawalpindi preserves each patient row and links to the source and calendar month. The vw_rawalpindi_calls view groups by emergency number and call timestamp, using the first row for call attributes. This is a proxy for distinct calls. Any fatal label flags the call, including 140 mixed-label groups. Counts by vehicle type overlap. The 2023 data end in July. Keep these local records separate from national totals and simulated vehicle profiles. The file identifies vehicle categories only.
