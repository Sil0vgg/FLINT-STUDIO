"""Builds docs/guide/index.html, the interactive FLINT guide. Run: python tools/build_guide.py
Every code block carries a data-check attribute that tests/test_guide.py enforces:
  run    - executed and must finish without error      gui    - executed with a display, auto-closed
  syntax - must parse                                  error  - must fail (it demonstrates an error)"""
import html, os, sys

OWNER = os.environ.get("FLINT_OWNER", "YOUR-GITHUB-USERNAME")
REPO = f"{OWNER}/FLINT-STUDIO"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "guide", "index.html")


def code(src, check="run", title=None, lang="flint"):
    t = f'<div class="ct">{html.escape(title)}</div>' if title else ""
    return f'<div class="cw">{t}<pre class="code" data-check="{check}" data-lang="{lang}"><code>{html.escape(src.strip(chr(10)))}</code></pre></div>'


def quest(*items):
    return '<ul class="quests">' + "".join(f'<li><label><input type="checkbox"><span>{i}</span></label></li>' for i in items) + "</ul>"


def tip(kind, text):
    icon = {"tip": "💡", "warn": "⚠️", "fun": "🎉", "nerd": "🤓"}[kind]
    return f'<div class="callout {kind}"><span>{icon}</span><div>{text}</div></div>'


SNIP_MAP = """player = {"name": "Sil0v", "hp": 100}
player["hp"] -= 25
player["level"] = 2
print(player["name"], player["hp"])
print(player.keys(), player.has("level"), player.get("gold", 0))

point = (3, 4)
print(point[0] + point[1])"""

SNIP_WEB = """import web

app = web.server(port = 8080)

function home():
    return web.html("<h1>Hello from FLINT!</h1>")

function greet(request):
    return "Hi, " + web.escape(request["params"]["name"]) + "!"

function api():
    return {"ok": true, "numbers": [1, 2, 3]}

app.route("/", home)
app.route("/hello/:name", greet)
app.route("/api", api)
app.run()"""

SNIP_TEMPLATE = """import web
page = "<p>Hello {{ name }}!</p>"
print(web.template(page, {"name": "<script>alert(1)</script>"}))"""

SNIP_HTTP = """import http
import json

reply = http.get("https://example.com/api")
if reply["ok"]:
    print(reply["json"])
else:
    print("server said", reply["status"])

print(json.stringify({"hello": [1, 2, 3]}))"""

SNIP_FILE = """import filesystem
import json

filesystem.write("notes.json", json.stringify({"todo": ["learn FLINT"]}, pretty = true))
data = json.parse(filesystem.read("notes.json"))
print(data["todo"][0])
filesystem.delete("notes.json")"""


S = []   # (id, emoji, title, subtitle, body)

S.append(("welcome", "🔥", "Welcome to FLINT", "Strike a spark. Build something.", f'''
<p class="lead">FLINT is a programming language that reads like plain English and runs like it has somewhere to be.
Press <kbd>F5</kbd>, watch your code come alive. That's the whole trick.</p>
<div class="cards">
  <a class="card" href="#game"><b>🎮 Make a game</b><span>A window, a game loop, keyboard controls. Dodge-style action in ~40 lines.</span></a>
  <a class="card" href="#website"><b>🌐 Build a website</b><span>Routes, pages, JSON APIs and static files from a few lines of FLINT.</span></a>
  <a class="card" href="#apps"><b>🪟 Craft a desktop app</b><span>Dark or light themes, accent colours, rounded buttons, frameless windows.</span></a>
  <a class="card" href="#windows"><b>🖥️ Talk to Windows</b><span>CPU, memory, processes, screen size, environment variables, native windows.</span></a>
</div>
{tip("fun", "<b>How this guide works.</b> Every level ends with <b>quests</b>. Tick them as you go; the bar at the top remembers your progress. Every code block has a copy button, and <b>every example here is run by the FLINT test suite</b>, so if it is in this guide, it works.")}
'''))

S.append(("install", "📦", "Get FLINT on your computer", "Pick your adventure. They all end with a working <code>flint</code> command.", f'''
<h3>Option A &mdash; one line in Command Prompt <small>(recommended)</small></h3>
<p>Open <b>Command Prompt</b> (press <kbd>Win</kbd>, type <code>cmd</code>) and paste:</p>
{code(f'curl -L -o "%TEMP%\\FLINTInstaller.exe" https://github.com/{REPO}/releases/latest/download/FLINTInstaller.exe && "%TEMP%\\FLINTInstaller.exe" /SILENT /TASKS="addtopath,assoc,desktopicon"', "skip", "Command Prompt", "bat")}
<p>That downloads the installer, installs FLINT Studio, adds <code>flint</code> to your PATH, gives <code>.FLINT</code> files their icon, and puts a shortcut on your desktop. Open a <i>new</i> terminal afterwards.</p>
<h3>Option B &mdash; PowerShell, with a safety check</h3>
{code(f'irm https://raw.githubusercontent.com/{REPO}/main/install.ps1 | iex', "skip", "PowerShell", "powershell")}
<p>Same result, but it also verifies the installer's SHA-256 checksum before running it.</p>
<h3>Option C &mdash; the installer with clicks</h3>
<p>Download <code>FLINTInstaller.exe</code> from the <a href="https://github.com/{REPO}/releases/latest">Releases page</a> and double-click it. Tick the boxes you like.</p>
<h3>Option D &mdash; you already have Python</h3>
{code(f'pip install git+https://github.com/{REPO}.git', "skip", "Any terminal", "bat")}
<p>You get two commands: <code>flint</code> (run programs) and <code>flint-studio</code> (the IDE).</p>
<h3>Check it worked</h3>
{code("flint version\nflint run hello.FLINT", "skip", "Terminal", "bat")}
{tip("tip", "<b>SmartScreen warning?</b> Windows is cautious about new programs from small publishers. Click <i>More info &rarr; Run anyway</i>. The full source is on GitHub, so you can read exactly what you are installing (or build it yourself with <code>build_windows.bat</code>).")}
{quest("Installed FLINT", "Typed <code>flint version</code> in a terminal and saw a version number")}
'''))

S.append(("studio", "🧭", "Tour of FLINT Studio", "Your cockpit. Nothing here bites.", f'''
<p>FLINT Studio opens with a little spark and a jingle <small>(you can turn that off: <i>View &rarr; Sound Effects</i>)</small>. Then you meet:</p>
<div class="map">
  <div><b>Title bar</b><span>Menus, the big blue <b>Run</b> button, Stop, and window controls. It is custom-made, so it matches the theme.</span></div>
  <div><b>Activity bar</b><span>Left edge. Switch between the <b>Explorer</b> (your files) and <b>Search</b> (find text in every file).</span></div>
  <div><b>Editor</b><span>Tabs on top, code in the middle. A dot on a tab means <i>unsaved</i>.</span></div>
  <div><b>Bottom panel</b><span><b>Output</b> shows what your program prints (and has a box to type answers to <code>input()</code>). <b>Problems</b> lists errors and warnings. Click one to jump to it.</span></div>
  <div><b>Status bar</b><span>Error/warning counts, cursor position, and the <b>signature</b> of the function you are typing a call to.</span></div>
</div>
<h3>Superpowers you get for free</h3>
<ul>
<li><b>Smart suggestions.</b> Start typing and a list pops up. Type <code>player.</code> and it lists <i>that</i> object's fields and methods. Type <code>cw</code> and it finds <code>create_window</code>. Background workers do the thinking so typing never lags.</li>
<li><b>Live error checking.</b> Mistakes get a tinted line and a red dot in the gutter, with a plain-English hint.</li>
<li><b>Warnings that save you hours.</b> Unused variables, unused imports, and the classic &ldquo;I changed a variable inside a function and nothing happened&rdquo;.</li>
<li><b>Auto-closing brackets and quotes</b>, bracket matching, auto-indent after <code>:</code>.</li>
</ul>
<h3>Shortcuts worth learning</h3>
<table><tr><th>Do this</th><th>Press</th></tr>
<tr><td>Run / Stop</td><td><kbd>F5</kbd> / <kbd>Shift+F5</kbd></td></tr>
<tr><td>Suggestions</td><td><kbd>Ctrl+Space</kbd> (they also appear as you type)</td></tr>
<tr><td>Go to definition</td><td><kbd>F12</kbd> or <kbd>Ctrl+Click</kbd></td></tr>
<tr><td>Find in this file / in all files</td><td><kbd>Ctrl+F</kbd> / <kbd>Ctrl+Shift+F</kbd></td></tr>
<tr><td>Comment or uncomment lines</td><td><kbd>Ctrl+/</kbd></td></tr>
<tr><td>New / Open / Save / Close tab</td><td><kbd>Ctrl+N</kbd> <kbd>Ctrl+O</kbd> <kbd>Ctrl+S</kbd> <kbd>Ctrl+W</kbd></td></tr>
<tr><td>Hide side bar / bottom panel</td><td><kbd>Ctrl+B</kbd> / <kbd>Ctrl+J</kbd></td></tr></table>
{tip("tip", "<b>Closing with unsaved work?</b> Studio asks <i>&ldquo;Save changes?&rdquo;</i> for each file. Say <b>Save</b> and you are safe; say <b>Cancel</b> and nothing closes. Only after that does the goodbye animation play.")}
{quest("Pressed <kbd>F5</kbd> on the starter file and saw the output", "Triggered a suggestion with <kbd>Ctrl+Space</kbd>", "Made a typo on purpose and found it in the Problems panel")}
'''))

S.append(("hello", "👋", "Level 1: Hello, world", "Make the computer talk.", f'''
<p>Create a new file (<kbd>Ctrl+N</kbd>), type this, and press <kbd>F5</kbd>:</p>
{code('print("Hello, World!")\nprint("1 + 2 =", 1 + 2)')}
<p><code>print</code> shows things in the Output panel. Text goes in quotes; numbers do not. Anything after <code>#</code> is a comment, a note for humans that FLINT ignores.</p>
{code('# This line is ignored\nprint("This one is not")  # neither is this\nprint(7 * 6)', "run")}
<p>Want to ask a question? <code>input()</code> waits for you to type an answer into the box under the Output panel:</p>
{code('name = input("What is your name? ")\nprint("Nice to meet you, " + name + "!")', "skip")}
{quest("Printed your own message", "Did some maths with <code>+ - * / ** // %</code>")}
'''))

S.append(("variables", "🧰", "Level 2: Variables &amp; types", "Name things so you can use them later.", f'''
<p>A variable is a labelled box. Write <code>name = value</code> and it exists.</p>
{code('name = "Sil0v"\nage: integer = 18\nspeed: float = 120.5\nalive = true\nnothing = null\nprint(name, age, speed, alive, nothing)\nprint(type(name), type(age), type(speed), type(alive))')}
<table><tr><th>Type</th><th>Looks like</th><th>Notes</th></tr>
<tr><td>integer</td><td><code>42</code></td><td>whole numbers, any size</td></tr><tr><td>float</td><td><code>3.14</code></td><td>decimals</td></tr>
<tr><td>string</td><td><code>"hi"</code> or <code>'hi'</code></td><td>text</td></tr><tr><td>boolean</td><td><code>true</code> <code>false</code></td><td>yes/no</td></tr>
<tr><td>array</td><td><code>[1, 2, 3]</code></td><td>ordered list</td></tr><tr><td>map</td><td><code>{{"a": 1}}</code></td><td>look things up by name</td></tr>
<tr><td>tuple</td><td><code>(3, 4)</code></td><td>a fixed pair or group</td></tr><tr><td>null</td><td><code>null</code></td><td>&ldquo;nothing here&rdquo;</td></tr></table>
<p>Adding <code>: integer</code> after a name is optional. It makes FLINT check you did not put text where a number belongs.</p>
{code('age: integer = "eighteen"', "error")}
{tip("warn", "<b>Text and numbers do not mix with <code>+</code>.</b> Convert first: <code>&quot;Age: &quot; + convert(age, &quot;string&quot;)</code>. Or just use a comma in <code>print</code>.")}
{code('age = 18\nprint("Age: " + convert(age, "string"))\nprint("Age:", age)\nprint(format("{{}} is {{}} years old", "Sil0v", age))')}
{quest("Made variables of three different types", "Used <code>type()</code> to check them")}
'''))

S.append(("flow", "🔀", "Level 3: Decisions &amp; loops", "Teach your program to choose and repeat.", f'''
{code('age = 15\nif age >= 18:\n    print("adult")\nelif age >= 13:\n    print("teen")\nelse:\n    print("kid")\n\nif age > 10 and not age > 20:\n    print("between 11 and 20")')}
<p>The indentation <b>is</b> the structure. Four spaces after every line that ends in <code>:</code>. Studio indents for you when you press <kbd>Enter</kbd>.</p>
{code('for i in 3:\n    print("loop", i)\n\ntotal = 0\nfor n in range(1, 6):\n    total += n\nprint("sum of 1 to 5 =", total)\n\ncountdown = 3\nwhile countdown > 0:\n    print(countdown)\n    countdown -= 1\nprint("liftoff!")')}
<p><code>for i in 3</code> counts 0, 1, 2. Use <code>break</code> to leave a loop early and <code>continue</code> to skip to the next round.</p>
{quest("Wrote an <code>if / elif / else</code>", "Counted with <code>for</code>", "Used <code>break</code> to escape a loop")}
'''))

S.append(("functions", "⚙️", "Level 4: Functions", "Wrap a recipe once, cook it forever.", f'''
{code('function area(w, h = 10):\n    return w * h\n\nprint(area(3))\nprint(area(3, 4))\nprint(area(h = 2, w = 5))   # named arguments, any order')}
<p>Functions can call themselves (<b>recursion</b>), as long as they know when to stop:</p>
{code('function fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\n\nprint(fact(10))')}
<h3>The one rule that surprises everyone: <code>global</code></h3>
<p>Variables you create <i>inside</i> a function belong to that function. To change one that lives <i>outside</i> (like a score), say so with <code>global</code>:</p>
{code('score = 0\n\nfunction add_point():\n    global score\n    score += 1\n\nadd_point()\nadd_point()\nprint("score:", score)')}
<p>Forget it and FLINT stops you with a helpful message instead of silently doing nothing:</p>
{code('score = 0\nfunction add_point():\n    score += 1\nadd_point()', "error")}
{tip("nerd", "Studio's editor warns you about the sneakier version too: <code>score = 5</code> inside a function creates a <i>new</i> local variable that hides the global. You will see &ldquo;hides the global&rdquo; in the Problems panel.")}
{quest("Wrote a function with a default argument", "Called it with a named argument", "Changed a global from inside a function")}
'''))

S.append(("collections", "🗂️", "Level 5: Arrays, maps &amp; tuples", "Hold lots of things at once.", f'''
{code('fruits = ["apple", "banana"]\nfruits.push("cherry")\nprint(fruits[0], fruits[-1], length(fruits))\nfor f in fruits:\n    print(upper(f))\nfruits.sort()\nprint(fruits.join(", "))')}
{code(SNIP_MAP)}
<table><tr><th>Arrays</th><td><code>push pop length contains join sort reverse</code></td></tr>
<tr><th>Maps</th><td><code>keys values has get remove length</code></td></tr>
<tr><th>Text</th><td><code>upper lower trim replace split contains find starts_with ends_with length</code></td></tr></table>
{quest("Built an array and looped over it", "Made a map and read from it")}
'''))

S.append(("classes", "🧱", "Level 6: Classes", "Make your own kinds of things.", f'''
{code('class Player:\n    health = 100\n    name = ""\n\n    function init(n):\n        name = n\n\n    function damage(amount):\n        health -= amount\n\n    function status():\n        return name + " has " + convert(health, "string") + " hp"\n\np = Player("Sil0v")\nq = Player("Ada")\np.damage(25)\nprint(p.status())\nprint(q.status())')}
<p>Declare <b>fields</b> at the top (<code>health = 100</code>). Inside methods you use them by their bare name, with no <code>self</code> needed. <code>init</code> runs when you make a new one. Each object has its own copy of the fields.</p>
{tip("tip", "Type <code>p.</code> in Studio and the suggestion list shows <code>health</code>, <code>name</code>, <code>damage</code> and <code>status</code>. Press <kbd>F12</kbd> on a class name to jump to where you wrote it.")}
{quest("Made a class with two methods", "Made two objects and saw they are independent")}
'''))

S.append(("errors", "🚑", "Level 7: When things go wrong", "Errors are just very honest messages.", f'''
<p>Run a broken program and FLINT tells you what, where and often how to fix it:</p>
<pre class="out">error: Undefined variable 'cout'
  --&gt; main.FLINT:2
  hint: Did you mean 'count'?</pre>
<p>Click the error in <b>Problems</b> and Studio jumps right to the line. To handle errors yourself, use <code>try / catch</code>, and <code>throw</code> your own:</p>
{code('try:\n    x = 1 / 0\ncatch e:\n    print("Oops:", e)\n\nfunction risky(n):\n    if n < 0:\n        throw "negative numbers not allowed"\n    return n\n\ntry:\n    risky(-1)\ncatch problem:\n    print("caught:", problem)')}
{quest("Caught an error with <code>try / catch</code>", "Used <code>throw</code> in your own function")}
'''))

S.append(("game", "🎮", "Boss level: Make a game", "Windows, key presses, and a game loop.", f'''
<p>The <code>graphics</code> module gives you a window and simple drawing. A game is a <b>loop</b>: <i>clear, update, draw, present, repeat</i>.</p>
{code('import graphics\n\nwin = graphics.window("Hello Game", 480, 320)\nx = 40\ndt = 0.016\n\nwhile win.is_open():\n    win.clear()\n    if win.key_down("right"):\n        x += 200 * dt\n    win.circle(x, 160, 20, "#6B8AB8")\n    win.text(10, 10, "Hold the right arrow!", color = "white")\n    dt = win.present(60)', "gui")}
<p><code>present(60)</code> shows the frame, waits to hold 60 frames per second, and hands back <code>dt</code>: the seconds the last frame took. Multiply speeds by <code>dt</code> and your game runs the same on every computer.</p>
<h3>Your toolbox</h3>
<table><tr><th>Draw</th><td><code>rect circle line polygon text image clear</code></td></tr>
<tr><th>Keys</th><td><code>key_down("left")</code> (held) &nbsp; <code>key_pressed("space")</code> (just pressed, once)</td></tr>
<tr><th>Mouse</th><td><code>mouse_x() mouse_y() mouse_down() mouse_pressed()</code></td></tr>
<tr><th>Helpers</th><td><code>graphics.overlap(...)</code> <code>graphics.distance(...)</code> <code>graphics.clamp(...)</code> <code>graphics.rgb(r, g, b)</code></td></tr></table>
<p>Collision? Two rectangles touch when <code>graphics.overlap(ax, ay, aw, ah, bx, by, bw, bh)</code> is <code>true</code>:</p>
{code('import graphics\nprint(graphics.overlap(0, 0, 10, 10, 5, 5, 10, 10))\nprint(graphics.overlap(0, 0, 10, 10, 50, 50, 10, 10))\nprint(graphics.distance(0, 0, 3, 4))')}
{tip("fun", "<b>Want a finished one?</b> <i>File &rarr; New Project &rarr; Game</i> creates <b>Dodge!</b>: falling blocks, a score, game-over and restart with <kbd>R</kbd>. Read it, then break it. Make the blocks faster. Make them green. Make them <i>rain</i>.")}
{code('# Idea: play a sound when you score (Windows)\nimport audio\naudio.beep(880, 120)', "syntax")}
{quest("Moved a shape with the arrow keys", "Created the Game template and played it", "Changed something about the game and ran it again")}
'''))

S.append(("website", "🌐", "Boss level: Build a website", "FLINT can serve pages. For real.", f'''
<p>The <code>web</code> module is a tiny web server. You say which <b>route</b> shows which <b>function's</b> result:</p>
{code(SNIP_WEB, "syntax")}
<p>Run it and open <code>http://localhost:8080</code>. Visit <code>/hello/Ada</code> or <code>/api</code>. Press <b>Stop</b> to shut it down.</p>
<ul>
<li>Handlers may take <code>request</code> or nothing. They can return text (shown as HTML), a map or array (sent as JSON), or <code>web.json()</code>, <code>web.text()</code>, <code>web.redirect()</code>, <code>web.file()</code>.</li>
<li><code>request</code> has <code>method path query params form json headers body</code>.</li>
<li><code>app.route("/save", save, ["POST"])</code> accepts form posts and JSON bodies.</li>
<li><code>app.static("/public", "public")</code> serves a folder of CSS, images and scripts. Path tricks like <code>../</code> are blocked.</li>
<li><code>web.template(text, values)</code> fills <code>{{{{ name }}}}</code> holes, <b>escaping HTML by default</b> so visitors cannot inject scripts. Use <code>{{{{{{ raw }}}}}}</code> only for markup you trust.</li>
</ul>
{code(SNIP_TEMPLATE, "run")}
<p>It can also be a <b>client</b>. The <code>http</code> and <code>json</code> modules fetch and read data from the internet:</p>
{code(SNIP_HTTP, "syntax")}
{tip("tip", "<b>Safe by default:</b> servers listen on <code>127.0.0.1</code>, so only <i>your</i> computer can reach them. Pass <code>host = &quot;0.0.0.0&quot;</code> only when you want other devices on your network to connect.")}
{quest("Served a page in your browser", "Added a route with a <code>:name</code> in it", "Created the Website template")}
'''))

S.append(("apps", "🪟", "Boss level: Craft a styled desktop app", "Real windows, your colours.", f'''
<p>The <code>ui</code> module builds windows out of widgets, stacked top to bottom. Callbacks are just FLINT functions:</p>
{code('import ui\n\napp = ui.window("Hello UI", 360, 260, accent = "#7B5CFF")\n\nfunction greet():\n    status.text = "Hello, " + name.get() + "!"\n\napp.label("Say hello", size = 20, bold = true)\nname = app.input(placeholder = "Your name", on_enter = greet)\nstatus = app.label("")\napp.button("Greet", greet)\napp.run()', "gui")}
<h3>Style it your way</h3>
{code('import ui\n\napp = ui.window("Styled", 420, 380, theme = "light", accent = "#E85D75", frameless = true)\napp.label("Appearance", size = 18, bold = true)\napp.checkbox("Enable notifications", checked = true)\napp.slider(0, 100, value = 60)\napp.progress(0.6)\ncard = app.card()\ncard.label("Cards group things", bold = true)\ncard.input(placeholder = "Type something")\nbuttons = app.row()\nbuttons.button("Save")\nbuttons.button("Cancel", style = "secondary")\napp.run()', "gui")}
<table><tr><th><code>theme</code></th><td><code>"dark"</code> (default) or <code>"light"</code></td></tr>
<tr><th><code>accent</code></th><td>any colour, like <code>"#7B5CFF"</code>, used for buttons, checkboxes, progress</td></tr>
<tr><th><code>background</code>, <code>font</code></th><td>override the window colour and typeface</td></tr>
<tr><th><code>frameless = true</code></th><td>swaps the Windows title bar for a themed one with drag, minimise and close</td></tr>
<tr><th>native title bar</th><td>On Windows 10/11, normal windows get a <b>dark title bar</b> that matches the theme automatically</td></tr>
<tr><th>Button <code>style</code></th><td><code>"primary"</code> <code>"secondary"</code> <code>"danger"</code></td></tr></table>
<h3>The widget shelf</h3>
<table><tr><th>label</th><td><code>text</code> <code>color</code> <code>background</code> (read or change them: <code>lbl.text = "Hi"</code>)</td></tr>
<tr><th>button</th><td><code>text</code> <code>enabled</code> <code>on_click</code></td></tr><tr><th>input</th><td><code>get() set() clear() focus()</code> &nbsp; <code>on_change</code> <code>on_enter</code> &nbsp; <code>password = true</code></td></tr>
<tr><th>text</th><td>multi-line: <code>get() set() append() clear()</code></td></tr><tr><th>checkbox</th><td><code>checked</code> <code>on_change</code></td></tr>
<tr><th>slider, progress</th><td><code>value</code> (progress is 0.0 to 1.0)</td></tr>
<tr><th>list</th><td><code>add() remove(i) clear() items() select(i)</code> &nbsp; <code>selected</code> <code>selected_item</code> <code>on_select</code></td></tr>
<tr><th>canvas</th><td>a drawing surface with the same <code>rect circle text</code> tools as games, plus <code>on_click</code></td></tr>
<tr><th>layout</th><td><code>row() column() card() spacer() divider()</code></td></tr>
<tr><th>timers</th><td><code>app.every(1000, fn)</code> <code>app.after(500, fn)</code> <code>app.cancel(timer)</code></td></tr>
<tr><th>dialogs</th><td><code>ui.message()</code> <code>ui.confirm()</code> <code>ui.ask()</code> <code>ui.open_file()</code> <code>ui.save_file()</code> <code>ui.choose_folder()</code></td></tr></table>
{code('import ui\n\napp = ui.window("Clock", 300, 150)\nclock = app.label("", size = 32, bold = true, align = "center")\n\nfunction tick():\n    import time\n    clock.text = time.format(null, "%H:%M:%S")\n\ntick()\napp.every(1000, tick)\napp.run()', "gui")}
{tip("warn", "A bug inside a button callback will not crash your window. The error is printed in Output and the app keeps running, so you can fix it and try again.")}
{quest("Built a window with a button that does something", "Switched the theme and accent colour", "Tried <code>frameless = true</code>", "Created the Desktop App template")}
'''))

S.append(("windows", "🖥️", "Boss level: Talk to Windows", "Ask your computer questions. Get real answers.", f'''
<p>The built-in <code>windows</code> module calls the real Windows APIs. On other systems it politely says it is Windows-only.</p>
{code('import windows\n\nos = windows.get_os_version()\nprint(os["name"], "build", os["build"])\n\ncpu = windows.get_cpu_info()\nprint(cpu["name"], "-", cpu["logical_cores"], "logical cores")\n\nmem = windows.get_memory_info()\ngb = 1024 * 1024 * 1024\nprint("RAM:", round(mem["used_physical"] / gb, 1), "GB used of", round(mem["total_physical"] / gb, 1), "GB")\n\nscreen = windows.get_screen_resolution()\nprint("Screen:", screen["width"], "x", screen["height"], "at", screen["scale_percent"], "% scale")\nprint("Processes:", length(windows.get_processes()))', "syntax", "Windows only")}
<table><tr><th><code>get_os_version()</code></th><td>name, build, edition...</td></tr><tr><th><code>get_system_info()</code></th><td>computer name, user, architecture, uptime, admin?</td></tr>
<tr><th><code>get_memory_info()</code></th><td>total / used / available RAM in bytes</td></tr><tr><th><code>get_cpu_info()</code></th><td>name, vendor, cores, MHz</td></tr>
<tr><th><code>get_screen_resolution()</code></th><td>real pixels, monitors, DPI scale</td></tr><tr><th><code>get_processes()</code></th><td>every running program</td></tr>
<tr><th><code>launch_process(cmd, args)</code></th><td>start a program, wait for it, capture its output</td></tr>
<tr><th><code>get/set_environment_variable()</code></th><td>this program, or saved to your account with <code>scope = "user"</code></td></tr>
<tr><th><code>create_window()</code></th><td>a native Win32 window (text only for now)</td></tr></table>
{code('import windows\n\nresult = windows.launch_process("cmd.exe", ["/c", "echo hi from cmd"], capture = true)\nprint(result["output"], result["exit_code"])\nwindows.launch_process("notepad.exe")', "syntax", "Windows only")}
<p>The complete reference lives in <b>Help &rarr; windows Module Reference</b>.</p>
{quest("Printed your CPU name", "Launched Notepad from FLINT")}
'''))

S.append(("reference", "📚", "Cheat sheet", "Everything on one screen.", f'''
<div class="cols">
<div><h4>Built-in functions</h4><p><code>print input type length range convert assert panic format</code><br><code>sqrt pow sin cos tan floor ceil round random abs min max</code><br><code>upper lower trim replace split join</code></p></div>
<div><h4>Modules (<code>import ...</code>)</h4><p><code>math</code> &middot; <code>strings</code> &middot; <code>filesystem</code> &middot; <code>time</code> &middot; <code>json</code> &middot; <code>http</code> &middot; <code>web</code> &middot; <code>graphics</code> &middot; <code>ui</code> &middot; <code>audio</code> &middot; <code>windows</code></p></div>
<div><h4>Files</h4><p><code>filesystem.read(path)</code> <code>write(path, text)</code> <code>append</code> <code>exists</code> <code>delete</code> <code>mkdir</code> <code>list</code></p></div>
<div><h4>Time &amp; data</h4><p><code>time.now() sleep(s) clock() format() parts()</code><br><code>json.parse(text)</code> <code>json.stringify(v, pretty = true)</code></p></div>
</div>
{code(SNIP_FILE)}
<h3>Command line</h3>
{code("flint run main.FLINT     run a program\nflint repl              type code and see results instantly\nflint version           show the version", "skip", "Terminal", "bat")}
'''))

S.append(("help", "🛟", "Stuck? Start here", "Everyone gets stuck. Here is the usual suspects.", f'''
<details><summary>Nothing happens when I press Run</summary><p>Save the file first (Studio does this automatically) and check the <b>Problems</b> panel. A red dot in the gutter marks the broken line.</p></details>
<details><summary>My variable does not change inside a function</summary><p>You need <code>global name</code> on the first line of the function. See <a href="#functions">Level 4</a>.</p></details>
<details><summary>"Cannot add string and integer"</summary><p>Use a comma in <code>print("x:", x)</code> or <code>convert(x, "string")</code> before joining with <code>+</code>.</p></details>
<details><summary>Windows SmartScreen blocks the installer</summary><p>Click <i>More info</i>, then <i>Run anyway</i>. New programs from small publishers always get this until they build up reputation.</p></details>
<details><summary>"flint" is not recognised in my terminal</summary><p>Open a <b>new</b> terminal window after installing. If it still fails, re-run the installer and tick <i>Add FLINT to PATH</i>.</p></details>
<details><summary>My game or app window is blurry on a high-resolution screen</summary><p>FLINT game and app windows use Windows' standard scaling so sizes stay predictable. Make the window bigger with <code>graphics.window("x", 960, 720)</code>.</p></details>
<details><summary>The website says &ldquo;cannot listen on port&rdquo;</summary><p>Another program is using that port. Pick another: <code>web.server(port = 8081)</code>.</p></details>
<details><summary>Can I turn off the jingle?</summary><p>Yes: <i>View &rarr; Sound Effects On/Off</i>. You can also switch off the whole intro/outro animation there.</p></details>
<details><summary>Not available yet</summary><p>Class inheritance, threads, a debugger with breakpoints, a package manager, and compiling to a standalone native program. FLINT runs through an interpreter today.</p></details>
<p class="end">Found a bug or have an idea? <a href="https://github.com/{REPO}/issues">Open an issue</a>. Pull requests welcome. Now go build something. 🔥</p>
'''))

CSS = r'''
:root{--bg:#101114;--s:#17191E;--r:#1E2128;--b:#262A31;--fg:#F1F3F5;--dim:#9298A2;--acc:#6B8AB8;--hi:#86A2CB;--spark:#E8D8A8;--err:#E5848E;--ok:#8DB596;color-scheme:dark}
@media (prefers-color-scheme:light){:root.auto{--bg:#F5F6F8;--s:#fff;--r:#EDEFF2;--b:#D5D9E0;--fg:#16181D;--dim:#5C6370;--acc:#3D6FB6;--hi:#5686C9;--spark:#B8860B;color-scheme:light}}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:70px}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.65 system-ui,"Segoe UI",sans-serif}
a{color:var(--hi)}code,kbd,pre{font-family:"Cascadia Code",Consolas,"DejaVu Sans Mono",monospace}
code{background:var(--r);padding:.1em .38em;border-radius:5px;font-size:.88em}
kbd{background:var(--r);border:1px solid var(--b);border-bottom-width:2px;border-radius:6px;padding:.05em .45em;font-size:.82em}
#bar{position:fixed;top:0;left:0;height:4px;width:0;background:linear-gradient(90deg,var(--acc),var(--spark));z-index:50;transition:width .4s}
header.top{position:fixed;top:4px;left:0;right:0;height:52px;display:flex;align-items:center;gap:14px;padding:0 20px;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--b);z-index:40}
header .brand{font-weight:800;letter-spacing:.14em}header .brand i{color:var(--spark);font-style:normal}header .pct{margin-left:auto;color:var(--dim);font-size:.85rem}
#menu{display:none;background:none;border:1px solid var(--b);color:var(--fg);border-radius:8px;padding:4px 10px}
nav#toc{position:fixed;top:56px;bottom:0;left:0;width:272px;overflow:auto;padding:18px 12px 40px;border-right:1px solid var(--b);background:var(--s)}
nav#toc a{display:flex;gap:10px;align-items:center;padding:8px 12px;border-radius:10px;color:var(--dim);text-decoration:none;font-size:.93rem}
nav#toc a:hover{background:var(--r);color:var(--fg)}nav#toc a.on{background:var(--r);color:var(--fg);box-shadow:inset 3px 0 var(--acc)}nav#toc a.done::after{content:"✓";margin-left:auto;color:var(--ok)}
main{margin:56px 0 0 272px;padding:0 clamp(18px,5vw,64px) 120px;max-width:1040px}
.hero{padding:84px 0 40px;position:relative}.hero h1{font-size:clamp(3rem,9vw,6rem);line-height:1;margin:0;letter-spacing:.06em;font-weight:900}
.hero h1 span{color:var(--acc)}.hero p{color:var(--dim);font-size:1.2rem;max-width:36rem}
.spark{position:absolute;left:min(48ch,70%);top:46px;width:34px;height:34px;color:var(--spark);animation:tw 2.4s ease-in-out infinite}@keyframes tw{0%,100%{transform:scale(.7) rotate(0);opacity:.6}50%{transform:scale(1.15) rotate(20deg);opacity:1}}
section{padding:42px 0 6px;border-top:1px solid var(--b);margin-top:36px}section:first-of-type{border:0}
section>h2{font-size:1.9rem;margin:0 0 4px;display:flex;gap:12px;align-items:center}section>h2 em{font-style:normal;font-size:1.7rem}
.sub{color:var(--dim);margin:0 0 22px}.lead{font-size:1.2rem}h3{margin:30px 0 8px;font-size:1.15rem}h3 small{color:var(--dim);font-weight:400}h4{margin:0 0 6px;color:var(--hi)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:26px 0}
.card{display:block;background:var(--s);border:1px solid var(--b);border-radius:16px;padding:18px;text-decoration:none;color:var(--fg);transition:.2s}
.card:hover{transform:translateY(-4px);border-color:var(--acc);box-shadow:0 14px 30px -18px var(--acc)}.card b{display:block;margin-bottom:6px}.card span{color:var(--dim);font-size:.92rem}
.cw{margin:14px 0;border:1px solid var(--b);border-radius:14px;background:var(--s);overflow:hidden;position:relative}
.ct{padding:6px 14px;font-size:.75rem;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);border-bottom:1px solid var(--b)}
pre.code{margin:0;padding:16px 18px;overflow:auto;font-size:.9rem;line-height:1.55;tab-size:4}pre.code code{background:none;padding:0}
.cp{position:absolute;top:8px;right:8px;background:var(--r);border:1px solid var(--b);color:var(--dim);border-radius:8px;padding:3px 10px;font-size:.78rem;cursor:pointer}.cp:hover{color:var(--fg);border-color:var(--acc)}
.cw:has(.ct) .cp{top:36px}
pre.out{background:#0B0C0E;border:1px solid var(--b);border-radius:12px;padding:14px 16px;color:var(--err);overflow:auto}
.tk-k{color:#8FA8D8}.tk-s{color:#A9C08C}.tk-n{color:#D4A373}.tk-c{color:#6B7380}.tk-d{color:#E8D8A8}.tk-b{color:#7FB3C4}
.callout{display:flex;gap:14px;border-radius:14px;padding:14px 16px;margin:18px 0;background:var(--s);border:1px solid var(--b);border-left:4px solid var(--acc)}
.callout.warn{border-left-color:var(--spark)}.callout.fun{border-left-color:var(--ok)}.callout.nerd{border-left-color:#B49BD6}.callout>span{font-size:1.3rem}
table{border-collapse:collapse;width:100%;margin:14px 0;font-size:.94rem}th,td{border-bottom:1px solid var(--b);padding:9px 12px;text-align:left;vertical-align:top}th{color:var(--dim);font-weight:600;white-space:nowrap}
.map{display:grid;gap:10px;margin:18px 0}.map div{background:var(--s);border:1px solid var(--b);border-radius:12px;padding:12px 16px}.map b{display:block;color:var(--hi)}.map span{color:var(--dim)}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px}.cols>div{background:var(--s);border:1px solid var(--b);border-radius:14px;padding:14px 16px}
ul.quests{list-style:none;padding:16px 18px;margin:26px 0 0;background:linear-gradient(135deg,var(--s),var(--r));border:1px dashed var(--acc);border-radius:16px}
ul.quests::before{content:"⭐ QUESTS";display:block;font-size:.72rem;letter-spacing:.16em;color:var(--spark);margin-bottom:8px}
ul.quests li{margin:6px 0}ul.quests label{display:flex;gap:10px;cursor:pointer;align-items:flex-start}ul.quests input{accent-color:var(--acc);width:18px;height:18px;margin-top:4px}
ul.quests input:checked+span{color:var(--dim);text-decoration:line-through}
details{background:var(--s);border:1px solid var(--b);border-radius:12px;padding:12px 16px;margin:10px 0}summary{cursor:pointer;font-weight:600}details p{margin:10px 0 0;color:var(--dim)}
.end{text-align:center;margin-top:50px;font-size:1.1rem}
#win{position:fixed;inset:0;display:none;place-items:center;background:#000a;z-index:100}#win.show{display:grid}#win div{background:var(--s);border:1px solid var(--acc);border-radius:20px;padding:34px 40px;text-align:center;max-width:420px}
#win h2{margin:0 0 6px;font-size:2rem}#win button{margin-top:16px;background:var(--acc);color:#0B0C0E;border:0;border-radius:10px;padding:10px 20px;font-weight:700;cursor:pointer}
canvas#fx{position:fixed;inset:0;pointer-events:none;z-index:90}
@media (max-width:900px){nav#toc{transform:translateX(-100%);transition:.25s;z-index:60}nav#toc.open{transform:none}main{margin-left:0}#menu{display:block}.spark{display:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;scroll-behavior:auto!important}}
'''

JS = r'''
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const store={get(){try{return JSON.parse(localStorage.getItem("flint-guide")||"{}")}catch(e){return{}}},set(v){try{localStorage.setItem("flint-guide",JSON.stringify(v))}catch(e){}}};
/* syntax colours */
const KW=new Set("function class if elif else while for in return import try catch throw break continue and or not true false null pass global".split(" "));
const BI=new Set("print input type length range convert assert panic format sqrt pow floor ceil round random upper lower trim replace split join abs min max".split(" "));
$$("pre.code[data-lang=flint] code").forEach(c=>{const src=c.textContent,re=/(#[^\n]*)|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(\b\d+(?:\.\d+)?\b)|([A-Za-z_]\w*)/g;let out="",last=0,prev="",m;
const esc=s=>s.replace(/&/g,"&amp;").replace(/</g,"&lt;");
while((m=re.exec(src))){out+=esc(src.slice(last,m.index));const t=m[0];
 if(m[1])out+=`<span class="tk-c">${esc(t)}</span>`;else if(m[2])out+=`<span class="tk-s">${esc(t)}</span>`;else if(m[3])out+=`<span class="tk-n">${t}</span>`;
 else if(KW.has(t))out+=`<span class="tk-k">${t}</span>`;else if(prev==="function"||prev==="class")out+=`<span class="tk-d">${t}</span>`;else if(BI.has(t))out+=`<span class="tk-b">${t}</span>`;else out+=t;
 if(m[4])prev=t;last=re.lastIndex}
c.innerHTML=out+esc(src.slice(last))});
/* copy buttons */
$$(".cw").forEach(w=>{const b=document.createElement("button");b.className="cp";b.textContent="Copy";b.onclick=()=>{navigator.clipboard.writeText($("pre",w).textContent).then(()=>{b.textContent="Copied ✓";setTimeout(()=>b.textContent="Copy",1400)})};w.appendChild(b)});
/* nav */
const secs=$$("main section[id]"),toc=$("#toc");
secs.forEach(s=>{const a=document.createElement("a");a.href="#"+s.id;a.dataset.id=s.id;a.innerHTML=`<span>${$("h2 em",s).textContent}</span>${$("h2 b",s).textContent}`;toc.appendChild(a);a.onclick=()=>toc.classList.remove("open")});
$("#menu").onclick=()=>toc.classList.toggle("open");
const spy=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){$$("#toc a").forEach(a=>a.classList.toggle("on",a.dataset.id===e.target.id))}}),{rootMargin:"-30% 0px -60% 0px"});secs.forEach(s=>spy.observe(s));
/* quests + progress */
const boxes=$$("ul.quests input");let st=store.get();
boxes.forEach((b,i)=>{b.checked=!!st["q"+i];b.onchange=()=>{st=store.get();st["q"+i]=b.checked;store.set(st);paint(b.checked);if(b.checked)burst(b)}});
let celebrated=false;
function paint(){const done=boxes.filter(b=>b.checked).length,p=boxes.length?Math.round(done/boxes.length*100):0;$("#bar").style.width=p+"%";$("#pct").textContent=p+"% complete";
 secs.forEach(s=>{const q=$$("ul.quests input",s);$(`#toc a[data-id=${s.id}]`).classList.toggle("done",q.length>0&&q.every(x=>x.checked))});
 if(p===100&&!celebrated&&boxes.length){celebrated=true;$("#win").classList.add("show");for(let i=0;i<5;i++)setTimeout(()=>burst(null,innerWidth*Math.random(),innerHeight*.5*Math.random()+80),i*220)}}
$("#win button").onclick=()=>$("#win").classList.remove("show");paint();
/* sparks */
const cv=$("#fx"),cx=cv.getContext("2d");let parts=[];function size(){cv.width=innerWidth;cv.height=innerHeight}size();addEventListener("resize",size);
function burst(el,x,y){if(!cx)return;if(matchMedia("(prefers-reduced-motion:reduce)").matches)return;if(el){const r=el.getBoundingClientRect();x=r.left+9;y=r.top+9}
 for(let i=0;i<22;i++){const a=Math.random()*6.283,s=1.5+Math.random()*4;parts.push({x,y,vx:Math.cos(a)*s,vy:Math.sin(a)*s-1.5,l:1,c:Math.random()<.6?"#E8D8A8":"#86A2CB"})}requestAnimationFrame(step)}
function step(){if(!cx)return;cx.clearRect(0,0,cv.width,cv.height);parts=parts.filter(p=>p.l>0);parts.forEach(p=>{p.x+=p.vx;p.y+=p.vy;p.vy+=.12;p.l-=.02;cx.globalAlpha=Math.max(p.l,0);cx.fillStyle=p.c;cx.fillRect(p.x,p.y,3,3)});if(parts.length)requestAnimationFrame(step)}
$(".hero").addEventListener("click",e=>burst(null,e.clientX,e.clientY));
'''


def build():
    body = "".join(f'<section id="{i}"><h2><em>{e}</em><b>{t}</b></h2><p class="sub">{sub}</p>{b}</section>' for i, e, t, sub, b in S)
    page = f'''<!doctype html>
<html lang="en" class="auto"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The FLINT Guide</title><meta name="description" content="Learn FLINT: games, websites and desktop apps, one spark at a time.">
<style>{CSS}</style></head><body>
<div id="bar"></div>
<header class="top"><button id="menu" aria-label="Menu">☰</button><span class="brand">FLINT<i> ✦</i> GUIDE</span><span class="pct" id="pct">0% complete</span></header>
<nav id="toc" aria-label="Chapters"></nav>
<main>
<div class="hero"><svg class="spark" viewBox="0 0 24 24" fill="currentColor"><path d="M12 0l3 9 9 3-9 3-3 9-3-9-9-3 9-3z"/></svg>
<h1>FLINT<span>.</span></h1><p>The friendly programming language. Learn it by building games, websites and apps. <small>(Click here for sparks.)</small></p></div>
{body}
</main>
<div id="win"><div><h2>🎉 You did it!</h2><p>Every quest complete. You officially know FLINT. Go make something wonderful.</p><button>Back to the guide</button></div></div>
<canvas id="fx"></canvas>
<script>{JS}</script></body></html>'''
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f: f.write(page)
    return len(page)


if __name__ == "__main__":
    print("guide written:", build(), "bytes ->", OUT)
