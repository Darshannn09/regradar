"""Restore the saved text-to-SQL experiment results into APP.TEXT2SQL_EVAL."""
import glob
import os
import sys

import pandas as pd
import snowflake.connector
from dotenv import load_dotenv
from snowflake.connector.pandas_tools import write_pandas

load_dotenv()

files = sorted(glob.glob("eval/results/*.csv"))
if not files:
    sys.exit("No CSV files found in eval/results/. Run this from the regradar-team folder.")

frames = []
for f in files:
    df = pd.read_csv(f)
    print(f"{f}: {len(df)} rows")
    frames.append(df)

data = pd.concat(frames, ignore_index=True)
data.columns = [c.strip().upper().replace(" ", "_") for c in data.columns]
print(f"\nColumns: {', '.join(data.columns)}")
print(f"Total rows to load: {len(data)}\n")

conn = snowflake.connector.connect(
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    role=os.getenv("SNOWFLAKE_ROLE", "REGRADAR_DEV"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "REGRADAR_WH"),
    database="REGRADAR_DB",
)

try:
    conn.cursor().execute("CREATE SCHEMA IF NOT EXISTS REGRADAR_DB.APP")
    ok, _, nrows, _ = write_pandas(
        conn, data, "TEXT2SQL_EVAL",
        database="REGRADAR_DB", schema="APP",
        auto_create_table=True, overwrite=True, quote_identifiers=False,
    )
    count = conn.cursor().execute("SELECT COUNT(*) FROM REGRADAR_DB.APP.TEXT2SQL_EVAL").fetchone()[0]
    print(f"{'OK' if ok else 'FAILED'}: loaded {nrows} rows; APP.TEXT2SQL_EVAL now has {count} rows")
finally:
    conn.close()
