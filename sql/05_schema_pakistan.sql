PRAGMA foreign_keys=ON;
CREATE TABLE Source_Registry (
 source_key TEXT PRIMARY KEY, title TEXT NOT NULL, source_url TEXT NOT NULL,
 publisher_url TEXT, license TEXT NOT NULL, downloaded_at TEXT NOT NULL,
 sha256 TEXT NOT NULL, local_file TEXT NOT NULL, raw_rows INTEGER, notes TEXT
);
CREATE TABLE Dim_Period (
 period_key TEXT PRIMARY KEY, label TEXT NOT NULL, start_date TEXT, end_date TEXT,
 year INTEGER, grain TEXT NOT NULL CHECK(grain IN ('month','fiscal_year','year','snapshot','unknown'))
);
CREATE TABLE Dim_Geography (
 geography_key INTEGER PRIMARY KEY, name TEXT NOT NULL, level TEXT NOT NULL,
 province TEXT, UNIQUE(name,level)
);
CREATE TABLE Dim_Vehicle (
 vehicle_key INTEGER PRIMARY KEY, make TEXT NOT NULL, model TEXT NOT NULL,
 model_year INTEGER NOT NULL DEFAULT -1, category TEXT NOT NULL,
 UNIQUE(make,model,model_year,category)
);
CREATE TABLE Fact_Market (
 market_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 source_row TEXT NOT NULL, period_key TEXT NOT NULL REFERENCES Dim_Period,
 vehicle_key INTEGER NOT NULL REFERENCES Dim_Vehicle,
 measure TEXT NOT NULL CHECK(measure IN ('Production','Sales')),
 units INTEGER CHECK(units>=0), classification TEXT, UNIQUE(source_key,source_row)
);
CREATE TABLE Fact_Listings (
 listing_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 source_row TEXT NOT NULL, vehicle_key INTEGER NOT NULL REFERENCES Dim_Vehicle,
 geography_key INTEGER NOT NULL REFERENCES Dim_Geography,
 period_key TEXT NOT NULL REFERENCES Dim_Period, asking_price_pkr REAL CHECK(asking_price_pkr>0),
 mileage_km REAL CHECK(mileage_km>=0), fuel TEXT, transmission TEXT, engine_cc INTEGER,
 condition TEXT, title TEXT, updated_date TEXT, content_hash TEXT NOT NULL,
 UNIQUE(source_key,source_row)
);
CREATE TABLE Fact_Reviews (
 review_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 source_row TEXT NOT NULL, vehicle_key INTEGER NOT NULL REFERENCES Dim_Vehicle,
 style REAL, comfort REAL, fuel_economy REAL, performance REAL, value_for_money REAL,
 review_text TEXT, UNIQUE(source_key,source_row)
);
CREATE TABLE Fact_Accidents (
 accident_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 source_row TEXT NOT NULL, period_key TEXT NOT NULL REFERENCES Dim_Period,
 geography_key INTEGER NOT NULL REFERENCES Dim_Geography,
 accidents INTEGER CHECK(accidents>=0), fatal_accidents INTEGER, nonfatal_accidents INTEGER,
 killed INTEGER, injured INTEGER, vehicles_involved INTEGER,
 is_canonical INTEGER NOT NULL CHECK(is_canonical IN (0,1)),
 UNIQUE(source_key,period_key,geography_key)
);
CREATE UNIQUE INDEX canonical_accident ON Fact_Accidents(period_key,geography_key) WHERE is_canonical=1;
CREATE TABLE Fact_Registrations (
 registration_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 source_row TEXT NOT NULL, period_key TEXT NOT NULL REFERENCES Dim_Period,
 geography_key INTEGER NOT NULL REFERENCES Dim_Geography, category TEXT NOT NULL,
 registered_vehicles INTEGER, UNIQUE(source_key,source_row,category)
);
CREATE TABLE Fact_District_Indicators (
 indicator_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 source_row TEXT NOT NULL, period_key TEXT NOT NULL REFERENCES Dim_Period,
 geography_key INTEGER NOT NULL REFERENCES Dim_Geography, indicator TEXT NOT NULL,
 value REAL, UNIQUE(source_key,source_row)
);
CREATE TABLE Fact_Rescue_Snapshot (
 rescue_key INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 geography_key INTEGER NOT NULL REFERENCES Dim_Geography,
 period_key TEXT NOT NULL REFERENCES Dim_Period,
 road_accidents INTEGER, emergency_calls INTEGER, patients_rescued INTEGER,
 UNIQUE(source_key,geography_key,period_key)
);
CREATE TABLE Data_Quality_Issues (
 issue_key INTEGER PRIMARY KEY, source_key TEXT REFERENCES Source_Registry,
 source_row TEXT, issue_type TEXT NOT NULL, details TEXT NOT NULL
);
CREATE TABLE ETL_Execution_Log (
 run_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, completed_at TEXT NOT NULL,
 status TEXT NOT NULL, fact_rows INTEGER NOT NULL, validation_json TEXT NOT NULL
);
CREATE INDEX listing_vehicle ON Fact_Listings(vehicle_key);
CREATE INDEX listing_source ON Fact_Listings(source_key);
CREATE INDEX market_period ON Fact_Market(period_key);
CREATE TABLE Market_Source_Totals (
 source_row TEXT PRIMARY KEY, period_key TEXT REFERENCES Dim_Period,
 category TEXT, label TEXT, measure TEXT, units INTEGER
);
CREATE VIEW vw_market_monthly AS
 SELECT p.period_key,p.start_date,p.year,v.make,v.model,v.category,f.measure,f.units,f.source_key
 FROM Fact_Market f JOIN Dim_Period p USING(period_key) JOIN Dim_Vehicle v USING(vehicle_key);
CREATE VIEW vw_listings AS
 SELECT f.*,v.make,v.model,v.model_year,g.name AS registered_city
 FROM Fact_Listings f JOIN Dim_Vehicle v USING(vehicle_key) JOIN Dim_Geography g USING(geography_key);
CREATE VIEW vw_accidents AS
 SELECT f.*,p.label AS fiscal_year,p.year,g.name AS region,g.level AS geography_level
 FROM Fact_Accidents f JOIN Dim_Period p USING(period_key) JOIN Dim_Geography g USING(geography_key)
 WHERE is_canonical=1;
CREATE VIEW vw_registration_stock AS
 SELECT f.*,g.name AS region,g.level AS geography_level,p.label AS reporting_period
 FROM Fact_Registrations f JOIN Dim_Geography g USING(geography_key) JOIN Dim_Period p USING(period_key);
CREATE VIEW vw_national_fiscal_context AS
 WITH market AS (
  SELECT CAST(substr(p.start_date,1,4) AS INTEGER) - CASE WHEN CAST(substr(p.start_date,6,2) AS INTEGER)<7 THEN 1 ELSE 0 END AS fy_start,
    SUM(CASE WHEN f.measure='Sales' THEN f.units END) AS sales_units,
    SUM(CASE WHEN f.measure='Production' THEN f.units END) AS production_units,
    COUNT(DISTINCT CASE WHEN f.measure='Sales' THEN f.period_key END) AS sales_months
  FROM Fact_Market f JOIN Dim_Period p USING(period_key) GROUP BY fy_start
 )
 SELECT a.fiscal_year,a.year,a.accidents,a.killed,a.injured,m.sales_units,m.production_units,m.sales_months
 FROM vw_accidents a LEFT JOIN market m ON m.fy_start=a.year
 WHERE a.region='Pakistan';

-- Advertised features are source claims; absence is not evidence of absence.
CREATE TABLE Listing_Features (
 listing_key INTEGER NOT NULL REFERENCES Fact_Listings,
 feature TEXT NOT NULL, provenance TEXT NOT NULL DEFAULT 'source_listing_claim',
 PRIMARY KEY(listing_key,feature)
);
CREATE TABLE Synthetic_Crash_Scenarios (
 scenario_id TEXT PRIMARY KEY,
 listing_key INTEGER NOT NULL REFERENCES Fact_Listings,
 mechanical_fault TEXT NOT NULL, severity TEXT NOT NULL,
 is_synthetic INTEGER NOT NULL CHECK(is_synthetic=1),
 generation_method TEXT NOT NULL
);
CREATE VIEW vw_synthetic_vehicle_safety AS
 SELECT s.*,l.make,l.model,l.model_year,l.asking_price_pkr AS reference_asking_price_pkr,
 l.mileage_km,l.fuel,l.transmission,l.engine_cc,l.source_key,l.source_row,
 'Historical listing asking price; not crashed vehicle value' AS price_provenance,
 'Generated fault and severity; profile reference is not an observed crash link' AS linkage_provenance,
 (SELECT group_concat(feature, '; ') FROM Listing_Features f WHERE f.listing_key=l.listing_key) AS advertised_features
 FROM Synthetic_Crash_Scenarios s JOIN vw_listings l USING(listing_key);
CREATE TABLE Review_Topic_Evidence (
 review_key INTEGER NOT NULL REFERENCES Fact_Reviews,
 topic TEXT NOT NULL, excerpt TEXT NOT NULL, extraction_method TEXT NOT NULL,
 PRIMARY KEY(review_key,topic)
);
CREATE VIEW vw_review_topic_evidence AS
 SELECT e.*,v.make,v.model,v.model_year,r.source_key,r.source_row,
 s.source_url, 'Owner statement; not verified mechanical failure or crash evidence' AS evidence_status
 FROM Review_Topic_Evidence e JOIN Fact_Reviews r USING(review_key)
 JOIN Dim_Vehicle v USING(vehicle_key) JOIN Source_Registry s USING(source_key);
CREATE TABLE Scenario_Calibration (
 calibration_id TEXT PRIMARY KEY,
 accident_key INTEGER NOT NULL REFERENCES Fact_Accidents,
 fatal_count INTEGER NOT NULL, nonfatal_count INTEGER NOT NULL,
 fatal_probability REAL NOT NULL, method TEXT NOT NULL
);

CREATE TABLE Fact_Rawalpindi (
 source_row INTEGER PRIMARY KEY, source_key TEXT NOT NULL REFERENCES Source_Registry,
 period_key TEXT NOT NULL REFERENCES Dim_Period,
 emergency_number TEXT NOT NULL, year INTEGER, month INTEGER, day_of_month INTEGER,
 weekday TEXT, weekday_type TEXT, time_band TEXT, season TEXT, light TEXT,
 call_time TEXT NOT NULL, weather TEXT, reported_patients INTEGER, gender TEXT,
 age_range TEXT, response_time REAL, education TEXT, accident_class TEXT NOT NULL,
 injury_type TEXT, cause TEXT NOT NULL, patient_status TEXT,
 bicycles INTEGER, bikes INTEGER, buses INTEGER, cars INTEGER, carts INTEGER,
 rickshaws INTEGER, tractors INTEGER, trains INTEGER, trucks INTEGER, vans INTEGER, other INTEGER
);
CREATE INDEX rawalpindi_call ON Fact_Rawalpindi(emergency_number,call_time);
CREATE VIEW vw_rawalpindi_calls AS
 SELECT f.source_row,f.emergency_number,f.call_time,f.period_key,f.year,f.month,f.weather,f.light,f.cause,f.bicycles,f.bikes,f.buses,f.cars,f.carts,f.rickshaws,f.tractors,f.trains,f.trucks,f.vans,f.other,g.patient_rows,g.any_fatal
 FROM Fact_Rawalpindi f JOIN (
    SELECT MIN(source_row) source_row, COUNT(*) patient_rows,
           MAX(accident_class='Fatal') any_fatal
    FROM Fact_Rawalpindi GROUP BY emergency_number,call_time
 ) g USING(source_row);
