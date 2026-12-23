import os, socket, sys, tempfile, threading, time, unittest, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import tkinter as tk
    _r = tk.Tk(); _r.destroy(); HAVE = True
except Exception:
    HAVE = False
from flint import templates
from flint.interpreter import Interpreter
from flint.libs.gui import Host


def run_in(folder, src, out):
    cwd = os.getcwd(); os.chdir(folder)
    try: Interpreter(out=out.append, base_dir=folder).run(src)
    finally: os.chdir(cwd)


class Templates(unittest.TestCase):
    def make(self, kind):
        d = tempfile.mkdtemp(); folder = os.path.join(d, "proj")
        main = templates.create(kind, folder, "proj")
        return folder, open(main, encoding="utf-8").read()

    def test_console(self):
        import builtins
        folder, src = self.make("Console")
        old = builtins.input; builtins.input = lambda p="": "Sil0v"
        try:
            out = []; run_in(folder, src, out)
        finally: builtins.input = old
        self.assertEqual(out[0], "Hello, Sil0v!"); self.assertEqual(out[-1], "Counting: 3")

    def test_empty_and_project_file(self):
        folder, src = self.make("Empty")
        out = []; run_in(folder, src, out); self.assertEqual(out, ["Hello from FLINT!"])
        self.assertIn('entry = "main.FLINT"', open(os.path.join(folder, "project.flproj")).read())

    def test_website_serves_pages_and_api(self):
        folder, src = self.make("Website")
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        src = src.replace("port = 8080", f"port = {port}").replace("app.run(open_browser = true)", "app.run(max_requests = 4)")
        out, errs = [], []
        def target():
            try: run_in(folder, src, out)
            except Exception as e: errs.append(e)
        t = threading.Thread(target=target, daemon=True); t.start()
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", port), 0.1).close(); break
            except OSError: time.sleep(0.05)
        get = lambda p: urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=5).read().decode()
        page = get("/?name=Ada")
        self.assertIn("Hello, Ada!", page); self.assertIn("visitor number <b>1</b>", page)
        self.assertIn("visitor number <b>2</b>", get("/"))
        self.assertIn('"visits": 2', get("/api/time"))
        self.assertIn("grid", get("/public/style.css"))
        t.join(5); self.assertFalse(errs, errs)

    @unittest.skipUnless(HAVE, "needs Tk and a display")
    def test_game_runs_and_ends_when_closed(self):
        Host.reset(); os.environ["FLINT_AUTOCLOSE_MS"] = "700"
        try:
            folder, src = self.make("Game"); out = []; run_in(folder, src, out)
        finally: del os.environ["FLINT_AUTOCLOSE_MS"]; Host.reset()

    @unittest.skipUnless(HAVE, "needs Tk and a display")
    def test_desktop_app_logic(self):
        Host.reset()
        folder, src = self.make("Desktop App")
        it = Interpreter(out=lambda s: None); it.run(src.replace("app.run()", ""))
        g = it.globals.vars; Host.root.update()
        g["entry"].methods["set"]("write tests"); g["add"].__class__          # function object exists
        it.call(g["add"], [], {}, None); it.call(g["add"], [], {}, None)       # second add ignored: entry is empty now
        self.assertEqual(g["tasks"].methods["items"](), ["write tests"]); self.assertEqual(g["count"].flint_get("text"), "1 tasks")
        g["tasks"].methods["select"](0); it.call(g["remove_selected"], [], {}, None)
        self.assertEqual(g["count"].flint_get("text"), "0 tasks"); Host.reset()


if __name__ == "__main__":
    unittest.main(verbosity=2)
