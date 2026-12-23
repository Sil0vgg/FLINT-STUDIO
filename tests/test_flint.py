import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flint.interpreter import Interpreter
from flint.errors import FlintError
from flint.parser import parse


def run(src, base="."):
    out = []
    Interpreter(out=out.append, base_dir=base).run(src)
    return out


def err(src):
    try:
        run(src)
    except FlintError as e:
        return e
    raise AssertionError("expected FlintError")


class T(unittest.TestCase):
    def test_hello(self): self.assertEqual(run('print("Hello, World!")'), ["Hello, World!"])

    def test_variables(self):
        self.assertEqual(run('a = 1\nb: string = "x"\nc: float = 2\nprint(a, b, c, type(c))'), ["1 x 2.0 float"])

    def test_type_mismatch(self): self.assertIn("Type mismatch", err('age: integer = "x"').msg)

    def test_arithmetic(self):
        self.assertEqual(run("print(2 + 3 * 4)\nprint(2 ** 3 ** 2 > 500)\nprint(7 // 2, 7 % 3, 7 / 2, -3 + 1)"),
                         ["14", "true", "3 1 3.5 -2"])

    def test_div_zero(self): self.assertEqual(err("print(1 / 0)").line, 1)

    def test_functions(self):
        src = 'function f(a, b = 2, c = 3):\n    return a * 100 + b * 10 + c\nprint(f(1))\nprint(f(1, c = 9))\nprint(f(b = 5, a = 4))'
        self.assertEqual(run(src), ["123", "129", "453"])

    def test_recursion(self):
        self.assertEqual(run("function fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\nprint(fact(20))\nfunction d(n):\n    if n == 0:\n        return 0\n    return 1 + d(n - 1)\nprint(d(300))"),
                         ["2432902008176640000", "300"])

    def test_conditions(self):
        src = "function g(x):\n    if x < 0:\n        return \"neg\"\n    elif x == 0:\n        return \"zero\"\n    else:\n        return \"pos\"\nprint(g(-1), g(0), g(5))\nprint(true and not false, 1 in [1, 2])"
        self.assertEqual(run(src), ["neg zero pos", "true true"])

    def test_loops(self):
        src = "t = 0\nfor n in 5:\n    if n == 3:\n        continue\n    t += n\nprint(t)\ni = 0\nwhile true:\n    i += 1\n    if i > 4:\n        break\nprint(i)\nfor c in \"ab\":\n    print(c)"
        self.assertEqual(run(src), ["7", "5", "a", "b"])

    def test_arrays_maps(self):
        src = 'a = [10, 20, 30]\na[1] = 5\na.push(40)\nprint(a, a[0], a[-1], length(a))\nm = {"x": 1}\nm["y"] = 2\nprint(m, m.keys())\nt = (1, "a")\nprint(t)'
        self.assertEqual(run(src), ["[10, 5, 30, 40] 10 40 4", '{"x": 1, "y": 2} ["x", "y"]', '(1, "a")'])

    def test_index_error(self): self.assertIn("out of range", err("a = [1]\nprint(a[3])").msg)

    def test_classes(self):
        src = ("class P:\n    health = 100\n    name = \"\"\n    function init(n):\n        name = n\n    function damage(amount):\n        health -= amount\n"
               "    function info():\n        return name + \":\" + convert(health, \"string\")\n"
               "p = P(\"a\")\nq = P(\"b\")\np.damage(25)\nprint(p.health, q.health, p.info())")
        self.assertEqual(run(src), ["75 100 a:75"])

    def test_local_scope(self):
        self.assertEqual(run("x = 1\nfunction f():\n    x = 2\nf()\nprint(x)"), ["1"])

    def test_global_declaration(self):
        self.assertEqual(run("n = 0\nfunction bump():\n    global n\n    n += 1\nbump()\nbump()\nprint(n)"), ["2"])
        self.assertEqual(run("n = 0\nfunction f():\n    global n\n    n = 10\nf()\nprint(n)"), ["10"])

    def test_outer_scope_augmented_assignment_is_an_error_with_a_fix(self):
        e = err("n = 0\nfunction bump():\n    n += 1\nbump()")
        self.assertIn("outer scope", e.msg); self.assertIn("global n", e.hint); self.assertEqual(e.line, 3)
        with self.assertRaises(FlintError): run("global x")                      # only inside functions
        self.assertEqual(run("class C:\n    n = 1\n    function up():\n        n += 1\nc = C()\nc.up()\nprint(c.n)"), ["2"])   # fields are fine

    def test_imports(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "helper.FLINT"), "w").write("function twice(x):\n    return x * 2\n")
            self.assertEqual(run("import helper\nimport math\nprint(helper.twice(4), math.sqrt(16))", d), ["8 4.0"])

    def test_missing_module(self): self.assertIn("not found", err("import nope").msg)

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.txt").replace("\\", "/")
            src = f'import filesystem\nfilesystem.write("{p}", "hi")\nprint(filesystem.read("{p}"), filesystem.exists("{p}"))\nfilesystem.delete("{p}")\nprint(filesystem.exists("{p}"))'
            self.assertEqual(run(src), ["hi true", "false"])

    def test_error_handling(self):
        src = 'try:\n    panic("boom")\ncatch e:\n    print("caught", e)\ntry:\n    throw "custom"\ncatch e:\n    print(e)\ntry:\n    x = 1 / 0\ncatch e:\n    print(e)'
        self.assertEqual(run(src), ["caught panic: boom", "custom", "Division by zero"])

    def test_stdlib(self):
        self.assertEqual(run('print(floor(2.7), ceil(2.1), round(2.5), pow(2, 10), upper("a"), split("a,b", ","), "x".upper())'),
                         ["2 3 2 1024 A [\"a\", \"b\"] X"])

    def test_diagnostics(self):
        e = err("count = 1\nprint(cout)")
        self.assertEqual((e.line, e.hint), (2, "Did you mean 'count'?"))
        with self.assertRaises(FlintError) as c: parse("x = : 5")
        self.assertIn("'='", c.exception.hint)
        with self.assertRaises(FlintError) as c: parse("if true\n    pass")
        self.assertIn("':'", c.exception.hint)

    def test_string_add_hint(self): self.assertIn("convert", err('print("a" + 1)').hint)

    def test_assert(self): self.assertIn("nope", err('assert(1 == 2, "nope")').msg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
