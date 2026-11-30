"""Search evaluation: precision@10 and hit@3 for vector-only, keyword-only, and hybrid search.

    Step 1  python eval/search_eval.py --export
            -> eval/results/search_runs.csv   (top 10 per query per method)
            -> eval/results/search_labels.csv (one row per query x document, 'relevant' pre-filled)
    Step 2  open search_labels.csv, CHECK EVERY 'relevant' VALUE BY HAND (1 = relevant, 0 = not), save
    Step 3  python eval/search_eval.py --score
            -> table per method, saved to REGRADAR_DB.APP.SEARCH_EVAL
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL_DIR.parent))

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.search import match  # noqa: E402

METHODS = {"vector": (1.0, 0.0, 0.0), "keyword": (0.0, 1.0, 0.0), "hybrid": None}
RESULTS = EVAL_DIR / "results"
RUNS, LABELS = RESULTS / "search_runs.csv", RESULTS / "search_labels.csv"


def guess(q, doc, title, cfr_by_doc):
    """Pre-fill only. A person must confirm every label before scoring."""
    t = (title or "").lower()
    return int(doc in q.get("documents", [])
               or bool(set(q.get("cfr", [])) & cfr_by_doc.get(doc, set()))
               or any(k in t for k in q.get("keywords", [])))


def export(queries):
    RESULTS.mkdir(exist_ok=True)
    runs, docs = [], {}
    for q in queries:
        for method, w in METHODS.items():
            for rank, r in enumerate(match(q["naics"], q["query"], limit=10, weights=w), 1):
                runs.append({"qid": q["id"], "method": method, "rank": rank,
                             "document_number": r["document_number"], "score": r["score"]})
                docs[(q["id"], r["document_number"])] = r["title"]
        print(f"  {q['id']}: exported")
    nums = sorted({d for _, d in docs})
    cfr_by_doc = defaultdict(set)
    for b in range(0, len(nums), 500):
        params = {f"d{i}": d for i, d in enumerate(nums[b:b + 500])}
        for r in db.query("SELECT document_number, cfr_citation FROM REGRADAR_DB.SILVER.RULE_CFR_PARTS "
                          "WHERE document_number IN (" + ", ".join(f"%({k})s" for k in params) + ")", params):
            cfr_by_doc[r["document_number"]].add(r["cfr_citation"])
    qmap = {q["id"]: q for q in queries}
    with open(RUNS, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(runs[0]))
        w.writeheader()
        w.writerows(runs)
    with open(LABELS, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["qid", "query", "document_number", "title", "relevant"])
        for (qid, doc), title in sorted(docs.items()):
            w.writerow([qid, qmap[qid]["query"], doc, title, guess(qmap[qid], doc, title, cfr_by_doc)])
    print(f"\nWrote {RUNS.name} and {LABELS.name} ({len(docs)} judgments). "
          f"Now check every 'relevant' value by hand, then run --score.")


def score():
    labels = {(r["qid"], r["document_number"]): r["relevant"].strip() == "1"
              for r in csv.DictReader(open(LABELS, encoding="utf-8"))}
    ranked = defaultdict(list)
    for r in csv.DictReader(open(RUNS, encoding="utf-8")):
        ranked[(r["method"], r["qid"])].append((int(r["rank"]), r["document_number"]))
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    cur = db.cursor()
    db.ensure_ai_tables(cur)
    summary = defaultdict(list)
    for (method, qid), items in sorted(ranked.items()):
        rel = [labels.get((qid, d), False) for _, d in sorted(items)]
        p10, hit3 = sum(rel[:10]) / 10, any(rel[:3])
        summary[method].append((p10, hit3))
        cur.execute("INSERT INTO REGRADAR_DB.APP.SEARCH_EVAL (RUN_ID, METHOD, QID, P_AT_10, HIT_AT_3) "
                    "VALUES (%(r)s, %(m)s, %(q)s, %(p)s, %(h)s)",
                    {"r": run_id, "m": method, "q": qid, "p": p10, "h": hit3})
    print(f"\nrun {run_id}\n{'method':<10}{'precision@10':>14}{'hit@3':>10}")
    for method in METHODS:
        vals = summary.get(method, [])
        if vals:
            print(f"{method:<10}{100 * sum(p for p, _ in vals) / len(vals):>13.1f}%"
                  f"{100 * sum(h for _, h in vals) / len(vals):>9.1f}%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--export", action="store_true")
    g.add_argument("--score", action="store_true")
    args = ap.parse_args()
    qs = json.loads((EVAL_DIR / "search_queries.json").read_text(encoding="utf-8"))
    export(qs) if args.export else score()
