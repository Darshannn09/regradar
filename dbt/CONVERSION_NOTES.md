# How sql/03, 05 and 06 became dbt

| Old file | New place in dbt |
|---|---|
| sql/03_silver_build.sql (20 CREATE TABLE … AS) | models/silver/*.sql (20 models) |
| sql/05_gold_load.sql (TRUNCATE + 20 INSERTs) | models/gold/*.sql (10 dims, 4 bridges, 6 facts) |
| GOLD.DATE_KEY() function | macros/date_key.sql |
| sql/06 PASS/FAIL checks (22) | models/gold/schema.yml (4 unique + 7 relationships) + tests/ (11 singular) |
| sql/06 INFO findings (6) | analyses/source_findings.sql |

## What changed (and why)
- CREATE / INSERT / TRUNCATE lines removed: dbt writes `create or replace table … as (select …)` itself.
- `BRONZE.RAW_X` -> `{{ source('bronze','RAW_X') }}`; silver/gold table names -> `{{ ref('x') }}`.
  dbt reads these to work out the build order (bronze -> silver -> dims -> bridges -> facts).
- Gold INSERT column lists became `AS column_name` aliases on the first SELECT.
- Trailing semicolons removed (dbt breaks on them).
- `+transient: false`: dbt makes transient tables by default, which would drop Fail-safe.

## Left out on purpose
- `CREATE TABLE IF NOT EXISTS BRONZE.RAW_MA_BILLS`: dbt never creates bronze tables.
  It belongs in the Snowflake setup script (01_setup.sql), before the first bronze load.
- The row-count SELECTs at the end of 03 and 05: replaced by dbt tests.

## To verify once Snowflake is back
- DIM_JURISDICTION column names (the old INSERT did not list them): compare with sql/04_gold_schema.sql.
- 04_gold_schema.sql declared PK/FK constraints and fixed column sizes; dbt tables get types from the
  SELECT instead. Key integrity is now enforced by the dbt tests.
- Row counts: dev schemas (DBT_DARSHAN_SILVER / _GOLD) must match the old SILVER / GOLD counts.
