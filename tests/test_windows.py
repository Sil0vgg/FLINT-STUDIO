import ctypes, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flint import winapi
from flint.errors import FlintError
from flint.interpreter import Interpreter

ON_WIN = sys.platform == "win32"
NAMES = ["create_window", "get_system_info", "get_os_version", "get_memory_info", "get_cpu_info",
         "get_processes", "launch_process", "get_environment_variable", "set_environment_variable",
         "get_screen_resolution"]


def run(src):
    out = []
    Interpreter(out=out.append).run(src)
    return out


class Layout(unittest.TestCase):
    """Win32 structure sizes (x64). These must match the Windows SDK exactly."""
    @unittest.skipUnless(ctypes.sizeof(ctypes.c_void_p) == 8, "x64 layouts")
    def test_sizes(self):
        for cls, size in ((winapi.OSVERSIONINFOEXW, 284), (winapi.SYSTEM_INFO, 48),
                          (winapi.MEMORYSTATUSEX, 64), (winapi.PROCESSENTRY32W, 568),
                          (winapi.PROCESS_MEMORY_COUNTERS, 72),
                          (winapi.SYSTEM_LOGICAL_PROCESSOR_INFORMATION, 32),
                          (winapi.RECT, 16), (winapi.PAINTSTRUCT, 72), (winapi.MSG, 48)):
            self.assertEqual(ctypes.sizeof(cls), size, cls.__name__)


class Registration(unittest.TestCase):
    def test_all_functions_exported(self):
        for n in NAMES: self.assertIn(n, winapi.EXPORTS)

    def test_import_in_flint_needs_no_file(self):
        self.assertEqual(run("import windows\nprint(type(windows))"), ["module"])

    def test_existing_modules_still_work(self):
        self.assertEqual(run("import math\nimport strings\nprint(math.sqrt(9), strings.upper(\"a\"))"), ["3.0 A"])


@unittest.skipIf(ON_WIN, "non-Windows behaviour")
class NotWindows(unittest.TestCase):
    def test_meaningful_errors(self):
        for n in NAMES:
            with self.assertRaises(FlintError) as c:
                winapi.EXPORTS[n]() if n not in ("get_environment_variable", "set_environment_variable", "launch_process") else winapi.EXPORTS[n]("x")
            self.assertIn("only available on Windows", c.exception.msg)

    def test_error_from_flint_program(self):
        with self.assertRaises(FlintError) as c: run("import windows\nwindows.get_cpu_info()")
        self.assertEqual(c.exception.line, 2)


@unittest.skipUnless(ON_WIN, "needs Windows")
class Live(unittest.TestCase):
    def test_os_version(self):
        v = winapi.EXPORTS["get_os_version"]()
        self.assertTrue(v["name"].startswith("Windows")); self.assertGreater(v["build"], 0)
        self.assertEqual(v["version"], f'{v["major"]}.{v["minor"]}.{v["build"]}')

    def test_system_info(self):
        s = winapi.EXPORTS["get_system_info"]()
        self.assertEqual(s["computer_name"], os.environ.get("COMPUTERNAME"))
        self.assertIn(s["architecture"], ("x64", "arm64", "x86"))
        self.assertGreaterEqual(s["processor_count"], 1)
        self.assertTrue(os.path.isdir(s["windows_directory"])); self.assertGreater(s["uptime_seconds"], 0)

    def test_memory(self):
        m = winapi.EXPORTS["get_memory_info"]()
        self.assertGreater(m["total_physical"], m["available_physical"]); self.assertGreater(m["available_physical"], 0)
        self.assertEqual(m["used_physical"], m["total_physical"] - m["available_physical"])

    def test_cpu(self):
        c = winapi.EXPORTS["get_cpu_info"]()
        self.assertGreaterEqual(c["logical_cores"], 1)
        if c["physical_cores"] is not None: self.assertLessEqual(c["physical_cores"], c["logical_cores"])
        self.assertTrue(c["name"])

    def test_processes_contains_self(self):
        ps = winapi.EXPORTS["get_processes"]()
        me = [p for p in ps if p["pid"] == os.getpid()]
        self.assertEqual(len(me), 1); self.assertTrue(me[0]["name"].lower().startswith("python") or me[0]["name"].lower().endswith(".exe"))

    def test_launch(self):
        r = winapi.EXPORTS["launch_process"]("cmd.exe", ["/c", "echo hello"], capture=True)
        self.assertEqual(r["exit_code"], 0); self.assertEqual(r["output"].strip(), "hello")
        r = winapi.EXPORTS["launch_process"]("cmd.exe", ["/c", "exit 7"], wait=True)
        self.assertEqual(r["exit_code"], 7)
        with self.assertRaises(FlintError) as c: winapi.EXPORTS["launch_process"]("definitely_not_a_program.exe")
        self.assertIn("not found", c.exception.msg)

    def test_environment(self):
        g, s = winapi.EXPORTS["get_environment_variable"], winapi.EXPORTS["set_environment_variable"]
        self.assertIsNone(g("FLINT_TEST_VAR"))
        s("FLINT_TEST_VAR", "abc"); self.assertEqual(g("FLINT_TEST_VAR"), "abc")
        r = winapi.EXPORTS["launch_process"]("cmd.exe", ["/c", "echo %FLINT_TEST_VAR%"], capture=True)
        self.assertEqual(r["output"].strip(), "abc")                     # inherited by child processes
        s("FLINT_TEST_VAR", ""); self.assertEqual(g("FLINT_TEST_VAR"), "")
        s("FLINT_TEST_VAR", None); self.assertIsNone(g("FLINT_TEST_VAR"))
        self.assertTrue(g("PATH"))
        with self.assertRaises(FlintError): g("A=B")
        with self.assertRaises(FlintError): g("X", scope="machine")

    def test_user_scope_roundtrip(self):
        g, s = winapi.EXPORTS["get_environment_variable"], winapi.EXPORTS["set_environment_variable"]
        s("FLINT_TEST_USER_VAR", "persist", scope="user")
        try: self.assertEqual(g("FLINT_TEST_USER_VAR", scope="user"), "persist")
        finally: s("FLINT_TEST_USER_VAR", None, scope="user")
        self.assertIsNone(g("FLINT_TEST_USER_VAR", scope="user"))

    def test_screen(self):
        r = winapi.EXPORTS["get_screen_resolution"]()
        self.assertGreater(r["width"], 0); self.assertGreater(r["height"], 0)
        self.assertGreaterEqual(r["monitor_count"], 1); self.assertGreaterEqual(r["dpi"], 96)

    def test_window(self):
        w = winapi.EXPORTS["create_window"]("FLINT test", 320, 200)
        try:
            self.assertTrue(w.is_open()); w.set_text("hello"); w.set_title("renamed")
            self.assertTrue(w.pump(10)); self.assertEqual(w.title, "renamed")
        finally: w.close()
        self.assertFalse(w.is_open()); self.assertFalse(w.pump(0))
        with self.assertRaises(FlintError): w.set_text("x")
        with self.assertRaises(FlintError): winapi.EXPORTS["create_window"]("t", 5, 5)

    def test_from_flint_program(self):
        out = run('import windows\nr = windows.launch_process("cmd.exe", ["/c", "echo hi"], capture = true)\nprint(r["output"].trim(), r["exit_code"])\nw = windows.create_window(title = "T", width = 200, height = 120)\nw.set_text("x")\nw.pump(5)\nprint(type(w), w.is_open())\nw.close()\nprint(w.is_open())')
        self.assertEqual(out, ["hi 0", "window true", "false"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
