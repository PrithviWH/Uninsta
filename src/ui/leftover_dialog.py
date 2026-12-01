# src/ui/leftover_dialog.py
import os
import tkinter as tk
from tkinter import ttk

from .components import (
    ACCENT_RED,
    ACCENT_RED_HOVER,
    PRIMARY_DARK,
    SECONDARY_DARK,
    TERTIARY_DARK,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    PillButton,
)


class LeftoverTracesDialog:
    """Modal dialog showing detected leftover files/folders and registry keys."""

    def __init__(self, parent, app_name: str, traces: dict, font_family="Segoe UI", icon_path=None):
        self.parent = parent
        self.app_name = app_name
        self.traces = traces
        self.font_family = font_family
        self.icon_path = icon_path
        self.confirmed = False

    def show(self) -> bool:
        win = tk.Toplevel(self.parent)
        win.title("Leftover Traces Found")
        win.geometry("600x430")
        win.minsize(480, 340)
        win.configure(bg=PRIMARY_DARK)
        win.transient(self.parent)
        win.grab_set()

        if self.icon_path:
            try:
                win.iconbitmap(self.icon_path)
            except Exception:
                pass

        win.update_idletasks()
        try:
            from ctypes import byref, c_int, sizeof, windll
            hwnd = windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), sizeof(c_int))
        except Exception:
            pass

        x = self.parent.winfo_x() + (self.parent.winfo_width() // 2) - 300
        y = self.parent.winfo_y() + (self.parent.winfo_height() // 2) - 215
        win.geometry(f"+{max(0, x)}+{max(0, y)}")

        # Header
        header = tk.Frame(win, bg=SECONDARY_DARK, padx=16, pady=12)
        header.pack(fill=tk.X)

        tk.Label(
            header,
            text=f"Leftover traces found for {self.app_name}",
            font=(self.font_family, 11, "bold"),
            bg=SECONDARY_DARK,
            fg=TEXT_PRIMARY,
            anchor=tk.W,
        ).pack(fill=tk.X)

        total_count = len(self.traces.get("paths", [])) + len(self.traces.get("registry_keys", []))
        tk.Label(
            header,
            text=f"Found {total_count} remaining item(s). Do you want to delete them permanently?",
            font=(self.font_family, 9),
            bg=SECONDARY_DARK,
            fg=TEXT_SECONDARY,
            anchor=tk.W,
            pady=2,
        ).pack(fill=tk.X)

        tk.Frame(win, bg=TERTIARY_DARK, height=1).pack(fill=tk.X)

        # Trace list
        body = tk.Frame(win, bg=PRIMARY_DARK, padx=12, pady=10)
        body.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(body, orient=tk.VERTICAL, style="Geek.Vertical.TScrollbar")
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        tree = ttk.Treeview(
            body,
            columns=("type", "path"),
            show="headings",
            style="Geek.Treeview",
            yscrollcommand=scrollbar.set,
            selectmode="none",
        )
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=tree.yview)

        tree.heading("type", text="Type", anchor=tk.W)
        tree.heading("path", text="Location / Registry Key", anchor=tk.W)
        tree.column("type", width=95, minwidth=80, stretch=False, anchor=tk.W)
        tree.column("path", width=460, minwidth=220, stretch=True, anchor=tk.W)

        for path in self.traces.get("paths", []):
            kind = "Folder" if os.path.isdir(path) else "File"
            tree.insert("", tk.END, values=(kind, path))

        for reg_key in self.traces.get("registry_keys", []):
            tree.insert("", tk.END, values=("Registry", reg_key))

        tk.Frame(win, bg=TERTIARY_DARK, height=1).pack(fill=tk.X)

        # Footer buttons
        footer = tk.Frame(win, bg=SECONDARY_DARK, padx=16, pady=10)
        footer.pack(fill=tk.X)

        def on_yes():
            self.confirmed = True
            win.destroy()

        def on_no():
            self.confirmed = False
            win.destroy()

        yes_btn = PillButton(
            footer,
            text="Yes, Delete All Traces",
            command=on_yes,
            bg=ACCENT_RED,
            hover_bg=ACCENT_RED_HOVER,
            fg="#FFFFFF",
            font=(self.font_family, 9, "bold"),
            padx=14,
            pady=5,
        )
        yes_btn.config(highlightbackground=ACCENT_RED)
        yes_btn.pack(side=tk.RIGHT)

        no_btn = PillButton(
            footer,
            text="No, Skip",
            command=on_no,
            bg=PRIMARY_DARK,
            hover_bg=TERTIARY_DARK,
            fg=TEXT_PRIMARY,
            font=(self.font_family, 9),
            padx=14,
            pady=5,
        )
        no_btn.pack(side=tk.RIGHT, padx=(0, 8))

        win.bind("<Escape>", lambda _e: on_no())
        win.bind("<Return>", lambda _e: on_yes())

        win.lift()
        win.attributes("-topmost", True)
        win.after(150, lambda: win.attributes("-topmost", False) if win.winfo_exists() else None)
        win.focus_force()

        self.parent.wait_window(win)
        return self.confirmed
