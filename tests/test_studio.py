import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import tkinter as tk
    _root = tk.Tk(); _root.destroy()
    HAVE_GUI = True
except Exception:
    HAVE_GUI = False


@unittest.skipUnless(HAVE_GUI, "needs Tk and a display")
class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from flint.studio import Studio as S
        cls.root = tk.Tk(); cls.app = S(cls.root)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = os.path.join(cls.tmp.name, "demo.FLINT")
        open(cls.path, "w").write('import windows\nclass P:\n    hp = 1\n    function hit(n):\n        hp -= n\np = P()\n')

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy(); cls.tmp.cleanup()

    def pump(self, s=0.6):
        end = time.time() + s
        while time.time() < end: self.root.update(); time.sleep(0.01)

    def editor(self):
        self.app.open_folder(self.tmp.name); ed = self.app.open_file(self.path); self.pump(0.8); return ed

    def test_extension_and_title(self):
        ed = self.editor(); self.assertEqual(ed.title, "demo.FLINT")

    def test_background_diagnostics(self):
        ed = self.editor()
        self.assertTrue(any("never used" in d["message"] for d in ed.diag))

    def test_completion_and_signature_from_workers(self):
        ed = self.editor()
        ed.text.insert("end", "p.hi"); ed.text.mark_set("insert", "end-1c")
        ed.want_popup = True; ed.request_completion(True); self.pump()
        self.assertEqual(ed.items[0]["label"], "hit"); self.assertTrue(ed.popup)
        ed._accept(); ed.text.insert("end", "("); ed.want_popup = False; ed.request_completion(False); self.pump()
        self.assertIn("hit(n)", self.app.st_sig.cget("text"))

    def test_run_program(self):
        self.app.new_file(); ed = self.app.active
        ed.path = os.path.join(self.tmp.name, "run.FLINT")
        ed.text.delete("1.0", "end"); ed.text.insert("1.0", 'print("sum:", 2 + 3)\n')
        self.app.run(); self.pump(2.5)
        out = self.app.out.get("1.0", "end")
        self.assertIn("sum: 5", out); self.assertIn("code 0", out)

    def test_runtime_error_goes_to_problems(self):
        self.app.new_file(); ed = self.app.active
        ed.path = os.path.join(self.tmp.name, "bad.FLINT")
        ed.text.delete("1.0", "end"); ed.text.insert("1.0", "count = 1\nprint(cout)\n")
        self.app.run(); self.pump(2.5)
        self.assertEqual(self.app.run_problem[1], 2); self.assertIn("count", self.app.run_problem[2])

    def test_window_chrome_state(self):
        self.app.toggle_max(); self.assertTrue(self.app.maxed)
        self.app.toggle_max(); self.assertFalse(self.app.maxed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
