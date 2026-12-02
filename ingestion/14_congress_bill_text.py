"""
RegRadar | 14_congress_bill_text.py
Downloads every text version (introduced, reported, engrossed, enrolled...) of the small-business bills.

Input : data/congress_text/small_biz_bills.csv   (header: congress,bill_type,bill_number   e.g. 118,HR,815)
Output: data/congress_text/<congress>-<TYPE>-<number>.json   (same bill_id format as SILVER.BILLS)

Safe to stop and restart: bills that already have a file are skipped.
Quick test:  python ingestion/14_congress_bill_text.py --limit 1
"""
import argparse, csv, json, os, pathlib, sys, time
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

KEY = os.getenv("CONGRESS_API_KEY") or os.getenv("DATA_GOV_API_KEY") or os.getenv("REGS_API_KEY")
ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "congress_text"
BILL_FILE = OUT / "small_biz_bills.csv"


def get(url, params=None, as_json=True):
    for attempt in range(6):
        r = requests.get(url, params=params, timeout=90)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(60 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json() if as_json else r.text
    raise RuntimeError(f"Gave up after 6 attempts: {url}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    if not KEY:
        sys.exit("No API key found. Put CONGRESS_API_KEY=... in your .env file.")
    if not BILL_FILE.exists():
        print(f"{BILL_FILE} not found yet - nothing to fetch. (It is created from SILVER once Snowflake is ready.)")
        return

    rows = list(csv.DictReader(BILL_FILE.open()))
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} bills to fetch", flush=True)

    for n, row in enumerate(rows, 1):
        congress, btype, number = row["congress"].strip(), row["bill_type"].strip().upper(), row["bill_number"].strip()
        bill_id = f"{congress}-{btype}-{number}"
        out_file = OUT / f"{bill_id}.json"
        if out_file.exists():
            continue
        data = get(f"https://api.congress.gov/v3/bill/{congress}/{btype.lower()}/{number}/text",
                   {"api_key": KEY, "format": "json"})
        versions = []
        for v in data.get("textVersions", []):
            url = next((f["url"] for f in v.get("formats", []) if f.get("type") == "Formatted Text"), None)
            if url:
                versions.append({"type": v.get("type"), "date": v.get("date"),
                                 "url": url, "text": get(url, as_json=False)})
                time.sleep(0.5)
        out_file.write_text(json.dumps({"bill_id": bill_id, "versions": versions}))
        print(f"[{n}/{len(rows)}] {bill_id}: {len(versions)} text versions", flush=True)
        time.sleep(0.8)          # stays well under the Congress.gov hourly limit


if __name__ == "__main__":
    main()
