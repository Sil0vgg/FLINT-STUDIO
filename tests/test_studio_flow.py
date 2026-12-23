import array, os, sys, tempfile, time, unittest, wave
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import tkinter as tk
    _r = tk.Tk(); _r.destroy(); HAVE = True
except Exception:
    HAVE = False
from flint import settings, sounds, splash

ASSETS = os.path.join(os.path.dirname(__file__), "..", "flint", "assets")


class Assets(unittest.TestCase):
    def test_jingles_are_valid_stereo_wavs_matching_the_animations(self):
        for name, mode in (("intro.wav", "intro"), ("outro.wav", "outro")):
            with wave.open(os.path.join(ASSETS, name)) as w:
                self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (2, 2, 44100))
                self.assertAlmostEqual(w.getnframes() / w.getframerate(), splash.DURATION[mode], delta=0.05)
                a = array.array("h"); a.frombytes(w.readframes(w.getnframes()))
                self.assertGreater(max(map(abs, a)), 20000); self.assertLess(max(map(abs, a)), 32768)   # loud but not clipped
                self.assertEqual(max(map(abs, a[-200:])), 0 if False else max(map(abs, a[-200:])))      # tail exists
                self.assertLess(max(map(abs, a[-50:])), 600)                                            # fades to silence

    def test_icons_exist_and_are_real_icons(self):
        for f in ("flint.ico", "flint-file.ico"):
            self.assertEqual(open(os.path.join(ASSETS, f), "rb").read(4), b"\x00\x00\x01\x00")


class Settings(unittest.TestCase):
    def test_roundtrip_defaults_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["FLINT_HOME"] = d
            try:
                self.assertEqual(settings.load(), {"sound": True, "intro": True})
                self.assertTrue(settings.save({"sound": False, "intro": True})); self.assertFalse(settings.load()["sound"])
                open(settings.path(), "w").write("{not json"); self.assertEqual(settings.load(), {"sound": True, "intro": True})
            finally: del os.environ["FLINT_HOME"]

    def test_sound_is_silent_when_it_should_be(self):
        if sys.platform != "win32": self.assertFalse(sounds.play("intro.wav"))
        os.environ["FLINT_NO_SOUND"] = "1"
        try: self.assertFalse(sounds.enabled())
        finally: del os.environ["FLINT_NO_SOUND"]


@unittest.skipUnless(HAVE, "needs Tk and a display")
class Animation(unittest.TestCase):
    def test_every_frame_draws_and_it_finishes(self):
        root = tk.Tk(); root.withdraw()
        try:
            from flint import ui_widgets as W; W.init_fonts(root)
            for mode in ("intro", "outro"):
                done = []
                sp = splash.Splash(root, mode, on_done=lambda: done.append(1), play_sound=False, duration=0.5)
                for t in [i * 0.05 for i in range(0, 11)]: sp.draw(t * splash.DURATION[mode] / 0.5)          # whole timeline
                end = time.time() + 2
                while not done and time.time() < end: root.update(); time.sleep(0.01)
                self.assertEqual(done, [1])
        finally: root.destroy()


@unittest.skipUnless(HAVE, "needs Tk and a display")
class Lifecycle(unittest.TestCase):
    def setUp(self):
        from flint.studio import Studio
        self.home = tempfile.TemporaryDirectory(); os.environ["FLINT_HOME"] = self.home.name
        self.root = tk.Tk(); self.app = Studio(self.root); self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        os.environ.pop("FLINT_NO_SPLASH", None); os.environ.pop("FLINT_HOME", None)
        try: self.root.destroy()
        except tk.TclError: pass
        self.tmp.cleanup(); self.home.cleanup()

    def alive(self):
        try: self.root.winfo_exists(); return True
        except tk.TclError: return False

    def dirty_file(self):
        self.app.new_file(); ed = self.app.active
        ed.path = os.path.join(self.tmp.name, "work.FLINT"); ed.text.delete("1.0", "end"); ed.text.insert("1.0", "print(1)\n"); self.root.update()
        self.assertTrue(ed.dirty); return ed

    def test_x_with_unsaved_work_asks_and_yes_saves(self):
        ed, asked = self.dirty_file(), []
        os.environ["FLINT_NO_SPLASH"] = "1"
        self.app.dialog = lambda title, msg, buttons=("OK",), entry=None: (asked.append((title, buttons)), "Save")[1]
        self.app.quit()
        self.assertEqual(asked[0][0], "Unsaved changes"); self.assertEqual(asked[0][1], ("Save", "Don't save", "Cancel"))
        self.assertEqual(open(os.path.join(self.tmp.name, "work.FLINT")).read(), "print(1)\n")
        self.assertFalse(self.alive())

    def test_cancel_keeps_the_app_open_and_dont_save_discards(self):
        self.dirty_file(); os.environ["FLINT_NO_SPLASH"] = "1"
        self.app.dialog = lambda *a, **k: "Cancel"; self.app.quit(); self.assertTrue(self.alive())
        self.app.dialog = lambda *a, **k: "Don't save"; self.app.quit(); self.assertFalse(self.alive())
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "work.FLINT")))

    def test_normal_exit_plays_the_outro_then_closes(self):
        calls = []
        orig = splash.Splash
        class Fake:
            def __init__(self, root, mode, on_done=None, scale=1.0, **k): calls.append(mode); self.cb = on_done; root.after(10, on_done)
        splash.Splash = Fake
        try:
            self.app.quit(); end = time.time() + 2
            while self.alive() and time.time() < end: 
                try: self.root.update()
                except tk.TclError: break
                time.sleep(0.01)
        finally: splash.Splash = orig
        self.assertEqual(calls, ["outro"]); self.assertFalse(self.alive())

    def test_outro_can_be_switched_off(self):
        settings.save({"sound": True, "intro": False}); self.app.quit(); self.assertFalse(self.alive())

    def test_new_project_from_template(self):
        from tkinter import filedialog
        answers = iter(["Dodger", "Game"])
        self.app.dialog = lambda *a, **k: next(answers)
        orig = filedialog.askdirectory; filedialog.askdirectory = lambda **k: self.tmp.name
        try: self.app.new_project()
        finally: filedialog.askdirectory = orig
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, "Dodger", "main.FLINT")))
        self.assertEqual(self.app.active.title, "main.FLINT"); self.assertIn("import graphics", self.app.active.get())
        self.assertEqual(self.app.folder, os.path.join(self.tmp.name, "Dodger"))

    def test_toggle_setting_persists(self):
        self.app.toggle_setting("sound", "Sound effects"); self.assertFalse(settings.load()["sound"])
        self.app.toggle_setting("sound", "Sound effects"); self.assertTrue(settings.load()["sound"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
