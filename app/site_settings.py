import json
from pathlib import Path

from flask import current_app

SETTING_KEYS = {
    "name": "SCHOOL_NAME",
    "short_name": "SCHOOL_SHORT_NAME",
    "tagline": "SCHOOL_TAGLINE",
    "motto": "SCHOOL_MOTTO",
    "phone": "SCHOOL_PHONE",
    "phone_alt": "SCHOOL_PHONE_ALT",
    "email": "SCHOOL_EMAIL",
    "address": "SCHOOL_ADDRESS",
    "working_hours": "SCHOOL_WORKING_HOURS",
    "currency": "CURRENCY_SYMBOL",
}


def _settings_path() -> Path:
    return Path(current_app.instance_path) / "school_settings.json"


def default_settings() -> dict:
    return {
        key: current_app.config.get(config_key, "")
        for key, config_key in SETTING_KEYS.items()
    }


def load_settings() -> dict:
    data = default_settings()
    try:
        path = _settings_path()
        if path.exists():
            stored = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                for key in SETTING_KEYS:
                    if key in stored and isinstance(stored[key], str):
                        data[key] = stored[key].strip()
    except (OSError, ValueError):
        pass
    return data


def save_settings(values: dict) -> dict:
    data = default_settings()
    for key in SETTING_KEYS:
        value = values.get(key)
        data[key] = value.strip() if isinstance(value, str) else ""
    path = _settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def reset_settings() -> None:
    path = _settings_path()
    if path.exists():
        path.unlink()
