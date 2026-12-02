"""
RegRadar | 16_load_enrichment.py
Loads the enrichment downloads into Snowflake.

  --comments    data/regulations_gov_comments/comments_*.json -> BRONZE.RAW_REGS_COMMENTS  (full refresh)
  --bill-diffs  data/bill_diffs/bill_diffs.jsonl             -> AI.BILL_DIFFS             (adds new pairs only,
                                                                                            keeps Pranjal's summaries)
Examples:
  python ingestion/16_load_enrichment.py --comments
  python ingestion/16_load_enrichment.py --bill-diffs
"""
import argparse, json, os, pathlib, sys

import snowflake.connector

snowflake.connector.paramstyle = "qmark"      # values are sent separately from the SQL (handles big JSON safely)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMMENTS_DIR = ROOT / "data" / "regulations_gov_comments"
DIFFS_FILE = ROOT / "data" / "bill_diffs" / "bill_diffs.jsonl"


def connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"], database=os.environ["SNOWFLAKE_DATABASE"],
        schema="AI",
    )


def load_comments(con):
    files = sorted(COMMENTS_DIR.glob("comments_*.json"))
    rows = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
            json.loads(text)                       # skip a file that is still being written
            rows.append((text, f.name))
        except (json.JSONDecodeError, UnicodeDecodeError) as err:
            print(f"  skipping {f.name}: {err}")
    cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS BRONZE.RAW_REGS_COMMENTS
                   (PAYLOAD VARIANT, SOURCE_FILE STRING, LOADED_AT TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP())""")
    cur.execute("BEGIN")
    cur.execute("DELETE FROM BRONZE.RAW_REGS_COMMENTS")          # full refresh: the files are the source of truth
    for text, name in rows:
        cur.execute("INSERT INTO BRONZE.RAW_REGS_COMMENTS (PAYLOAD, SOURCE_FILE) SELECT PARSE_JSON(?), ?",
                    (text, name))
    cur.execute("COMMIT")
    total = cur.execute("SELECT COUNT(*), SUM(ARRAY_SIZE(PAYLOAD:comments)) FROM BRONZE.RAW_REGS_COMMENTS").fetchone()
    print(f"BRONZE.RAW_REGS_COMMENTS: {total[0]} documents, {total[1] or 0} comments")


def load_bill_diffs(con):
    if not DIFFS_FILE.exists():
        sys.exit(f"{DIFFS_FILE} not found. Run ingestion/15_bill_diffs.py first.")
    records = [json.loads(line) for line in DIFFS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    cur = con.cursor()
    cur.execute("""CREATE TEMPORARY TABLE BILL_DIFFS_STAGE
                   (bill_id STRING, from_version STRING, to_version STRING, added_text STRING, removed_text STRING)""")
    cur.executemany("INSERT INTO BILL_DIFFS_STAGE VALUES (?, ?, ?, ?, ?)",
                    [(r["bill_id"], r["from_version"], r["to_version"], r["added_text"], r["removed_text"])
                     for r in records])
    cur.execute("""
        MERGE INTO AI.BILL_DIFFS t
        USING BILL_DIFFS_STAGE s
          ON t.bill_id = s.bill_id
         AND EQUAL_NULL(t.from_version, s.from_version)
         AND EQUAL_NULL(t.to_version, s.to_version)
        WHEN NOT MATCHED THEN INSERT (bill_id, from_version, to_version, added_text, removed_text)
                              VALUES (s.bill_id, s.from_version, s.to_version, s.added_text, s.removed_text)""")
    total = cur.execute("SELECT COUNT(*), COUNT(DISTINCT bill_id) FROM AI.BILL_DIFFS").fetchone()
    print(f"AI.BILL_DIFFS: {total[0]} diffs across {total[1]} bills")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--comments", action="store_true")
    parser.add_argument("--bill-diffs", action="store_true")
    args = parser.parse_args()
    if not (args.comments or args.bill_diffs):
        parser.error("choose --comments and/or --bill-diffs")
    con = connect()
    try:
        if args.comments:
            load_comments(con)
        if args.bill_diffs:
            load_bill_diffs(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()