"""40 | Embed every rule (federal + Massachusetts) into AI.RULE_CHUNKS for vector search.

Incremental: only chunks not yet embedded with the current model are processed,
so Airflow's enrichment step can run it daily.

    python ai_jobs/40_embed_rules.py --limit 50   # quick test
    python ai_jobs/40_embed_rules.py              # incremental (default)
    python ai_jobs/40_embed_rules.py --rebuild    # delete this model's vectors and redo all
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.config import EMBED_DIM, EMBED_MODEL  # noqa: E402
from regradar_core.ai.embeddings import embed  # noqa: E402

BATCH = 2000
CHUNK_CHARS, OVERLAP = 900, 150


def federal_chunks(cur):
    rows = db.query("SELECT document_number, COALESCE(title, '') AS title, COALESCE(abstract, '') AS abstract "
                    "FROM REGRADAR_DB.SILVER.RULES WHERE document_number IS NOT NULL", cur=cur)
    for r in rows:
        text = f"{r['title']}. {r['abstract']}".strip(" .")
        if text:
            yield {"document_number": r["document_number"], "source_system": "Federal Register",
                   "chunk_id": 0, "chunk_text": text[:2000]}


def massachusetts_chunks(cur):
    text_col = db.pick("SILVER", "MA_REGULATIONS", ["FULL_TEXT", "TEXT", "REGULATION_TEXT", "CONTENT", "BODY"])
    cite_col = db.pick("SILVER", "MA_REGULATIONS", ["CITATION", "DOCUMENT_NUMBER"])
    if not (text_col and cite_col):
        print("  (skipping Massachusetts: no text/citation column in SILVER.MA_REGULATIONS)")
        return
    rows = db.query(f"""SELECT m.{cite_col} AS citation, COALESCE(r.title, m.{cite_col}) AS title,
                               m.{text_col} AS body
                        FROM REGRADAR_DB.SILVER.MA_REGULATIONS m
                        LEFT JOIN REGRADAR_DB.GOLD.DIM_RULE r
                          ON r.document_number = m.{cite_col} AND r.source_system = 'mass.gov'""", cur=cur)
    step = CHUNK_CHARS - OVERLAP
    for r in rows:
        body = " ".join(str(r["body"] or "").split())
        for i, start in enumerate(range(0, len(body), step)):
            piece = body[start:start + CHUNK_CHARS]
            yield {"document_number": r["citation"], "source_system": "mass.gov", "chunk_id": i,
                   "chunk_text": f"Massachusetts regulation {r['citation']}, {r['title']}: {piece}"[:2000]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    cur = db.cursor()
    db.ensure_ai_tables(cur)
    if args.rebuild:
        cur.execute("DELETE FROM REGRADAR_DB.AI.RULE_CHUNKS WHERE model = %(m)s", {"m": EMBED_MODEL})
    done = {(r["document_number"], int(r["chunk_id"])) for r in db.query(
        "SELECT document_number, chunk_id FROM REGRADAR_DB.AI.RULE_CHUNKS "
        "WHERE model = %(m)s AND document_number IS NOT NULL", {"m": EMBED_MODEL}, cur)}
    todo = [c for c in list(federal_chunks(cur)) + list(massachusetts_chunks(cur))
            if (c["document_number"], c["chunk_id"]) not in done]
    if args.limit:
        todo = todo[:args.limit]
    print(f"Model {EMBED_MODEL} ({EMBED_DIM} dims): {len(done):,} chunks already embedded, {len(todo):,} to do")

    t0 = time.time()
    for b in range(0, len(todo), BATCH):
        batch = todo[b:b + BATCH]
        vecs = embed([c["chunk_text"] for c in batch])
        for c, v in zip(batch, vecs):
            c["embedding"] = [round(float(x), 6) for x in v]
            c["model"] = EMBED_MODEL
        tmp = db.stage_and_copy(cur, "rule_chunks", batch)
        cur.execute(f"""INSERT INTO REGRADAR_DB.AI.RULE_CHUNKS
                        (DOCUMENT_NUMBER, SOURCE_SYSTEM, CHUNK_ID, CHUNK_TEXT, EMBEDDING, MODEL)
                        SELECT v:document_number::STRING, v:source_system::STRING, v:chunk_id::NUMBER,
                               v:chunk_text::STRING, v:embedding::ARRAY::VECTOR(FLOAT, {EMBED_DIM}),
                               v:model::STRING
                        FROM {tmp}""")
        print(f"  {min(b + BATCH, len(todo)):,}/{len(todo):,} chunks  ({time.time() - t0:.0f}s)")

    total = db.query("SELECT COUNT(*) AS chunks, COUNT(DISTINCT document_number) AS docs, "
                     "COUNT_IF(source_system = 'mass.gov') AS ma_chunks FROM REGRADAR_DB.AI.RULE_CHUNKS "
                     "WHERE model = %(m)s", {"m": EMBED_MODEL}, cur)[0]
    print(f"\nAI.RULE_CHUNKS now: {total['chunks']:,} chunks for {total['docs']:,} rules "
          f"({total['ma_chunks']:,} Massachusetts chunks)")


if __name__ == "__main__":
    main()
