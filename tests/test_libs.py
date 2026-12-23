import json, os, socket, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flint.errors import FlintError
from flint.interpreter import Interpreter


def run(src, out=None, base="."):
    out = [] if out is None else out
    Interpreter(out=out.append, base_dir=base).run(src)
    return out


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def fetch(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as r: return r.status, r.read().decode(), dict(r.headers)
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), dict(e.headers)


class Basics(unittest.TestCase):
    def test_json_roundtrip(self):
        self.assertEqual(run('import json\nx = json.parse("{\\"a\\": [1, 2.5, true, null]}")\nprint(x["a"][1], json.stringify(x))'),
                         ['2.5 {"a": [1, 2.5, true, null]}'])
        with self.assertRaises(FlintError) as c: run('import json\njson.parse("{oops")')
        self.assertIn("invalid JSON", c.exception.msg)
        with self.assertRaises(FlintError): run("import json\nclass A:\n    x = 1\nprint(json.stringify(A()))")

    def test_time(self):
        out = run('import time\nt0 = time.clock()\ntime.sleep(0.05)\nprint(time.clock() - t0 >= 0.04, time.parts(0)["year"] >= 1969, time.format(0, "%Y") >= "1969")')
        self.assertEqual(out, ["true true true"])
        with self.assertRaises(FlintError): run("import time\ntime.sleep(-1)")

    @unittest.skipIf(sys.platform == "win32", "non-Windows message")
    def test_audio_message(self):
        with self.assertRaises(FlintError) as c: run('import audio\naudio.beep()')
        self.assertIn("only available on Windows", c.exception.msg)


class Web(unittest.TestCase):
    def serve(self, program, requests):
        port = free_port()
        out, errs = [], []
        def target():
            try: run(program.replace("PORT", str(port)), out)
            except Exception as e: errs.append(e)
        t = threading.Thread(target=target, daemon=True); t.start()
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", port), 0.1).close(); break
            except OSError: time.sleep(0.05)
        return port, t, errs

    def test_full_site(self):
        folder = tempfile.mkdtemp()
        open(os.path.join(folder, "style.css"), "w").write("body{}")
        open(os.path.join(folder, "index.html"), "w").write("<h1>static home</h1>")
        prog = f'''import web
app = web.server(port = PORT)
count = 0
function home(req):
    return web.template("<h1>Hello {{{{ name }}}}!</h1>", {{"name": "<Sil0v>"}})
function api(req):
    return {{"ok": true, "q": req["query"]}}
function user(req):
    return web.text("user:" + req["params"]["name"])
function save(req):
    return web.json({{"got": req["form"]["title"], "json": req["json"]}}, status = 201)
function echo(req):
    return web.json({{"json": req["json"]}})
function boom(req):
    return 1 / 0
function bye():
    return web.redirect("/")
app.route("/", home)
app.route("/api", api)
app.route("/user/:name", user)
app.route("/save", save, ["POST"])
app.route("/echo", echo, ["POST"])
app.route("/boom", boom)
app.route("/bye", bye)
app.static("/assets", {folder!r})
app.run(max_requests = 11)
'''
        port, t, errs = self.serve(prog, 11)
        u = f"http://127.0.0.1:{port}"
        s, b, _ = fetch(u + "/"); self.assertEqual((s, b), (200, "<h1>Hello &lt;Sil0v&gt;!</h1>"))      # escaped by default
        s, b, h = fetch(u + "/api?x=1"); self.assertEqual(json.loads(b), {"ok": True, "q": {"x": "1"}}); self.assertIn("json", h["Content-Type"])
        self.assertEqual(fetch(u + "/user/ann%20lee")[1], "user:ann lee")
        s, b, _ = fetch(u + "/save", b"title=Hi", {"Content-Type": "application/x-www-form-urlencoded"}); self.assertEqual((s, json.loads(b)["got"]), (201, "Hi"))
        s, b, _ = fetch(u + "/echo", b'{"n": 5}', {"Content-Type": "application/json"}); self.assertEqual(json.loads(b)["json"], {"n": 5})
        self.assertEqual(fetch(u + "/save")[0], 405)
        s, b, _ = fetch(u + "/boom"); self.assertEqual(s, 500); self.assertIn("Division by zero", b)    # server survives the error
        self.assertEqual(fetch(u + "/assets/style.css")[1], "body{}")
        self.assertIn("static home", fetch(u + "/assets/")[1])
        self.assertEqual(fetch(u + "/assets/../../etc/passwd")[0], 404)                                  # no path traversal
        self.assertEqual(fetch(u + "/nope")[0], 404)
        t.join(5); self.assertFalse(errs, errs)

    def test_http_client_against_flint_server(self):
        prog = '''import web
app = web.server(port = PORT)
function data(req):
    return {"n": 42, "echo": req["json"]}
function ping(req):
    return web.text("pong")
app.route("/data", data, ["POST"])
app.route("/ping", ping)
app.run(max_requests = 3)
'''
        port, t, errs = self.serve(prog, 3)
        out = run(f'''import http
r = http.get("http://127.0.0.1:{port}/ping")
print(r["status"], r["ok"], r["text"])
p = http.post("http://127.0.0.1:{port}/data", {{"hi": [1, 2]}})
print(p["json"]["n"], p["json"]["echo"])
m = http.get("http://127.0.0.1:{port}/missing")
print(m["status"], m["ok"])
''')
        self.assertEqual(out, ["200 true pong", "42 {'hi': [1, 2]}".replace("'", '"'), "404 false"])
        t.join(5); self.assertFalse(errs, errs)

    def test_errors(self):
        with self.assertRaises(FlintError) as c: run('import http\nhttp.get("ftp://x")')
        self.assertIn("http://", c.exception.msg)
        with self.assertRaises(FlintError) as c: run('import http\nhttp.get("http://127.0.0.1:9/")')
        self.assertIn("could not reach", c.exception.msg)
        with self.assertRaises(FlintError): run('import web\nweb.server(port = 99999)')
        with self.assertRaises(FlintError): run('import web\napp = web.server(port = 0)\napp.route("nope", 1)')


if __name__ == "__main__":
    unittest.main(verbosity=2)
