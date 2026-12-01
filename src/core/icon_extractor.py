# src/core/icon_extractor.py
import ctypes
from ctypes import wintypes
import os
import re
import struct
import zlib

_GUID_RE = re.compile(r"\{[0-9A-Fa-f\-]{36}\}")
_SYSTEM_EXES = {"msiexec.exe", "msiexec", "rundll32.exe", "rundll32", "cmd.exe", "cmd", "powershell.exe", "powershell"}


def _encode_png_rgba(width: int, height: int, rgba_bytes: bytes) -> bytes:
    """Encode raw RGBA bytes into a PNG for tk.PhotoImage."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw_rows = bytearray()
    stride = width * 4
    for y in range(height):
        raw_rows.append(0)
        start = y * stride
        raw_rows.extend(rgba_bytes[start:start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def make_default_icon_png(size: int = 16, bg_rgba=(59, 34, 110, 255)) -> bytes:
    """Create a clean, subtle rounded-square fallback PNG icon."""
    r, g, b, a = bg_rgba
    buf = bytearray(size * size * 4)
    inner_min = max(3, size // 4)
    inner_max = size - 1 - inner_min
    for y in range(size):
        for x in range(size):
            idx = (y * size + x) * 4
            if (x in (0, size - 1)) and (y in (0, size - 1)):
                buf[idx:idx + 4] = b"\x00\x00\x00\x00"
            elif inner_min <= x <= inner_max and inner_min <= y <= inner_max:
                buf[idx:idx + 4] = bytes((196, 181, 253, 255))
            else:
                buf[idx:idx + 4] = bytes((r, g, b, a))
    return _encode_png_rgba(size, size, bytes(buf))


def parse_icon_location(display_icon: str, uninstall_cmd: str = "") -> tuple[str, int]:
    """
    Parse a Windows DisplayIcon string into (file_path, icon_index).
    Falls back to the executable in uninstall_cmd if DisplayIcon is missing.
    """
    raw = os.path.expandvars((display_icon or "").strip())
    if raw:
        idx = 0
        if "," in raw and not raw.endswith(","):
            path_part, idx_part = raw.rsplit(",", 1)
            try:
                idx = int(idx_part.strip())
                raw = path_part.strip()
            except ValueError:
                pass
        path = raw.strip('"').strip("'")
        if path and os.path.isfile(path):
            return path, idx

    cmd = os.path.expandvars((uninstall_cmd or "").strip())
    if cmd:
        if cmd.startswith('"'):
            end = cmd.find('"', 1)
            exe = cmd[1:end] if end != -1 else cmd.strip('"')
        else:
            exe = cmd.split()[0]
        if exe and os.path.basename(exe).lower() not in _SYSTEM_EXES and os.path.isfile(exe):
            return exe, 0

    return "", 0


def _find_msi_cached_icon(app: dict) -> str:
    """Check C:\\Windows\\Installer\\{GUID}\\ for cached MSI icon files."""
    candidates_text = " ".join([
        app.get("uninstall_cmd", ""),
        app.get("registry_path", ""),
        app.get("display_icon", ""),
    ])
    match = _GUID_RE.search(candidates_text)
    if not match:
        return ""
    guid = match.group(0)
    installer_dir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Installer", guid)
    if not os.path.isdir(installer_dir):
        return ""
    try:
        files = sorted(os.listdir(installer_dir))
    except OSError:
        return ""
    # Prefer .ico / .exe / *Icon* files
    prioritized = sorted(
        files,
        key=lambda f: (
            0 if f.lower().endswith(".ico") else (1 if "icon" in f.lower() else (2 if f.lower().endswith(".exe") else 3)),
            f.lower(),
        ),
    )
    for fname in prioritized:
        full = os.path.join(installer_dir, fname)
        if os.path.isfile(full):
            return full
    return ""


def _find_install_location_icon(app: dict) -> str:
    """Search InstallLocation for an .ico or .exe matching the app name."""
    loc = os.path.expandvars((app.get("install_location") or "").strip())
    if not loc or not os.path.isdir(loc):
        return ""
    app_words = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", app.get("name", ""))]
    try:
        entries = os.listdir(loc)
    except OSError:
        return ""

    exes_and_icos = [
        f for f in entries
        if f.lower().endswith((".ico", ".exe")) and "unins" not in f.lower() and "setup" not in f.lower()
    ]
    for fname in exes_and_icos:
        low = fname.lower()
        if any(w in low for w in app_words):
            full = os.path.join(loc, fname)
            if os.path.isfile(full):
                return full
    for fname in exes_and_icos:
        full = os.path.join(loc, fname)
        if os.path.isfile(full):
            return full
    return ""


def resolve_app_icon_png(app: dict, size: int = 16) -> bytes | None:
    """
    Resolve and extract a PNG icon for an app using:
    1. DisplayIcon / UninstallString executable
    2. C:\\Windows\\Installer\\{GUID} MSI icon cache
    3. InstallLocation .exe / .ico
    """
    path, idx = parse_icon_location(app.get("display_icon", ""), app.get("uninstall_cmd", ""))
    if path:
        png = extract_icon_png(path, idx, size=size)
        if png:
            return png

    msi_icon = _find_msi_cached_icon(app)
    if msi_icon:
        png = extract_icon_png(msi_icon, 0, size=size)
        if png:
            return png

    loc_icon = _find_install_location_icon(app)
    if loc_icon:
        png = extract_icon_png(loc_icon, 0, size=size)
        if png:
            return png

    return None


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


def extract_icon_png(file_path: str, icon_index: int = 0, size: int = 16) -> bytes | None:
    """Extract a 16x16 or 32x32 PNG icon from a Windows .exe/.dll/.ico file."""
    if not file_path or not os.path.isfile(file_path):
        return None
    try:
        shell32 = ctypes.windll.shell32
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        shell32.ExtractIconExW.argtypes = [
            wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.HICON),
            ctypes.POINTER(wintypes.HICON), wintypes.UINT
        ]
        shell32.ExtractIconExW.restype = wintypes.UINT

        user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(_ICONINFO)]
        user32.GetIconInfo.restype = wintypes.BOOL
        user32.DestroyIcon.argtypes = [wintypes.HICON]
        user32.DestroyIcon.restype = wintypes.BOOL
        user32.GetDC.argtypes = [wintypes.HWND]
        user32.GetDC.restype = wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.ReleaseDC.restype = ctypes.c_int

        gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
        gdi32.CreateCompatibleDC.restype = wintypes.HDC
        gdi32.DeleteDC.argtypes = [wintypes.HDC]
        gdi32.DeleteDC.restype = wintypes.BOOL
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteObject.restype = wintypes.BOOL
        gdi32.GetDIBits.argtypes = [
            wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
            ctypes.c_void_p, ctypes.POINTER(_BITMAPINFOHEADER), wintypes.UINT
        ]
        gdi32.GetDIBits.restype = ctypes.c_int

        hicon = wintypes.HICON()
        if size > 16:
            count = shell32.ExtractIconExW(file_path, icon_index, ctypes.byref(hicon), None, 1)
        else:
            count = shell32.ExtractIconExW(file_path, icon_index, None, ctypes.byref(hicon), 1)
        if count == 0 or not hicon:
            return None

        try:
            icon_info = _ICONINFO()
            if not user32.GetIconInfo(hicon, ctypes.byref(icon_info)):
                return None
            try:
                hdc = user32.GetDC(None)
                mem_dc = gdi32.CreateCompatibleDC(hdc)
                bmi = _BITMAPINFOHEADER()
                bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
                bmi.biWidth = size
                bmi.biHeight = -size
                bmi.biPlanes = 1
                bmi.biBitCount = 32
                bmi.biCompression = 0

                buf = (ctypes.c_ubyte * (size * size * 4))()
                hbm = icon_info.hbmColor or icon_info.hbmMask
                rows = gdi32.GetDIBits(mem_dc, hbm, 0, size, ctypes.byref(buf), ctypes.byref(bmi), 0)
                gdi32.DeleteDC(mem_dc)
                user32.ReleaseDC(None, hdc)

                if rows != size:
                    return None

                raw = bytearray(buf)
                has_alpha = False
                for i in range(0, len(raw), 4):
                    raw[i], raw[i + 2] = raw[i + 2], raw[i]
                    if raw[i + 3] != 0:
                        has_alpha = True
                if not has_alpha:
                    for i in range(3, len(raw), 4):
                        raw[i] = 255
                return _encode_png_rgba(size, size, bytes(raw))
            finally:
                if icon_info.hbmColor:
                    gdi32.DeleteObject(icon_info.hbmColor)
                if icon_info.hbmMask:
                    gdi32.DeleteObject(icon_info.hbmMask)
        finally:
            user32.DestroyIcon(hicon)
    except Exception:
        return None
