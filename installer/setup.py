# installer/setup.py
"""
Uninsta Setup Wizard - Premium Windows installer for Uninsta.
Preserves all existing installation, shortcut, and registry registration logic
across a 5-screen Windows 11-inspired dark indigo/violet setup experience.
"""

from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import winreg

# --- Deep Navy, Indigo & Violet Palette ---
BG_DARK = "#0A0914"
SURFACE = "#121024"
CARD_BG = "#17142C"
CARD_HOVER = "#1E1A38"
BORDER = "#2A254B"
BORDER_ACTIVE = "#7C3AED"

TEXT_PRIMARY = "#F3F4F6"
TEXT_SECONDARY = "#B4BBD0"
TEXT_MUTED = "#7C849E"

ACCENT_PRIMARY = "#7C3AED"
ACCENT_HOVER = "#6D28D9"
ACCENT_PRESSED = "#5B21B6"
ACCENT_LIGHT = "#C4B5FD"
SUCCESS = "#10B981"
SUCCESS_BG = "#0F2E26"

APP_NAME = "Uninsta"
APP_DISPLAY_NAME = "Uninsta - Program Uninstaller"
APP_VERSION = "1.0.0"
PUBLISHER = "PrithviWH"
UNINSTALL_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Uninsta"


def _resource_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[1]


def _default_install_dir() -> Path:
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return local_app_data / "Programs" / APP_NAME


def _bundled_exe_size_mb() -> str:
    res = _resource_dir()
    for candidate in (res / f"{APP_NAME}.exe", res / "dist" / f"{APP_NAME}.exe"):
        if candidate.exists():
            mb = candidate.stat().st_size / (1024 * 1024)
            return f"{mb:.1f} MB"
    return "13.7 MB"


def _create_shortcut(lnk_path: Path, target_exe: Path, icon_path: Path, description: str):
    lnk_path.parent.mkdir(parents=True, exist_ok=True)
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{str(lnk_path)}'); "
        f"$s.TargetPath = '{str(target_exe)}'; "
        f"$s.WorkingDirectory = '{str(target_exe.parent)}'; "
        f"$s.IconLocation = '{str(icon_path)}'; "
        f"$s.Description = '{description}'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _register_in_windows(install_dir: Path, exe_path: Path, icon_path: Path, uninstall_script: Path):
    size_kb = max(1, exe_path.stat().st_size // 1024)
    install_date = datetime.now().strftime("%Y%m%d")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_DISPLAY_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f"{icon_path},0")
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "InstallDate", 0, winreg.REG_SZ, install_date)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninstall_script}"')
        winreg.SetValueEx(key, "QuietUninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninstall_script}"')
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def _write_uninstaller_script(install_dir: Path) -> Path:
    desktop_lnk = Path.home() / "Desktop" / f"{APP_NAME}.lnk"
    start_lnk = (
        Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME / f"{APP_NAME}.lnk"
    )
    script_path = install_dir / "uninstall_uninsta.bat"
    script_content = (
        "@echo off\r\n"
        f"taskkill /F /IM {APP_NAME}.exe >nul 2>&1\r\n"
        f'del /F /Q "{desktop_lnk}" >nul 2>&1\r\n'
        f'rmdir /S /Q "{start_lnk.parent}" >nul 2>&1\r\n'
        f'reg delete "HKCU\\{UNINSTALL_REG_KEY}" /f >nul 2>&1\r\n'
        f'start /b "" cmd /c "timeout /t 1 /nobreak >nul & rmdir /S /Q \\"{install_dir}\\""\r\n'
    )
    script_path.write_text(script_content, encoding="utf-8")
    return script_path


def _perform_install(
    res_dir: Path,
    install_dir: Path,
    create_desktop_shortcut: bool = True,
    create_startmenu_shortcut: bool = True,
    register_windows: bool = True,
    progress_cb=None,
) -> Path:
    """Install Uninsta into install_dir, optionally creating shortcuts and registry entries."""
    def report(pct: int, msg: str):
        if progress_cb:
            progress_cb(pct, msg)

    report(15, "Verifying installation package...")
    src_exe = res_dir / f"{APP_NAME}.exe"
    src_ico = res_dir / "icon.ico"
    if not src_exe.exists():
        raise FileNotFoundError(f"Bundled {APP_NAME}.exe not found")

    install_dir.mkdir(parents=True, exist_ok=True)

    report(40, "Copying Uninsta.exe...")
    dst_exe = install_dir / f"{APP_NAME}.exe"
    shutil.copy2(src_exe, dst_exe)

    dst_ico = install_dir / "icon.ico"
    if src_ico.exists():
        shutil.copy2(src_ico, dst_ico)

    uninstall_script = _write_uninstaller_script(install_dir)

    report(65, "Creating shortcuts...")
    if create_desktop_shortcut:
        _create_shortcut(Path.home() / "Desktop" / f"{APP_NAME}.lnk", dst_exe, dst_ico, APP_DISPLAY_NAME)

    if create_startmenu_shortcut:
        start_dir = (
            Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
            / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
        )
        _create_shortcut(start_dir / f"{APP_NAME}.lnk", dst_exe, dst_ico, APP_DISPLAY_NAME)

    report(85, "Registering in Windows Installed Apps...")
    if register_windows:
        _register_in_windows(install_dir, dst_exe, dst_ico, uninstall_script)

    report(100, "Finalizing installation...")
    return dst_exe


def _hex_lerp(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


class WizardButton(tk.Label):
    """Refined button with hover, pressed, focused, and disabled states."""

    def __init__(self, parent, text, command, variant="primary", padx=18, pady=7, font_size=9):
        self.variant = variant
        self.command = command
        self.enabled = True
        self.pressed = False

        if variant == "primary":
            self.bg_norm, self.bg_hov, self.bg_prs = ACCENT_PRIMARY, ACCENT_HOVER, ACCENT_PRESSED
            self.fg_norm, self.border_norm = "#FFFFFF", ACCENT_PRIMARY
        else:
            self.bg_norm, self.bg_hov, self.bg_prs = CARD_BG, CARD_HOVER, "#252046"
            self.fg_norm, self.border_norm = TEXT_PRIMARY, BORDER

        super().__init__(
            parent,
            text=text,
            font=("Segoe UI", font_size, "bold" if variant == "primary" else "normal"),
            bg=self.bg_norm,
            fg=self.fg_norm,
            padx=padx,
            pady=pady,
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=self.border_norm,
            highlightcolor=ACCENT_LIGHT,
        )

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Return>", lambda _e: self._invoke())
        self.bind("<space>", lambda _e: self._invoke())

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        if enabled:
            self.config(bg=self.bg_norm, fg=self.fg_norm, cursor="hand2")
        else:
            self.config(bg=SURFACE, fg=TEXT_MUTED, cursor="arrow", highlightbackground=BORDER)

    def _invoke(self):
        if self.enabled and self.command:
            self.command()

    def _on_enter(self, _e):
        if self.enabled and not self.pressed:
            self.config(bg=self.bg_hov, highlightbackground=ACCENT_LIGHT if self.variant == "primary" else "#3D366B")

    def _on_leave(self, _e):
        if self.enabled:
            self.pressed = False
            self.config(bg=self.bg_norm, highlightbackground=self.border_norm)

    def _on_press(self, _e):
        if self.enabled:
            self.pressed = True
            self.config(bg=self.bg_prs)

    def _on_release(self, event):
        if not self.enabled:
            return
        was = self.pressed
        self.pressed = False
        inside = self.winfo_containing(*event.widget.winfo_pointerxy()) is self
        self.config(bg=self.bg_hov if inside else self.bg_norm)
        if was and inside:
            self._invoke()


class GradientProgressBar(tk.Canvas):
    """Smooth purple-gradient progress bar drawn on Canvas."""

    def __init__(self, parent, height=10, **kwargs):
        super().__init__(parent, height=height, bg=BG_DARK, bd=0, highlightthickness=0, **kwargs)
        self._value = 0.0
        self._target = 0.0
        self._animating = False
        self.bind("<Configure>", lambda _e: self._redraw())

    def set_target(self, percent: float):
        self._target = max(0.0, min(100.0, float(percent)))
        if not self._animating:
            self._animating = True
            self._animate()

    def _animate(self):
        diff = self._target - self._value
        if abs(diff) <= 0.6:
            self._value = self._target
            self._redraw()
            self._animating = False
            return
        self._value += diff * 0.25
        self._redraw()
        self.after(16, self._animate)

    def _redraw(self):
        self.delete("all")
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        # Track
        self.create_rectangle(0, 0, w, h, fill=CARD_BG, outline=BORDER)
        fill_w = int((w - 2) * (self._value / 100.0))
        if fill_w <= 2:
            return
        steps = max(1, min(32, fill_w // 4))
        seg_w = fill_w / steps
        for i in range(steps):
            t = i / max(1, steps - 1)
            color = _hex_lerp("#5B21B6", "#A78BFA", t)
            x0 = 1 + int(i * seg_w)
            x1 = 1 + int((i + 1) * seg_w) + 1
            self.create_rectangle(x0, 1, min(w - 1, x1), h - 1, fill=color, outline="")


class VectorOptionRow(tk.Frame):
    """Modern clickable option card with Canvas-drawn vector checkbox."""

    def __init__(self, parent, variable: tk.BooleanVar, title: str, description: str):
        super().__init__(
            parent,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            padx=14,
            pady=10,
            cursor="hand2",
        )
        self.var = variable
        self.chk = tk.Canvas(self, width=20, height=20, bg=CARD_BG, bd=0, highlightthickness=0)
        self.chk.pack(side=tk.LEFT, padx=(0, 12))

        text_col = tk.Frame(self, bg=CARD_BG)
        text_col.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.title_lbl = tk.Label(text_col, text=title, font=("Segoe UI", 10, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY, anchor=tk.W)
        self.title_lbl.pack(fill=tk.X)

        self.desc_lbl = tk.Label(text_col, text=description, font=("Segoe UI", 8), bg=CARD_BG, fg=TEXT_SECONDARY, anchor=tk.W)
        self.desc_lbl.pack(fill=tk.X, pady=(1, 0))

        self._draw_check()
        for w in (self, self.chk, text_col, self.title_lbl, self.desc_lbl):
            w.bind("<Button-1>", self._toggle)
            w.bind("<Enter>", lambda _e: self._set_hover(True))
            w.bind("<Leave>", lambda _e: self._set_hover(False))

    def _set_hover(self, hovering: bool):
        bg = CARD_HOVER if hovering else CARD_BG
        border = "#3E366D" if hovering else BORDER
        self.config(bg=bg, highlightbackground=border)
        for w in (self.chk, self.title_lbl, self.desc_lbl):
            w.config(bg=bg)
        self.title_lbl.master.config(bg=bg)

    def _toggle(self, _e=None):
        self.var.set(not self.var.get())
        self._draw_check()

    def _draw_check(self):
        self.chk.delete("all")
        checked = self.var.get()
        fill = ACCENT_PRIMARY if checked else BG_DARK
        outline = ACCENT_LIGHT if checked else BORDER
        self.chk.create_rectangle(2, 2, 18, 18, fill=fill, outline=outline, width=1)
        if checked:
            self.chk.create_line(5, 10, 8.5, 13.5, 15, 6.5, fill="#FFFFFF", width=2, capstyle=tk.ROUND, joinstyle=tk.ROUND)


class SetupWizard:
    """5-screen Windows Setup Wizard for Uninsta."""

    STEPS = ["Welcome", "Location", "Options", "Install", "Complete"]

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_DISPLAY_NAME} Setup")
        self.root.geometry("680x500")
        self.root.minsize(600, 460)
        self.root.resizable(True, True)
        self.root.configure(bg=BG_DARK)

        self.res_dir = _resource_dir()
        icon_file = self.res_dir / "icon.ico"
        if icon_file.exists():
            try:
                self.root.iconbitmap(str(icon_file))
            except Exception:
                pass

        self.root.update_idletasks()
        try:
            from ctypes import byref, c_int, sizeof, windll
            hwnd = windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), sizeof(c_int))
        except Exception:
            pass

        x = (self.root.winfo_screenwidth() // 2) - 340
        y = (self.root.winfo_screenheight() // 2) - 250
        self.root.geometry(f"+{max(0, x)}+{max(0, y)}")

        self.logo_24 = self._load_logo("logo_24.png")
        self.logo_64 = self._load_logo("logo_64.png")

        self.install_dir_var = tk.StringVar(value=str(_default_install_dir()))
        self.desktop_var = tk.BooleanVar(value=True)
        self.startmenu_var = tk.BooleanVar(value=True)
        self.register_var = tk.BooleanVar(value=True)
        self.launch_var = tk.BooleanVar(value=True)

        self.installed_exe_path: Path | None = None
        self.step_labels = []
        self._pulse_angle = 0
        self._installing = False

        self._build_chrome()
        self._show_step(0)

    def _load_logo(self, filename: str):
        p = self.res_dir / "assets" / filename
        if p.exists():
            try:
                return tk.PhotoImage(file=str(p))
            except tk.TclError:
                return None
        return None

    def _build_chrome(self):
        # Persistent Header
        header = tk.Frame(self.root, bg=SURFACE, padx=22, pady=12)
        header.pack(fill=tk.X)

        brand = tk.Frame(header, bg=SURFACE)
        brand.pack(side=tk.LEFT)

        if self.logo_24:
            tk.Label(brand, image=self.logo_24, bg=SURFACE).pack(side=tk.LEFT, padx=(0, 10))
        tk.Label(brand, text=APP_NAME, font=("Segoe UI", 12, "bold"), bg=SURFACE, fg=TEXT_PRIMARY).pack(side=tk.LEFT)
        tk.Label(
            brand, text=f"v{APP_VERSION}", font=("Segoe UI", 8, "bold"),
            bg=CARD_BG, fg=ACCENT_LIGHT, padx=6, pady=1,
            highlightthickness=1, highlightbackground=BORDER,
        ).pack(side=tk.LEFT, padx=(8, 0))

        # Step pills on right
        steps_frame = tk.Frame(header, bg=SURFACE)
        steps_frame.pack(side=tk.RIGHT)
        for idx, name in enumerate(self.STEPS):
            lbl = tk.Label(steps_frame, text=name, font=("Segoe UI", 8), bg=SURFACE, fg=TEXT_MUTED, padx=5)
            lbl.pack(side=tk.LEFT)
            self.step_labels.append(lbl)
            if idx < len(self.STEPS) - 1:
                tk.Label(steps_frame, text="›", font=("Segoe UI", 8), bg=SURFACE, fg=BORDER).pack(side=tk.LEFT)

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)

        # Dynamic Screen Container
        self.content = tk.Frame(self.root, bg=BG_DARK, padx=28, pady=20)
        self.content.pack(fill=tk.BOTH, expand=True)

        # Persistent Footer
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)
        self.footer = tk.Frame(self.root, bg=SURFACE, padx=22, pady=12)
        self.footer.pack(fill=tk.X)

    def _clear_content_and_footer(self):
        for w in self.content.winfo_children():
            w.destroy()
        for w in self.footer.winfo_children():
            w.destroy()

    def _update_step_pills(self, active_idx: int):
        for idx, lbl in enumerate(self.step_labels):
            if idx == active_idx:
                lbl.config(fg=ACCENT_LIGHT, font=("Segoe UI", 8, "bold"))
            elif idx < active_idx:
                lbl.config(fg=SUCCESS, font=("Segoe UI", 8))
            else:
                lbl.config(fg=TEXT_MUTED, font=("Segoe UI", 8))

    def _show_step(self, idx: int):
        self._clear_content_and_footer()
        self._update_step_pills(idx)
        builders = [
            self._build_welcome,
            self._build_location,
            self._build_options,
            self._build_progress,
            self._build_complete,
        ]
        builders[idx]()

    # --- Screen 1: Welcome ---
    def _build_welcome(self):
        card = tk.Frame(self.content, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill=tk.BOTH, expand=True)

        # Subtle purple gradient accent bar at top of card
        accent_bar = tk.Canvas(card, height=4, bg=CARD_BG, bd=0, highlightthickness=0)
        accent_bar.pack(fill=tk.X)
        accent_bar.bind("<Configure>", lambda e: self._draw_gradient_bar(accent_bar, e.width, 4))

        inner = tk.Frame(card, bg=CARD_BG, padx=28, pady=24)
        inner.pack(fill=tk.BOTH, expand=True)

        if self.logo_64:
            tk.Label(inner, image=self.logo_64, bg=CARD_BG).pack(anchor=tk.W, pady=(0, 14))

        tk.Label(inner, text="Welcome to Uninsta", font=("Segoe UI", 20, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(anchor=tk.W)
        tk.Label(inner, text="A smarter way to uninstall software", font=("Segoe UI", 11), bg=CARD_BG, fg=ACCENT_LIGHT).pack(anchor=tk.W, pady=(2, 10))

        tk.Label(
            inner,
            text=(
                "Remove desktop applications and Microsoft Store apps cleanly, "
                "and automatically scan for leftover folders, files, and registry traces."
            ),
            font=("Segoe UI", 9),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
            wraplength=540,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 18))

        info = tk.Frame(inner, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER, padx=14, pady=10)
        info.pack(fill=tk.X, side=tk.BOTTOM)

        tk.Label(
            info,
            text=f"Destination:  {self.install_dir_var.get()}",
            font=("Segoe UI", 8),
            bg=SURFACE,
            fg=TEXT_SECONDARY,
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            info,
            text=f"Required space:  ~{_bundled_exe_size_mb()}   •   Version {APP_VERSION}",
            font=("Segoe UI", 8),
            bg=SURFACE,
            fg=TEXT_MUTED,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(2, 0))

        WizardButton(self.footer, "Install Uninsta", lambda: self._show_step(3), variant="primary", padx=20).pack(side=tk.RIGHT)
        WizardButton(self.footer, "Customize Installation", lambda: self._show_step(1), variant="secondary", padx=16).pack(side=tk.RIGHT, padx=(0, 8))
        WizardButton(self.footer, "Cancel", self.root.destroy, variant="secondary", padx=14).pack(side=tk.LEFT)

    def _draw_gradient_bar(self, canvas: tk.Canvas, width: int, height: int):
        canvas.delete("all")
        steps = 24
        seg_w = max(1, width / steps)
        for i in range(steps):
            color = _hex_lerp("#4C1D95", "#A78BFA", i / (steps - 1))
            canvas.create_rectangle(int(i * seg_w), 0, int((i + 1) * seg_w) + 1, height, fill=color, outline="")

    # --- Screen 2: Installation Location ---
    def _build_location(self):
        tk.Label(self.content, text="Installation Location", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_PRIMARY).pack(anchor=tk.W)
        tk.Label(self.content, text="Choose the folder where Uninsta will be installed.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_SECONDARY).pack(anchor=tk.W, pady=(2, 16))

        card = tk.Frame(self.content, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER, padx=18, pady=16)
        card.pack(fill=tk.X)

        tk.Label(card, text="DESTINATION FOLDER", font=("Segoe UI", 8, "bold"), bg=CARD_BG, fg=TEXT_SECONDARY).pack(anchor=tk.W)

        row = tk.Frame(card, bg=CARD_BG)
        row.pack(fill=tk.X, pady=(8, 10))

        entry = tk.Entry(
            row,
            textvariable=self.install_dir_var,
            font=("Segoe UI", 10),
            bg=BG_DARK,
            fg=TEXT_PRIMARY,
            insertbackground=TEXT_PRIMARY,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_PRIMARY,
        )
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6, padx=(0, 10))

        WizardButton(row, "Browse...", self._browse, variant="secondary", padx=14, pady=6).pack(side=tk.RIGHT)

        tk.Label(
            card,
            text=f"Required disk space: ~{_bundled_exe_size_mb()}   •   Default: %LOCALAPPDATA%\\Programs\\Uninsta",
            font=("Segoe UI", 8),
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(anchor=tk.W)

        WizardButton(self.footer, "Next", lambda: self._show_step(2), variant="primary", padx=22).pack(side=tk.RIGHT)
        WizardButton(self.footer, "Back", lambda: self._show_step(0), variant="secondary", padx=16).pack(side=tk.RIGHT, padx=(0, 8))
        WizardButton(self.footer, "Cancel", self.root.destroy, variant="secondary", padx=14).pack(side=tk.LEFT)

    def _browse(self):
        chosen = filedialog.askdirectory(initialdir=self.install_dir_var.get())
        if chosen:
            self.install_dir_var.set(str(Path(chosen) / APP_NAME))

    # --- Screen 3: Installation Options ---
    def _build_options(self):
        tk.Label(self.content, text="Installation Options", font=("Segoe UI", 16, "bold"), bg=BG_DARK, fg=TEXT_PRIMARY).pack(anchor=tk.W)
        tk.Label(self.content, text="Configure shortcuts and Windows integration.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_SECONDARY).pack(anchor=tk.W, pady=(2, 16))

        VectorOptionRow(
            self.content,
            self.desktop_var,
            "Create Desktop Shortcut",
            "Places an Uninsta shortcut on your Desktop for quick access.",
        ).pack(fill=tk.X, pady=(0, 10))

        VectorOptionRow(
            self.content,
            self.startmenu_var,
            "Create Start Menu Shortcut",
            "Adds Uninsta to your Windows Start Menu.",
        ).pack(fill=tk.X, pady=(0, 10))

        VectorOptionRow(
            self.content,
            self.register_var,
            "Register in Windows Installed Apps",
            "Registers Uninsta in Windows Settings with uninstall support.",
        ).pack(fill=tk.X)

        WizardButton(self.footer, "Install Uninsta", lambda: self._show_step(3), variant="primary", padx=20).pack(side=tk.RIGHT)
        WizardButton(self.footer, "Back", lambda: self._show_step(1), variant="secondary", padx=16).pack(side=tk.RIGHT, padx=(0, 8))
        WizardButton(self.footer, "Cancel", self.root.destroy, variant="secondary", padx=14).pack(side=tk.LEFT)

    # --- Screen 4: Installation Progress ---
    def _build_progress(self):
        card = tk.Frame(self.content, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER, padx=24, pady=24)
        card.pack(fill=tk.BOTH, expand=True)

        top = tk.Frame(card, bg=CARD_BG)
        top.pack(fill=tk.X, pady=(0, 18))

        self.spinner_canvas = tk.Canvas(top, width=28, height=28, bg=CARD_BG, bd=0, highlightthickness=0)
        self.spinner_canvas.pack(side=tk.LEFT, padx=(0, 12))

        tk.Label(top, text="Installing Uninsta...", font=("Segoe UI", 15, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(side=tk.LEFT)

        self.pct_label = tk.Label(top, text="0%", font=("Segoe UI", 12, "bold"), bg=CARD_BG, fg=ACCENT_LIGHT)
        self.pct_label.pack(side=tk.RIGHT)

        self.progress_bar = GradientProgressBar(card, height=12)
        self.progress_bar.pack(fill=tk.X, pady=(0, 12))

        self.prog_status_lbl = tk.Label(card, text="Preparing installation...", font=("Segoe UI", 9), bg=CARD_BG, fg=TEXT_SECONDARY, anchor=tk.W)
        self.prog_status_lbl.pack(fill=tk.X)

        cancel_btn = WizardButton(self.footer, "Installing...", None, variant="secondary", padx=16)
        cancel_btn.set_enabled(False)
        cancel_btn.pack(side=tk.RIGHT)

        self._installing = True
        self._animate_spinner()
        threading.Thread(target=self._run_install, daemon=True).start()

    def _animate_spinner(self):
        if not self._installing or not hasattr(self, "spinner_canvas") or not self.spinner_canvas.winfo_exists():
            return
        self.spinner_canvas.delete("all")
        self.spinner_canvas.create_oval(3, 3, 25, 25, outline=BORDER, width=3)
        self.spinner_canvas.create_arc(3, 3, 25, 25, start=self._pulse_angle, extent=110, style=tk.ARC, outline=ACCENT_LIGHT, width=3)
        self._pulse_angle = (self._pulse_angle - 14) % 360
        self.root.after(28, self._animate_spinner)

    def _report_progress(self, percent: int, message: str):
        def _update():
            if hasattr(self, "progress_bar") and self.progress_bar.winfo_exists():
                self.progress_bar.set_target(percent)
                self.pct_label.config(text=f"{percent}%")
                self.prog_status_lbl.config(text=message)
        self.root.after(0, _update)

    def _run_install(self):
        try:
            install_dir = Path(self.install_dir_var.get().strip())
            dst_exe = _perform_install(
                res_dir=self.res_dir,
                install_dir=install_dir,
                create_desktop_shortcut=self.desktop_var.get(),
                create_startmenu_shortcut=self.startmenu_var.get(),
                register_windows=self.register_var.get(),
                progress_cb=self._report_progress,
            )
            self.installed_exe_path = dst_exe
            self._installing = False
            self.root.after(450, lambda: self._show_step(4))
        except Exception as e:
            self._installing = False
            self.root.after(0, lambda err=str(e): self._on_install_error(err))

    def _on_install_error(self, err: str):
        messagebox.showerror("Installation Failed", f"Could not complete installation:\n{err}")
        self._show_step(0)

    # --- Screen 5: Installation Complete ---
    def _build_complete(self):
        card = tk.Frame(self.content, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER, padx=28, pady=24)
        card.pack(fill=tk.BOTH, expand=True)

        hero = tk.Frame(card, bg=CARD_BG)
        hero.pack(anchor=tk.W, pady=(0, 14))

        if self.logo_64:
            tk.Label(hero, image=self.logo_64, bg=CARD_BG).pack(side=tk.LEFT, padx=(0, 14))

        badge = tk.Canvas(hero, width=32, height=32, bg=CARD_BG, bd=0, highlightthickness=0)
        badge.pack(side=tk.LEFT, anchor=tk.S)
        badge.create_oval(2, 2, 30, 30, fill=SUCCESS_BG, outline=SUCCESS, width=2)
        badge.create_line(9, 16, 14, 21, 23, 11, fill=SUCCESS, width=2.5, capstyle=tk.ROUND, joinstyle=tk.ROUND)

        tk.Label(card, text="Uninsta is ready", font=("Segoe UI", 19, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(anchor=tk.W)
        tk.Label(card, text="Installation completed successfully.", font=("Segoe UI", 10), bg=CARD_BG, fg=SUCCESS).pack(anchor=tk.W, pady=(2, 8))

        tk.Label(
            card,
            text=f"Version {APP_VERSION} installed to {self.install_dir_var.get()}",
            font=("Segoe UI", 8),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
        ).pack(anchor=tk.W, pady=(0, 16))

        VectorOptionRow(
            card,
            self.launch_var,
            "Launch Uninsta",
            "Start Uninsta immediately after closing the setup wizard.",
        ).pack(fill=tk.X, side=tk.BOTTOM)

        WizardButton(self.footer, "Launch Uninsta", self._launch_and_exit, variant="primary", padx=20).pack(side=tk.RIGHT)
        WizardButton(self.footer, "Finish", self._finish, variant="secondary", padx=16).pack(side=tk.RIGHT, padx=(0, 8))

    def _launch_and_exit(self):
        if self.installed_exe_path and self.installed_exe_path.exists():
            try:
                subprocess.Popen([str(self.installed_exe_path)], cwd=str(self.installed_exe_path.parent))
            except Exception:
                pass
        self.root.destroy()

    def _finish(self):
        if self.launch_var.get():
            self._launch_and_exit()
        else:
            self.root.destroy()


def _parse_cli_args(argv: list[str]) -> tuple[bool, Path]:
    """Parse silent-install flags and optional target directory from CLI arguments."""
    silent = False
    install_dir = _default_install_dir()
    i = 0
    while i < len(argv):
        arg = argv[i]
        lower = arg.lower()
        if lower in {"/s", "/silent", "/verysilent", "--silent", "-s", "--quiet", "/q"}:
            silent = True
        elif lower.startswith("--dir="):
            install_dir = Path(arg.split("=", 1)[1].strip('"'))
        elif lower == "--dir" and i + 1 < len(argv):
            i += 1
            install_dir = Path(argv[i].strip('"'))
        i += 1
    return silent, install_dir


def main():
    silent, install_dir = _parse_cli_args(sys.argv[1:])
    if silent:
        try:
            _perform_install(
                res_dir=_resource_dir(),
                install_dir=install_dir,
                create_desktop_shortcut=False,
                create_startmenu_shortcut=True,
                register_windows=True,
            )
            sys.exit(0)
        except Exception as e:
            sys.stderr.write(f"Silent installation failed: {e}\n")
            sys.exit(1)

    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    SetupWizard(root)
    root.mainloop()


if __name__ == "__main__":
    main()
