"""`time`, `json` and `audio` modules."""
import json as _json
import sys
import threading
import time as _time

from ..errors import FlintError
from ..runtime import exporter

TIME, JSON, AUDIO = {}, {}, {}
t_ = exporter(TIME, "time")
j_ = exporter(JSON, "json")
a_ = exporter(AUDIO, "audio")


# ----------------------------------------------------------------------------- time
@t_
def now():
    return _time.time()


@t_
def clock():
    return _time.monotonic()


@t_
def sleep(seconds):
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds < 0:
        raise FlintError("time.sleep() needs a number of seconds that is 0 or more")
    _time.sleep(seconds)


@t_
def format(timestamp=None, pattern="%Y-%m-%d %H:%M:%S"):
    return _time.strftime(pattern, _time.localtime(_time.time() if timestamp is None else timestamp))


@t_
def parts(timestamp=None):
    t = _time.localtime(_time.time() if timestamp is None else timestamp)
    return {"year": t.tm_year, "month": t.tm_mon, "day": t.tm_mday, "hour": t.tm_hour, "minute": t.tm_min,
            "second": t.tm_sec, "weekday": t.tm_wday, "day_of_year": t.tm_yday}


# ----------------------------------------------------------------------------- json
def _plain(v, path="value"):
    if v is None or isinstance(v, (bool, int, float, str)): return v
    if isinstance(v, (list, tuple)): return [_plain(x, f"{path}[{i}]") for i, x in enumerate(v)]
    if isinstance(v, dict):
        for k in v:
            if not isinstance(k, str): raise FlintError(f"json.stringify(): map keys must be strings ({path} has key {k!r})")
        return {k: _plain(x, f"{path}[{k!r}]") for k, x in v.items()}
    raise FlintError(f"json.stringify(): {path} is a {type(v).__name__} which cannot be turned into JSON")


@j_
def parse(text):
    if not isinstance(text, str): raise FlintError("json.parse() needs a string")
    try:
        return _json.loads(text)
    except ValueError as e:
        raise FlintError(f"json.parse(): invalid JSON ({e})")


@j_
def stringify(value, pretty=False):
    return _json.dumps(_plain(value), indent=2 if pretty else None, ensure_ascii=False)


# ----------------------------------------------------------------------------- audio (Windows winsound)
def _winsound():
    if sys.platform != "win32":
        raise FlintError(f"audio is only available on Windows for now (this program is running on {sys.platform})")
    import winsound
    return winsound


@a_
def beep(frequency=880, milliseconds=200):
    ws = _winsound()
    if not (37 <= frequency <= 32767): raise FlintError("audio.beep(): frequency must be between 37 and 32767 Hz")
    if not (1 <= milliseconds <= 10000): raise FlintError("audio.beep(): milliseconds must be between 1 and 10000")
    threading.Thread(target=ws.Beep, args=(int(frequency), int(milliseconds)), daemon=True).start()   # never block a game loop


@a_
def play(path, wait=False):
    ws = _winsound()
    try:
        open(path, "rb").close()
    except OSError as e:
        raise FlintError(f"audio.play(): cannot open '{path}': {e.strerror}")
    ws.PlaySound(path, ws.SND_FILENAME | (0 if wait else ws.SND_ASYNC))


@a_
def stop():
    ws = _winsound()
    ws.PlaySound(None, ws.SND_PURGE)
