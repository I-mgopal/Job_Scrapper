# main.py
"""
LinkedIn Job Intelligence Scout — Main Orchestrator
----------------------------------------------------
Run:
    python main.py
    python main.py --keywords "AI Engineer,LLM Developer" --platforms wellfound,naukri
    python main.py --no-llm        # skip LLM extraction (rule-based only, free)
    python main.py --dry-run       # scrape only, no Qdrant/Sheets write
"""
import argparse
import asyncio
import json
import os
import sys
from datetime import datetime

# ── Make imports work from project root ───────────────
sys.path.insert(0, os.path.dirname(__file__))

from config.settings import (
    DEFAULT_KEYWORDS, DEFAULT_LOCATION, OUTPUT_JSON, OUTPUT_XLSX
)


async def run(
    keywords: list[str],
    platforms: list[str],
    location: str,
    use_llm: bool,
    dry_run: bool,
):
    from memory.qdrant_store import ensure_collection, is_duplicate, upsert_job
    from scrapers.unified_scraper import scrape_all
    from agents.extractor_agent import extract_job
    from output.xlsx_writer import write_xlsx
    from output.sheets_writer import append_batch

    print("\n" + "═" * 60)
    print("  LinkedIn Job Intelligence Scout")
    print(f"  Keywords : {keywords}")
    print(f"  Platforms: {platforms}")
    print(f"  Location : {location}")
    print(f"  LLM mode : {'ON' if use_llm else 'OFF (rule-based)'}")
    print(f"  Dry run  : {dry_run}")
    print("═" * 60 + "\n")

    if not dry_run:
        ensure_collection()

    all_processed: list = []
    raw_cache:     list = []

    for keyword in keywords:
        print(f"\n{'─'*50}")
        print(f"🔍  Processing keyword: '{keyword}'")
        print(f"{'─'*50}")

        # 1. Scrape
        raw_jobs = await scrape_all(keyword, platforms, location)
        raw_cache.extend(raw_jobs)

        # 2. Process each job
        new_count  = 0
        skip_count = 0

        for raw in raw_jobs:
            post_id = raw.get("post_id", "")

            # 3. Qdrant dedup check
            if not dry_run and post_id and is_duplicate(post_id):
                skip_count += 1
                continue

            # 4. LLM / rule-based extraction
            try:
                job = extract_job(raw, use_llm=use_llm)
            except Exception as e:
                print(f"  ⚠ Extraction failed for {post_id}: {e}")
                continue

            # 5. Upsert to Qdrant
            if not dry_run:
                upsert_job(job)

            all_processed.append(job)
            new_count += 1

            print(
                f"  ✅ [{job.source_platform or '?':12s}] "
                f"{(job.role or 'Unknown role')[:40]:<40} "
                f"@ {(job.company_name or '?')[:25]}"
            )

        print(f"\n  Keyword '{keyword}': "
              f"{new_count} new  |  {skip_count} duplicates skipped")

    # 6. Save raw JSON cache
    os.makedirs("data", exist_ok=True)
    with open(OUTPUT_JSON, "w") as f:
        json.dump(raw_cache, f, indent=2, default=str)
    print(f"\n💾  Raw JSON saved → {OUTPUT_JSON}")

    if not all_processed:
        print("\n⚠  No jobs processed. Check scraper output above.")
        return

    # 7. Write Excel
    xlsx_path = write_xlsx(all_processed)

    # 8. Push to Google Sheets
    if not dry_run:
        pushed = append_batch(all_processed)
        if pushed:
            print(f"📊  Google Sheets: {pushed} rows written")
        else:
            print("📊  Google Sheets: skipped (check GOOGLE_SHEET_ID / creds)")

    # 9. Final summary
    print("\n" + "═" * 60)
    print(f"  ✅  DONE — {len(all_processed)} jobs processed")
    print(f"  📁  Excel  → {xlsx_path}")
    print(f"  📁  JSON   → {OUTPUT_JSON}")
    print("═" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(description="LinkedIn Job Intelligence Scout")
    parser.add_argument(
        "--keywords", type=str,
        default=",".join(DEFAULT_KEYWORDS),
        help="Comma-separated keywords, e.g. 'AI Engineer,LLM Developer'"
    )
    parser.add_argument(
        "--platforms", type=str,
        default="wellfound,linkedin,indeed,naukri,remoteok",
        help="Comma-separated platforms"
    )
    parser.add_argument(
        "--location", type=str, default=DEFAULT_LOCATION,
        help="Job location for JobSpy scrapers"
    )
    parser.add_argument(
        "--no-llm", action="store_true",
        help="Skip LLM extraction; use rule-based only (free)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Scrape and extract only; skip Qdrant and Sheets writes"
    )
    args = parser.parse_args()

    asyncio.run(run(
        keywords  = [k.strip() for k in args.keywords.split(",")],
        platforms = [p.strip() for p in args.platforms.split(",")],
        location  = args.location,
        use_llm   = not args.no_llm,
        dry_run   = args.dry_run,
    ))


if __name__ == "__main__":
    main()
