# scrapers/wellfound_scraper.py
"""
Wellfound scraper — 3 strategies, auto-fallback:
  1. Network interception  (best — captures raw GraphQL JSON)
  2. __NEXT_DATA__ parser  (no login, parses Apollo state)
  3. Login + interception  (most data, needs credentials)
"""
import asyncio
import json
import os
from datetime import datetime

from bs4 import BeautifulSoup

from config.settings import SCROLL_ROUNDS


# ─────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────

STEALTH_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

LAUNCH_ARGS = [
    "--no-sandbox",
    "--disable-blink-features=AutomationControlled",
    "--disable-dev-shm-usage",
    "--disable-infobars",
]


def _parse_startup_jobs(startup: dict) -> list[dict]:
    """Extract job dicts from a startup node returned by GraphQL."""
    jobs = []
    company  = startup.get("name", "")
    funding  = startup.get("funding", "")
    linkedin = startup.get("linkedInUrl", "")
    website  = startup.get("websiteUrl", startup.get("companyUrl", ""))

    for job in startup.get("jobs", []):
        jobs.append({
            "post_id":          f"wf_{job.get('id', '')}",
            "role":             job.get("title"),
            "company_name":     company,
            "location":         ", ".join(job.get("locationNames", [])),
            "remote":           job.get("remote"),
            "salary_package":   job.get("compensation"),
            "primary_skills":   ", ".join(
                s.get("name", "") for s in job.get("skills", [])[:5]
            ),
            "secondary_skills": ", ".join(
                s.get("name", "") for s in job.get("skills", [])[5:]
            ),
            "job_type":         job.get("jobType"),
            "date_posted":      job.get("liveStartAt", ""),
            "post_url":         "https://wellfound.com" + job.get("jobUrl", ""),
            "company_linkedin":  linkedin,
            "company_website":   website,
            "funding":           funding,
            "source_platform":   "wellfound",
        })
    return jobs


# ─────────────────────────────────────────────
# Strategy 1 — Network interception
# ─────────────────────────────────────────────

async def _strategy_intercept(keyword: str, scroll: int) -> list[dict]:
    """Intercepts Wellfound's own GraphQL responses — no HTML parsing needed."""
    try:
        from playwright.async_api import async_playwright
        from playwright_stealth import stealth_async
    except ImportError:
        print("[Wellfound] playwright-stealth not installed, skipping strategy 1")
        return []

    captured: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=LAUNCH_ARGS)
        ctx     = await browser.new_context(
            user_agent=STEALTH_UA,
            viewport={"width": 1440, "height": 900},
            locale="en-US",
            timezone_id="America/New_York",
        )
        page = await ctx.new_page()
        await stealth_async(page)

        # Block heavy assets — makes pages load faster
        await page.route(
            "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,mp4}",
            lambda r: r.abort()
        )

        async def on_response(response):
            if "graphql" not in response.url:
                return
            if response.status != 200:
                return
            try:
                body = await response.json()
                data = body.get("data", {})
                for startup in data.get("jobSearch", {}).get("startups", []):
                    captured.extend(_parse_startup_jobs(startup))
            except Exception:
                pass

        page.on("response", on_response)

        url = f"https://wellfound.com/jobs?q={keyword.replace(' ', '+')}"
        print(f"  [Strategy 1] Opening: {url}")
        await page.goto(url, wait_until="networkidle", timeout=30_000)

        for i in range(scroll):
            await page.keyboard.press("End")
            await asyncio.sleep(2.5)

            # Click "Load more" button if present
            btn = page.locator("button:has-text('Load more'), button:has-text('Show more')")
            if await btn.count() > 0:
                await btn.first.click()
                await asyncio.sleep(2)

            print(f"  [Strategy 1] Scroll {i+1}/{scroll} — {len(captured)} jobs")

        await browser.close()

    return captured


# ─────────────────────────────────────────────
# Strategy 2 — __NEXT_DATA__ Apollo State
# ─────────────────────────────────────────────

async def _strategy_next_data(keyword: str) -> list[dict]:
    """Parses Apollo state embedded in __NEXT_DATA__ script tag."""
    try:
        from playwright.async_api import async_playwright
        from playwright_stealth import stealth_async
    except ImportError:
        return []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=LAUNCH_ARGS)
        ctx     = await browser.new_context(
            user_agent=STEALTH_UA,
            viewport={"width": 1280, "height": 800},
        )
        page = await ctx.new_page()
        await stealth_async(page)

        url = f"https://wellfound.com/jobs?q={keyword.replace(' ', '+')}"
        print(f"  [Strategy 2] Opening: {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)

        try:
            await page.wait_for_selector("#__NEXT_DATA__", timeout=10_000)
        except Exception:
            await browser.close()
            return []

        html  = await page.content()
        await browser.close()

    soup   = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script:
        print("  [Strategy 2] __NEXT_DATA__ not found")
        return []

    raw    = json.loads(script.string)
    apollo = (
        raw.get("props", {})
           .get("pageProps", {})
           .get("apolloState", {})
    )

    jobs: list[dict] = []
    for key, node in apollo.items():
        if not key.startswith("JobListing:"):
            continue

        company_ref  = node.get("startup", {}).get("__ref", "")
        company_node = apollo.get(company_ref, {})

        skill_refs = node.get("skills", [])
        skills = []
        for ref in skill_refs:
            sn = apollo.get(ref.get("__ref", ""), {})
            name = sn.get("displayName") or sn.get("name")
            if name:
                skills.append(name)

        jobs.append({
            "post_id":          f"wf_{node.get('id', key.split(':')[-1])}",
            "role":             node.get("title"),
            "company_name":     company_node.get("name"),
            "location":         node.get("locationNames"),
            "remote":           node.get("remote"),
            "salary_package":   node.get("compensation"),
            "primary_skills":   ", ".join(skills[:5]),
            "secondary_skills": ", ".join(skills[5:]),
            "date_posted":      node.get("liveStartAt", ""),
            "post_url":         "https://wellfound.com" + node.get("jobUrl", ""),
            "company_website":  company_node.get("companyUrl"),
            "funding":          company_node.get("funding"),
            "source_platform":  "wellfound",
        })

    print(f"  [Strategy 2] Parsed {len(jobs)} jobs from __NEXT_DATA__")
    return jobs


# ─────────────────────────────────────────────
# Strategy 3 — Login + interception
# ─────────────────────────────────────────────

async def _strategy_login(keyword: str, scroll: int) -> list[dict]:
    """Logs in first for full data access, then intercepts GraphQL."""
    try:
        from playwright.async_api import async_playwright
        from playwright_stealth import stealth_async
    except ImportError:
        return []

    email    = os.getenv("WELLFOUND_EMAIL", "")
    password = os.getenv("WELLFOUND_PASSWORD", "")
    if not email or not password:
        print("  [Strategy 3] WELLFOUND_EMAIL / PASSWORD not set, skipping")
        return []

    captured: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=LAUNCH_ARGS)
        ctx     = await browser.new_context(
            user_agent=STEALTH_UA,
            viewport={"width": 1440, "height": 900},
        )

        # Load saved cookies if available
        cookie_file = "data/wellfound_cookies.json"
        if os.path.exists(cookie_file):
            with open(cookie_file) as f:
                await ctx.add_cookies(json.load(f))
            print("  [Strategy 3] Loaded saved cookies")

        page = await ctx.new_page()
        await stealth_async(page)

        # Check if already logged in
        await page.goto("https://wellfound.com", wait_until="domcontentloaded")
        if "login" in page.url:
            print("  [Strategy 3] Logging in...")
            await page.goto("https://wellfound.com/login", wait_until="networkidle")
            await page.fill('input[name="email"]',    email)
            await asyncio.sleep(1)
            await page.fill('input[name="password"]', password)
            await asyncio.sleep(1)
            await page.click('button[type="submit"]')
            await page.wait_for_load_state("networkidle")

            # Save cookies for next run
            os.makedirs("data", exist_ok=True)
            cookies = await ctx.cookies()
            with open(cookie_file, "w") as f:
                json.dump(cookies, f)
            print("  [Strategy 3] Login OK — cookies saved")

        async def on_response(response):
            if "graphql" not in response.url or response.status != 200:
                return
            try:
                body = await response.json()
                for startup in body.get("data", {}).get("jobSearch", {}).get("startups", []):
                    captured.extend(_parse_startup_jobs(startup))
            except Exception:
                pass

        page.on("response", on_response)
        url = f"https://wellfound.com/jobs?q={keyword.replace(' ', '+')}"
        await page.goto(url, wait_until="networkidle", timeout=30_000)

        for i in range(scroll):
            await page.keyboard.press("End")
            await asyncio.sleep(2.5)
            print(f"  [Strategy 3] Scroll {i+1}/{scroll} — {len(captured)} jobs")

        await browser.close()

    return captured


# ─────────────────────────────────────────────
# Public entry point — auto-fallback
# ─────────────────────────────────────────────

async def scrape_wellfound(keyword: str, scroll: int = SCROLL_ROUNDS) -> list[dict]:
    """
    Tries all 3 strategies in order, returns first successful result.
    Falls back gracefully if a strategy fails or is blocked.
    """
    print(f"\n[Wellfound] Scraping keyword: '{keyword}'")

    # Strategy 1
    jobs = await _strategy_intercept(keyword, scroll)
    if len(jobs) >= 3:
        print(f"[Wellfound] Strategy 1 succeeded: {len(jobs)} jobs")
        return jobs

    # Strategy 2
    print("[Wellfound] Strategy 1 insufficient, trying Strategy 2...")
    jobs = await _strategy_next_data(keyword)
    if len(jobs) >= 3:
        print(f"[Wellfound] Strategy 2 succeeded: {len(jobs)} jobs")
        return jobs

    # Strategy 3
    print("[Wellfound] Strategy 2 insufficient, trying Strategy 3 (login)...")
    jobs = await _strategy_login(keyword, scroll)
    print(f"[Wellfound] Strategy 3 result: {len(jobs)} jobs")
    return jobs
