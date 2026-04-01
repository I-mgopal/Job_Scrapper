# scrapers/jobspy_scraper.py
"""
Multi-platform scraper using JobSpy:
  - LinkedIn, Indeed, Naukri, Glassdoor, ZipRecruiter
Plus RemoteOK free public JSON API.
"""
import time
import requests
from config.settings import MAX_RESULTS_PER_SITE, DEFAULT_LOCATION


def scrape_jobspy(
    keyword: str,
    platforms: list[str] | None = None,
    location: str = DEFAULT_LOCATION,
    results: int = MAX_RESULTS_PER_SITE,
) -> list[dict]:
    """
    Scrapes LinkedIn, Indeed, Naukri, Glassdoor via JobSpy.
    Returns list of raw job dicts.
    """
    try:
        from jobspy import scrape_jobs
    except ImportError:
        print("[JobSpy] Not installed. Run: pip install python-jobspy")
        return []

    if platforms is None:
        platforms = ["linkedin", "indeed", "naukri", "glassdoor"]

    # Filter to only supported JobSpy platforms
    supported = {"linkedin", "indeed", "glassdoor", "zip_recruiter", "naukri", "google"}
    platforms  = [p for p in platforms if p in supported]

    if not platforms:
        return []

    print(f"[JobSpy] Scraping {platforms} for '{keyword}' in '{location}'")

    try:
        df = scrape_jobs(
            site_name=platforms,
            search_term=keyword,
            location=location,
            results_wanted=results,
            country_indeed="India",
            hours_old=168,           # last 7 days
            description_format="markdown",
        )
    except Exception as e:
        print(f"[JobSpy] Error: {e}")
        return []

    jobs = []
    for _, row in df.iterrows():
        # Build skills from description keywords (basic NLP-free extraction)
        desc = str(row.get("description", ""))

        jobs.append({
            "post_id":          f"spy_{row.get('id', '')}_{row.get('site', '')}",
            "role":             row.get("title"),
            "company_name":     row.get("company"),
            "location":         _fmt_location(row.get("location")),
            "salary_package":   _fmt_salary(row),
            "primary_skills":   "",          # filled by CrewAI extractor
            "secondary_skills": "",
            "must_to_have":     "",
            "years_of_experience": "",
            "date_posted":      str(row.get("date_posted", "")),
            "post_url":         row.get("job_url", ""),
            "email":            row.get("emails", ""),
            "source_platform":  row.get("site", ""),
            "raw_description":  desc[:3000],  # cap for LLM context
        })

    print(f"[JobSpy] Got {len(jobs)} jobs from {platforms}")
    return jobs


def scrape_remoteok(keyword: str) -> list[dict]:
    """Hits RemoteOK's free public JSON API — no scraping, no auth."""
    print(f"[RemoteOK] Fetching jobs for '{keyword}'")
    try:
        resp = requests.get(
            "https://remoteok.com/api",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        all_jobs = resp.json()[1:]   # index 0 is metadata
    except Exception as e:
        print(f"[RemoteOK] Error: {e}")
        return []

    kw_lower = keyword.lower()
    matched  = []
    for job in all_jobs:
        tags = " ".join(job.get("tags", [])).lower()
        if kw_lower in tags or kw_lower in job.get("position", "").lower():
            matched.append({
                "post_id":          f"rok_{job.get('id', '')}",
                "role":             job.get("position"),
                "company_name":     job.get("company"),
                "location":         "Remote",
                "primary_skills":   ", ".join(job.get("tags", [])[:5]),
                "secondary_skills": ", ".join(job.get("tags", [])[5:]),
                "date_posted":      job.get("date", ""),
                "post_url":         job.get("url", ""),
                "salary_package":   job.get("salary", ""),
                "source_platform":  "remoteok",
                "raw_description":  job.get("description", "")[:3000],
            })

    print(f"[RemoteOK] Matched {len(matched)} jobs")
    return matched


# ── Helpers ──────────────────────────────────────────

def _fmt_location(loc) -> str:
    if loc is None:
        return ""
    if hasattr(loc, "city"):
        parts = [loc.city, loc.state, loc.country]
        return ", ".join(p for p in parts if p)
    return str(loc)


def _fmt_salary(row) -> str:
    mn = row.get("min_amount")
    mx = row.get("max_amount")
    cu = row.get("currency", "")
    iv = row.get("interval", "")
    if mn and mx:
        return f"{cu}{int(mn):,} – {cu}{int(mx):,} / {iv}"
    if mn:
        return f"{cu}{int(mn):,}+ / {iv}"
    return ""
