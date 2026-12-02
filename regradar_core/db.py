"""Snowflake connection helper for regradar_core (reads the same .env as ingestion/)."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


@lru_cache(maxsize=1)
def _connection():
    import snowflake.connector
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.getenv("SNOWFLAKE_ROLE", "REGRADAR_DEV"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "REGRADAR_WH"), database="REGRADAR_DB",
        client_session_keep_alive=False)


def query(sql, params=None):
    """Run a read-only query and return a list of dicts with lowercase keys."""
    cur = _connection().cursor()
    try:
        cur.execute(sql, params or {})
        cols = [c[0].lower() for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        cur.close()
