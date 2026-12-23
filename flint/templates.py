"""Starter projects for File > New Project. Every template is run by the test suite."""

CONSOLE = {"main.FLINT": '''# Your first FLINT program. Press F5 to run it.
name = input("What is your name? ")
print("Hello, " + name + "!")

for i in 3:
    print("Counting:", i + 1)
'''}

GAME = {"main.FLINT": '''# DODGE! Move with the left and right arrow keys. Press R to restart.
import graphics
import math

win = graphics.window("Dodge!", 640, 480)
px = 300
py = 420
enemies = []
timer = 0
score = 0
alive = true
dt = 0.016

while win.is_open():
    win.clear()

    if alive:
        if win.key_down("left"):
            px -= 320 * dt
        if win.key_down("right"):
            px += 320 * dt
        px = graphics.clamp(px, 0, 600)

        timer += dt
        score += dt
        if timer > 0.5:
            timer = 0
            enemies.push([math.randint(0, 610), -30, 120 + score * 6])

        survivors = []
        for e in enemies:
            e[1] += e[2] * dt
            if graphics.overlap(px, py, 40, 40, e[0], e[1], 30, 30):
                alive = false
            if e[1] < 500:
                survivors.push(e)
        enemies = survivors

    win.rect(px, py, 40, 40, color = "#6B8AB8")
    for e in enemies:
        win.rect(e[0], e[1], 30, 30, color = "#E5848E")
    win.text(10, 10, "Score: " + convert(floor(score), "string"), color = "white", size = 16, bold = true)

    if not alive:
        win.text(320, 220, "Game over!  Press R", color = "white", size = 28, anchor = "center", bold = true)
        if win.key_pressed("r"):
            enemies = []
            score = 0
            alive = true
            px = 300

    dt = win.present(60)
'''}

WEBSITE = {"main.FLINT": '''# A tiny website. Run it, then open the address it prints.
import web
import time
import filesystem

app = web.server(port = 8080)
visits = 0
page = filesystem.read("public/index.html")

function home(request):
    global visits
    visits += 1
    name = request["query"].get("name", "friend")
    return web.template(page, {"name": name, "visits": visits})

function api_time():
    return {"time": time.format(), "visits": visits}

app.route("/", home)
app.route("/api/time", api_time)
app.static("/public", "public")
app.run(open_browser = true)
''', "public/index.html": '''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My FLINT site</title>
  <link rel="stylesheet" href="/public/style.css">
</head>
<body>
  <main>
    <h1>Hello, {{ name }}!</h1>
    <p>This page was built by a FLINT program. You are visitor number <b>{{ visits }}</b>.</p>
    <p>Try <a href="/?name=World">/?name=World</a> or the <a href="/api/time">JSON API</a>.</p>
  </main>
</body>
</html>
''', "public/style.css": '''body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #101114; color: #f1f3f5; font-family: system-ui, sans-serif; }
main { max-width: 34rem; padding: 2rem; }
h1 { color: #86a2cb; }
a { color: #86a2cb; }
'''}

APP = {"main.FLINT": '''# A to-do app with a real window. Everything on screen is styled by FLINT.
import ui

app = ui.window("Todo", 420, 540)

function refresh():
    count.text = convert(length(tasks.items()), "string") + " tasks"

function add():
    task = entry.get()
    if task != "":
        tasks.add(task)
        entry.clear()
        refresh()

function remove_selected():
    i = tasks.selected
    if i >= 0:
        tasks.remove(i)
        refresh()

app.label("My Todos", size = 22, bold = true)
entry = app.input(placeholder = "What needs doing?", on_enter = add)
tasks = app.list([], rows = 10)
count = app.label("0 tasks", color = "#9298A2")
buttons = app.row()
buttons.button("Add", add)
buttons.button("Remove selected", remove_selected, style = "secondary")
app.run()
'''}

EMPTY = {"main.FLINT": '# Start here.\nprint("Hello from FLINT!")\n'}

TEMPLATES = {
    "Console": (CONSOLE, "A text program that talks to you in the Output panel"),
    "Game": (GAME, "A 2D game with a window, keyboard input and a game loop"),
    "Website": (WEBSITE, "A web server with pages, a JSON API and static files"),
    "Desktop App": (APP, "A styled window with buttons, inputs and lists"),
    "Empty": (EMPTY, "A blank file"),
}


def create(kind, folder, name):
    """Write a template into `folder` (which must not exist) and a project file. Returns the main file path."""
    import os
    files, _ = TEMPLATES[kind]
    os.makedirs(folder)
    for rel, text in files.items():
        path = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    with open(os.path.join(folder, "project.flproj"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f'project:\n    name = "{name}"\n    template = "{kind}"\n    entry = "main.FLINT"\n')
    return os.path.join(folder, "main.FLINT")
