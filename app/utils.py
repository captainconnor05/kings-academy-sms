import re
import unicodedata
from datetime import date, datetime

from app.constants import GRADE_SCALE


def now() -> datetime:
    return datetime.now()


def normalize_name(value: str | None) -> str | None:
    if not value:
        return value
    return re.sub(r"\s+", " ", str(value).strip()).upper()


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    return re.sub(r"[-\s]+", "-", value) or "post"


def compute_grade(total: float) -> tuple[str, str]:
    """Return (letter_grade, remark) for a score out of 100."""
    try:
        score = float(total)
    except (TypeError, ValueError):
        score = 0.0
    for lower, letter, remark in GRADE_SCALE:
        if score >= lower:
            return letter, remark
    return "F", "Needs Improvement"


def grade_css(grade: str) -> str:
    return {
        "A": "success",
        "B": "info",
        "C": "primary",
        "D": "warning",
        "E": "secondary",
        "F": "danger",
    }.get(grade, "secondary")


def age_from_dob(dob: date | None) -> int | None:
    if not dob:
        return None
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def academic_year_for(value: date | None = None) -> str:
    value = value or date.today()
    start = value.year if value.month >= 9 else value.year - 1
    return f"{start}/{start + 1}"


def parse_date(value: str | None, fallback: date | None = None) -> date | None:
    if not value:
        return fallback
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return fallback


def next_sequence(existing: list[str], prefix: str) -> int:
    highest = 0
    for value in existing:
        match = re.search(r"(\d+)$", value or "")
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1
