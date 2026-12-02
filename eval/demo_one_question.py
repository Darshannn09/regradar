"""Live demo: one question, answered BEFORE and AFTER applying Spider 2.0's techniques.

    python eval/demo_one_question.py --qid Q21
    python eval/demo_one_question.py --qid Q20 --docs eval/schema_docs_v1.md
    python eval/demo_one_question.py --list
Nothing is saved; it only reads from Snowflake. The AI's SQL is read-only (SELECT/WITH).
"""
import argparse
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import text2sql_eval as t  # noqa: E402

LINE = "-" * 78


def short(rows):
    if rows is None:
        return "(no result)"
    return f"{rows[:5]}{' ...' if len(rows) > 5 else ''}"


def run_before(cur, model, q, schema):
    prompt = t.baseline_prompt(schema, q["question"])
    text, seconds = t.complete(cur, model, prompt)
    sql = t.extract_sql(text)
    rows, error = t.run_sql(cur, sql)
    return sql, rows, error, seconds, len(prompt)


def run_after(cur, model, q, schema, docs, samples):
    history, total_s, total_chars = [], 0.0, 0
    for attempt in range(1, t.MAX_ATTEMPTS + 1):
        prompt = t.spider2_prompt(schema, docs, samples, q["question"], history)
        text, seconds = t.complete(cur, model, prompt)
        total_s += seconds
        total_chars += len(prompt)
        sql = t.extract_sql(text)
        rows, error = t.run_sql(cur, sql)
        print(f"\n  Attempt {attempt}  ({seconds:.1f}s, prompt ~{len(prompt) // 4:,} tokens)")
        print(textwrap.indent(sql or "(no SQL)", "    "))
        if error:
            print(f"    Snowflake: ERROR {error}")
            print("    -> error sent back to the model, retrying")
            history.append((sql, f"ERROR: {error}"))
        elif not rows:
            print("    Snowflake: 0 rows")
            print("    -> empty result sent back to the model, retrying")
            history.append((sql, "The query ran but returned 0 rows."))
        else:
            print(f"    Snowflake: {short(rows)}")
            return sql, rows, None, attempt, total_s, total_chars
    return sql, rows, error, t.MAX_ATTEMPTS, total_s, total_chars


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qid", default="Q21")
    ap.add_argument("--provider", default="ollama", choices=["cortex", "ollama", "openai"])
    ap.add_argument("--model", default="qwen2.5-coder:7b")
    ap.add_argument("--docs", default=str(t.EVAL_DIR / "schema_docs.md"))
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    questions = json.loads((t.EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    if args.list:
        for q in questions:
            print(f"{q['id']}  [{q['pattern']}]  {q['question']}")
        return
    q = next((x for x in questions if x["id"] == args.qid), None)
    if not q:
        raise SystemExit(f"No question {args.qid}. Use --list to see the ids.")

    t.PROVIDER = args.provider
    conn, cur = t.connect()
    docs = Path(args.docs).read_text(encoding="utf-8")
    schema, samples = t.schema_listing(cur), t.sample_values(cur)
    gold_rows, _ = t.run_sql(cur, q["gold_sql"])

    print("=" * 78)
    print(f"QUESTION {q['id']}  [{q['pattern']}]")
    print(f"  {q['question']}")
    print(f"MODEL: {args.provider}:{args.model}    DOCS: {Path(args.docs).name}")
    print(f"CORRECT ANSWER (from our gold SQL): {short(gold_rows)}")
    print("=" * 78)

    print(f"\n{LINE}\nBEFORE: the model sees table and column names only\n{LINE}")
    b_sql, b_rows, b_err, b_s, b_chars = run_before(cur, args.model, q, schema)
    print(textwrap.indent(b_sql or "(no SQL)", "    "))
    print(f"    Snowflake: {'ERROR ' + b_err if b_err else short(b_rows)}")
    b_ok = t.is_correct(gold_rows, b_rows)

    print(f"\n{LINE}\nAFTER: + documentation + real sample values + feedback loop\n{LINE}")
    a_sql, a_rows, a_err, a_n, a_s, a_chars = run_after(cur, args.model, q, schema, docs, samples)
    a_ok = t.is_correct(gold_rows, a_rows)

    print(f"\n{'=' * 78}\nSCORECARD for {q['id']}")
    print(f"  {'':<10}{'result':<10}{'attempts':>10}{'time':>10}{'prompt':>16}")
    print(f"  {'BEFORE':<10}{'PASS' if b_ok else 'FAIL':<10}{1:>10}{b_s:>9.1f}s{b_chars // 4:>12,} tok")
    print(f"  {'AFTER':<10}{'PASS' if a_ok else 'FAIL':<10}{a_n:>10}{a_s:>9.1f}s{a_chars // 4:>12,} tok")
    print("=" * 78)
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
