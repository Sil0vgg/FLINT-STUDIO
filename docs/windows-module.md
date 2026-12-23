# The `windows` module

Built into FLINT. `import windows` needs no extra file. Every function calls real Windows APIs (kernel32, ntdll, user32,
advapi32, shell32 and the registry). On any other operating system each function stops with the error
`windows.<name>() is only available on Windows`.

Functions return ordinary FLINT values: integers, strings, booleans, `null`, arrays and maps.
Native functions accept named arguments, e.g. `windows.create_window(title = "Hi", width = 400)`.

## System information

### `windows.get_os_version()`
Map with: `name` ("Windows 10", "Windows 11", "Windows Server"), `major`, `minor`, `build`, `revision`, `version`
("10.0.22631"), `edition`, `display_version`, `service_pack`, `is_server`.
Uses `RtlGetVersion`, so the version is accurate even for programs without a compatibility manifest.

### `windows.get_system_info()`
Map with: `computer_name`, `user_name`, `architecture` ("x64", "arm64", "x86"), `processor_count`, `page_size`,
`allocation_granularity`, `min_app_address`, `max_app_address`, `windows_directory`, `system_directory`, `is_admin`
(running elevated), `uptime_seconds`.

### `windows.get_memory_info()`
Map of byte counts: `total_physical`, `available_physical`, `used_physical`, `percent_used`, `total_virtual`,
`available_virtual`, `total_pagefile`, `available_pagefile`.

### `windows.get_cpu_info()`
Map with: `name`, `vendor`, `identifier`, `mhz`, `architecture`, `logical_cores`, `physical_cores`
(`physical_cores` is `null` if Windows does not report it).

### `windows.get_screen_resolution()`
Map in real pixels (not DPI-scaled): `width`, `height` (primary display), `virtual_width`, `virtual_height`
(all displays together), `monitor_count`, `dpi`, `scale_percent`.

## Processes

### `windows.get_processes()`
Array of maps, one per running process: `pid`, `parent_pid`, `name`, `threads`, `memory_bytes` (working set; `null`
for protected processes you may not inspect).

### `windows.launch_process(command, args = [], wait = false, cwd = null, capture = false)`
Starts a program. Returns a map `{pid, exit_code, output}`.
* `wait = true` waits for it to finish and fills `exit_code`.
* `capture = true` also waits and fills `output` with everything the program printed.
* Otherwise it returns immediately with `exit_code` and `output` set to `null`.

Errors: a missing program gives `Cannot launch 'x': file not found`.

```
r = windows.launch_process("cmd.exe", ["/c", "echo hi"], capture = true)
print(r["output"], r["exit_code"])
windows.launch_process("notepad.exe")
```

## Environment variables

### `windows.get_environment_variable(name, scope = "process")`
Returns the value as a string, or `null` if it is not set.

### `windows.set_environment_variable(name, value, scope = "process")`
Sets the variable and returns `true`. Pass `null` as the value to delete it.
* `scope = "process"` (default): affects this program and any programs it launches afterwards.
* `scope = "user"`: also saved to your account (HKCU\Environment) and Windows is notified; new programs see it.

## Native windows

### `windows.create_window(title = "FLINT", width = 640, height = 400)`
Creates and shows a real top-level Win32 window (`width` and `height` are the inner size, 64 to 16384). Returns a
`window` object:

| Member | Meaning |
| --- | --- |
| `set_text(text)` | Draw text centred in the window |
| `set_title(title)` | Change the title bar text |
| `pump(timeout_ms = 0)` | Process pending events, waiting up to `timeout_ms`; returns `true` while the window is open |
| `run()` | Keep the window alive until the user closes it |
| `close()` | Close the window |
| `is_open()` | `true` until the window is closed |
| `title`, `width`, `height`, `text` | Current values |

```
win = windows.create_window(title = "Counter", width = 360, height = 160)
n = 0
while win.pump(250):
    n += 1
    win.set_text("Ticks: " + convert(n, "string"))
```

This release draws text only; buttons, input fields and mouse or keyboard events are not available yet.
