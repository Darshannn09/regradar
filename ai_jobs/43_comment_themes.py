"""43 | Themes in public comments -> AI.COMMENT_THEMES.

For each Regulations.gov document with enough comments: embed the comments, cluster them
with k-means, and let the local LLM name each cluster from its most typical comments.
Reads Darshan's SILVER.COMMENTS (column names are detected; override with --doc-col/--text-col).

    python ai_jobs/43_comment_themes.py
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.config import LLM_MODEL  # noqa: E402
from regradar_core.ai.embeddings import embed  # noqa: E402
from regradar_core.ai.llm import chat_json  # noqa: E402

ATTACHMENT_ONLY = re.compile(r"^\s*(please\s+)?see (the )?attach|^\s*attached\b", re.I)

LABEL_PROMPT = """These public comments on a U.S. regulation belong to one group.
Give the group a short, neutral label (max 8 words) describing the shared point.
Return JSON like {{"label": "Costs too high for small farms"}}.
Comments:
{examples}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc-col")
    ap.add_argument("--text-col")
    ap.add_argument("--min-comments", type=int, default=8)
    ap.add_argument("--max-themes", type=int, default=5)
    args = ap.parse_args()

    cur = db.cursor()
    db.ensure_ai_tables(cur)
    doc_col = args.doc_col or db.pick("SILVER", "COMMENTS", [
        "COMMENT_ON_DOCUMENT_ID", "DOCUMENT_ID", "COMMENT_ON_ID", "REGS_GOV_DOCUMENT_ID"])
    text_col = args.text_col or db.pick("SILVER", "COMMENTS", ["COMMENT_TEXT", "COMMENT", "TEXT", "BODY"])
    if not (doc_col and text_col):
        sys.exit("SILVER.COMMENTS not found, or its columns have other names. "
                 "Ask Darshan, then pass --doc-col and --text-col.")

    groups, attachment_only = defaultdict(list), 0
    for r in db.query(f"SELECT {doc_col} AS doc, {text_col} AS txt FROM REGRADAR_DB.SILVER.COMMENTS "
                      f"WHERE {text_col} IS NOT NULL", cur=cur):
        txt = " ".join(str(r["txt"]).split())
        if len(txt) < 25 or ATTACHMENT_ONLY.search(txt):
            attachment_only += 1
            continue
        groups[r["doc"]].append(txt[:1500])
    print(f"{len(groups)} documents with comment text; {attachment_only:,} comments skipped "
          f"(empty or 'see attached')")

    for doc, texts in groups.items():
        if len(texts) < args.min_comments:
            continue
        texts = texts[:2000]
        vecs = np.asarray(embed(texts))
        k = max(2, min(args.max_themes, len(texts) // 8))
        km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(vecs)
        cur.execute("DELETE FROM REGRADAR_DB.AI.COMMENT_THEMES WHERE document_id = %(d)s", {"d": doc})
        for theme in range(k):
            idx = np.where(km.labels_ == theme)[0]
            dist = np.linalg.norm(vecs[idx] - km.cluster_centers_[theme], axis=1)
            typical = [texts[i] for i in idx[np.argsort(dist)[:5]]]
            label = str(chat_json(LABEL_PROMPT.format(
                examples="\n".join(f"- {t[:400]}" for t in typical))).get("label") or f"Theme {theme + 1}")
            cur.execute("INSERT INTO REGRADAR_DB.AI.COMMENT_THEMES "
                        "(DOCUMENT_ID, THEME_ID, LABEL, COMMENT_COUNT, EXAMPLE_TEXT, MODEL) "
                        "VALUES (%(d)s, %(t)s, %(l)s, %(n)s, %(e)s, %(m)s)",
                        {"d": doc, "t": theme + 1, "l": label[:200], "n": int(len(idx)),
                         "e": typical[0][:1000], "m": LLM_MODEL})
        print(f"  {doc}: {len(texts)} comments -> {k} themes")


if __name__ == "__main__":
    main()
