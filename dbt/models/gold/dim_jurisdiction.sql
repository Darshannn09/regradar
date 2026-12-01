-- CHECK: column names must match sql/04_gold_schema.sql (the old INSERT did not list them)
SELECT column1 AS jurisdiction_key,
       column2 AS jurisdiction_code,
       column3 AS jurisdiction_name,
       column4 AS jurisdiction_level
FROM VALUES
  (-1, 'UNK', 'Unknown', 'Unknown'),
  ( 1, 'US',  'United States', 'Federal'),
  ( 2, 'MA',  'Massachusetts', 'State')
