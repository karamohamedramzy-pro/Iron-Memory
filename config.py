import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)


def _load_or_create_secret_key() -> str:
    env_key = os.environ.get("IRON_MEMORY_SECRET_KEY")
    if env_key:
        return env_key
    key_path = os.path.join(INSTANCE_DIR, ".secret_key")
    if os.path.exists(key_path):
        with open(key_path, "r", encoding="utf-8") as handle:
            existing = handle.read().strip()
            if existing:
                return existing
    generated = secrets.token_hex(32)
    with open(key_path, "w", encoding="utf-8") as handle:
        handle.write(generated)
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    return generated


class Config:
    SECRET_KEY = _load_or_create_secret_key()
    DATABASE_PATH = os.environ.get(
        "IRON_MEMORY_DB_PATH",
        os.path.join(INSTANCE_DIR, "iron_memory.db"),
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7  # 7 days
    APP_NAME = "الذاكرة الحديدية"
    DEFAULT_CURRENCY = "د.ج"
    CURRENCIES = [
        ("د.ج", "الدينار الجزائري (د.ج)"),
        ("ر.س", "الريال السعودي (ر.س)"),
        ("د.إ", "الدرهم الإماراتي (د.إ)"),
        ("ج.م", "الجنيه المصري (ج.م)"),
        ("د.م", "الدرهم المغربي (د.م)"),
        ("د.ت", "الدينار التونسي (د.ت)"),
        ("$", "الدولار الأمريكي ($)"),
        ("€", "اليورو (€)"),
    ]
