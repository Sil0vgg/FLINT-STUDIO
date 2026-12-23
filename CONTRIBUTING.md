# Contributing to FLINT Studio

Thanks for helping! Small fixes and big ideas are both welcome.

## Set up
```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/FLINT-STUDIO.git
cd FLINT-STUDIO
python -m unittest discover -s tests -v
```
You need Python 3.10+ with tkinter. On Linux: `sudo apt install python3-tk xvfb` and run GUI tests with `xvfb-run -a python -m unittest discover -s tests -v`. There are no other dependencies.

## How the code is organised
* `flint/lexer.py`, `parser.py`, `interpreter.py`: the language. The syntax tree is plain tuples.
* `flint/stdlib.py`: built-in functions and the module registry (`MODULES`).
* `flint/libs/`: native modules. Add one with the `exporter` decorator from `flint/runtime.py`; it handles named arguments and turns Python errors into FlintErrors. Objects FLINT code can hold implement `flint_type()`, `flint_str()`, `flint_get(name)` and optionally `flint_set(name, value)`.
* `flint/winapi.py`: the `windows` module. Use fixed-width ctypes types so struct layouts are identical everywhere; `tests/test_windows.py` asserts their sizes.
* `flint/intel.py`: completions and diagnostics. They run on worker threads, so keep them pure functions over plain data.
* `flint/studio.py`, `editor.py`, `ui_widgets.py`, `splash.py`: the IDE.

## Rules of the road
1. **Every feature needs a test.** Windows-only code gets a test that runs on the Windows CI job.
2. **Docs must match reality.** Do not document what does not exist yet.
3. **Never fake results.** A function either works or raises a clear `FlintError`.
4. **The guide is generated.** Edit `tools/build_guide.py` (Python 3.12) and run it. Each code block carries a `data-check` tag and `tests/test_guide.py` runs them. CI fails if the committed HTML is stale.
5. Keep new modules free of third-party dependencies.

## Pull requests
Fork, branch, make your change, run the tests, open a PR and fill in the template. CI runs on Ubuntu and Windows with Python 3.10 and 3.12.

## Releasing (maintainers)
Update `flint/__init__.py` and `installer/flint.iss` versions and `CHANGELOG.md`, then:
```bash
git tag v0.4.0 && git push origin v0.4.0
```
The **Release** workflow builds `FLINTInstaller.exe`, its SHA-256 file and a portable zip, and attaches them to a GitHub Release.

## Replacing the `YOUR-GITHUB-USERNAME` placeholder
`python tools/set_owner.py <your-username>` updates every link, badge and script in one go.
