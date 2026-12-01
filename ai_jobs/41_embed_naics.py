"""41 | Embed NAICS index terms + 6-digit titles into AI.NAICS_INDEX_EMB (for the Profile Matcher).

Needs the Census "2022 NAICS Index File" (.xlsx) from census.gov/naics, saved in data/naics/
or ~/Downloads. Without it, only the 1,012 official titles are used (weaker matching).

    python ai_jobs/41_embed_naics.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.config import EMBED_DIM, EMBED_MODEL, REPO_ROOT  # noqa: E402
from regradar_core.ai.embeddings import embed  # noqa: E402


def find_index_file():
    for folder in [REPO_ROOT / "data" / "naics", Path.home() / "Downloads", Path.home() / "Desktop"]:
        files = sorted(set(folder.glob("*Index*.xlsx")) | set(folder.glob("*index*.xlsx")))
        if files:
            return files[-1]
    return None


def index_terms():
    src = find_index_file()
    if not src:
        print("  NAICS Index File not found: using official titles only. "
              "Download '2022 NAICS Index File' from census.gov/naics into data/naics/ for better matching.")
        return []
    print(f"  reading {src.name}")
    df = pd.read_excel(src, dtype=str)
    code_col = next(c for c in df.columns if "naics" in c.lower() or "code" in c.lower())
    desc_col = next(c for c in df.columns if c != code_col and
                    any(w in c.lower() for w in ("desc", "index", "title")))
    out = []
    for code, desc in zip(df[code_col], df[desc_col]):
        code, desc = str(code).strip(), " ".join(str(desc).split())
        if re.fullmatch(r"\d{6}", code) and desc and desc.lower() != "nan":
            out.append({"naics_code": code, "description": desc, "source": "index"})
    return out


def main():
    cur = db.cursor()
    db.ensure_ai_tables(cur)
    rows = index_terms()
    titles = db.query("SELECT naics_code, naics_title FROM REGRADAR_DB.GOLD.DIM_INDUSTRY "
                      "WHERE REGEXP_LIKE(naics_code, '[0-9]{6}')", cur=cur)
    rows += [{"naics_code": t["naics_code"], "description": t["naics_title"], "source": "title"} for t in titles]
    seen, unique = set(), []
    for r in rows:
        key = (r["naics_code"], r["description"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(r)
    print(f"  {len(unique):,} terms to embed ({len(titles):,} titles)")

    vecs = embed([r["description"] for r in unique], batch_size=256)
    cur.execute("DELETE FROM REGRADAR_DB.AI.NAICS_INDEX_EMB WHERE model = %(m)s", {"m": EMBED_MODEL})
    for b in range(0, len(unique), 5000):
        batch = unique[b:b + 5000]
        for r, v in zip(batch, vecs[b:b + 5000]):
            r["embedding"] = [round(float(x), 6) for x in v]
            r["model"] = EMBED_MODEL
        tmp = db.stage_and_copy(cur, "naics_index", batch)
        cur.execute(f"""INSERT INTO REGRADAR_DB.AI.NAICS_INDEX_EMB (NAICS_CODE, DESCRIPTION, SOURCE, EMBEDDING, MODEL)
                        SELECT v:naics_code::STRING, v:description::STRING, v:source::STRING,
                               v:embedding::ARRAY::VECTOR(FLOAT, {EMBED_DIM}), v:model::STRING FROM {tmp}""")
    n = db.query("SELECT COUNT(*) AS n FROM REGRADAR_DB.AI.NAICS_INDEX_EMB WHERE model = %(m)s",
                 {"m": EMBED_MODEL}, cur)[0]["n"]
    print(f"AI.NAICS_INDEX_EMB now has {n:,} rows")


if __name__ == "__main__":
    main()
