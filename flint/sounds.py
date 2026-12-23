"""Plays FLINT Studio's jingles (Windows, via winsound). Silent elsewhere, when muted, or if anything goes wrong."""
import os
import sys

from . import settings
from .ui_widgets import asset


def enabled():
    return sys.platform == "win32" and settings.load()["sound"] and not os.environ.get("FLINT_NO_SOUND")


def play(name):
    """Start playing assets/<name> in the background. Returns True if playback was started."""
    if not enabled(): return False
    try:
        import winsound
        winsound.PlaySound(asset(name), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return True
    except Exception:
        return False


def stop():
    if sys.platform == "win32":
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
