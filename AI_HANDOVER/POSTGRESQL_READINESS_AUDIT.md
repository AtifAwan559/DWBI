# PostgreSQL Readiness and SQLite Migration Safety Audit

**Audit date:** 2026-12-01  
**Scope:** Read-only inspection of database selection/configuration, SQLite and PostgreSQL DDL/views, database-interacting ETL and analytics code, Power BI export paths, requirements, PostgreSQL-related project documentation, local PostgreSQL readiness, and the two prior audit reports.

**No database, SQL schema, migration, ETL, export, dashboard, or presentation code was executed. No PostgreSQL connection was attempted. No credentials or connection-string values are included in this report.**

## 1. Executive summary

**Final decision: NOT READY.**

The project has PostgreSQL DDL, PostgreSQL-specific view SQL, a connector branch, and a migration script, but those artifacts do not establish a safe or functioning PostgreSQL deployment. SQLite remains the configured operational database. No PostgreSQL installation, service, local listener, driver, or PostgreSQL `DATABASE_URL` was detected in the checked local environment.

Two independent implementation blockers were confirmed:

1. `sql/01_schema_postgres.sql` starts with `DROP SCHEMA IF EXISTS safety_dw CASCADE`; the migration executes and commits this DDL without checking or protecting existing target data.
2. The migration copies SQLite integer values directly into PostgreSQL boolean columns. The first table in migration order, `Dim_Date`, has `is_weekend` as SQLite `INTEGER` but PostgreSQL `BOOLEAN`; the migration supplies the SQLite integer values unchanged. This is an incompatibility likely to stop loading at the first table after the schema has already been created and committed.

Even after those blockers, the ETL pipeline still creates, rebuilds, and atomically swaps a SQLite file instead of using the backend connector. Streamlit and analytics use SQLite-style `?` parameter markers, and new PostgreSQL connections do not set the `safety_dw` schema search path. Power BI’s existing CSVs are snapshots of SQLite data; they do not automatically follow a database switch.

No migration or cutover should be attempted until the destructive DDL is made safe, type/dialect compatibility is addressed, ETL and consumer paths are adapted and tested, and a disposable PostgreSQL environment is available.

Evidence labels:

- **VERIFIED** — directly confirmed by source, requirements, reports, or safe local environment inspection.
- **PARTIALLY VERIFIED** — evidence exists but an important part was not exercised.
- **UNVERIFIED** — not checked.
- **FAILED** — a confirmed incompatibility or unsafe behavior exists in the implementation.

## 2. Current database architecture and selection

### Selection behavior

- **VERIFIED:** `config.py` builds `DATABASE_URL` from the process environment or `.env`; absent either, it defaults to a SQLite URL for `data/automotive_safety_dw.db`. It separately reads `SQLITE_DB_PATH`.
- **VERIFIED:** `config.is_postgres_configured()` recognizes a value beginning with `postgresql`.
- **VERIFIED:** `etl/db_connector.py:get_connection()` attempts PostgreSQL via `psycopg2`, then `psycopg` only if the former package is not importable. It does not fall back to SQLite when PostgreSQL is configured but unavailable; a connection or driver error is raised. Otherwise it opens the SQLite path and sets SQLite PRAGMAs.
- **VERIFIED:** The checked process environment and project `.env` contained no `DATABASE_URL`; `.env` was absent. The `.env.example` contains a SQLite URL template, not PostgreSQL connection settings. The currently selected project configuration therefore defaults to SQLite.
- **VERIFIED:** The PostgreSQL DDL creates a schema named `safety_dw`. This is a schema name, not a documented PostgreSQL database name. No target database name, role, host, port, SSL policy, or secret-management procedure is specified by project configuration/docs.
- **PARTIALLY VERIFIED:** `get_backend_status()` infers the backend from URL configuration and driver presence, not a successful connection. The app obtains a connection first, so this status helper is not a readiness test.

### Environment readiness

| Check | Result |
|---|---|
| `psql`, `postgres`, `pg_ctl`, `initdb`, `pg_config` on PATH | **VERIFIED absent** |
| Standard PostgreSQL Program Files directories | **VERIFIED absent** |
| PostgreSQL Windows service | **VERIFIED none discovered** |
| PostgreSQL process | **VERIFIED none discovered** |
| Local TCP port 5432 listener | **VERIFIED none detected** |
| Python `psycopg` / `psycopg2` in the selected Python environment | **VERIFIED absent** |
| SQLAlchemy / pandas / Streamlit in that environment | **VERIFIED present** |
| `DATABASE_URL` in the checked process environment or project `.env` | **VERIFIED absent; value was never printed** |
| PostgreSQL driver in `requirements.txt` | **VERIFIED absent** |
| Documented PostgreSQL database name / connection details | **VERIFIED absent** |

These checks establish that PostgreSQL is not locally discoverable through the inspected PATH, standard install locations, service/process inventory, and default local port. They do not prove that no remote PostgreSQL service exists. No remote or unknown database was contacted.

## 3. SQLite-specific behavior and backend coverage

### Database-facing code

| Area | Inspected implementation and PostgreSQL impact |
|---|---|
| `config.py` | SQLite file path and SQLite URL are defaults. Configuration itself has no PostgreSQL database/schema settings beyond accepting `DATABASE_URL`. |
| `etl/db_connector.py` | SQLite branch calls `sqlite3.connect`, enables foreign keys, sets `journal_mode=WAL`, `synchronous=NORMAL`, and cache size. These PRAGMAs are SQLite-specific. PostgreSQL branch does not set `search_path`, session read-only behavior, or a connection pool. |
| `etl/run_etl.py` | **SQLite-only:** directly creates a staging SQLite file, sets PRAGMAs, executes SQLite DDL/views, checkpoints WAL, deletes/replaces the configured SQLite database file, and preserves a backup. It does not call `get_connection()` or inspect `DATABASE_URL`. |
| `etl/load_dimensions.py` | Uses `sqlite3.Connection`, `executescript`, `?` placeholders, and SQLite `INSERT OR IGNORE`. It executes `02_schema_sqlite.sql`. |
| `etl/transform_*.py` | Complaint, recall, investigation, communication, and quarterly loaders use `cursor.executemany` with `?` placeholders and receive the SQLite connection through `DimensionManager`. The SQL is not adapted to PostgreSQL's parameter style. |
| `etl/reconciliation.py` | Accepts a `sqlite3.Connection`; its query SQL is largely portable, but its caller is the SQLite-only orchestrator and it has no PostgreSQL-specific connection or validation path. It writes reconciliation reports when run. |
| `etl/extract.py` | Reads ZIP/CSV source data and does not connect to a database. |
| `analytics/create_views.py` | Uses `get_connection`; for PostgreSQL, sets `search_path` for that connection before creating views. It then executes view counts. It is not part of ETL and was not run. |
| `analytics/test_queries.py` | Uses `get_connection` and `pandas.read_sql_query` with a raw connection. PostgreSQL execution was not tested; pandas' supported SQLAlchemy path is not used. |
| `analytics/anomaly_detection.py` | Accepts a SQLite connection and uses `pandas.read_sql_query` with a `?` parameter. It is not PostgreSQL-ready as written. |
| `dashboard/app.py` | Uses the connector, but parameterized page queries use `?`; the SQLite connection is ordinary read-write and sets WAL mode. The PostgreSQL branch does not establish `safety_dw` as the search path. |
| `powerbi/export_powerbi_data.py` | Uses the connector and raw `pandas.read_sql_query`. Its table/view names are unqualified. Existing CSV files are static exports and do not refresh when a backend changes. |
| `etl/migrate_sqlite_to_postgres.py` | Uses `sqlite3`, `psycopg2` only, `execute_values`, and a hard-coded ordered list of tables. It is a one-off copy script, not a dual-backend ETL layer. |

SQLite-specific syntax and behavior found in ETL include `PRAGMA`, `executescript`, `INSERT OR IGNORE`, `INSERT OR REPLACE`, `?` bind markers, SQLite file staging/deletion/move, and WAL checkpointing. Database table/view SQL is mostly portable but the PostgreSQL views use PostgreSQL-specific `::numeric` casts and are maintained separately. There is no common SQL dialect abstraction.

## 4. SQLite/PostgreSQL schema comparison

### Tables, columns, keys, and relationships

**VERIFIED from the two DDL files:** Both schemas define the same 17 named tables: 8 dimensions, 5 facts, 2 bridges, and 2 governance tables. The migration order lists all 17. Both schemas declare 8 analytical views in their respective view files.

| Object / property | SQLite DDL | PostgreSQL DDL | Compatibility implication |
|---|---|---|---|
| `Dim_Date.date_key` | `INTEGER PRIMARY KEY` | `INT PRIMARY KEY` | Compatible for current key range; not generated in either schema. |
| Surrogate keys | `INTEGER PRIMARY KEY AUTOINCREMENT` | `SERIAL` or `BIGSERIAL` | Migration copies explicit IDs and calls `setval` for the serial-backed columns. The `Dim_Date` key is correctly marked non-serial. |
| `Dim_Date.full_date` | `TEXT` | `DATE` | String-to-date conversion is implicit during insertion and is not explicitly validated. |
| Boolean-like dimensions | `is_weekend`, `is_major_oem`, `is_active`, `is_safety_critical` are SQLite `INTEGER` (0/1) | PostgreSQL `BOOLEAN` | **Migration blocker:** values are selected as Python integers and inserted without boolean conversion. |
| `Fact_Recall_Quarterly.completion_rate_pct` | `REAL` | `NUMERIC(5,2)` | PostgreSQL imposes scale/precision and may round; actual value ranges/precision were not profiled for migration. |
| `ETL_Execution_Log.duration_seconds` | `REAL` | `NUMERIC(10,2)` | PostgreSQL may round to two decimal places. |
| `ETL_Execution_Log.start_time`, `end_time` | SQLite `TEXT` | PostgreSQL `TIMESTAMP` | Text timestamps must parse successfully; ETL emits ISO strings, but existing values were not migration-tested. |
| `Source_Registry.file_size_bytes` | SQLite `INTEGER` | PostgreSQL `BIGINT` | Wider PostgreSQL range; no loss expected for ordinary file sizes. |
| Text columns | Mostly SQLite `TEXT` | Many PostgreSQL `VARCHAR(n)` columns | PostgreSQL enforces declared length limits; SQLite does not. Actual maximum lengths were not audited against all target limits. |
| Other numeric columns | SQLite dynamically typed `INTEGER` / `REAL` | Primarily fixed `INT`, some `BIGINT` / `NUMERIC` | PostgreSQL rejects incompatible values and applies fixed ranges/types; SQLite's dynamic typing may have accepted values PostgreSQL rejects. |
| Primary/unique keys | Declared PKs and unique constraints | Corresponding PKs and unique constraints | Business-key unique constraints are broadly aligned. PostgreSQL serial sequences must remain aligned after explicit-ID imports. |
| Declared FKs | Dimension relationships and bridge-to-investigation-key relationship | Corresponding declared relationships | `Fact_Investigations.close_date_key` and `Fact_Recalls.notif_date_key` are not declared date FKs in either DDL. |
| Campaign-number joins | No campaign-number FKs | No campaign-number FKs | `Fact_Investigations.campno`, both bridge `campno` columns, and `Fact_Recall_Quarterly.campno` are logical joins, not enforced recall FKs. Do not treat them as constraints. |
| Indexes | Core lookup indexes | Mostly corresponding indexes, plus several additional indexes | Index differences primarily affect query performance, not intended row semantics. |

The previous KPI audit reports 52,081 `Bridge_InvestigationRecall` rows whose campaign numbers match recall campaigns, but also 73,680 non-null unmatched and 28,741 null investigation campaign values, plus 16 unmatched quarterly campaign values. These are data-level relationships, not declared-FK violations. No stronger campaign constraints should be added without resolving those records.

### Views and analytical SQL

- **VERIFIED:** `03_views_analytics.sql` and `03_views_postgres.sql` define the same eight view names and substantially parallel calculations. PostgreSQL versions use casts such as `::numeric`; SQLite versions use `CAST(... AS FLOAT)` or SQLite-compatible expressions.
- The executive KPI view pre-aggregates each fact domain by manufacturer key before joining, which avoids direct fact-to-fact row multiplication. Recall units are deduplicated with `MAX(potentially_affected)` per manufacturer/campaign.
- The previous KPI audit intentionally did not execute `vw_executive_safety_kpis` because its plan scanned several large fact tables and used temporary grouping/distinct operations. Its PostgreSQL performance and result parity remain **UNVERIFIED**.
- PostgreSQL DDL creates objects in `safety_dw`. The migration session sets that search path for DDL/view creation, and `analytics/create_views.py` sets it for its own PostgreSQL session. The normal PostgreSQL connector does not set it for future dashboard, analytics, or exporter connections, while their SQL uses unqualified object names. Without a configured session search path or schema-qualified SQL, those connections may not find the tables/views.
- The schemas do not add `campno` foreign keys to bridges, investigations, or quarterly reports. That is consistent with the previously observed unmatched values.

## 5. Migration-script safety assessment

`etl/migrate_sqlite_to_postgres.py` was inspected but **not executed**.

| Question | Finding |
|---|---|
| Does it copy all 17 tables? | **VERIFIED:** Yes. `MIGRATION_ORDER` enumerates 8 dimensions, 5 facts, 2 bridges, and 2 governance tables. |
| Does it preserve primary keys? | **VERIFIED:** It selects `*`, includes all source columns in the target insert, and imports explicit key values. It resets serial sequences for the 16 serial-backed tables after loading. |
| Does it preserve NULLs and data types? | **PARTIALLY VERIFIED:** Python `None` values are passed through to the PostgreSQL adapter, but there is no explicit conversion/validation layer. SQLite booleans are integers; date and timestamp text and dynamically typed values are passed as-is. The integer-to-boolean mismatch is a concrete blocker. |
| Does it handle duplicates? | **FAILED / NOT SAFE:** It does not deduplicate. Target PK/unique constraints may reject duplicate source keys, aborting the current table load. No preflight duplicate check or conflict policy is implemented. |
| Large-table memory use? | **PARTIALLY VERIFIED:** Source reads use `fetchmany(batch_size)` with a default of 25,000 and `execute_values` pages of 5,000, so it avoids loading the entire warehouse into memory. A 25,000-row batch can still be large with long text fields; this was not benchmarked. |
| Transactions and rollback? | **FAILED:** Schema DDL is committed before copying. Each table is committed independently. There is no exception handler, rollback strategy, or `finally` cleanup; failures can leave a committed empty/partial schema and prior tables. |
| Resume after interruption? | **FAILED:** No checkpoint/resume mechanism. Rerunning starts by applying DDL that drops the schema and all its objects/data. |
| Source/target row-count validation? | **PARTIALLY VERIFIED:** It counts fetched rows and compares each target table count with that number. It does not query/record a separate source count, compare checksums/content, or fail the overall run when a per-table status is `FAIL`; it still prints “MIGRATION & RECONCILIATION COMPLETE.” |
| PK uniqueness / FK integrity verification? | **PARTIALLY VERIFIED:** Target constraints may reject duplicates and declared FK violations during insert, but no explicit post-load PK/FK audit is run. Campaign matches are not declared FKs and are not validated by the script. |
| Views migrated/recreated? | **PARTIALLY VERIFIED:** It runs `03_views_postgres.sql` after copying tables. It does not execute/report row counts or compare view outputs; DDL success is not analytical parity validation. |
| Sequence alignment? | **VERIFIED in source:** Calls `setval` to the imported maximum for each nonempty serial-backed table. Runtime success is unverified. |
| Can it overwrite/delete target data? | **FAILED / DESTRUCTIVE:** It executes `DROP SCHEMA IF EXISTS safety_dw CASCADE` and commits before copying. This deletes existing objects and data in that schema with no target check, confirmation, backup, or environment isolation. |

### First-load failure and partial-target scenario

The first migration table is `Dim_Date`. The SQLite schema stores `is_weekend` as an integer, and `load_dimensions.py` generates 0/1 integers. The PostgreSQL column is `BOOLEAN`. Migration inserts the rows unchanged through `execute_values`; PostgreSQL does not accept an integer expression as a boolean assignment without conversion. This is expected to fail on the first table. Since the destructive schema DDL has already been committed, failure can leave an empty `safety_dw` schema after prior target data has been dropped.

## 6. ETL, analytics, Streamlit, and Power BI compatibility

### ETL

- **NOT READY:** `etl/run_etl.py` never calls the dual-backend connector. It creates a staging SQLite database, applies `02_schema_sqlite.sql`, runs all transforms with the SQLite connection, and replaces the SQLite database file. Setting `DATABASE_URL` to PostgreSQL does not redirect the ETL.
- Transform and dimension code uses SQLite parameter markers and `INSERT OR IGNORE` / `INSERT OR REPLACE`; PostgreSQL requires adapted SQL and parameter handling. The staging-file swap and SQLite PRAGMAs cannot be reused as a PostgreSQL loading strategy.
- `etl/reconciliation.py` does not provide complete migration validation and generates filesystem reports when the ETL runs.

### Analytics and Streamlit

- **NOT READY:** PostgreSQL table/view objects are created under `safety_dw`, but normal connector sessions do not set `search_path`; app and analytic SQL uses unqualified names.
- Dashboard/anomaly queries use `?` placeholders with raw `pandas.read_sql_query` and a raw psycopg connection is not the documented SQLAlchemy connection path. PostgreSQL parameter markers are not adapted. Parameterized Streamlit filters and the anomaly threshold query are likely to fail on PostgreSQL.
- The analytics view-creation script sets `search_path` only for that connection. That does not configure future dashboard connections.
- The SQLite connector applies `journal_mode=WAL`; this is SQLite-specific and can change SQLite journal state. For production, interactive dashboard connections should use a least-privilege read-only database role. SQLite reads should use a read-only URI / query-only configuration and should not change journal mode at dashboard startup. ETL should have a separate, explicitly authorized write role.
- A production PostgreSQL path should use a supported SQLAlchemy engine/connection with an installed PostgreSQL driver, consistent parameter binding, connection lifecycle/pooling, explicit schema resolution, and separate read/write roles. None of those changes are implemented here.

### Power BI

- `powerbi/export_powerbi_data.py` uses `get_connection`, but executes raw pandas queries against unqualified table/view names. The driver/search-path limitations also apply to exports.
- Existing CSVs are static files generated from a backend at a point in time. Switching the application backend does not refresh them. Re-exporting is required after a validated migration; this audit did not do so.
- The existing KPI report found that complaint/recall CSVs are limited to 50,000 rows and investigation/communications/quarterly CSVs to 25,000 rows. They cannot be treated as full-table KPI sources.
- **VERIFIED documentation mismatch:** `powerbi/PowerBI_Implementation_Guide.md` suggests direct ODBC to PostgreSQL/SQLite but gives no verified PostgreSQL target database or driver configuration. Its diagram also gives `Dim_Date.date_key -> Fact_Recalls.date_key` although the actual column is `recall_date_key`, and models `Fact_Recalls.campno` as the “one” side of relationships to quarterly reports and investigations even though recall campaign numbers repeat in `Fact_Recalls`. Those model relationships need correction before relying on direct Power BI database connections.
- The README and architecture documentation correctly state that PostgreSQL deployment/migration is unverified. In contrast, `reports/FINAL_INDEPENDENT_AUDIT.md` says the PostgreSQL DDL “executes directly” if a server is started and describes the schemas as identical. That statement is contradicted by the destructive DDL and type differences identified here.

## 7. Prioritized risk register

| Priority / evidence | Risk and affected files | Potential consequence | Recommended remediation |
|---|---|---|---|
| **CRITICAL — FAILED (source confirmed)** | Destructive target reset: `sql/01_schema_postgres.sql`, `etl/migrate_sqlite_to_postgres.py` | Any existing objects/data in schema `safety_dw` on the configured target are dropped before migration; wrong-target configuration can cause irreversible loss. | Do not run as written. Use an isolated, explicitly named empty target; remove automatic `DROP SCHEMA ... CASCADE`; require preflight confirmation and tested backups/restore. |
| **HIGH — FAILED (type mismatch confirmed)** | Integer-to-boolean copy: `sql/02_schema_sqlite.sql`, `sql/01_schema_postgres.sql`, `etl/migrate_sqlite_to_postgres.py`, `etl/load_dimensions.py` | Migration is expected to fail on `Dim_Date.is_weekend` after the target schema has already been destructively reset; other boolean dimensions have the same mismatch. | Add explicit, tested boolean conversion for every mapped column and preflight all source/target type conversions before loading. |
| **HIGH — FAILED (source confirmed)** | ETL is SQLite-only: `etl/run_etl.py`, `etl/load_dimensions.py`, all `etl/transform_*.py`, `sql/02_schema_sqlite.sql` | A backend setting does not move ETL writes to PostgreSQL; SQLite may continue to be rebuilt while dashboards/exports point elsewhere, causing divergence. | Redesign ETL around a backend-neutral connection/SQL layer or a separately tested PostgreSQL implementation. Do not treat connector support as ETL support. |
| **HIGH — FAILED (source confirmed)** | PostgreSQL schema resolution: `etl/db_connector.py`, `sql/01_schema_postgres.sql`, `dashboard/app.py`, `analytics/*`, `powerbi/export_powerbi_data.py` | Target objects live in `safety_dw`; new connector sessions do not set that search path, while consumers use unqualified names. Queries can fail with missing relations. | Set and verify schema resolution on every connection or qualify all object references. Test with the production role and no implicit developer search path. |
| **HIGH — PARTIALLY VERIFIED** | PostgreSQL runtime unavailable: `requirements.txt`, `.env.example`, `config.py`, `etl/db_connector.py` | No local server/service/driver or PostgreSQL connection configuration is available to validate DDL, driver behavior, or end-to-end consumers. | Provision an approved disposable PostgreSQL environment and install dependencies only after approval; use secret-safe configuration and never test against an unknown/production target. |
| **HIGH — FAILED (migration control weakness)** | Partial commits and false-success reporting: `etl/migrate_sqlite_to_postgres.py` | A failure can leave an incomplete target; the script can print completion despite per-table count failures; rerun destroys schema rather than resuming. | Implement explicit error propagation, rollback/cleanup, migration ledger/resume or atomic staging/swap, and a final nonzero failure when any reconciliation check fails. |
| **HIGH — PARTIALLY VERIFIED** | Consumer DBAPI / SQL dialect incompatibility: `dashboard/app.py`, `analytics/anomaly_detection.py`, `analytics/test_queries.py`, `powerbi/export_powerbi_data.py`, `etl/db_connector.py` | PostgreSQL queries with `?` markers and raw pandas DBAPI connections may fail; no supported SQLAlchemy PostgreSQL engine/driver is configured. | Use a supported SQLAlchemy connection/engine and a consistent parameter style; test every parameterized page/query on PostgreSQL. |
| **MEDIUM — PARTIALLY VERIFIED** | Type-width/precision conversion: `sql/01_schema_postgres.sql`, `sql/02_schema_sqlite.sql`, `etl/migrate_sqlite_to_postgres.py` | `VARCHAR(n)` limits, strict PostgreSQL numeric types, `NUMERIC(5,2)` rounding, and typed date/timestamps may reject or alter SQLite values. | Profile source maximum lengths, ranges, NULLs, booleans, dates, and timestamps; document intentional casts/rounding and compare migrated content. |
| **MEDIUM — PARTIALLY VERIFIED** | Incomplete migration validation: `etl/migrate_sqlite_to_postgres.py`, `etl/reconciliation.py`, `analytics/create_views.py` | Table counts alone may miss changed values, key relationships, or analytical drift; views are created but not exercised or compared. | Validate all 17 row counts, PK uniqueness, declared FKs, documented campaign anti-joins, sequence next values, all eight view results, and KPI calculations against the SQLite baseline. |
| **MEDIUM — VERIFIED documentation mismatch** | Power BI model claims: `powerbi/PowerBI_Implementation_Guide.md`; stale snapshots: `powerbi/exported_views/` | Incorrect date column/cardinality and static sampled exports can yield invalid or stale Power BI results after cutover. | Correct the model from actual schema grain; use a unique campaign dimension/bridge for campaign relationships; regenerate and reconcile exports only after approval and verified migration. |
| **LOW — VERIFIED documentation mismatch** | Direct-execution claim: `reports/FINAL_INDEPENDENT_AUDIT.md` | Readers may assume PostgreSQL DDL is safe to run despite destructive and type compatibility risks. | Revise only after approval to state that PostgreSQL artifacts are untested and not safe for deployment until blockers are resolved. |

## 8. Recommended migration sequence

1. **Preserve the current source:** Keep SQLite as the operational source; make and verify a restorable backup before any migration work. Do not run the present PostgreSQL DDL against a valuable target.
2. **Provision an isolated PostgreSQL test environment:** Confirm server version, database name, schema, role privileges, network/SSL policy, backup/restore procedure, and secret-management approach. No local PostgreSQL environment is currently detected.
3. **Make schema and mapping decisions:** Remove destructive automatic schema drops; explicitly map booleans, date/timestamp fields, text widths, numeric precision, identity keys, and NULL semantics. Preserve the current declared FK model; do not promote campaign-number matches to enforced FKs without data reconciliation.
4. **Make migration failure-safe:** Add a preflight, safe target identity check, validation before writes, reliable transaction/rollback or staging strategy, resumability or clear restart procedure, structured failure reporting, and complete post-load checks. Test against a disposable database only.
5. **Adapt all writers and consumers:** Route ETL to PostgreSQL deliberately; replace SQLite-only PRAGMAs, DDL, file-swap logic, `INSERT OR IGNORE/REPLACE`, and `?` parameters. Configure every connection's schema resolution. Use a read-only dashboard/reporting role and a separate ETL writer role.
6. **Validate the migrated warehouse:** Compare source/target row counts for all 17 tables; verify PKs, declared FKs, campaign anti-joins, NULLs, ranges, sequence next values, and all eight views. Independently compare the KPI calculations in `KPI_POWERBI_VALIDATION.md`; benchmark the executive view before production use.
7. **Validate applications and BI:** Exercise all Streamlit pages and parameterized filters against PostgreSQL; test anomaly detection and empty results. Rebuild/export Power BI data from PostgreSQL, verify column names and data parity, and correct the Power BI model cardinalities/date key. Do not use the row-limited CSVs as full fact tables.
8. **Cut over only after approval:** Agree on a maintenance window, freeze/coordinate writes, capture a final source snapshot, run reconciliations, switch configuration, perform health/KPI checks, and retain a tested rollback path to the untouched SQLite baseline.

## 9. Pre-migration checklist

- [ ] Approved PostgreSQL server and isolated, explicitly identified target database exist.
- [ ] PostgreSQL version, database/schema (`safety_dw`), roles, privileges, network policy, SSL, and secret handling are documented.
- [ ] Required driver is included in a reviewed dependency manifest and confirmed in the target runtime.
- [ ] Destructive `DROP SCHEMA ... CASCADE` behavior is removed or otherwise prevented from touching existing data.
- [ ] Source backup is restorable and migration reads a consistent snapshot.
- [ ] All source columns are profiled for type, boolean, NULL, length, range, and date/timestamp conversion compatibility.
- [ ] Campaign match rules remain explicit and unmatched/null campaign records are accounted for.
- [ ] Migration errors roll back or preserve a clearly identified partial stage; reruns cannot silently wipe or duplicate data.
- [ ] Validation covers 17 table counts, PK uniqueness, declared FK integrity, campaign anti-joins, serial sequences, and all 8 analytical views.
- [ ] Every ETL, dashboard, analytics, and Power BI consumer has a PostgreSQL-compatible connection, parameter style, schema resolution, and tested query path.
- [ ] Current Power BI extracts are regenerated and validated from the approved target; sampled extracts are not used for full-table totals.
- [ ] Cutover and rollback procedures are approved; SQLite remains preserved until PostgreSQL parity is accepted.

## 10. Final decision

**NOT READY.**

PostgreSQL must not become the primary warehouse based only on the current DDL and migration script. The destructive schema drop, integer-to-boolean migration blocker, SQLite-only ETL, missing PostgreSQL environment/driver/configuration, and unverified consumer compatibility make a safe cutover unsupported by current evidence.

### Audit scope confirmation

The only file created for this assessment is `AI_HANDOVER/POSTGRESQL_READINESS_AUDIT.md`. No existing project files were modified. No PostgreSQL executable, service, process, or local port was found in the checks performed; no database was contacted. No SQL, migration, ETL, database write, package installation, or environment-variable change was performed.
