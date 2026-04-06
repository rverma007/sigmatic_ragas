"""
config.py — All configurable settings for Sigmatic RAGAS Evaluation

Edit this file to change credentials, questions, DB connection, or OpenAI settings.
Everything in this file is the SINGLE source of truth for the evaluation run.

Sensitive values (API keys, DB password) are loaded from .env file.
Create a .env file in the project root — see README.md for details.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # loads all values from .env into environment

# ─── Project Paths ────────────────────────────────────────────────────────────
# Base directory of this project (auto-detected — do not change)
BASE_DIR        = Path(__file__).parent.resolve()

# Sub-folders (created automatically on first run)
REPORTS_DIR     = BASE_DIR / "reports"       # ragas_report.json, ragas_history.json
SCREENSHOTS_DIR = BASE_DIR / "screenshots"   # browser screenshots for debugging

# ─── Sigmatic Credentials ────────────────────────────────────────────────────
# Target dashboard URL — change this to switch environments (staging / prod)
URL      = "https://staging.sigmatic.ai/dashboard/"
EMAIL    = "admin@sigmatic.ai"
PASSWORD = "admin123"

# ─── Question to Ask ─────────────────────────────────────────────────────────
# This question is typed into the Smart Assistance chat on the dashboard.
QUESTION = "Give me count of surgeons"

# ─── Ground Truth (FALLBACK only — used if DB connection fails) ──────────────
# Keep this as a sensible fallback when the DB is unreachable.
GROUND_TRUTH = (
    "ruchika."
)

# ─── PostgreSQL Connection ───────────────────────────────────────────────────
# All values loaded from .env — no hardcoded secrets here.
DB_HOST     = os.getenv("DB_HOST")
DB_PORT     = int(os.getenv("DB_PORT", "5432"))
DB_NAME     = os.getenv("DB_NAME")
DB_USER     = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# ─── SQL to fetch live ground truth from DB ──────────────────────────────────
# This query must return a single numeric value (COUNT).
# The result is formatted into a natural-language ground truth sentence.
GROUND_TRUTH_SQL = """
    SELECT COUNT(*)
    FROM   bigsky.dim_physician
    WHERE  is_performing_surgeon = true
"""

# ─── OpenAI Settings ─────────────────────────────────────────────────────────
# OPENAI_API_KEY is loaded from .env — do not hardcode it here.
OPENAI_API_KEY         = os.getenv("OPENAI_API_KEY")
OPENAI_LLM_MODEL       = "gpt-4o"                  # LLM used as RAGAS judge
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"   # Embeddings for answer relevancy

# ─── Browser Settings ────────────────────────────────────────────────────────
# HEADLESS=True  → run silently (no visible browser window) — ideal for CI/CD
# HEADLESS=False → show the browser window — useful for debugging
HEADLESS = False

# ─── Timeout Settings ────────────────────────────────────────────────────────
# Increase ANSWER_TIMEOUT if the AI takes longer to respond (e.g. slow network).
ANSWER_TIMEOUT = 30   # seconds to wait for AI response