"""
RegRadar | 15_bill_diffs.py
Compares each bill text version with the one before it and records what was added and removed.
No API calls and no Snowflake: it only reads the files from 14_congress_bill_text.py.

Input : data/congress_text/*.json
Output: data/bill_diffs/bill_diffs.jsonl   (one line per pair of versions, columns of AI.BILL_DIFFS)
The SUMMARY column is left empty; Pranjal's LLM job fills it.
"""
import difflib, html, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
IN = ROOT / "data" / "congress_text"
OUT = ROOT / "data" / "bill_diffs"
MAX_CHARS = 50_000            # keeps each row a sensible size


def clean(raw_html):
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw_html))
    return [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    files = [f for f in IN.glob("*.json")]
    for f in files:
        bill = json.loads(f.read_text())
        versions = sorted(bill.get("versions", []), key=lambda v: v.get("date") or "")
        for old, new in zip(versions, versions[1:]):
            diff = difflib.unified_diff(clean(old["text"]), clean(new["text"]), lineterm="", n=0)
            added, removed = [], []
            for line in diff:
                if line.startswith("+") and not line.startswith("+++"):
                    added.append(line[1:])
                elif line.startswith("-") and not line.startswith("---"):
                    removed.append(line[1:])
            rows.append({
                "bill_id": bill["bill_id"],
                "from_version": old.get("type"),
                "to_version": new.get("type"),
                "added_text": "\n".join(added)[:MAX_CHARS],
                "removed_text": "\n".join(removed)[:MAX_CHARS],
                "summary": None,
            })
    out_file = OUT / "bill_diffs.jsonl"
    with out_file.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(f"{len(files)} bills read, {len(rows)} version-to-version diffs written to {out_file}")


if __name__ == "__main__":
    main()
