"""
Central configuration for the app.
Using MySQL, matching what was presented in the project proposal.
"""

import os
from urllib.parse import quote_plus

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Database ---
MYSQL_USER = "root"
MYSQL_PASSWORD = "Vinu@2004"
MYSQL_DB = "ai_tutor"  # can contain @ or other symbols safely now
MYSQL_HOST = "localhost"
MYSQL_PORT = "3306"


# quote_plus escapes special characters like @ so they don't break the URL
DATABASE_URL = f"mysql+pymysql://{MYSQL_USER}:{quote_plus(MYSQL_PASSWORD)}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"

# --- App ---
SECRET_KEY = "ai-scribe-secret-key-2024"
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"txt", "pdf"}

# --- Auth ---
SESSION_EXPIRY_DAYS = 7