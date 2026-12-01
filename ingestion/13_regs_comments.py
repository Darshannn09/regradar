"""
RegRadar | 13_regs_comments.py
Downloads public comments from Regulations.gov for documents that are open for comment.

Input : data/regulations_gov_comments/open_doc_ids.txt   (one Regulations.gov document ID per line)
Output: data/regulations_gov_comments/comments_<DOCUMENT_ID>.json

Safe to stop and restart: documents that already have a file are skipped.
Documents the API refuses (withdrawn, not found) are logged and skipped, not fatal.
Quick test:  python ingestion/13_regs_comments.py --limit 2
"""
import argparse, json, os, pathlib, sys, time
import requests

try:                                    # reads the repo's .env when run on a laptop
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

KEY = os.getenv("REGS_API_KEY") or os.getenv("REGULATIONS_GOV_API_KEY") or os.getenv("DATA_GOV_API_KEY")
BASE = "https://api.regulations.gov/v4"
ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "regulations_gov_comments"
ID_FILE = OUT / "open_doc_ids.txt"
SKIPPED_FILE = OUT / "skipped_doc_ids.txt"
MAX_PER_DOC = int(os.getenv("MAX_COMMENTS_PER_DOC", "40"))   # keeps the overnight run within the API limit


def get(url, params=None):
    """GET with the API key, waiting politely when the hourly limit is close."""
    for attempt in range(8):
        r = requests.get(url, params={**(params or {}), "api_key": KEY}, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            wait = 60 * (attempt + 1)
            print(f"  status {r.status_code}, waiting {wait}s", flush=True)
            time.sleep(wait)
            continue
        r.raise_for_status()
        if int(r.headers.get("X-RateLimit-Remaining", 100)) < 10:
            print("  close to the rate limit, pausing 5 minutes", flush=True)
            time.sleep(300)
        return r.json()
    raise RuntimeError(f"Gave up after 8 attempts: {url}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="only process the first N documents")
    args = parser.parse_args()

    if not KEY:
        sys.exit("No API key found. Put REGS_API_KEY=... in your .env file.")
    if not ID_FILE.exists():
        print(f"{ID_FILE} not found yet - nothing to fetch. (It is created from SILVER once Snowflake is ready.)")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    doc_ids = [line.strip().strip('"') for line in ID_FILE.read_text().splitlines() if line.strip()]
    if args.limit:
        doc_ids = doc_ids[: args.limit]
    print(f"{len(doc_ids)} documents to check, up to {MAX_PER_DOC} comments each", flush=True)

    saved = skipped = 0
    for n, doc_id in enumerate(doc_ids, 1):
        out_file = OUT / f"comments_{doc_id}.json"
        if out_file.exists():
            continue
        try:
            doc = get(f"{BASE}/documents/{doc_id}")["data"]
            object_id = doc["attributes"]["objectId"]
            listing = get(f"{BASE}/comments", {"filter[commentOnId]": object_id,
                                               "page[size]": 250, "sort": "-postedDate"})
        except (requests.HTTPError, KeyError, RuntimeError) as err:
            print(f"[{n}/{len(doc_ids)}] {doc_id}: SKIPPED ({err})", flush=True)
            with SKIPPED_FILE.open("a") as fh:
                fh.write(f"{doc_id}\t{err}\n")
            skipped += 1
            continue

        comments = []
        for c in listing.get("data", [])[:MAX_PER_DOC]:
            try:
                comments.append(get(f"{BASE}/comments/{c['id']}")["data"])   # full text is only in the detail call
            except (requests.HTTPError, RuntimeError) as err:
                print(f"  comment {c['id']} skipped ({err})", flush=True)
        out_file.write_text(json.dumps({
            "document_id": doc_id,
            "document_title": doc["attributes"].get("title"),
            "comment_end_date": doc["attributes"].get("commentEndDate"),
            "total_comments": listing.get("meta", {}).get("totalElements"),
            "comments": comments,
        }))
        saved += 1
        print(f"[{n}/{len(doc_ids)}] {doc_id}: saved {len(comments)} comments", flush=True)

    print(f"Done. {saved} documents saved this run, {skipped} skipped (see {SKIPPED_FILE.name}).")


if __name__ == "__main__":
    main()