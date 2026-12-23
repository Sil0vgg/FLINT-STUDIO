import io, os, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flint import __main__ as cli, __version__


def call(*args):
    buf = io.StringIO()
    with redirect_stdout(buf): code = cli.main(list(args))
    return code, buf.getvalue()


class CLI(unittest.TestCase):
    def test_version_help_doctor(self):
        self.assertEqual(call("version"), (0, f"FLINT {__version__}\n"))
        self.assertIn("flint new", call("help")[1])
        code, out = call("doctor"); self.assertIn("FLINT " + __version__, out)

    def test_new_creates_each_kind_and_runs(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd(); os.chdir(d)
            try:
                for kind, marker in (("console", "input("), ("game", "import graphics"), ("website", "import web"), ("app", "import ui"), ("empty", "Hello from FLINT")):
                    code, out = call("new", f"p_{kind}", "--template", kind)
                    self.assertEqual(code, 0, out); self.assertIn(marker, open(os.path.join(d, f"p_{kind}", "main.FLINT")).read())
                self.assertEqual(call("new", "p_game")[0], 1)                                  # already exists
                self.assertEqual(call("new", "x", "--template", "bogus")[0], 2)
                self.assertEqual(call("new")[0], 2)
                self.assertEqual(cli.run_file(os.path.join(d, "p_empty", "main.FLINT")), 0)
            finally: os.chdir(cwd)

    def test_run_reports_errors_with_location(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.FLINT"); open(p, "w").write("x = 1\nprint(y)\n")
            r = subprocess.run([sys.executable, "-m", "flint", "run", p], capture_output=True, text=True, cwd=os.path.join(os.path.dirname(__file__), ".."))
            self.assertEqual(r.returncode, 1); self.assertIn("bad.FLINT:2", r.stderr); self.assertIn("Undefined variable 'y'", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
