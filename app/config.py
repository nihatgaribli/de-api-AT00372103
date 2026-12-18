"""Settings in one place (environment variables override the defaults).

During the oral defense the teacher may ask for a live change: most of them
are a single line here, e.g. the page size or the API key.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("API_DB", ROOT / "data" / "air.db"))
SCHEMA_FILE = ROOT / "sql" / "schema.sql"

STUDENT_ID = "AT00372103"
SEED = int(os.environ.get("API_SEED", "372103"))   # digits of the student ID

# Write endpoints (POST/PUT/DELETE) need this key in the X-API-Key header.
API_KEY = os.environ.get("API_KEY", "dev-key-372103")

DEFAULT_LIMIT = 50
MAX_LIMIT = 500

SENSORS = ("pm25", "temperature", "humidity")
PM25_LIMIT = 35.0   # µg/m³ (WHO 24 h interim target); hours above it are counted in /stats
