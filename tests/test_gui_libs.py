import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import tkinter as tk
    _r = tk.Tk(); _r.destroy(); HAVE = True
except Exception:
    HAVE = False
from flint.errors import FlintError
from flint.interpreter import Interpreter


def start(src):
    from flint.libs.gui import Host
    out = []
    it = Interpreter(out=out.append)
    it.run(src)
    return it, out, Host


def click(widget, root):
    t = widget.tkw
    root.update(); t.event_generate("<Enter>"); t.event_generate("<Button-1>", x=4, y=4); t.event_generate("<ButtonRelease-1>", x=4, y=4); root.update()


@unittest.skipUnless(HAVE, "needs Tk and a display")
class Games(unittest.TestCase):
    def tearDown(self):
        from flint.libs.gui import Host; Host.reset()

    def test_game_loop_input_and_drawing(self):
        src = '''import graphics
win = graphics.window("Test", 320, 240, background = "#101114")
x = 100
frames = 0
dt = 0
function frame():
    global x, dt
    win.clear()
    if win.key_down("Right"):
        x += 10
    if win.key_pressed("space"):
        print("jump")
    win.rect(x, 100, 40, 40, color = "#6B8AB8")
    win.circle(160, 60, 20, "red")
    win.line(0, 0, 100, 100, color = "white", width = 2)
    win.text(10, 10, "Score: 5", color = "white", size = 16, bold = true)
    win.polygon([[200, 200], [250, 200], [225, 160]], color = "green")
    dt = win.present(1000)
'''
        it, out, Host = start(src)
        g = it.globals.vars; frame = g["frame"]
        it.call(frame, [], {}, None)
        win = g["win"]
        self.assertTrue(win.is_open()); self.assertEqual((win.width, win.height), (320, 240))
        win.top.event_generate("<KeyPress>", keysym="Right"); it.call(frame, [], {}, None); it.call(frame, [], {}, None)
        self.assertGreater(g["x"], 100)
        win.top.event_generate("<KeyPress>", keysym="space"); it.call(frame, [], {}, None)
        self.assertEqual(out, ["jump"])                                  # key_pressed fires once per press
        win.top.event_generate("<KeyRelease>", keysym="Right"); x0 = g["x"]; it.call(frame, [], {}, None); it.call(frame, [], {}, None)
        self.assertEqual(g["x"], x0)
        self.assertGreater(len(win.canvas.find_all()), 4)
        self.assertEqual(it.call(it.globals.vars["graphics"].vars["overlap"], [0, 0, 10, 10, 5, 5, 10, 10], {}, None), True)
        win.close(); self.assertFalse(win.is_open())
        with self.assertRaises(FlintError): win.flint_get("rect")(0, 0, 1, 1)

    def test_autoclose_ends_a_real_loop(self):
        os.environ["FLINT_AUTOCLOSE_MS"] = "300"
        try:
            from flint.libs.gui import Host; Host.reset()
            out = []
            Interpreter(out=out.append).run('import graphics\nwin = graphics.window("Loop", 200, 120)\nn = 0\nwhile win.is_open():\n    win.clear()\n    win.text(5, 5, "hi")\n    win.present(60)\n    n += 1\nprint(n > 5)')
            self.assertEqual(out, ["true"])
        finally:
            del os.environ["FLINT_AUTOCLOSE_MS"]

    def test_bad_input(self):
        with self.assertRaises(FlintError): start('import graphics\ngraphics.window("x", 5, 5)')
        with self.assertRaises(FlintError) as c:
            it, _, _ = start('import graphics\nw = graphics.window("x", 100, 100)\nw.rect(0, 0, 5, 5, color = "notacolor")')
        self.assertIn("Colors are names", c.exception.hint)
        with self.assertRaises(FlintError): start('import graphics\nw = graphics.window("x", 100, 100, background = "nope")')


@unittest.skipUnless(HAVE, "needs Tk and a display")
class Apps(unittest.TestCase):
    def tearDown(self):
        from flint.libs.gui import Host; Host.reset()

    def test_widgets_events_and_properties(self):
        src = '''import ui
app = ui.window("Todo", 420, 520, theme = "dark")
title = app.label("My Todos", size = 20, bold = true)
entry = app.input(placeholder = "What needs doing?")
items = app.list([])
status = app.label("0 items", color = "#9298A2")
function toggled(on):
    print("toggled", on)
done = app.checkbox("Hide done", checked = false, on_change = toggled)
bar = app.progress(0.25)
vol = app.slider(0, 10, value = 3)
function add():
    if entry.get() != "":
        items.add(entry.get())
        status.text = convert(length(items.items()), "string") + " items"
        entry.set("")
btn = app.button("Add", add)
row = app.row()
r1 = row.button("Left", style = "secondary")
r2 = row.button("Right", style = "danger")
card = app.card()
inner = card.label("inside a card")
'''
        it, out, Host = start(src)
        g = it.globals.vars; root = Host.root; root.update()
        e = g["entry"]; self.assertEqual(e.methods["get"](), "")                       # placeholder is not content
        e.methods["set"]("buy milk"); self.assertEqual(e.flint_get("text"), "buy milk")
        click(g["btn"], root)
        self.assertEqual(g["items"].methods["items"](), ["buy milk"]); self.assertEqual(g["status"].flint_get("text"), "1 items")
        self.assertEqual(e.methods["get"](), "")
        click(g["done"], root); self.assertEqual(out, ["toggled true"]); self.assertTrue(g["done"].flint_get("checked"))
        g["done"].flint_set("checked", False); self.assertFalse(g["done"].flint_get("checked"))
        g["bar"].flint_set("value", 0.8); self.assertEqual(g["bar"].flint_get("value"), 0.8)
        self.assertEqual(g["vol"].flint_get("value"), 3)
        g["btn"].flint_set("enabled", False); click(g["btn"], root); self.assertEqual(len(g["items"].methods["items"]()), 1)   # disabled = no click
        with self.assertRaises(FlintError): g["btn"].flint_set("nope", 1)
        with self.assertRaises(FlintError): g["status"].flint_get("nope")
        app = g["app"]; app.m_set_title("Renamed"); self.assertEqual(app.flint_get("title"), "Renamed")

    def test_run_timers_and_close(self):
        os.environ["FLINT_AUTOCLOSE_MS"] = "2000"
        try:
            from flint.libs.gui import Host; Host.reset()
            out = []
            Interpreter(out=out.append).run('''import ui
app = ui.window("T", 300, 200, theme = "light", accent = "#7b5cff")
n = 0
function tick():
    global n
    n += 1
    print("tick", n)
    if n == 3:
        app.close()
app.every(30, tick)
app.run()
print("closed", n)''')
            self.assertEqual(out, ["tick 1", "tick 2", "tick 3", "closed 3"])
        finally:
            del os.environ["FLINT_AUTOCLOSE_MS"]

    def test_callback_errors_do_not_kill_the_window(self):
        src = 'import ui\napp = ui.window("E", 300, 200)\nfunction bad():\n    print(1 / 0)\nb = app.button("Boom", bad)\n'
        it, out, Host = start(src)
        click(it.globals.vars["b"], Host.root)
        self.assertTrue(it.globals.vars["app"].open)

    def test_frameless_and_themes_and_validation(self):
        it, out, Host = start('import ui\na = ui.window("F", 300, 200, frameless = true, theme = "light")\nl = a.label("hi")')
        self.assertTrue(it.globals.vars["a"].frameless)
        with self.assertRaises(FlintError): start('import ui\nui.window("x", 300, 200, theme = "neon")')
        with self.assertRaises(FlintError): start('import ui\na = ui.window("x", 300, 200)\na.button("b", style = "huge")')
        with self.assertRaises(FlintError): start('import ui\nui.window("x", 10, 10)')


if __name__ == "__main__":
    unittest.main(verbosity=2)
