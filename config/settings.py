# config/settings.py
import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM ──────────────────────────────────────────────
OPENAI_API_KEY   = os.getenv("OPENAI_API_KEY", "")
GROQ_API_KEY     = os.getenv("GROQ_API_KEY", "")
LLM_PROVIDER     = os.getenv("LLM_PROVIDER", "openai").lower()  # "openai" or "groq"
LLM_MODEL        = os.getenv("LLM_MODEL", "gpt-4o-mini")

# ── Qdrant ───────────────────────────────────────────
QDRANT_URL       = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY   = os.getenv("QDRANT_API_KEY", "")         # leave blank for local
COLLECTION_NAME  = "linkedin_job_scout"
EMBEDDING_MODEL  = "all-MiniLM-L6-v2"                      # 384-dim, fast & free
VECTOR_SIZE      = 384

# ── Google Sheets ─────────────────────────────────────
GOOGLE_SHEET_ID      = os.getenv("GOOGLE_SHEET_ID", "")
GOOGLE_CREDS_FILE    = os.getenv("GOOGLE_CREDS_FILE", "config/google_creds.json")
WORKSHEET_NAME       = "Jobs"

# ── Scraper ───────────────────────────────────────────
DEFAULT_KEYWORDS     = ["AI Engineer", "ML Engineer", "LLM Developer", "Data Scientist"]
DEFAULT_LOCATION     = "India"
MAX_RESULTS_PER_SITE = 50
SCROLL_ROUNDS        = 6          # Wellfound Playwright scroll depth
REQUEST_DELAY        = 2.5        # seconds between requests (be polite)

# ── Platforms ─────────────────────────────────────────
PLATFORMS = ["wellfound", "linkedin", "indeed", "naukri"]

# ── Output ────────────────────────────────────────────
OUTPUT_XLSX = "data/jobs_output.xlsx"
OUTPUT_JSON = "data/raw_jobs.json"

# The 20 required hackathon columns (in order)
REQUIRED_COLUMNS = [
    "Post ID",
    "Role",
    "Company Name",
    "Location",
    "Primary Skills",
    "Secondary Skills",
    "Must To Have",
    "Years of Experience",
    "Looking For College Students",
    "Intern",
    "Salary Package",
    "Email",
    "Phone",
    "Hiring Intent",
    "Author Name",
    "Author LinkedIn URL",
    "Post URL",
    "Date Posted",
    "Date Processed",
    "Keyword Matched",
]
