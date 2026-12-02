-- Structure: every bronze table stores its data in a PAYLOAD VARIANT column.
-- Returns a row (= test fails) when the count differs. Expected count is a variable:
--   dbt build --vars '{expected_bronze_tables: 15}'   (once RAW_REGS_COMMENTS is added)
SELECT COUNT(*) AS actual, {{ var('expected_bronze_tables', 15) }} AS expected
FROM {{ target.database }}.INFORMATION_SCHEMA.COLUMNS
WHERE table_schema = 'BRONZE' AND data_type = 'VARIANT' AND column_name = 'PAYLOAD'
HAVING COUNT(*) <> {{ var('expected_bronze_tables', 15) }}
