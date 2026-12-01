# installer/setup.py
"""
Uninsta Setup Wizard - Professional branded Windows installer for Uninsta.
Bundles Uninsta.exe and installs it with shortcuts and Windows Uninstall registration.
"""

from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import winreg

# Aurora Violet & Deep Midnight Palette
BG_DARK = "#0D0B18"
CARD_BG = "#171429"
BORDER = "#2B2648"
TEXT_PRIMARY = "#F3F4F6"
TEXT_SECONDARY = "#B6BECB"
ACCENT = "#7C3AED"
ACCENT_HOVER = "#6D28D9"
ACCENT_LIGHT = "#C4B5FD"
SUCCESS = "#10B981"

APP_NAME = "Uninsta"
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
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f"{icon_path},0")
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "InstallDate", 0, winreg.REG_SZ, install_date)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd.exe /c "{uninstall_script}"')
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


class SetupWizard:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} Setup v{APP_VERSION}")
        self.root.geometry("560x430")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_DARK)

        res_dir = _resource_dir()
        icon_file = res_dir / "icon.ico"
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

        x = (self.root.winfo_screenwidth() // 2) - 280
        y = (self.root.winfo_screenheight() // 2) - 215
        self.root.geometry(f"+{max(0, x)}+{max(0, y)}")

        self.logo_img = None
        logo_40 = res_dir / "assets" / "logo_40.png"
        if logo_40.exists():
            try:
                self.logo_img = tk.PhotoImage(file=str(logo_40))
            except tk.TclError:
                self.logo_img = None

        self.install_dir_var = tk.StringVar(value=str(_default_install_dir()))
        self.desktop_var = tk.BooleanVar(value=True)
        self.startmenu_var = tk.BooleanVar(value=True)
        self.register_var = tk.BooleanVar(value=True)
        self.launch_var = tk.BooleanVar(value=True)

        self._build_ui()

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg=CARD_BG, padx=22, pady=16)
        header.pack(fill=tk.X)

        if self.logo_img:
            tk.Label(header, image=self.logo_img, bg=CARD_BG).pack(side=tk.LEFT, padx=(0, 14))
        else:
            tk.Label(header, text="❖", font=("Segoe UI", 22), bg=CARD_BG, fg=ACCENT_LIGHT).pack(side=tk.LEFT, padx=(0, 14))

        title_col = tk.Frame(header, bg=CARD_BG)
        title_col.pack(side=tk.LEFT)

        tk.Label(
            title_col, text=f"Install {APP_NAME} v{APP_VERSION}",
            font=("Segoe UI", 14, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY,
        ).pack(anchor=tk.W)
        tk.Label(
            title_col, text="Program Manager & Leftover Trace Cleaner for Windows",
            font=("Segoe UI", 9), bg=CARD_BG, fg=TEXT_SECONDARY,
        ).pack(anchor=tk.W, pady=(2, 0))

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)

        # Body
        self.body = tk.Frame(self.root, bg=BG_DARK, padx=24, pady=18)
        self.body.pack(fill=tk.BOTH, expand=True)

        # Install location card
        loc_card = tk.Frame(self.body, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER, padx=14, pady=12)
        loc_card.pack(fill=tk.X, pady=(0, 12))

        tk.Label(loc_card, text="DESTINATION FOLDER", font=("Segoe UI", 8, "bold"), bg=CARD_BG, fg=TEXT_SECONDARY).pack(anchor=tk.W)

        path_row = tk.Frame(loc_card, bg=CARD_BG)
        path_row.pack(fill=tk.X, pady=(6, 0))

        self.path_entry = tk.Entry(
            path_row, textvariable=self.install_dir_var, font=("Segoe UI", 9),
            bg=BG_DARK, fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
            relief=tk.FLAT, highlightthickness=1, highlightbackground=BORDER,
        )
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5, padx=(0, 8))

        browse_btn = tk.Label(
            path_row, text="Browse...", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_PRIMARY,
            padx=12, pady=5, cursor="hand2", highlightthickness=1, highlightbackground=BORDER,
        )
        browse_btn.pack(side=tk.RIGHT)
        browse_btn.bind("<Button-1>", lambda _e: self._browse())

        # Options card
        opt_card = tk.Frame(self.body, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER, padx=14, pady=10)
        opt_card.pack(fill=tk.X, pady=(0, 14))

        tk.Label(opt_card, text="OPTIONS", font=("Segoe UI", 8, "bold"), bg=CARD_BG, fg=TEXT_SECONDARY).pack(anchor=tk.W, pady=(0, 4))

        for var, text in [
            (self.desktop_var, "Create Desktop shortcut"),
            (self.startmenu_var, "Create Start Menu shortcut"),
            (self.register_var, "Register in Windows Installed Apps"),
        ]:
            tk.Checkbutton(
                opt_card, text=text, variable=var, font=("Segoe UI", 9),
                bg=CARD_BG, fg=TEXT_PRIMARY, selectcolor=BG_DARK,
                activebackground=CARD_BG, activeforeground=TEXT_PRIMARY,
                bd=0, highlightthickness=0, anchor=tk.W,
            ).pack(fill=tk.X, pady=2)

        # Progress & status
        self.status_lbl = tk.Label(self.body, text="Ready to install.", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_SECONDARY, anchor=tk.W)
        self.status_lbl.pack(fill=tk.X, pady=(2, 6))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Setup.Horizontal.TProgressbar", troughcolor=CARD_BG, background=ACCENT, bordercolor=BORDER, lightcolor=ACCENT, darkcolor=ACCENT)
        self.progress = ttk.Progressbar(self.body, style="Setup.Horizontal.TProgressbar", mode="determinate", maximum=100)
        self.progress.pack(fill=tk.X)

        # Footer
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)
        footer = tk.Frame(self.root, bg=CARD_BG, padx=22, pady=12)
        footer.pack(fill=tk.X)

        self.cancel_btn = tk.Label(
            footer, text="Cancel", font=("Segoe UI", 9), bg=BG_DARK, fg=TEXT_SECONDARY,
            padx=16, pady=6, cursor="hand2", highlightthickness=1, highlightbackground=BORDER,
        )
        self.cancel_btn.pack(side=tk.RIGHT, padx=(8, 0))
        self.cancel_btn.bind("<Button-1>", lambda _e: self.root.destroy())

        self.install_btn = tk.Label(
            footer, text="Install", font=("Segoe UI", 9, "bold"), bg=ACCENT, fg="#FFFFFF",
            padx=22, pady=6, cursor="hand2",
        )
        self.install_btn.pack(side=tk.RIGHT)
        self.install_btn.bind("<Button-1>", lambda _e: self._start_install())

    def _browse(self):
        chosen = filedialog.askdirectory(initialdir=self.install_dir_var.get())
        if chosen:
            self.install_dir_var.set(str(Path(chosen) / APP_NAME))

    def _start_install(self):
        self.install_btn.unbind("<Button-1>")
        self.install_btn.config(bg="#4C2889", text="Installing...")
        threading.Thread(target=self._run_install, daemon=True).start()

    def _set_progress(self, val: int, text: str):
        self.root.after(0, lambda: (self.progress.config(value=val), self.status_lbl.config(text=text)))

    def _run_install(self):
        try:
            res_dir = _resource_dir()
            src_exe = res_dir / f"{APP_NAME}.exe"
            src_ico = res_dir / "icon.ico"
            if not src_exe.exists():
                raise FileNotFoundError(f"Bundled {APP_NAME}.exe not found")

            install_dir = Path(self.install_dir_var.get().strip())
            install_dir.mkdir(parents=True, exist_ok=True)

            self._set_progress(25, "Copying Uninsta.exe...")
            dst_exe = install_dir / f"{APP_NAME}.exe"
            shutil.copy2(src_exe, dst_exe)

            dst_ico = install_dir / "icon.ico"
            if src_ico.exists():
                shutil.copy2(src_ico, dst_ico)

            uninstall_script = _write_uninstaller_script(install_dir)

            self._set_progress(55, "Creating shortcuts...")
            if self.desktop_var.get():
                _create_shortcut(Path.home() / "Desktop" / f"{APP_NAME}.lnk", dst_exe, dst_ico, f"{APP_NAME} Program Uninstaller")

            if self.startmenu_var.get():
                start_dir = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
                _create_shortcut(start_dir / f"{APP_NAME}.lnk", dst_exe, dst_ico, f"{APP_NAME} Program Uninstaller")

            self._set_progress(80, "Registering in Windows...")
            if self.register_var.get():
                _register_in_windows(install_dir, dst_exe, dst_ico, uninstall_script)

            self._set_progress(100, "Installation complete!")
            self.root.after(0, lambda: self._on_complete(dst_exe))
        except Exception as e:
            self.root.after(0, lambda err=str(e): messagebox.showerror("Setup Error", f"Installation failed:\n{err}"))

    def _on_complete(self, dst_exe: Path):
        self.status_lbl.config(fg=SUCCESS, text=f"{APP_NAME} was installed successfully.")
        self.cancel_btn.pack_forget()
        self.install_btn.config(bg=ACCENT, text="Finish & Launch")
        self.install_btn.bind("<Button-1>", lambda _e: self._finish(dst_exe))

    def _finish(self, dst_exe: Path):
        try:
            subprocess.Popen([str(dst_exe)], cwd=str(dst_exe.parent))
        except Exception:
            pass
        self.root.destroy()


def main():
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
