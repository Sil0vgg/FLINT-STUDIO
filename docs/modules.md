# Module reference

Import with `import name`. Native functions accept named arguments, e.g. `web.server(port = 9000)`.

## time
`now()` seconds since 1970 · `clock()` a steady timer · `sleep(seconds)` · `format(timestamp = now, pattern = "%Y-%m-%d %H:%M:%S")` · `parts(timestamp = now)` map with year, month, day, hour, minute, second, weekday, day_of_year.

## json
`parse(text)` to arrays, maps, numbers, text, booleans, null (invalid JSON gives an error) · `stringify(value, pretty = false)`.

## http (client)
`get(url, headers = {}, timeout = 15)` · `post(url, body = "", headers = {}, timeout = 15)` (a map or array body is sent as JSON) · `download(url, path)`.
They return `{status, ok, headers, text, json}`; `json` is filled when the server says it sent JSON. 4xx/5xx replies are returned, not raised; network failures raise an error.

## web (server)
`server(port = 8080, host = "127.0.0.1")` returns a server with `route(path, handler, methods = ["GET"])`, `static(url_prefix, folder)`, `run(max_requests = 0, open_browser = false)`, `stop()`.
Paths may contain `:name` parts, available in `request["params"]`. The request map has `method path query params form json headers body ip`.
Handlers return text (HTML), a map or array (JSON), `null` (204), or a response from `web.html(body, status)`, `web.text()`, `web.json()`, `web.redirect(url)`, `web.file(path)`.
Also `web.escape(text)` and `web.template(text, values)` (`{{ name }}` escaped, `{{{ name }}}` raw, dotted names like `{{ user.name }}`).
Errors inside a handler produce a 500 page; the server keeps running. Static folders cannot be escaped with `..`.

## graphics (games)
`window(title, width, height, background = "#101114", resizable = false)` returns a window with:
drawing `clear(color) rect(x, y, w, h, color, outline, line_width) circle(x, y, r, color) line(...) polygon(points, color) text(x, y, text, color, size, anchor, bold) image(x, y, path)`;
loop `is_open() present(fps = 60)` (returns seconds since the last frame) `close() set_title(t)`;
input `key_down(name) key_pressed(name) mouse_x() mouse_y() mouse_down(button) mouse_pressed(button)`.
Key names: letters, digits, `left right up down space enter escape`.
Helpers: `graphics.rgb(r, g, b)`, `overlap(ax, ay, aw, ah, bx, by, bw, bh)`, `distance(x1, y1, x2, y2)`, `clamp(value, low, high)`.

## ui (desktop apps)
`window(title, width, height, theme = "dark", accent = null, background = null, font = null, frameless = false, resizable = true)`.
Widgets: `label button input text checkbox slider list progress image canvas spacer divider row column card`.
Window: `run() close() set_title() every(ms, fn) after(ms, fn) cancel(timer) on_key(fn)`.
Dialogs: `ui.message(text) confirm(text) ask(prompt, default) open_file() save_file() choose_folder()`.
Callbacks may take or omit their arguments. Errors in a callback are printed and the window keeps running.

## audio (Windows)
`beep(frequency = 880, milliseconds = 200)` (does not block) · `play(path, wait = false)` for .wav files · `stop()`.

## windows (Windows)
See [windows-module.md](windows-module.md).

## math, strings, filesystem
`math`: `sqrt pow sin cos tan floor ceil round random randint abs min max pi e` · `strings`: `upper lower trim replace split join contains find format` · `filesystem`: `read write append delete exists mkdir list`.

## Testing aid
Set the environment variable `FLINT_AUTOCLOSE_MS=1500` and every `graphics`/`ui` window closes itself after that many milliseconds. The test suite uses it.
