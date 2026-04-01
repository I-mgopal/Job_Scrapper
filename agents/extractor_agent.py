# agents/extractor_agent.py
"""
CrewAI-based extraction agent (Lyzr replacement).

Given raw job text from any platform, it uses an LLM to:
  - Extract all 20 required hackathon columns
  - Classify hiring intent
  - Identify primary vs secondary skills
  - Detect college/intern signals
  - Find contact info (email, phone)

Returns a populated JobPost object.
"""
import json
import re
from datetime import datetime

from schemas.job_schema import JobPost
from config.settings import LLM_MODEL, OPENAI_API_KEY, GROQ_API_KEY, LLM_PROVIDER

# ── Prompt template ───────────────────────────────────────────────────────────

EXTRACTION_PROMPT = """
You are an expert job data analyst. Extract structured information from the job posting below.

Return ONLY a valid JSON object with exactly these keys (use null for missing fields):

{{
  "role": "Job title / role name",
  "company_name": "Company name",
  "location": "City, State/Country",
  "primary_skills": "Top 3-5 technical skills as comma-separated string",
  "secondary_skills": "Additional nice-to-have skills as comma-separated string",
  "must_to_have": "Hard requirements (e.g. 'AWS certified, 5+ years Python')",
  "years_of_experience": "e.g. '3-5 years' or '2+ years'",
  "looking_for_college_students": true/false/null,
  "intern": true/false/null,
  "salary_package": "Salary info if present, else null",
  "email": "Email address if found in post, else null",
  "phone": "Phone number if found, else null",
  "hiring_intent": "One of: Active Hiring / Exploring / Referral / Unknown",
  "author_name": "Name of person who posted, if available",
  "author_linkedin_url": "LinkedIn URL of poster if present, else null",
  "date_posted": "Date posted if mentioned, else null"
}}

Rules:
- hiring_intent = "Active Hiring" if they say "we're hiring", "apply now", "open role"
- hiring_intent = "Referral" if they ask for referrals or say "DM me" 
- hiring_intent = "Exploring" if passive language like "looking for", "seeking"
- looking_for_college_students = true if they mention "freshers", "campus", "0 years exp", "college"
- intern = true if "intern", "internship", "trainee" appears
- primary_skills: most important hard/technical skills (Python, React, AWS etc.)
- secondary_skills: soft skills, domain knowledge, frameworks

KEYWORD MATCHED: {keyword}
PLATFORM: {platform}
POST URL: {url}

JOB POSTING:
{text}
"""


# ── LLM call ─────────────────────────────────────────────────────────────────

def _call_llm(prompt: str) -> str:
    """Direct Provider call — no CrewAI overhead for single extractions."""
    import openai
    
    # Configure for Groq or OpenAI
    if LLM_PROVIDER == "groq" and GROQ_API_KEY:
        client = openai.OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=GROQ_API_KEY
        )
    else:
        client = openai.OpenAI(api_key=OPENAI_API_KEY)

    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise job data extractor. "
                    "Always return valid JSON only. No markdown, no explanation."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        max_tokens=1000,
    )
    return response.choices[0].message.content.strip()


def _parse_json(raw: str) -> dict:
    """Strip markdown fences and parse JSON safely."""
    raw = re.sub(r"```json\s*", "", raw)
    raw = re.sub(r"```\s*", "", raw)
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Try extracting just the JSON object
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise


# ── Rule-based fallback (no LLM cost) ────────────────────────────────────────

_SKILL_KEYWORDS = [
    "python", "java", "javascript", "typescript", "react", "node",
    "aws", "gcp", "azure", "docker", "kubernetes", "sql", "nosql",
    "tensorflow", "pytorch", "llm", "openai", "langchain", "rag",
    "machine learning", "deep learning", "nlp", "data science",
    "fastapi", "django", "flask", "go", "rust", "c++", "scala",
]

def _rule_based_extract(raw: dict) -> dict:
    """Fill in blanks using simple regex rules on raw_description."""
    desc = (raw.get("raw_description") or "").lower()

    # Skills from keywords
    found = [kw for kw in _SKILL_KEYWORDS if kw in desc]
    if not raw.get("primary_skills") and found:
        raw["primary_skills"]   = ", ".join(found[:5])
        raw["secondary_skills"] = ", ".join(found[5:10])

    # Email
    if not raw.get("email"):
        emails = re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", desc)
        raw["email"] = emails[0] if emails else None

    # Phone
    if not raw.get("phone"):
        phones = re.findall(r"[\+]?[\d\s\-\(\)]{10,15}", desc)
        raw["phone"] = phones[0].strip() if phones else None

    # Intern
    if raw.get("intern") is None:
        raw["intern"] = bool(re.search(r"\bintern\b|\binternship\b|\btrainee\b", desc))

    # College students
    if raw.get("looking_for_college_students") is None:
        raw["looking_for_college_students"] = bool(
            re.search(r"\bfresher\b|\bcampus\b|\bcollege\b|\b0 year\b|\bentry.level\b", desc)
        )

    # Hiring intent
    if not raw.get("hiring_intent"):
        if re.search(r"\bwe.re hiring\b|\bapply now\b|\bopen role\b|\bopen position\b", desc):
            raw["hiring_intent"] = "Active Hiring"
        elif re.search(r"\breferral\b|\bdm me\b|\bconnect with\b", desc):
            raw["hiring_intent"] = "Referral"
        else:
            raw["hiring_intent"] = "Exploring"

    return raw


# ── Main extraction entry point ───────────────────────────────────────────────

def extract_job(raw: dict, use_llm: bool = True) -> JobPost:
    """
    Takes a raw job dict from any scraper and returns a populated JobPost.

    Args:
        raw:     dict with at least post_id, raw_description, source_platform
        use_llm: set False to skip LLM and use rule-based only (faster, free)
    """
    text     = (raw.get("raw_description") or "")[:4000]
    keyword  = raw.get("keyword_matched", "")
    platform = raw.get("source_platform", "")
    url      = raw.get("post_url", "")

    extracted: dict = {}

    if use_llm and OPENAI_API_KEY and text.strip():
        try:
            prompt    = EXTRACTION_PROMPT.format(
                text=text, keyword=keyword, platform=platform, url=url
            )
            raw_json  = _call_llm(prompt)
            extracted = _parse_json(raw_json)
        except Exception as e:
            print(f"  [Extractor] LLM failed ({e}), using rule-based fallback")
            extracted = {}

    # Merge scraped fields → extracted fields (scraped wins for id/url/dates)
    merged = {**extracted}

    # Always prefer scraped values for these
    for field in ["post_id", "post_url", "date_posted",
                  "source_platform", "keyword_matched", "raw_description"]:
        if raw.get(field):
            merged[field] = raw[field]

    # Scraper may already have skills/company/role — don't overwrite with null
    for field in ["role", "company_name", "location", "salary_package",
                  "primary_skills", "secondary_skills"]:
        if not merged.get(field) and raw.get(field):
            merged[field] = raw[field]

    # Rule-based fill for anything still missing
    merged = _rule_based_extract(merged)

    # Build JobPost, ignoring unknown keys
    valid_fields = JobPost.model_fields.keys()
    filtered     = {k: v for k, v in merged.items() if k in valid_fields}

    return JobPost(**filtered)
