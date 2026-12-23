import os, sys, threading
from .errors import FlintError, FlintThrow
from .interpreter import Interpreter
from .stdlib import fmt

from . import __version__ as VERSION
HELP = """FLINT %s: a friendly programming language

usage:
  flint run <file.FLINT>                 run a program
  flint new <name> [--template KIND]     create a project (console, game, website, app, empty)
  flint studio [path]                    open FLINT Studio
  flint repl                             interactive prompt
  flint doctor                           check your installation
  flint version | help""" % VERSION


def run_file(path):
    if not os.path.exists(path):
        print(f"error: file not found: {path}"); return 1
    with open(path, encoding="utf-8") as f: src = f.read()
    it = Interpreter(base_dir=os.path.dirname(os.path.abspath(path)))
    try:
        it.run(src, path)
    except FlintError as e:
        print(e.render(path), file=sys.stderr); return 1
    except FlintThrow as e:
        print(f"error: uncaught throw: {fmt(e.value)}", file=sys.stderr); return 1
    return 0


def repl():
    it, buf = Interpreter(), []
    print(f"FLINT {VERSION} REPL. Ctrl+D to exit. End indented blocks with a blank line.")
    while True:
        try: line = input("... " if buf else ">>> ")
        except EOFError: print(); return 0
        if buf and line.strip(): buf.append(line); continue
        if buf: src, buf = "\n".join(buf), []
        elif line.rstrip().endswith(":"): buf.append(line); continue
        else: src = line
        try: it.run(src)
        except FlintError as e: print(e.render())
        except FlintThrow as e: print("uncaught throw:", fmt(e.value))


def new_project(args):
    from . import templates
    names = {"console": "Console", "game": "Game", "website": "Website", "web": "Website", "app": "Desktop App", "desktop": "Desktop App", "empty": "Empty"}
    kind, rest = "Console", list(args)
    if "--template" in rest:
        i = rest.index("--template")
        if i + 1 >= len(rest) or rest[i + 1].lower() not in names:
            print("error: --template must be one of: console, game, website, app, empty"); return 2
        kind = names[rest[i + 1].lower()]; del rest[i:i + 2]
    if len(rest) != 1:
        print("usage: flint new <name> [--template console|game|website|app|empty]"); return 2
    folder = os.path.abspath(rest[0])
    if os.path.exists(folder):
        print(f"error: '{rest[0]}' already exists"); return 1
    main_file = templates.create(kind, folder, os.path.basename(folder))
    print(f"Created {kind} project in {folder}\nRun it:  flint run \"{os.path.relpath(main_file)}\"")
    return 0


def doctor():
    import platform
    ok = True
    print(f"FLINT {VERSION}  |  Python {platform.python_version()}  |  {platform.system()} {platform.release()}")
    try:
        import tkinter
        tk_ver = tkinter.TkVersion
        print(f"  [ok]   windows, games and FLINT Studio (Tk {tk_ver})")
    except ImportError:
        ok = False
        print("  [fail] tkinter is missing: graphics, ui and FLINT Studio will not work")
    print("  [ok]   core language, web, http, json, time" )
    if sys.platform == "win32": print("  [ok]   windows module and audio (Windows detected)")
    else: print("  [info] windows and audio modules need Windows")
    return 0 if ok else 1


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if not a or a[0] in ("help", "--help"): print(HELP); return 0
    if a[0] == "version": print(f"FLINT {VERSION}"); return 0
    if a[0] == "repl": return repl()
    if a[0] == "new": return new_project(a[1:])
    if a[0] == "doctor": return doctor()
    if a[0] == "studio":
        from .studio import main as studio_main
        studio_main(a[1:]); return 0
    if a[0] == "run" and len(a) > 1: return run_file(a[1])
    print(HELP); return 2


def cli():
    """Console-script entry point (pip install): run with a big stack, then exit with the program's status."""
    sys.exit(run_with_big_stack())


def run_with_big_stack():
    """Deep FLINT recursion needs a large stack; use the biggest size the OS accepts."""
    for mb in (256, 128, 64, 32, 16):
        try:
            threading.stack_size(mb * 1024 * 1024)
            break
        except (ValueError, RuntimeError):
            continue
    box = []
    t = threading.Thread(target=lambda: box.append(main()))
    t.start(); t.join()
    return box[0] if box else 1


if __name__ == "__main__":
    sys.exit(run_with_big_stack())
