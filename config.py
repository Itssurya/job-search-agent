"""Configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root
_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=_env_path)

# Database (Neon PostgreSQL)
DATABASE_URL = os.getenv("DATABASE_URL", "")

# OpenAI / ChatGPT (optional fallback) — keys start with sk-
OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY", "") or "").strip().strip('"').strip("'")

# Google Gemini (recommended) — keys start with AIza... (get at aistudio.google.com/apikey)
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY", "") or "").strip().strip('"').strip("'")

# If Gemini key was pasted into OPENAI_API_KEY by mistake, use it for Gemini only
if GEMINI_API_KEY == "" and OPENAI_API_KEY.startswith("AIza"):
    GEMINI_API_KEY = OPENAI_API_KEY
    OPENAI_API_KEY = ""
# e.g. models/gemini-flash-latest, models/gemini-2.5-flash, models/gemini-2.0-flash
GEMINI_MODEL = (os.getenv("GEMINI_MODEL", "models/gemini-2.5-flash") or "models/gemini-2.5-flash").strip()
# gemini | openai | auto (auto = Gemini if GEMINI_API_KEY set, else OpenAI)
AI_PROVIDER = (os.getenv("AI_PROVIDER", "auto") or "auto").strip().lower()
# Max jobs to score per run (0 = no limit). Use e.g. 25 to stay within free daily limits.
FILTER_MAX_LLM_JOBS = int(os.getenv("FILTER_MAX_LLM_JOBS", "0") or "0")

# HTTP API (single-user, no login): protect /v1/* with Authorization: Bearer <API_SECRET>
API_SECRET = (os.getenv("API_SECRET", "") or "").strip().strip('"').strip("'")
# Bind port for uvicorn (Fly/Render set PORT)
API_PORT = int(os.getenv("PORT", os.getenv("API_PORT", "8000")) or "8000")

# Email (optional)
EMAIL_TO = os.getenv("EMAIL_TO", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", "") or SMTP_USER

# Job search keywords
JOB_KEYWORDS = os.getenv("JOB_KEYWORDS", "Python, Machine Learning").split(",")
JOB_KEYWORDS = [k.strip() for k in JOB_KEYWORDS if k.strip()]

# Only jobs posted in the last 24 hours (LinkedIn URL filter; Wellfound/Naukri parse "posted" text)
PAST_24H_ONLY = os.getenv("PAST_24H_ONLY", "true").lower() == "true"

# Location / work-mode filtering (optional)
# Examples:
#   LOCATION_ALLOW=chennai,bengaluru,bangalore,india
#   MODE_ALLOW=remote,hybrid
LOCATION_ALLOW = [s.strip().lower() for s in os.getenv("LOCATION_ALLOW", "").split(",") if s.strip()]
MODE_ALLOW = [s.strip().lower() for s in os.getenv("MODE_ALLOW", "").split(",") if s.strip()]

# Resume path for matching (optional)
RESUME_PATH = os.getenv("RESUME_PATH", "")

# Candidate's Years of Experience (YoE) for strict job filtering
CANDIDATE_YOE = os.getenv("CANDIDATE_YOE", "2")

# Scheduler
SCHEDULE_HOUR = int(os.getenv("SCHEDULE_HOUR", "9"))
SCHEDULE_MINUTE = int(os.getenv("SCHEDULE_MINUTE", "0"))

# Optional: headless browser
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"

# CORS for dashboard: comma-separated origins (localhost vs 127.0.0.1 are different browsers).
# Default includes common Vite dev/preview ports.
_cors_raw = os.getenv(
    "FRONTEND_ORIGIN",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
)
FRONTEND_ORIGINS = [s.strip().rstrip("/") for s in _cors_raw.split(",") if s.strip()]
FRONTEND_ORIGIN = FRONTEND_ORIGINS[0] if FRONTEND_ORIGINS else "http://localhost:5173"
# IANA timezone for matching saved schedule slots (e.g. Asia/Kolkata, UTC)
SCHEDULER_TZ = (os.getenv("SCHEDULER_TZ", "UTC") or "UTC").strip()
