"""Snowflake access for the AI layer. Uses the same .env as the rest of the project."""
import json
import os
from functools import lru_cache

import snowflake.connector

from .config import REPO_ROOT

_conn = None


def connect():
    need = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD"]
    missing = [k for k in need if not os.getenv(k) or os.getenv(k, "").startswith("your")]
    if missing:
        raise RuntimeError(f"Missing in .env: {', '.join(missing)}")
    return snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        role=os.getenv("SNOWFLAKE_ROLE", "REGRADAR_DEV"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "REGRADAR_WH"),
        database="REGRADAR_DB",
    )


def cursor():
    """A cursor on one shared connection (reconnects if it was closed)."""
    global _conn
    if _conn is None or _conn.is_closed():
        _conn = connect()
    return _conn.cursor()


def query(sql, params=None, cur=None):
    """Run SQL and return rows as dicts with lowercase keys."""
    c = cur or cursor()
    if params:
        c.execute(sql, params)
    else:
        c.execute(sql)
    if not c.description:
        return []
    cols = [d[0].lower() for d in c.description]
    return [dict(zip(cols, row)) for row in c.fetchall()]


@lru_cache(maxsize=None)
def columns(schema, table):
    """Column names of a table (upper case); [] if the table doesn't exist."""
    rows = query("SELECT column_name FROM REGRADAR_DB.INFORMATION_SCHEMA.COLUMNS "
                 "WHERE table_schema = %(s)s AND table_name = %(t)s",
                 {"s": schema.upper(), "t": table.upper()})
    return [r["column_name"].upper() for r in rows]


def pick(schema, table, candidates):
    """First candidate column that exists in the table, so small naming differences don't break us."""
    cols = columns(schema, table)
    return next((c.upper() for c in candidates if c.upper() in cols), None)


def ensure_ai_tables(cur=None):
    """Run sql/09_ai_tables.sql (all IF NOT EXISTS, safe to repeat)."""
    text = (REPO_ROOT / "sql" / "09_ai_tables.sql").read_text(encoding="utf-8")
    text = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    c = cur or cursor()
    for stmt in (s.strip() for s in text.split(";")):
        if stmt:
            c.execute(stmt)
    columns.cache_clear()


def stage_and_copy(cur, name, rows):
    """Write rows as NDJSON, PUT them to @AI.AI_STAGE, COPY into a temporary VARIANT table.

    Same PUT + COPY INTO pattern as ingestion/30_load_bronze.py. Returns the temp table name,
    so the caller can INSERT ... SELECT v:field FROM it (that's where we cast to VECTOR).
    """
    path = REPO_ROOT / "data" / "staging" / f"ai_{name}.ndjson"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str) + "\n")
    cur.execute("CREATE STAGE IF NOT EXISTS REGRADAR_DB.AI.AI_STAGE FILE_FORMAT = (TYPE = JSON)")
    cur.execute(f"PUT 'file://{path.resolve().as_posix()}' @REGRADAR_DB.AI.AI_STAGE "
                "AUTO_COMPRESS=TRUE OVERWRITE=TRUE")
    tmp = f"REGRADAR_DB.AI.TMP_{name.upper()}"
    cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {tmp} (V VARIANT)")
    cur.execute(f"COPY INTO {tmp} FROM @REGRADAR_DB.AI.AI_STAGE/{path.name}.gz "
                "FILE_FORMAT = (TYPE = JSON) FORCE = TRUE")
    return tmp
