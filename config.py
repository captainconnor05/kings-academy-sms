import os
import secrets
import shutil
import tempfile
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
LOCAL_INSTANCE_DIR = BASE_DIR / "instance"


def _writable_dir() -> Path:
    """Pick a directory the app can actually write to (serverless-safe)."""
    for candidate in (
        LOCAL_INSTANCE_DIR,
        Path(tempfile.gettempdir()) / "kings-academy",
    ):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError:
            continue
    return Path(tempfile.gettempdir())


INSTANCE_DIR = _writable_dir()


def _restore_instance_files() -> None:
    """Copy bundled data into writable storage on read-only deployments."""
    if INSTANCE_DIR == LOCAL_INSTANCE_DIR:
        return
    for name in ("school.db", "school_settings.json", "secret_key"):
        source = LOCAL_INSTANCE_DIR / name
        destination = INSTANCE_DIR / name
        if source.exists() and not destination.exists():
            try:
                shutil.copy2(source, destination)
            except OSError:
                pass


_restore_instance_files()

load_dotenv(BASE_DIR / ".env")


def _secret_key() -> str:
    """Use the env value, or a generated key persisted when possible."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    key_file = INSTANCE_DIR / "secret_key"
    if key_file.exists():
        try:
            return key_file.read_text(encoding="utf-8").strip()
        except OSError:
            pass
    key = secrets.token_hex(32)
    try:
        key_file.write_text(key, encoding="utf-8")
    except OSError:
        pass
    return key


def _database_uri() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return f"sqlite:///{(INSTANCE_DIR / 'school.db').as_posix()}"
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    if url.startswith("sqlite:///"):
        raw = url[len("sqlite:///") :]
        if raw.startswith(":memory:"):
            return url
        source = Path(raw)
        if not source.is_absolute():
            source = BASE_DIR / source
        if INSTANCE_DIR == LOCAL_INSTANCE_DIR:
            return f"sqlite:///{source.as_posix()}"
        destination = INSTANCE_DIR / source.name
        if not destination.exists() and source.exists():
            try:
                shutil.copy2(source, destination)
            except OSError:
                pass
        return f"sqlite:///{destination.as_posix()}"
    return url


class Config:
    INSTANCE_DIR = INSTANCE_DIR
    SECRET_KEY = _secret_key()

    SQLALCHEMY_DATABASE_URI = _database_uri()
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
