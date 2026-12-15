# Current project status: Pakistan hybrid warehouse

The Pakistan project is now the default ETL and dashboard. The US/NHTSA code is preserved under the legacy profile.

## Installed results

- Downloaded resources: 10, with complete pagination and SHA-256 verification.
- Fact rows: 60,978 across seven fact tables.
- Canonical accident region/period records: 86; source editions remain available separately.
- PAMA category subtotal checks passed: 2,016.
- Foreign-key orphans: 0. Duplicate market business grains: 0. SQLite integrity: ok.
- Full table/view CSV exports: 19, with row counts and checksums.
- Dashboard: nine workspaces; automated interaction tests passed. Overview checked in a live browser; health endpoint returned ok.
- Test suite: 62 tests run successfully; one legacy US live-database class skipped because the US database is not installed.

## Known limits

Historical car listings are not current offers or completed sales. Accident data cannot support model-level safety rankings. Primary accident coverage ends at FY 2022–23; PAMA market coverage extends through June 2026. Published source inconsistencies are flagged in the quality table. Missing prices, dates and observations remain unavailable.

No live PakWheels scraping or paid third-party API is used. Some source reuse licenses are unspecified. PostgreSQL deployment, incremental loading, SCD2 and a compiled Power BI Desktop report are not part of this implementation.

## Start

```bash
.venv/bin/python -m streamlit run dashboard/app.py
```

Rebuild with `.venv/bin/python -m pakistan.run --offline`. See README.md, docs/pakistan_model.md and powerbi/Pakistan_Implementation_Guide.md for the current model and commands. Older reports under reports/ and AI_HANDOVER/ describe the legacy US dataset.

- Added 10,000 labelled synthetic vehicle-fault/severity scenarios linked to real Pakistan listings; PBS-calibrated fatal/nonfatal mix; faults and profile links remain independent simulations, not validated crash risks. Real fact counts and accident totals exclude them.
- Real advertised listing features now exported in Listing_Features. Full joined synthetic dataset is vw_synthetic_vehicle_safety.csv.

- Added traceable owner-review topic evidence and Scenario_Calibration provenance. Historical decision-support prototype, not a live real-time accident feed.
