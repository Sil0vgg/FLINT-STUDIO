import os, queue, sys, tempfile, threading, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flint import intel
from flint.stdlib import builtin_method

SRC = '''import math
class Player:
    health = 100
    name = ""
    function init(n, level = 1):
        name = n
    function damage(amount):
        health -= amount

function greet(who, greeting = "Hello"):
    unused = 5
    msg = greeting + who
    return msg

items = [1, 2]
title = "x"
p = Player("a")
'''


def labels(src, line, col, **kw):
    return [i["label"] for i in intel.completions(src, line, col, **kw)]


class Scanner(unittest.TestCase):
    def test_symbols(self):
        a = intel.scan(SRC)
        self.assertEqual(set(a["classes"]["Player"]["methods"]), {"init", "damage"})
        self.assertEqual(a["classes"]["Player"]["fields"]["health"], "integer")
        self.assertEqual(a["functions"]["greet"]["params"], 'who, greeting = "Hello"')
        self.assertEqual(a["types"]["p"], "instance:Player"); self.assertEqual(a["types"]["items"], "array")

    def test_scan_survives_broken_code(self):
        a = intel.scan("function f(a:\n    x = [1,\nclass\n")
        self.assertIn("f", a["functions"])

    def test_method_tables_match_runtime(self):
        samples = {"string": "x", "array": [1], "map": {}}
        for ty, table in intel.TYPE_MEMBERS.items():
            if ty in samples:
                for name in table: builtin_method(samples[ty], name)      # raises if it does not exist


class Completion(unittest.TestCase):
    def test_prefix_and_ranking(self):
        r = labels(SRC + "gre", 18, 3)
        self.assertEqual(r[0], "greet")
        self.assertIn("function", labels("fu", 1, 2))                      # keyword/snippet
        self.assertEqual(labels("pri", 1, 3)[0], "print")

    def test_fuzzy_initials(self):
        self.assertIn("create_window", labels("import windows\nwindows.cw", 2, 10))

    def test_scope_awareness(self):
        r = labels(SRC + "function t():\n    ms", 19, 6)
        self.assertNotIn("msg", r)                                          # local to greet()
        inside = SRC.replace("    return msg", "    ms\n    return msg")
        self.assertIn("msg", labels(inside, 13, 6))
        self.assertIn("greeting", labels(inside.replace("ms\n", "gree\n"), 13, 8))

    def test_member_completion_by_inferred_type(self):
        self.assertIn("push", labels(SRC + "items.", 18, 6))
        self.assertIn("upper", labels(SRC + "title.", 18, 6))
        r = labels(SRC + "p.", 18, 2)
        self.assertTrue({"damage", "health", "name"} <= set(r)); self.assertNotIn("push", r)

    def test_module_members_and_import(self):
        r = intel.completions("import windows\nwindows.get_", 2, 12)
        self.assertTrue(any(i["label"] == "get_os_version" and "get_os_version(" in i["detail"] for i in r))
        self.assertIn("math", labels("import ma", 1, 9))
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "helper.FLINT"), "w").close()
            self.assertIn("helper", labels("import he", 1, 9, base_dir=d))

    def test_no_completion_in_strings_or_comments(self):
        self.assertEqual(labels('x = "pri', 1, 8), []); self.assertEqual(labels("# pri", 1, 5), [])

    def test_snippet_inserts_body(self):
        it = [i for i in intel.completions("for", 1, 3) if i["kind"] == "snippet"][0]
        self.assertIn("\n    ", it["insert"])

    def test_type_annotation_context(self):
        self.assertIn("integer", labels("age: int", 1, 8))


class Signature(unittest.TestCase):
    def test_user_function_and_active_param(self):
        self.assertEqual(intel.signature_at(SRC + "greet(", 18, 6), ('who, greeting = "Hello"'.join(["greet(", ")"]), 0))
        self.assertEqual(intel.signature_at(SRC + 'greet("a", ', 18, 11)[1], 1)

    def test_builtin_module_and_method(self):
        self.assertIn("title", intel.signature_at("import windows\nwindows.create_window(", 2, 22)[0])
        self.assertEqual(intel.signature_at("x = [1]\nx.push(", 2, 7)[0], "push(item)")
        self.assertEqual(intel.signature_at(SRC + "p.damage(", 18, 9)[0], "damage(amount)")

    def test_nested_and_none(self):
        self.assertEqual(intel.signature_at("print(length(", 1, 13)[0][:6], "length")
        self.assertIsNone(intel.signature_at("x = 1", 1, 5))


class Diagnostics(unittest.TestCase):
    def test_syntax_error(self):
        d = intel.diagnostics("x = : 5")
        self.assertEqual((d["items"][0]["severity"], d["items"][0]["line"]), ("error", 1))

    def test_unused_variable_and_import(self):
        d = intel.diagnostics(SRC)["items"]
        msgs = [i["message"] for i in d]
        self.assertIn("Variable 'unused' is assigned but never used", msgs)
        self.assertIn("Module 'math' is imported but never used", msgs)
        self.assertFalse(any("'msg'" in m for m in msgs)); self.assertFalse(any("'who'" in m for m in msgs))

    def test_no_false_positives(self):
        ok = "import math\nfunction f(n):\n    total = 0\n    for i in n:\n        total += i\n    x = total\n    return math.sqrt(x)\nprint(f([1]))\n"
        self.assertEqual(intel.diagnostics(ok)["items"], [])
        kw = 'function g(name):\n    r = f(name = name)\n    return r\n'
        self.assertEqual(intel.diagnostics(kw)["items"], [])

    def test_global_shadowing_and_declared_globals(self):
        d = intel.diagnostics("n = 0\nfunction a():\n    n = 5\n    print(n)\nfunction b():\n    global n\n    n = 5\n")["items"]
        self.assertEqual([i["line"] for i in d], [3]); self.assertIn("hides the global", d[0]["message"]); self.assertIn("global n", d[0]["hint"])

    def test_completions_for_game_ui_and_web_objects(self):
        self.assertIn("present", labels('import graphics\nwin = graphics.window("a")\nwin.pr', 3, 6))
        self.assertIn("button", labels('import ui\napp = ui.window("a")\napp.bu', 3, 6))
        self.assertIn("route", labels('import web\napp = web.server()\napp.ro', 3, 6))
        self.assertIn("add", labels('import ui\napp = ui.window("a")\nitems = app.list([])\nitems.a', 4, 7))
        self.assertIn("button", labels('import ui\napp = ui.window("a")\nbox = app.row()\nbox.bu', 4, 6))
        self.assertIn("web", labels("import we", 1, 9)); self.assertIn("graphics", labels("import gra", 1, 10))

    def test_definition_lookup(self):
        syms = intel.diagnostics(SRC)["symbols"]
        self.assertEqual(intel.find_definition(syms, "greet"), 10)
        self.assertIsNone(intel.find_definition(syms, "nope"))


class Workers(unittest.TestCase):
    def test_background_result_and_latest_wins(self):
        out = queue.Queue()
        gate = threading.Event()
        def slow(src):
            gate.wait(2); return {"src": src}
        w = intel.Worker("diag", slow, out)
        for i in range(5): w.submit("ed1", i, {"src": f"v{i}"})
        gate.set()
        got = []
        deadline = time.time() + 3
        while time.time() < deadline and (not got or got[-1][2] != 4):
            try: got.append(out.get(timeout=0.5))
            except queue.Empty: pass
        self.assertEqual(got[-1][2], 4); self.assertEqual(got[-1][3]["src"], "v4")
        self.assertLessEqual(len(got), 2)                          # stale requests were dropped

    def test_worker_survives_crash(self):
        out = queue.Queue()
        w = intel.Worker("c", lambda x: 1 / x, out)
        w.submit("k", 1, {"x": 0}); self.assertIn("crash", out.get(timeout=2)[3])
        w.submit("k", 2, {"x": 1}); self.assertEqual(out.get(timeout=2)[3], 1.0)

    def test_complete_job_runs_off_thread(self):
        out = queue.Queue()
        w = intel.Worker("complete", intel.complete_job, out)
        w.submit("e", 1, {"src": "pri", "line": 1, "col": 3, "base_dir": "."})
        r = out.get(timeout=2)[3]
        self.assertEqual(r["items"][0]["label"], "print")


if __name__ == "__main__":
    unittest.main(verbosity=2)
