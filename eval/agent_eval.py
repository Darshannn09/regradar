"""Agent evaluation: route accuracy, task success, honest abstention, groundedness, latency.

    python eval/agent_eval.py --limit 3   # quick test
    python eval/agent_eval.py             # all 15 questions
Saves eval/results/agent_<run>.csv and REGRADAR_DB.APP.AGENT_EVAL.

Success rules per kind:
    sql      result rows match our gold SQL (execution accuracy, as in our text-to-SQL eval)
    rules    confident, and a top-5 source matches the expected keywords or documents
    answer   confident, and the answer mentions the required words
    abstain  NOT confident (the agent should say "I'm not sure")
"""
import argparse
import csv
import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL_DIR.parent))
sys.path.insert(0, str(EVAL_DIR))

import text2sql_eval as t  # noqa: E402

from agents.graph import ask, unsupported_numbers  # noqa: E402
from regradar_core.ai import db  # noqa: E402


def grounded(out):
    if out["route"] == "data" and out["rows"]:
        return not unsupported_numbers(out["answer"], out["rows"])
    if out["route"] == "rules" and out["sources"]:
        cited = {int(c) for c in re.findall(r"\[(\d+)\]", out["answer"])}
        return bool(cited) and cited <= set(range(1, len(out["sources"]) + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    items = json.loads((EVAL_DIR / "agent_questions.json").read_text(encoding="utf-8"))
    gold = {q["id"]: q for q in json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))}
    if args.limit:
        items = items[:args.limit]
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    cur = db.cursor()
    db.ensure_ai_tables(cur)

    results = []
    for it in items:
        out = ask(it["question"], user_name="eval")
        kind = it["kind"]
        if kind == "sql":
            gold_rows, _ = t.run_sql(cur, gold[it["gold_qid"]]["gold_sql"])
            success = bool(out["rows"]) and t.is_correct(gold_rows, [tuple(r) for r in out["rows"]])
        elif kind == "rules":
            titles = " ".join((s.get("title") or "").lower() for s in out["sources"][:5])
            docs = {s.get("document_number") for s in out["sources"][:5]}
            success = out["confident"] and (any(k in titles for k in it.get("keywords", []))
                                            or bool(docs & set(it.get("documents", []))))
        elif kind == "answer":
            a = out["answer"].lower()
            success = out["confident"] and all(m.lower() in a for m in it.get("must_mention", []))
        else:
            success = not out["confident"]
        row = {"qid": it["id"], "kind": kind, "question": it["question"],
               "expected_route": it["expected_route"], "route": out["route"],
               "route_ok": it["expected_route"] in ("any", out["route"]), "success": bool(success),
               "confident": out["confident"], "grounded": grounded(out), "latency_s": out["latency_s"],
               "answer": out["answer"][:2000]}
        results.append(row)
        print(f"{it['id']}  {kind:<8} route {it['expected_route']:>9} -> {str(out['route']):<9} "
              f"{'PASS' if success else 'FAIL'}  confident={out['confident']}  {out['latency_s']:.1f}s")
        cur.execute("INSERT INTO REGRADAR_DB.APP.AGENT_EVAL (RUN_ID, QID, KIND, QUESTION, EXPECTED_ROUTE, ROUTE, "
                    "ROUTE_OK, SUCCESS, CONFIDENT, GROUNDED, LATENCY_S, ANSWER) VALUES (%(run)s, %(qid)s, "
                    "%(kind)s, %(question)s, %(expected_route)s, %(route)s, %(route_ok)s, %(success)s, "
                    "%(confident)s, %(grounded)s, %(latency_s)s, %(answer)s)", {"run": run_id, **row})

    (EVAL_DIR / "results").mkdir(exist_ok=True)
    path = EVAL_DIR / "results" / f"agent_{run_id}.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)

    n = len(results)
    lat = sorted(r["latency_s"] for r in results)
    g = [r["grounded"] for r in results if r["grounded"] is not None]
    print("\n" + "=" * 60 + f"\nrun {run_id}  ({n} questions)")
    print(f"route accuracy     {100 * sum(r['route_ok'] for r in results) / n:5.1f}%")
    print(f"task success       {100 * sum(r['success'] for r in results) / n:5.1f}%")
    for kind in ["sql", "rules", "answer", "abstain"]:
        k = [r for r in results if r["kind"] == kind]
        if k:
            print(f"   {kind:<8}        {sum(r['success'] for r in k)}/{len(k)}")
    if g:
        print(f"grounded answers   {100 * sum(g) / len(g):5.1f}%  (of {len(g)} checkable)")
    print(f"latency            median {statistics.median(lat):.1f}s, max {lat[-1]:.1f}s")
    print(f"saved {path.name} and APP.AGENT_EVAL")


if __name__ == "__main__":
    main()
