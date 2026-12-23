<div align="center">
  <img src="flint/assets/flint.png" width="120" alt="FLINT logo">
  <h1>FLINT Studio</h1>
  <p><b>A friendly programming language, and the IDE built for it.</b><br>
  Make games, websites and styled desktop apps. Press <kbd>F5</kbd> and watch it run.</p>
  <p>
    <a href="https://github.com/Sil0vgg/FLINT-STUDIO/actions/workflows/ci.yml"><img src="https://github.com/Sil0vgg/FLINT-STUDIO/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="https://github.com/Sil0vgg/FLINT-STUDIO/releases/latest"><img src="https://img.shields.io/github/v/release/Sil0vgg/FLINT-STUDIO?color=6B8AB8" alt="Release"></a>
    <a href="LICENSE.txt"><img src="https://img.shields.io/badge/license-MIT-6B8AB8.svg" alt="License: MIT"></a>
  </p>
  <p>
    <a href="https://sil0vgg.github.io/FLINT-STUDIO/"><b>Interactive guide</b></a> ·
    <a href="https://github.com/Sil0vgg/FLINT-STUDIO/releases/latest">Download</a> ·
    <a href="docs/modules.md">Module reference</a> ·
    <a href="CONTRIBUTING.md">Contributing</a>
  </p>
  <img src="docs/img/studio-editor.png" width="860" alt="FLINT Studio: smart completions and live error checking">
</div>

<br>

### Install (Windows 10/11)

Paste this into **Command Prompt**:

```cmd
curl -L -o "%TEMP%\FLINTInstaller.exe" https://github.com/Sil0vgg/FLINT-STUDIO/releases/latest/download/FLINTInstaller.exe && "%TEMP%\FLINTInstaller.exe" /SILENT /TASKS="addtopath,assoc,desktopicon"
```

It installs FLINT Studio, puts `flint` on your PATH and gives `.FLINT` files their icon. Open a new terminal and try `flint version`.

<details>
<summary><b>Other ways to install</b></summary>
<br>

- **PowerShell, verifies a checksum:**
  ```powershell
  irm https://raw.githubusercontent.com/Sil0vgg/FLINT-STUDIO/main/install.ps1 | iex
  ```
- **Installer with clicks:** download `FLINTInstaller.exe` from [Releases](https://github.com/Sil0vgg/FLINT-STUDIO/releases/latest).
- **Portable:** unzip `FLINT-Studio-portable.zip` and run `FLINTStudio.exe`.
- **With Python 3.10+ (any OS):**
  ```bash
  pip install git+https://github.com/Sil0vgg/FLINT-STUDIO.git
  ```
  Gives you `flint` and `flint-studio`.
- **From source:** see Building from source.

Windows SmartScreen may warn about a new app from a small publisher: *More info → Run anyway*.

</details>

## A taste of FLINT

```python
import graphics

win = graphics.window("Hello Game", 480, 320)
x = 40
dt = 0.016

while win.is_open():
    win.clear()
    if win.key_down("right"):
        x += 200 * dt
    win.circle(x, 160, 20, "#6B8AB8")
    dt = win.present(60)
```

| 🎮 **Games** | 🌐 **Websites** | 🪟 **Desktop apps** |
|:---:|:---:|:---:|
| <img src="docs/img/game.png" width="250" alt="Game screenshot"> | `web.server()` with routes, JSON APIs, templates and static files | <img src="docs/img/app-dark.png" width="200" alt="Dark app"> <img src="docs/img/app-light.png" width="200" alt="Light app"> |
| `graphics` module: drawing, keyboard, mouse, game loop | `http` and `json` to talk to the internet | `ui` module: themes, accent colours, rounded widgets, frameless windows |

`File → New Project` creates a working **Game**, **Website**, **Desktop App** or **Console** program to start from.

## What you get

- **The language.** Indentation-based, readable, with functions (default and named arguments, recursion), classes, arrays, maps, tuples, `try / catch`, optional type annotations, and helpful error messages that say how to fix the problem.
- **FLINT Studio.** A dark, modern IDE with its own title bar, tabs, explorer, search, live error checking, an output panel with input, and a startup/exit animation with a jingle you can turn off.
- **Editor intelligence on background threads.** Context-aware completions (`player.` lists *that* object's fields and methods), function signatures as you type, go-to-definition, and warnings for unused variables and imports or accidental global shadowing. It is static analysis, not AI.
- **Batteries included.** `math` · `strings` · `filesystem` · `time` · `json` · `http` · `web` · `graphics` · `ui` · `audio` · `windows`.
- **`windows` module.** Real Win32 calls: OS version, CPU, memory, processes, screen resolution, environment variables, launching programs and native windows.
- **Installer and CLI.** `flint run`, `flint new`, `flint repl`, `flint doctor`, `flint studio`.
- **An interactive guide** with quests and progress tracking in `docs/guide` (also in Studio: *Help → Interactive Guide*). Every example in it is executed by the test suite.

## Status (honest)

FLINT is **alpha**. It runs on a tree-walking interpreter written in Python, which is fast enough for games, tools and small websites but is not a native compiler.

| **Works today** | **Not yet** |
|:---|:---|
| Language, interpreter, REPL, CLI | Native/LLVM compilation |
| Studio IDE, templates, installer | Debugger with breakpoints |
| `web`, `http`, `json`, `graphics`, `ui`, `time`, `windows`, `audio` (Windows) | Package manager, class inheritance, threads |
| Windows 10/11 x64 | macOS / Linux builds of Studio<br>(the language and CLI run anywhere with Python) |

## Building from source

FLINT itself has **no dependencies**, only Python 3.10+ with tkinter.

```bash
git clone https://github.com/Sil0vgg/FLINT-STUDIO.git
cd FLINT-STUDIO
python -m flint run examples/tour.FLINT     # run a program
python -m flint.studio                      # open the IDE
python -m unittest discover -s tests -v     # run the tests
```

To build `FLINTStudio.exe`, `flint.exe` and the installer on Windows, double-click **`build_windows.bat`**. It installs PyInstaller and Pillow, runs the tests, builds everything and (with [Inno Setup](https://jrsoftware.org/isinfo.php), installed via winget if missing) produces `release\FLINTInstaller.exe`.

## Project layout

```text
flint/            the language: lexer, parser, interpreter, stdlib
  libs/           web, http, json, time, audio, graphics and ui modules
  winapi.py       the windows module (ctypes + Win32)
  intel.py        completions, signatures, diagnostics, worker threads
  studio.py       FLINT Studio     editor.py  splash.py  ui_widgets.py
  assets/         icons and jingles
tests/            unit, GUI, web and guide tests
docs/             reference docs and the interactive guide
installer/        Inno Setup script and wizard artwork
tools/            icon / jingle / guide generators
```

## Contributing

Ideas, bug reports and pull requests are very welcome. Start with CONTRIBUTING.md. Be kind: see the Code of Conduct.

## License

MIT
