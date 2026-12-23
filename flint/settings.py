"""User settings for FLINT Studio, stored as JSON in ~/.flint/settings.json (override the folder with FLINT_HOME)."""
import json
import os

DEFAULTS = {"sound": True, "intro": True}


def path():
    return os.path.join(os.environ.get("FLINT_HOME") or os.path.join(os.path.expanduser("~"), ".flint"), "settings.json")


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            return {**DEFAULTS, **{k: v for k, v in json.load(f).items() if k in DEFAULTS}}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save(settings):
    try:
        os.makedirs(os.path.dirname(path()), exist_ok=True)
        with open(path(), "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
        return True
    except OSError:
        return False
