"""`http` (client) and `web` (server for websites and APIs) modules."""
import html as _html
import json as _json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from ..errors import FlintError
from ..runtime import RUNTIME, accepts_args, call_flint, exporter, fmt, native_method
from .basics import _plain

HTTP, WEB = {}, {}
h_ = exporter(HTTP, "http")
w_ = exporter(WEB, "web")


# ----------------------------------------------------------------------------- http client
def _request(url, method, body, headers, timeout):
    if not isinstance(url, str) or not url.lower().startswith(("http://", "https://")):
        raise FlintError("http: the URL must start with http:// or https://")
    headers = dict(headers or {})
    data = None
    if body is not None:
        if isinstance(body, (dict, list, tuple)):
            data = _json.dumps(_plain(body)).encode()
            headers.setdefault("Content-Type", "application/json")
        else:
            data = str(body).encode()
    headers.setdefault("User-Agent", "FLINT/0.4")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:                       # 4xx/5xx are answers, not failures
        return e.code, dict(e.headers), e.read()
    except urllib.error.URLError as e:
        raise FlintError(f"http.{method.lower()}(): could not reach {url} ({e.reason})")
    except (TimeoutError, OSError) as e:
        raise FlintError(f"http.{method.lower()}(): {e}")


def _result(status, headers, raw):
    text = raw.decode("utf-8", "replace")
    parsed = None
    if "json" in headers.get("Content-Type", "").lower():
        try: parsed = _json.loads(text)
        except ValueError: pass
    return {"status": status, "ok": 200 <= status < 300, "headers": headers, "text": text, "json": parsed}


@h_
def get(url, headers=None, timeout=15):
    return _result(*_request(url, "GET", None, headers, timeout))


@h_
def post(url, body="", headers=None, timeout=15):
    return _result(*_request(url, "POST", body, headers, timeout))


@h_
def download(url, path, timeout=60):
    status, _h, raw = _request(url, "GET", None, None, timeout)
    if status >= 400: raise FlintError(f"http.download(): server answered {status}")
    with open(path, "wb") as f: f.write(raw)
    return len(raw)


# ----------------------------------------------------------------------------- web helpers
def _resp(status, body, ctype, headers=None):
    return {"status": status, "body": body, "headers": {"Content-Type": ctype, **(headers or {})}}


@w_
def html(body, status=200):
    return _resp(status, str(body), "text/html; charset=utf-8")


@w_
def text(body, status=200):
    return _resp(status, str(body), "text/plain; charset=utf-8")


@w_
def json(value, status=200):
    return _resp(status, _json.dumps(_plain(value)), "application/json")


@w_
def redirect(url, status=302):
    return {"status": status, "body": "", "headers": {"Location": url}}


@w_
def file(path, content_type=None):
    return {"status": 200, "file": path, "headers": {"Content-Type": content_type} if content_type else {}}


@w_
def escape(value):
    return _html.escape(str(value), quote=True)


TOKEN = re.compile(r"\{\{\{\s*([\w.]+)\s*\}\}\}|\{\{\s*([\w.]+)\s*\}\}")


@w_
def template(text, values=None):
    """Replace {{ name }} (HTML-escaped) and {{{ name }}} (raw). Dotted names reach into maps: {{ user.name }}."""
    values = values or {}
    def lookup(path):
        cur = values
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur: cur = cur[part]
            else: return ""
        return cur
    def sub(m):
        raw = m.group(1) is not None
        v = fmt(lookup(m.group(1) or m.group(2)))
        return v if raw else _html.escape(v)
    return TOKEN.sub(sub, text)


# ----------------------------------------------------------------------------- web server
PAGE = "<!doctype html><meta charset=utf-8><title>{t}</title><body style='font-family:system-ui;background:#101114;color:#f1f3f5;padding:48px'><h1>{t}</h1><p style='color:#9298a2'>{m}</p>"


class Server:
    def __init__(self, port, host):
        self.port, self.host, self.routes, self.statics = port, host, [], []
        self.stopping, self.handled = False, 0

    def flint_type(self): return "server"
    def flint_str(self): return f"<server http://{self.host}:{self.port}>"

    def flint_get(self, name, line=None):
        if name in ("route", "static", "run", "stop"): return native_method(getattr(self, "m_" + name), "server." + name)
        if name == "port": return self.port
        if name == "url": return f"http://{'localhost' if self.host in ('127.0.0.1', '0.0.0.0') else self.host}:{self.port}"
        raise FlintError(f"server has no member '{name}'", line)

    def m_route(self, path, handler, methods=None):
        if not isinstance(path, str) or not path.startswith("/"): raise FlintError("web route paths must start with '/', e.g. \"/about\"")
        if not callable(handler) and not hasattr(handler, "params"): raise FlintError("web route handler must be a function")
        ms = {m.upper() for m in (methods or ["GET"])}
        pat = re.compile("^" + "/".join("(?P<%s>[^/]+)" % s[1:] if s.startswith(":") else re.escape(s) for s in path.split("/")) + "/?$")
        self.routes.append((pat, ms, handler))

    def m_static(self, prefix, folder):
        if not os.path.isdir(folder): raise FlintError(f"web static folder '{folder}' does not exist")
        self.statics.append((prefix.rstrip("/") + "/", os.path.abspath(folder)))

    def m_stop(self):
        self.stopping = True

    def m_run(self, max_requests=0, open_browser=False):
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): owner.dispatch(self)
            do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_GET
        try:
            httpd = HTTPServer((self.host, self.port), Handler)
        except OSError as e:
            raise FlintError(f"web: cannot listen on {self.host}:{self.port} ({e.strerror}). Is another program using that port?")
        httpd.timeout = 0.2
        self.port = httpd.server_address[1]                    # port 0 = pick a free one
        RUNTIME.interp.out(f"Serving on {self.flint_get('url')}   (press Stop to quit)")
        if open_browser:
            import webbrowser; webbrowser.open(self.flint_get("url"))
        self.stopping, self.handled = False, 0
        try:
            while not self.stopping and (max_requests == 0 or self.handled < max_requests):
                httpd.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            httpd.server_close()

    # ----- request handling
    def dispatch(self, h):
        self.handled += 1
        u = urlparse(h.path)
        path = unquote(u.path)
        length = min(int(h.headers.get("Content-Length") or 0), 5_000_000)
        raw = h.rfile.read(length) if length else b""
        body = raw.decode("utf-8", "replace")
        ctype = h.headers.get("Content-Type", "")
        form, js = {}, None
        if "x-www-form-urlencoded" in ctype: form = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(body).items()}
        if "json" in ctype:
            try: js = _json.loads(body)
            except ValueError: pass
        req = {"method": h.command, "path": path, "query": {k: v[0] if len(v) == 1 else v for k, v in parse_qs(u.query).items()},
               "headers": {k.lower(): v for k, v in h.headers.items()}, "body": body, "form": form, "json": js,
               "params": {}, "ip": h.client_address[0]}
        allowed = set()
        for pat, methods, handler in self.routes:
            m = pat.match(path)
            if not m: continue
            if h.command not in methods and not (h.command == "HEAD" and "GET" in methods):
                allowed |= methods; continue
            req["params"] = {k: unquote(v) for k, v in m.groupdict().items()}
            try:
                value = call_flint(handler, req) if accepts_args(handler) else call_flint(handler)
                self.send(h, value)
            except FlintError as e:
                sys.stderr.write(f"error in handler for {path}: {e.msg}" + (f" (line {e.line})" if e.line else "") + "\n"); sys.stderr.flush()
                self.send(h, _resp(500, PAGE.format(t="500: something broke", m=_html.escape(e.msg)), "text/html; charset=utf-8"))
            return
        if h.command in ("GET", "HEAD"):
            for prefix, folder in self.statics:
                if (path + "/").startswith(prefix) or path.startswith(prefix):
                    rel = path[len(prefix):].lstrip("/") or "index.html"
                    full = os.path.abspath(os.path.join(folder, rel))
                    if os.path.commonpath([folder, full]) == folder and os.path.isfile(full):
                        return self.send(h, {"status": 200, "file": full, "headers": {}})
        if allowed:
            return self.send(h, _resp(405, PAGE.format(t="405", m="That method is not allowed here."), "text/html; charset=utf-8", {"Allow": ", ".join(sorted(allowed))}))
        self.send(h, _resp(404, PAGE.format(t="404: not found", m=_html.escape(path)), "text/html; charset=utf-8"))

    def send(self, h, value):
        if value is None: value = {"status": 204, "body": ""}
        elif isinstance(value, str): value = _resp(200, value, "text/html; charset=utf-8")
        elif isinstance(value, (list, tuple)) or (isinstance(value, dict) and "body" not in value and "file" not in value):
            value = _resp(200, _json.dumps(_plain(value)), "application/json")
        elif not isinstance(value, dict):
            raise FlintError("web handler must return text, a map, an array, a web.* response, or null")
        status, headers = int(value.get("status", 200)), dict(value.get("headers") or {})
        if "file" in value:
            try:
                with open(value["file"], "rb") as f: payload = f.read()
            except OSError:
                payload, status = PAGE.format(t="404: not found", m="File missing").encode(), 404
                headers["Content-Type"] = "text/html; charset=utf-8"
            else:
                headers.setdefault("Content-Type", mimetypes.guess_type(value["file"])[0] or "application/octet-stream")
        else:
            payload = str(value.get("body", "")).encode("utf-8")
        h.send_response(status)
        for k, v in headers.items(): h.send_header(k, str(v))
        h.send_header("Content-Length", str(0 if h.command == "HEAD" else len(payload)))
        h.end_headers()
        if h.command != "HEAD": h.wfile.write(payload)


@w_
def server(port=8080, host="127.0.0.1"):
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535: raise FlintError("web.server(): port must be a number from 0 to 65535")
    return Server(port, host)


SERVER_MEMBERS = {"route": "route(path, handler, methods = [\"GET\"])", "static": "static(url_prefix, folder)",
                  "run": "run(max_requests = 0, open_browser = false)", "stop": "stop()"}
