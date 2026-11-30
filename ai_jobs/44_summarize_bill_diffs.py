"""44 | Plain-English summaries of bill text changes (AI.BILL_DIFFS.SUMMARY, filled where empty).

Darshan's job fills BILL_ID, FROM_VERSION, TO_VERSION, ADDED_TEXT, REMOVED_TEXT.

    python ai_jobs/44_summarize_bill_diffs.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.llm import chat  # noqa: E402


def main():
    cur = db.cursor()
    db.ensure_ai_tables(cur)
    rows = db.query("SELECT bill_id, from_version, to_version, added_text, removed_text "
                    "FROM REGRADAR_DB.AI.BILL_DIFFS WHERE summary IS NULL", cur=cur)
    print(f"{len(rows)} diffs to summarize")
    for i, r in enumerate(rows, 1):
        added, removed = (r["added_text"] or "")[:3000], (r["removed_text"] or "")[:3000]
        if not (added.strip() or removed.strip()):
            summary = "No text changes between these versions."
        else:
            summary = chat(f"""A bill changed from version "{r['from_version']}" to "{r['to_version']}".
Using ONLY the text below, explain in 2-3 plain sentences what changed and what it could mean
for a small business. Don't speculate beyond the text.
ADDED: {added}
REMOVED: {removed}""")
        cur.execute("UPDATE REGRADAR_DB.AI.BILL_DIFFS SET summary = %(s)s WHERE bill_id = %(b)s "
                    "AND from_version = %(f)s AND to_version = %(t)s",
                    {"s": summary, "b": r["bill_id"], "f": r["from_version"], "t": r["to_version"]})
        if i % 10 == 0:
            print(f"  {i}/{len(rows)}")
    print("done")


if __name__ == "__main__":
    main()
