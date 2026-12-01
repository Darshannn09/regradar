"""42 | Plain-English summaries + obligations per rule -> AI.RULE_SUMMARIES (local LLM, precomputed).

Default scope: rules tagged to an industry (BRIDGE_RULE_INDUSTRY, ~650) + the 3 Massachusetts
regulations. Resumable: skips rules already summarized with the current model.

    python ai_jobs/42_summarize_rules.py --limit 3   # check the output quality first
    caffeinate -i python ai_jobs/42_summarize_rules.py
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.config import LLM_MODEL  # noqa: E402
from regradar_core.ai.llm import chat_json  # noqa: E402

PROMPT = """You explain U.S. regulations to small-business owners in plain English.
Use ONLY the rule text below. Do not add facts that are not in the text.

Return JSON with exactly these keys:
  "summary": 2-3 sentences on what the rule does and why it matters,
  "obligations": a list of short actions a business must take (for a proposed rule: would have to take); [] if the text states none,
  "affects": one short phrase naming the kinds of businesses affected, or "not stated".

RULE
Title: {title}
Type: {document_type}   Agency: {agency}   Published: {published}   Effective: {effective}
Text: {body}
"""


def targets(cur, all_rules=False):
    type_col = db.pick("GOLD", "DIM_RULE", ["DOCUMENT_TYPE", "RULE_TYPE"])
    scope = "" if all_rules else (
        "WHERE r.source_system = 'mass.gov' "
        "OR r.rule_key IN (SELECT rule_key FROM REGRADAR_DB.GOLD.BRIDGE_RULE_INDUSTRY)")
    rows = db.query(f"""
        SELECT r.document_number, r.title, r.source_system,
               {f"r.{type_col}" if type_col else "NULL"} AS document_type,
               COALESCE(s.abstract, '') AS body, a.agency_name AS agency,
               pd.full_date AS published, ed.full_date AS effective
        FROM REGRADAR_DB.GOLD.DIM_RULE r
        JOIN REGRADAR_DB.GOLD.FACT_RULE f ON f.rule_key = r.rule_key
        LEFT JOIN REGRADAR_DB.SILVER.RULES s
               ON s.document_number = r.document_number AND r.source_system = 'Federal Register'
        LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
        LEFT JOIN REGRADAR_DB.GOLD.DIM_DATE pd ON pd.date_key = f.publication_date_key AND f.publication_date_key <> -1
        LEFT JOIN REGRADAR_DB.GOLD.DIM_DATE ed ON ed.date_key = f.effective_date_key AND f.effective_date_key <> -1
        {scope}
        ORDER BY r.source_system DESC, pd.full_date DESC NULLS LAST""", cur=cur)
    text_col = db.pick("SILVER", "MA_REGULATIONS", ["FULL_TEXT", "TEXT", "REGULATION_TEXT", "CONTENT", "BODY"])
    cite_col = db.pick("SILVER", "MA_REGULATIONS", ["CITATION", "DOCUMENT_NUMBER"])
    if text_col and cite_col:
        ma = {r["c"]: r["b"] for r in db.query(
            f"SELECT {cite_col} AS c, LEFT({text_col}, 6000) AS b FROM REGRADAR_DB.SILVER.MA_REGULATIONS", cur=cur)}
        for r in rows:
            if r["source_system"] == "mass.gov":
                r["body"], r["agency"] = ma.get(r["document_number"], ""), "Commonwealth of Massachusetts"
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--all-rules", action="store_true", help="every rule (many hours on a laptop)")
    args = ap.parse_args()

    cur = db.cursor()
    db.ensure_ai_tables(cur)
    done = {r["document_number"] for r in db.query(
        "SELECT DISTINCT document_number FROM REGRADAR_DB.AI.RULE_SUMMARIES WHERE model = %(m)s",
        {"m": LLM_MODEL}, cur)}
    todo = [r for r in targets(cur, args.all_rules) if r["document_number"] not in done and r["body"].strip()]
    if args.limit:
        todo = todo[:args.limit]
    print(f"Model {LLM_MODEL}: {len(done):,} already summarized, {len(todo):,} to do")

    t0, ok, failed = time.time(), 0, 0
    for i, r in enumerate(todo, 1):
        out = chat_json(PROMPT.format(title=r["title"], document_type=r["document_type"] or "",
                                      agency=r["agency"] or "", published=r["published"] or "n/a",
                                      effective=r["effective"] or "n/a", body=r["body"][:6000]))
        summary = str(out.get("summary") or "").strip()
        obligations = [str(o).strip() for o in (out.get("obligations") or []) if str(o).strip()]
        if not summary:
            failed += 1
            continue
        db.query("INSERT INTO REGRADAR_DB.AI.RULE_SUMMARIES (DOCUMENT_NUMBER, SUMMARY, OBLIGATIONS, AFFECTS, MODEL) "
                 "SELECT %(d)s, %(s)s, PARSE_JSON(%(o)s), %(a)s, %(m)s",
                 {"d": r["document_number"], "s": summary, "o": json.dumps(obligations),
                  "a": str(out.get("affects") or "not stated"), "m": LLM_MODEL}, cur)
        ok += 1
        if args.limit or i % 10 == 0:
            per = (time.time() - t0) / i
            print(f"  {i}/{len(todo)}  {per:.1f}s per rule, ~{per * (len(todo) - i) / 60:.0f} min left")
            if args.limit:
                print(f"    {r['document_number']}: {summary}\n    obligations: {obligations}")
    print(f"\nDone: {ok} summarized, {failed} failed (no valid JSON) in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
