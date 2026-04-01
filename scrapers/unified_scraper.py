# scrapers/unified_scraper.py
"""
Calls all platform scrapers and returns a merged deduplicated list.
Each job dict has at minimum: post_id, role, company_name, post_url,
raw_description, source_platform, keyword_matched.
"""
import asyncio
from config.settings import DEFAULT_LOCATION


async def scrape_all(
    keyword: str,
    platforms: list[str] | None = None,
    location: str = DEFAULT_LOCATION,
    count: int = 30,
) -> list[dict]:
    """
    platforms: list from ["wellfound", "linkedin", "indeed",
                          "naukri", "glassdoor", "remoteok"]
    Returns merged list of raw job dicts, tagged with keyword_matched.
    """
    if platforms is None:
        platforms = ["wellfound", "linkedin", "indeed", "naukri", "remoteok"]

    all_jobs: list[dict] = []

    # ── Wellfound (Playwright async) ──────────────────
    if "wellfound" in platforms:
        from scrapers.wellfound_scraper import scrape_wellfound
        wf_jobs = await scrape_wellfound(keyword)
        all_jobs.extend(wf_jobs)

    # ── JobSpy platforms (sync → run in thread) ───────
    spy_platforms = [p for p in platforms
                     if p in {"linkedin", "indeed", "naukri", "glassdoor", "zip_recruiter"}]
    if spy_platforms:
        from scrapers.jobspy_scraper import scrape_jobspy
        spy_jobs = await asyncio.to_thread(
            scrape_jobspy, keyword, spy_platforms, location, count
        )
        all_jobs.extend(spy_jobs)

    # ── RemoteOK (free API) ────────────────────────────
    if "remoteok" in platforms:
        from scrapers.jobspy_scraper import scrape_remoteok
        rok_jobs = await asyncio.to_thread(scrape_remoteok, keyword)
        all_jobs.extend(rok_jobs)

    # Tag keyword on every job
    for job in all_jobs:
        job["keyword_matched"] = keyword

    # Local dedup by post_id (cross-platform)
    seen: set[str] = set()
    unique: list[dict] = []
    for job in all_jobs:
        pid = job.get("post_id", "")
        if pid and pid not in seen:
            seen.add(pid)
            unique.append(job)

    print(f"\n[Unified] '{keyword}' → {len(unique)} unique jobs "
          f"(from {len(all_jobs)} total across {platforms})")
    return unique
