"""The built-in FLINT `windows` module.

Every function calls real Win32 APIs through ctypes (kernel32, ntdll, user32, advapi32,
shell32 and the registry). Nothing is simulated: on a non-Windows host each function
raises a FlintError that says so. Structures use fixed-width types so their layout is
identical to the Win32 definitions (x64) and can be checked on any platform.
"""
import ctypes
import functools
import subprocess
import sys
from ctypes import (POINTER, Structure, byref, c_int32, c_size_t, c_ssize_t, c_ubyte, c_uint16,
                    c_uint32, c_uint64, c_void_p, c_wchar, c_wchar_p, sizeof)

from .errors import FlintError

IS_WINDOWS = sys.platform == "win32"
EXPORTS = {}          # name -> callable, installed as the `windows` module by stdlib.py
ARCH = {0: "x86", 5: "arm", 6: "ia64", 9: "x64", 12: "arm64"}


# --------------------------------------------------------------------------- structures
class OSVERSIONINFOEXW(Structure):
    _fields_ = [("dwOSVersionInfoSize", c_uint32), ("dwMajorVersion", c_uint32),
                ("dwMinorVersion", c_uint32), ("dwBuildNumber", c_uint32),
                ("dwPlatformId", c_uint32), ("szCSDVersion", c_uint16 * 128),
                ("wServicePackMajor", c_uint16), ("wServicePackMinor", c_uint16),
                ("wSuiteMask", c_uint16), ("wProductType", c_ubyte), ("wReserved", c_ubyte)]


class SYSTEM_INFO(Structure):
    _fields_ = [("wProcessorArchitecture", c_uint16), ("wReserved", c_uint16),
                ("dwPageSize", c_uint32), ("lpMinimumApplicationAddress", c_void_p),
                ("lpMaximumApplicationAddress", c_void_p), ("dwActiveProcessorMask", c_size_t),
                ("dwNumberOfProcessors", c_uint32), ("dwProcessorType", c_uint32),
                ("dwAllocationGranularity", c_uint32), ("wProcessorLevel", c_uint16),
                ("wProcessorRevision", c_uint16)]


class MEMORYSTATUSEX(Structure):
    _fields_ = [("dwLength", c_uint32), ("dwMemoryLoad", c_uint32), ("ullTotalPhys", c_uint64),
                ("ullAvailPhys", c_uint64), ("ullTotalPageFile", c_uint64),
                ("ullAvailPageFile", c_uint64), ("ullTotalVirtual", c_uint64),
                ("ullAvailVirtual", c_uint64), ("ullAvailExtendedVirtual", c_uint64)]


class PROCESSENTRY32W(Structure):
    _fields_ = [("dwSize", c_uint32), ("cntUsage", c_uint32), ("th32ProcessID", c_uint32),
                ("th32DefaultHeapID", c_size_t), ("th32ModuleID", c_uint32),
                ("cntThreads", c_uint32), ("th32ParentProcessID", c_uint32),
                ("pcPriClassBase", c_int32), ("dwFlags", c_uint32), ("szExeFile", c_uint16 * 260)]


class PROCESS_MEMORY_COUNTERS(Structure):
    _fields_ = [("cb", c_uint32), ("PageFaultCount", c_uint32), ("PeakWorkingSetSize", c_size_t),
                ("WorkingSetSize", c_size_t), ("QuotaPeakPagedPoolUsage", c_size_t),
                ("QuotaPagedPoolUsage", c_size_t), ("QuotaPeakNonPagedPoolUsage", c_size_t),
                ("QuotaNonPagedPoolUsage", c_size_t), ("PagefileUsage", c_size_t),
                ("PeakPagefileUsage", c_size_t)]


class SYSTEM_LOGICAL_PROCESSOR_INFORMATION(Structure):
    _fields_ = [("ProcessorMask", c_size_t), ("Relationship", c_uint32), ("Data", c_uint64 * 2)]


class RECT(Structure):
    _fields_ = [("left", c_int32), ("top", c_int32), ("right", c_int32), ("bottom", c_int32)]


class PAINTSTRUCT(Structure):
    _fields_ = [("hdc", c_void_p), ("fErase", c_int32), ("rcPaint", RECT), ("fRestore", c_int32),
                ("fIncUpdate", c_int32), ("rgbReserved", c_ubyte * 32)]


class MSG(Structure):
    _fields_ = [("hwnd", c_void_p), ("message", c_uint32), ("wParam", c_size_t),
                ("lParam", c_ssize_t), ("time", c_uint32), ("pt_x", c_int32), ("pt_y", c_int32)]


def _wstr(arr):
    """Decode a fixed UTF-16 WCHAR array (Windows WCHAR is 16-bit on every host)."""
    units = []
    for u in arr:
        if u == 0:
            break
        units.append(u)
    return b"".join(u.to_bytes(2, "little") for u in units).decode("utf-16-le", "replace")


# --------------------------------------------------------------------------- plumbing
def api(fn):
    """Register fn as windows.<name>: Windows-only guard + error translation."""
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        if not IS_WINDOWS:
            raise FlintError(f"windows.{fn.__name__}() is only available on Windows "
                             f"(this program is running on {sys.platform})", None,
                             "Run this program on Windows 10 or 11.")
        try:
            return fn(*a, **kw)
        except FlintError:
            raise
        except OSError as e:
            raise FlintError(f"windows.{fn.__name__}() failed: {e}")
        except TypeError as e:
            raise FlintError(f"windows.{fn.__name__}(): {e}")
    wrapper.accepts_kwargs = True
    EXPORTS[fn.__name__] = wrapper
    return wrapper


_dlls = {}


def _fn(lib, name, restype, *argtypes):
    if lib not in _dlls:
        _dlls[lib] = ctypes.WinDLL(lib, use_last_error=True)
    f = getattr(_dlls[lib], name)
    f.restype, f.argtypes = restype, list(argtypes)
    return f


def _fail(what):
    code = ctypes.get_last_error()
    raise FlintError(f"{what} failed: {ctypes.FormatError(code).strip()} (Win32 error {code})")


def _reg(path, names, hive=None):
    import winreg
    out = {n: None for n in names}
    try:
        with winreg.OpenKey(hive or winreg.HKEY_LOCAL_MACHINE, path) as k:
            for n in names:
                try:
                    out[n] = winreg.QueryValueEx(k, n)[0]
                except FileNotFoundError:
                    pass
    except OSError:
        pass
    return out


def _sysinfo():
    si = SYSTEM_INFO()
    _fn("kernel32", "GetNativeSystemInfo", None, POINTER(SYSTEM_INFO))(byref(si))
    return si


def _text(fn, *prefix):
    size = c_uint32(512)
    buf = ctypes.create_unicode_buffer(512)
    if not fn(*prefix, buf, byref(size)):
        return None
    return buf.value


def _check_str(v, what):
    if not isinstance(v, str):
        raise FlintError(f"{what} must be a string, got {type(v).__name__}")
    return v


# --------------------------------------------------------------------------- system info
@api
def get_os_version():
    info = OSVERSIONINFOEXW()
    info.dwOSVersionInfoSize = sizeof(info)
    if _fn("ntdll", "RtlGetVersion", c_int32, POINTER(OSVERSIONINFOEXW))(byref(info)) != 0:
        raise FlintError("RtlGetVersion failed")
    major, minor, build = info.dwMajorVersion, info.dwMinorVersion, info.dwBuildNumber
    if info.wProductType != 1:
        name = "Windows Server"
    elif major == 10 and build >= 22000:
        name = "Windows 11"
    else:
        name = f"Windows {major}" if major >= 10 else f"Windows {major}.{minor}"
    r = _reg(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", ["EditionID", "DisplayVersion", "UBR"])
    return {"name": name, "major": major, "minor": minor, "build": build,
            "revision": r["UBR"], "version": f"{major}.{minor}.{build}",
            "edition": r["EditionID"], "display_version": r["DisplayVersion"],
            "service_pack": _wstr(info.szCSDVersion), "is_server": info.wProductType != 1}


@api
def get_system_info():
    si = _sysinfo()
    k = "kernel32"
    buf = ctypes.create_unicode_buffer(260)
    _fn(k, "GetWindowsDirectoryW", c_uint32, c_wchar_p, c_uint32)(buf, 260)
    windir = buf.value
    sysdir_buf = ctypes.create_unicode_buffer(260)
    _fn(k, "GetSystemDirectoryW", c_uint32, c_wchar_p, c_uint32)(sysdir_buf, 260)
    cname = _text(_fn(k, "GetComputerNameW", c_int32, c_wchar_p, POINTER(c_uint32)))
    uname = _text(_fn("advapi32", "GetUserNameW", c_int32, c_wchar_p, POINTER(c_uint32)))
    up = _fn(k, "GetTickCount64", c_uint64)()
    return {"computer_name": cname, "user_name": uname,
            "architecture": ARCH.get(si.wProcessorArchitecture, "unknown"),
            "processor_count": si.dwNumberOfProcessors, "page_size": si.dwPageSize,
            "allocation_granularity": si.dwAllocationGranularity,
            "min_app_address": si.lpMinimumApplicationAddress or 0,
            "max_app_address": si.lpMaximumApplicationAddress or 0,
            "windows_directory": windir, "system_directory": sysdir_buf.value,
            "is_admin": bool(_fn("shell32", "IsUserAnAdmin", c_int32)()),
            "uptime_seconds": up // 1000}


@api
def get_memory_info():
    m = MEMORYSTATUSEX()
    m.dwLength = sizeof(m)
    if not _fn("kernel32", "GlobalMemoryStatusEx", c_int32, POINTER(MEMORYSTATUSEX))(byref(m)):
        _fail("GlobalMemoryStatusEx")
    used = m.ullTotalPhys - m.ullAvailPhys
    return {"total_physical": m.ullTotalPhys, "available_physical": m.ullAvailPhys,
            "used_physical": used, "percent_used": m.dwMemoryLoad,
            "total_virtual": m.ullTotalVirtual, "available_virtual": m.ullAvailVirtual,
            "total_pagefile": m.ullTotalPageFile, "available_pagefile": m.ullAvailPageFile}


def _physical_cores():
    f = _fn("kernel32", "GetLogicalProcessorInformation", c_int32, c_void_p, POINTER(c_uint32))
    n = c_uint32(0)
    f(None, byref(n))
    if n.value == 0 or ctypes.get_last_error() != 122:      # ERROR_INSUFFICIENT_BUFFER
        return None
    count = n.value // sizeof(SYSTEM_LOGICAL_PROCESSOR_INFORMATION)
    arr = (SYSTEM_LOGICAL_PROCESSOR_INFORMATION * count)()
    if not f(arr, byref(n)):
        return None
    return sum(1 for e in arr if e.Relationship == 0)      # RelationProcessorCore


@api
def get_cpu_info():
    si = _sysinfo()
    r = _reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
             ["ProcessorNameString", "VendorIdentifier", "~MHz", "Identifier"])
    name = (r["ProcessorNameString"] or "").strip() or None
    return {"name": name, "vendor": r["VendorIdentifier"], "identifier": r["Identifier"],
            "mhz": r["~MHz"], "architecture": ARCH.get(si.wProcessorArchitecture, "unknown"),
            "logical_cores": si.dwNumberOfProcessors, "physical_cores": _physical_cores()}


# --------------------------------------------------------------------------- processes
@api
def get_processes():
    k = "kernel32"
    invalid = c_void_p(-1).value
    snap = _fn(k, "CreateToolhelp32Snapshot", c_void_p, c_uint32, c_uint32)(0x2, 0)   # SNAPPROCESS
    if snap in (None, 0, invalid):
        _fail("CreateToolhelp32Snapshot")
    first = _fn(k, "Process32FirstW", c_int32, c_void_p, POINTER(PROCESSENTRY32W))
    nxt = _fn(k, "Process32NextW", c_int32, c_void_p, POINTER(PROCESSENTRY32W))
    openp = _fn(k, "OpenProcess", c_void_p, c_uint32, c_int32, c_uint32)
    meminfo = _fn(k, "K32GetProcessMemoryInfo", c_int32, c_void_p, POINTER(PROCESS_MEMORY_COUNTERS), c_uint32)
    close = _fn(k, "CloseHandle", c_int32, c_void_p)
    out = []
    try:
        e = PROCESSENTRY32W()
        e.dwSize = sizeof(e)
        ok = first(snap, byref(e))
        while ok:
            mem = None
            h = openp(0x1000, 0, e.th32ProcessID)         # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                pmc = PROCESS_MEMORY_COUNTERS()
                pmc.cb = sizeof(pmc)
                if meminfo(h, byref(pmc), pmc.cb):
                    mem = pmc.WorkingSetSize
                close(h)
            out.append({"pid": e.th32ProcessID, "parent_pid": e.th32ParentProcessID,
                        "name": _wstr(e.szExeFile), "threads": e.cntThreads, "memory_bytes": mem})
            ok = nxt(snap, byref(e))
    finally:
        close(snap)
    return out


@api
def launch_process(command, args=None, wait=False, cwd=None, capture=False):
    _check_str(command, "command")
    args = [] if args is None else args
    if not isinstance(args, (list, tuple)):
        raise FlintError("args must be an array of strings")
    argv = [command] + [a if isinstance(a, str) else str(a) for a in args]
    try:
        p = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL if capture or wait else None,
                             stdout=subprocess.PIPE if capture else None,
                             stderr=subprocess.STDOUT if capture else None)
    except FileNotFoundError:
        raise FlintError(f"Cannot launch '{command}': file not found",
                         None, "Give a full path or a program on your PATH, e.g. \"notepad.exe\".")
    except PermissionError:
        raise FlintError(f"Cannot launch '{command}': access denied")
    except OSError as e:
        raise FlintError(f"Cannot launch '{command}': {e.strerror or e}")
    result = {"pid": p.pid, "exit_code": None, "output": None}
    if capture or wait:
        out, _ = p.communicate()
        result["exit_code"] = p.returncode
        if capture:
            result["output"] = out.decode("utf-8", "replace")
    return result


# --------------------------------------------------------------------------- environment
def _check_scope(scope):
    if scope not in ("process", "user"):
        raise FlintError(f"Unknown scope '{scope}'", None, 'Use "process" (this program and its children) or "user" (saved for your account).')


def _check_name(name):
    _check_str(name, "name")
    if not name or "=" in name or "\0" in name:
        raise FlintError(f"Invalid environment variable name {name!r}")


@api
def get_environment_variable(name, scope="process"):
    _check_name(name)
    _check_scope(scope)
    if scope == "user":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                return winreg.QueryValueEx(k, name)[0]
        except FileNotFoundError:
            return None
    f = _fn("kernel32", "GetEnvironmentVariableW", c_uint32, c_wchar_p, c_wchar_p, c_uint32)
    size = 512
    while True:
        buf = ctypes.create_unicode_buffer(size)
        ctypes.set_last_error(0)
        n = f(name, buf, size)
        if n == 0:
            code = ctypes.get_last_error()
            if code == 203:                                  # ERROR_ENVVAR_NOT_FOUND
                return None
            if code == 0:
                return ""
            _fail("GetEnvironmentVariableW")
        if n < size:
            return buf.value
        size = n + 1


@api
def set_environment_variable(name, value, scope="process"):
    """Set (or, with null, delete) a variable. "process" affects this program and the
    programs it launches; "user" also saves it for your account and notifies Windows."""
    _check_name(name)
    _check_scope(scope)
    if value is not None:
        _check_str(value, "value")
    if scope == "process":
        if not _fn("kernel32", "SetEnvironmentVariableW", c_int32, c_wchar_p, c_wchar_p)(name, value):
            _fail("SetEnvironmentVariableW")
        return True
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
        if value is None:
            try:
                winreg.DeleteValue(k, name)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, name, 0, winreg.REG_EXPAND_SZ if "%" in value else winreg.REG_SZ, value)
    res = c_size_t()
    _fn("user32", "SendMessageTimeoutW", c_ssize_t, c_void_p, c_uint32, c_size_t, c_wchar_p,
        c_uint32, c_uint32, POINTER(c_size_t))(0xFFFF, 0x1A, 0, "Environment", 0x2, 3000, byref(res))
    return True


# --------------------------------------------------------------------------- screen
@api
def get_screen_resolution():
    u = "user32"
    metric = _fn(u, "GetSystemMetrics", c_int32, c_int32)
    set_ctx = None
    old = None
    try:                                                     # real pixels, not DPI-virtualised ones
        set_ctx = _fn(u, "SetThreadDpiAwarenessContext", c_void_p, c_void_p)
        old = set_ctx(c_void_p(-4))                          # PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        set_ctx = None
    try:
        res = {"width": metric(0), "height": metric(1), "virtual_width": metric(78),
               "virtual_height": metric(79), "monitor_count": metric(80)}
        try:
            res["dpi"] = _fn(u, "GetDpiForSystem", c_uint32)()
        except (AttributeError, OSError):
            res["dpi"] = 96
        res["scale_percent"] = round(res["dpi"] * 100 / 96)
    finally:
        if set_ctx is not None and old:
            set_ctx(old)
    return res


# --------------------------------------------------------------------------- windows
_state = {"cls": None, "proc": None}
_windows = {}                                                # hwnd -> Window
_CLASS = "FlintNativeWindow"


def _types():
    WNDPROC = ctypes.WINFUNCTYPE(c_ssize_t, c_void_p, c_uint32, c_size_t, c_ssize_t)

    class WNDCLASSEXW(Structure):
        _fields_ = [("cbSize", c_uint32), ("style", c_uint32), ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", c_int32), ("cbWndExtra", c_int32), ("hInstance", c_void_p),
                    ("hIcon", c_void_p), ("hCursor", c_void_p), ("hbrBackground", c_void_p),
                    ("lpszMenuName", c_wchar_p), ("lpszClassName", c_wchar_p), ("hIconSm", c_void_p)]
    return WNDPROC, WNDCLASSEXW


def _wndproc(hwnd, msg, wparam, lparam):
    w = _windows.get(hwnd)
    if w is not None:
        if msg == 0x000F:                                    # WM_PAINT
            w._paint()
            return 0
        if msg == 0x0002:                                    # WM_DESTROY
            w.open = False
            _windows.pop(hwnd, None)
            return 0
    return _fn("user32", "DefWindowProcW", c_ssize_t, c_void_p, c_uint32, c_size_t, c_ssize_t)(
        hwnd, msg, wparam, lparam)


def _register_class():
    if _state["cls"]:
        return
    WNDPROC, WNDCLASSEXW = _types()
    _state["proc"] = WNDPROC(_wndproc)                       # keep alive for the whole process
    inst = _fn("kernel32", "GetModuleHandleW", c_void_p, c_wchar_p)(None)
    cursor = _fn("user32", "LoadCursorW", c_void_p, c_void_p, c_void_p)(None, c_void_p(32512))
    wc = WNDCLASSEXW()
    wc.cbSize, wc.lpfnWndProc, wc.hInstance = sizeof(wc), _state["proc"], inst
    wc.hCursor, wc.hbrBackground, wc.lpszClassName = cursor, c_void_p(6), _CLASS   # COLOR_WINDOW + 1
    if not _fn("user32", "RegisterClassExW", c_uint16, POINTER(WNDCLASSEXW))(byref(wc)):
        _fail("RegisterClassExW")
    _state["cls"] = True


class Window:
    """A real top-level Win32 window. FLINT sees it as the type `window`."""

    def __init__(self, title, width, height):
        _register_class()
        u = "user32"
        style = 0x00CF0000 | 0x10000000                      # WS_OVERLAPPEDWINDOW | WS_VISIBLE
        rc = RECT(0, 0, width, height)
        _fn(u, "AdjustWindowRectEx", c_int32, POINTER(RECT), c_uint32, c_int32, c_uint32)(byref(rc), style, 0, 0)
        inst = _fn("kernel32", "GetModuleHandleW", c_void_p, c_wchar_p)(None)
        self.title, self.width, self.height, self.text, self.open = title, width, height, "", True
        self.hwnd = _fn(u, "CreateWindowExW", c_void_p, c_uint32, c_wchar_p, c_wchar_p, c_uint32,
                        c_int32, c_int32, c_int32, c_int32, c_void_p, c_void_p, c_void_p, c_void_p)(
            0, _CLASS, title, style, 0x80000000, 0x80000000, rc.right - rc.left, rc.bottom - rc.top,
            None, None, inst, None)
        if not self.hwnd:
            _fail("CreateWindowExW")
        _windows[self.hwnd] = self
        _fn(u, "ShowWindow", c_int32, c_void_p, c_int32)(self.hwnd, 5)
        _fn(u, "UpdateWindow", c_int32, c_void_p)(self.hwnd)

    def _paint(self):
        u, g = "user32", "gdi32"
        ps = PAINTSTRUCT()
        hdc = _fn(u, "BeginPaint", c_void_p, c_void_p, POINTER(PAINTSTRUCT))(self.hwnd, byref(ps))
        rc = RECT()
        _fn(u, "GetClientRect", c_int32, c_void_p, POINTER(RECT))(self.hwnd, byref(rc))
        font = _fn(g, "GetStockObject", c_void_p, c_int32)(17)           # DEFAULT_GUI_FONT
        _fn(g, "SelectObject", c_void_p, c_void_p, c_void_p)(hdc, font)
        _fn(g, "SetBkMode", c_int32, c_void_p, c_int32)(hdc, 1)          # TRANSPARENT
        _fn(u, "DrawTextW", c_int32, c_void_p, c_wchar_p, c_int32, POINTER(RECT), c_uint32)(
            hdc, self.text, -1, byref(rc), 0x25)                         # CENTER | VCENTER | SINGLELINE
        _fn(u, "EndPaint", c_int32, c_void_p, POINTER(PAINTSTRUCT))(self.hwnd, byref(ps))

    # ----- methods exposed to FLINT
    def set_text(self, text):
        self._need_open()
        self.text = text if isinstance(text, str) else str(text)
        _fn("user32", "InvalidateRect", c_int32, c_void_p, c_void_p, c_int32)(self.hwnd, None, 1)

    def set_title(self, title):
        self._need_open()
        self.title = _check_str(title, "title")
        _fn("user32", "SetWindowTextW", c_int32, c_void_p, c_wchar_p)(self.hwnd, title)

    def pump(self, timeout_ms=0):
        """Process pending window messages; waits up to timeout_ms. True while the window is open."""
        if self.open:
            _fn("user32", "MsgWaitForMultipleObjects", c_uint32, c_uint32, c_void_p, c_int32,
                c_uint32, c_uint32)(0, None, 0, max(0, int(timeout_ms)), 0x04FF)
            msg = MSG()
            peek = _fn("user32", "PeekMessageW", c_int32, POINTER(MSG), c_void_p, c_uint32, c_uint32, c_uint32)
            tr = _fn("user32", "TranslateMessage", c_int32, POINTER(MSG))
            disp = _fn("user32", "DispatchMessageW", c_ssize_t, POINTER(MSG))
            while peek(byref(msg), None, 0, 0, 1):                       # PM_REMOVE
                tr(byref(msg))
                disp(byref(msg))
        return self.open

    def run(self):
        while self.pump(50):
            pass
        return None

    def close(self):
        if self.open:
            _fn("user32", "DestroyWindow", c_int32, c_void_p)(self.hwnd)
            self.open = False
        return None

    def is_open(self):
        return self.open

    def _need_open(self):
        if not self.open:
            raise FlintError("This window has been closed")

    # ----- FLINT object protocol
    def flint_type(self):
        return "window"

    def flint_str(self):
        return f"<window {self.title!r} {'open' if self.open else 'closed'}>"

    def flint_get(self, name, line=None):
        if name in ("title", "width", "height", "text"):
            return getattr(self, name)
        if name in ("set_text", "set_title", "pump", "run", "close", "is_open"):
            return _guard(getattr(self, name), name)
        raise FlintError(f"window has no member '{name}'", line)


def _guard(fn, name):
    from .runtime import native_method
    return native_method(fn, "window." + name)


@api
def create_window(title="FLINT", width=640, height=400):
    _check_str(title, "title")
    for label, v in (("width", width), ("height", height)):
        if isinstance(v, bool) or not isinstance(v, int) or not 64 <= v <= 16384:
            raise FlintError(f"{label} must be an integer between 64 and 16384")
    return Window(title, width, height)
