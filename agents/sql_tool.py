"""Text-to-SQL tool for the agent: the exact technique we evaluated (Spider 2.0-style).

Prompt = schema + our documentation (eval/schema_docs.md, v2) + real sample values,
then an execution-feedback loop (up to 3 attempts). Read-only: only SELECT/WITH runs.
"""
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "eval"))

import text2sql_eval as t  # noqa: E402  (reuses the evaluated prompt + helpers)

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.config import SQL_MODEL  # noqa: E402
from regradar_core.ai.llm import chat  # noqa: E402

DOCS_PATH = REPO_ROOT / "eval" / "schema_docs.md"


@lru_cache(maxsize=1)
def _context():
    """Schema listing, sample values, and docs; computed once per process (several queries)."""
    cur = db.cursor()
    return t.schema_listing(cur), t.sample_values(cur), DOCS_PATH.read_text(encoding="utf-8")


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


LITERAL = re.compile(r"""(?is)^\s*(?:-?\d+(?:\.\d+)?|'[^']*'|null|true|false)\s*(?:(?:as\s+)?"?[a-z_][\w$]*"?)?\s*$""")


def _split_top(select_list):
    parts, depth, cur = [], 0, ""
    for ch in select_list:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += ch
    return parts + [cur]


def _constant_only(sql):
    """True if a SELECT list holds only typed-in constants, e.g. SELECT 15.00 AS wage FROM ..."""
    for m in re.finditer(r"(?is)\bselect\s+(?:distinct\s+)?(.*?)\s+from\b", sql):
        items = [x for x in _split_top(m.group(1)) if x.strip()]
        if items and all(LITERAL.match(x) for x in items):
            return True
    return False


def run_select(cur, sql, max_rows=200):
    """Run one read-only query. Returns (columns, rows, error)."""
    if not sql or not re.match(r"^\s*(SELECT|WITH)\b", sql, re.I):
        return [], [], "Only SELECT queries are allowed."
    if not re.search(r"\bFROM\s+REGRADAR_DB\.", sql, re.I):
        return [], [], "The query must read from a REGRADAR_DB table; do not answer with constants."
    if _constant_only(sql):
        return [], [], "The query selects only constants typed into the SQL; select real columns or aggregates from the tables."
    try:
        cur.execute(sql, timeout=60)
        cols = [d[0] for d in cur.description]
        return cols, [[_plain(v) for v in row] for row in cur.fetchmany(max_rows)], None
    except Exception as e:  # Snowflake error text goes back to the model
        return [], [], str(e).splitlines()[0][:300]


def answer_with_sql(question, model=SQL_MODEL):
    t.PROVIDER = "ollama"
    schema, samples, docs = _context()
    cur = db.cursor()
    history, sql, cols, rows, err, attempt = [], None, [], [], None, 0
    for attempt in range(1, t.MAX_ATTEMPTS + 1):
        prompt = t.spider2_prompt(schema, docs, samples, question, history)
        text = chat(prompt, model=model)  # local Ollama, same model as our eval
        sql = t.extract_sql(text)
        cols, rows, err = run_select(cur, sql)
        if err:
            history.append((sql, f"ERROR: {err}"))
        elif not rows:
            history.append((sql, "The query ran but returned 0 rows."))
        else:
            break
    return {"sql": sql, "columns": cols, "rows": rows, "error": err, "attempts": attempt}
