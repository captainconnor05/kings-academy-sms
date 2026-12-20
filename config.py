import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
try:
    INSTANCE_DIR.mkdir(exist_ok=True)
except OSError:
    pass

load_dotenv(BASE_DIR / ".env")


def _secret_key() -> str:
    """Use the env value, or a generated key persisted for local development."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    key_file = INSTANCE_DIR / "secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    key_file.write_text(key, encoding="utf-8")
    return key


class Config:
    SECRET_KEY = _secret_key()

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        f"sqlite:///{(INSTANCE_DIR / 'school.db').as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # School identity (also editable through .env)
    SCHOOL_NAME = os.environ.get("SCHOOL_NAME", "Kings Academy")
    SCHOOL_SHORT_NAME = os.environ.get("SCHOOL_SHORT_NAME", "KA")
    SCHOOL_TAGLINE = os.environ.get("SCHOOL_TAGLINE", "Creche to JHS 3")
    SCHOOL_MOTTO = os.environ.get("SCHOOL_MOTTO", "Knowledge · Character · Service")
    SCHOOL_PHONE = os.environ.get("SCHOOL_PHONE", "0248 406 340")
    SCHOOL_PHONE_ALT = os.environ.get("SCHOOL_PHONE_ALT", "0200 103 839")
    SCHOOL_EMAIL = os.environ.get("SCHOOL_EMAIL", "kingsacademy526@yahoo.com")
    SCHOOL_ADDRESS = os.environ.get(
        "SCHOOL_ADDRESS", "Winneba, Central Region, Ghana"
    )
    SCHOOL_WORKING_HOURS = os.environ.get(
        "SCHOOL_WORKING_HOURS", "Monday - Friday, 7:00am - 4:30pm"
    )
    CURRENCY_SYMBOL = os.environ.get("CURRENCY_SYMBOL", "GH₵")

    ITEMS_PER_PAGE = 12
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
    WTF_CSRF_TIME_LIMIT = None


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
