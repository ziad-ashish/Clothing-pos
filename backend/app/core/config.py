"""
إعدادات التطبيق — تُقرأ من environment variables أو قيم افتراضية
"""
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.parent

# ─── JWT ────────────────────────────────────────────────────
SECRET_KEY: str = secrets.token_hex(32)   # يُولَّد عند كل تشغيل — يكفي لـ Desktop
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS: int = 12

# ─── App ─────────────────────────────────────────────────────
APP_TITLE: str = "Smart System — Clothing POS"
APP_VERSION: str = "1.0.0"
API_PREFIX: str = "/api/v1"

# ─── CORS (localhost فقط) ────────────────────────────────────
ALLOWED_ORIGINS: list[str] = [
    "http://localhost",
    "http://127.0.0.1",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "null",   # file:// protocol من المتصفح
]
