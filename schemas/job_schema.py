# schemas/job_schema.py
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class JobPost(BaseModel):
    # ── Identity ──────────────────────────────────────
    post_id: str = ""

    # ── Core Job Info ─────────────────────────────────
    role: Optional[str]                       = None
    company_name: Optional[str]               = None
    location: Optional[str]                   = None

    # ── Skills ───────────────────────────────────────
    primary_skills: Optional[str]             = None   # comma-separated top skills
    secondary_skills: Optional[str]           = None
    must_to_have: Optional[str]               = None

    # ── Experience & Type ─────────────────────────────
    years_of_experience: Optional[str]        = None
    looking_for_college_students: Optional[bool] = None
    intern: Optional[bool]                    = None

    # ── Compensation ──────────────────────────────────
    salary_package: Optional[str]             = None

    # ── Contact ───────────────────────────────────────
    email: Optional[str]                      = None
    phone: Optional[str]                      = None

    # ── Hiring Signal ─────────────────────────────────
    hiring_intent: Optional[str]              = None   # Active / Exploring / Referral

    # ── Author / Post Meta ────────────────────────────
    author_name: Optional[str]                = None
    author_linkedin_url: Optional[str]        = None
    post_url: Optional[str]                   = None
    date_posted: Optional[str]                = None
    date_processed: str                       = Field(
        default_factory=lambda: datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    )
    keyword_matched: Optional[str]            = None

    # ── Extra fields from scrapers (not in sheet) ─────
    source_platform: Optional[str]            = None
    raw_description: Optional[str]            = None

    def to_sheet_row(self) -> list:
        """Returns values in exact hackathon column order."""
        return [
            self.post_id,
            self.role,
            self.company_name,
            self.location,
            self.primary_skills,
            self.secondary_skills,
            self.must_to_have,
            self.years_of_experience,
            "Yes" if self.looking_for_college_students else ("No" if self.looking_for_college_students is not None else ""),
            "Yes" if self.intern else ("No" if self.intern is not None else ""),
            self.salary_package,
            self.email,
            self.phone,
            self.hiring_intent,
            self.author_name,
            self.author_linkedin_url,
            self.post_url,
            self.date_posted,
            self.date_processed,
            self.keyword_matched,
        ]
