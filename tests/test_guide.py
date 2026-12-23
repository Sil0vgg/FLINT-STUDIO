import html, os, re, sys, tempfile, unittest
from html.parser import HTMLParser
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flint.errors import FlintError
from flint.interpreter import Interpreter
from flint.parser import parse

GUIDE = os.path.join(os.path.dirname(__file__), "..", "docs", "guide", "index.html")
try:
    import tkinter as tk
    _r = tk.Tk(); _r.destroy(); HAVE_GUI = True
except Exception:
    HAVE_GUI = False


class Scan(HTMLParser):
    def __init__(self):
        super().__init__(); self.blocks, self.ids, self.hrefs, self.cur, self.depth = [], set(), [], None, 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a: self.ids.add(a["id"])
        if tag == "a" and a.get("href", "").startswith("#"): self.hrefs.append(a["href"][1:])
        if tag == "pre" and "code" in (a.get("class") or "").split():
            self.cur = {"check": a.get("data-check"), "lang": a.get("data-lang"), "text": ""}
    def handle_data(self, d):
        if self.cur is not None: self.cur["text"] += d
    def handle_endtag(self, tag):
        if tag == "pre" and self.cur is not None: self.blocks.append(self.cur); self.cur = None


def scan():
    s = Scan(); s.feed(open(GUIDE, encoding="utf-8").read()); return s


class Guide(unittest.TestCase):
    def test_every_block_is_tagged_and_links_resolve(self):
        s = scan()
        self.assertGreater(len(s.blocks), 25)
        for b in s.blocks: self.assertIn(b["check"], ("run", "gui", "syntax", "error", "skip"), b["text"][:40])
        self.assertEqual([h for h in s.hrefs if h not in s.ids], [])
        for sid in ("welcome", "install", "studio", "game", "website", "apps", "windows", "help"): self.assertIn(sid, s.ids)

    def test_no_placeholder_text_left_in_code(self):
        for b in scan().blocks: self.assertNotIn("TODO", b["text"])

    def test_flint_examples_do_what_the_guide_says(self):
        s = scan(); ran = parsed = errors = guis = 0
        for b in s.blocks:
            if b["lang"] != "flint": continue
            src, kind = b["text"], b["check"]
            if kind == "skip": continue
            if kind in ("syntax", "run", "gui"): parse(src); parsed += 1
            if kind == "run":
                cwd = os.getcwd(); d = tempfile.mkdtemp(); os.chdir(d)
                try: Interpreter(out=lambda s_: None).run(src)
                except FlintError as e: self.fail(f"guide example failed: {e.render()}\n---\n{src}")
                finally: os.chdir(cwd)
                ran += 1
            elif kind == "error":
                with self.assertRaises(FlintError, msg=src): Interpreter(out=lambda s_: None).run(src)
                errors += 1
            elif kind == "gui" and HAVE_GUI:
                from flint.libs.gui import Host
                Host.reset(); os.environ["FLINT_AUTOCLOSE_MS"] = "600"
                try: Interpreter(out=lambda s_: None).run(src)
                except FlintError as e: self.fail(f"guide GUI example failed: {e.render()}\n---\n{src}")
                finally: del os.environ["FLINT_AUTOCLOSE_MS"]; Host.reset()
                guis += 1
        self.assertGreater(ran, 12); self.assertGreaterEqual(errors, 2)
        if HAVE_GUI: self.assertGreaterEqual(guis, 4)

    def test_embedded_javascript_is_valid(self):
        import shutil, subprocess
        node = shutil.which("node")
        if not node: self.skipTest("node not installed")
        js = re.search(r"<script>(.*)</script>", open(GUIDE, encoding="utf-8").read(), re.S).group(1)
        f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8"); f.write(js); f.close()
        r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
