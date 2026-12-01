# src/ui/about_dialog.py
import tkinter as tk
import webbrowser

from ..utils.paths import get_resource_dir
from ..utils.version import get_build_date, get_version
from .components import (
    ACCENT_BLUE,
    ACCENT_BLUE_LIGHT,
    CARD_BG,
    PRIMARY_DARK,
    ROW_ALT_DARK,
    ROW_HOVER,
    TERTIARY_DARK,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    PillButton,
)


class AboutDialog:
    """Modern dark About dialog for Uninsta."""

    def __init__(self, parent, icon_path=None):
        self.parent = parent
        self.icon_path = icon_path
        self.window = None
        self.font_family = getattr(parent, 'font_family', "Segoe UI")
        self.font_size = getattr(parent, 'font_size', 10)

    def show(self):
        self.window = tk.Toplevel(self.parent)
        self.window.title("About Uninsta")
        self.window.geometry("440x420")
        self.window.resizable(False, False)
        self.window.configure(bg=PRIMARY_DARK)
        self.window.transient(self.parent)
        self.window.grab_set()

        if self.icon_path:
            try:
                self.window.iconbitmap(self.icon_path)
            except Exception:
                pass

        self.window.update_idletasks()
        try:
            from ctypes import byref, c_int, sizeof, windll
            hwnd = windll.user32.GetParent(self.window.winfo_id()) or self.window.winfo_id()
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), sizeof(c_int))
        except Exception:
            pass

        x = self.parent.winfo_x() + (self.parent.winfo_width() // 2) - 220
        y = self.parent.winfo_y() + (self.parent.winfo_height() // 2) - 210
        self.window.geometry(f"+{max(0, x)}+{max(0, y)}")

        container = tk.Frame(self.window, bg=PRIMARY_DARK, padx=20, pady=18)
        container.pack(fill=tk.BOTH, expand=True)

        # Hero Card
        hero = tk.Frame(
            container,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
            padx=16,
            pady=14,
        )
        hero.pack(fill=tk.X, pady=(0, 12))

        self._logo_img = None
        logo_40_path = get_resource_dir() / "assets" / "logo_40.png"
        if logo_40_path.exists():
            try:
                self._logo_img = tk.PhotoImage(file=str(logo_40_path))
            except tk.TclError:
                self._logo_img = None

        if self._logo_img:
            tk.Label(hero, image=self._logo_img, bg=CARD_BG).pack(side=tk.LEFT, padx=(0, 14))
        else:
            tk.Label(
                hero,
                text="❖",
                font=(self.font_family, 24),
                bg=CARD_BG,
                fg=ACCENT_BLUE_LIGHT,
            ).pack(side=tk.LEFT, padx=(0, 14))

        title_col = tk.Frame(hero, bg=CARD_BG)
        title_col.pack(side=tk.LEFT, fill=tk.X, expand=True)

        top_row = tk.Frame(title_col, bg=CARD_BG)
        top_row.pack(anchor=tk.W)

        tk.Label(
            top_row,
            text="Uninsta",
            font=(self.font_family, 16, "bold"),
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
        ).pack(side=tk.LEFT)

        tk.Label(
            top_row,
            text=f"v{get_version()}",
            font=(self.font_family, 8, "bold"),
            bg="#103B31",
            fg="#6EE7B7",
            padx=7,
            pady=1,
        ).pack(side=tk.LEFT, padx=(8, 0))

        tk.Label(
            title_col,
            text="Program Manager & Leftover Trace Cleaner",
            font=(self.font_family, 9),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
        ).pack(anchor=tk.W, pady=(2, 0))

        # Developer Card
        dev_card = tk.Frame(
            container,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
            padx=16,
            pady=12,
        )
        dev_card.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            dev_card,
            text="DEVELOPER",
            font=(self.font_family, 8, "bold"),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
        ).pack(anchor=tk.W)

        dev_row = tk.Frame(dev_card, bg=CARD_BG)
        dev_row.pack(fill=tk.X, pady=(4, 0))

        tk.Label(
            dev_row,
            text="Prithvi",
            font=(self.font_family, 12, "bold"),
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
        ).pack(side=tk.LEFT)

        tk.Label(
            dev_row,
            text=f"Build {get_build_date()}",
            font=(self.font_family, 8),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
        ).pack(side=tk.RIGHT)

        # Connect Card
        connect_card = tk.Frame(
            container,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
            padx=16,
            pady=12,
        )
        connect_card.pack(fill=tk.X)

        tk.Label(
            connect_card,
            text="CONNECT",
            font=(self.font_family, 8, "bold"),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
        ).pack(anchor=tk.W, pady=(0, 8))

        self._make_link_row(
            connect_card,
            platform="Instagram",
            handle="@prithvi0623",
            url="https://www.instagram.com/prithvi0623/",
        ).pack(fill=tk.X, pady=(0, 6))

        self._make_link_row(
            connect_card,
            platform="GitHub",
            handle="PrithviWH",
            url="https://github.com/PrithviWH?tab=repositories",
        ).pack(fill=tk.X)

        # Footer
        footer = tk.Frame(container, bg=PRIMARY_DARK)
        footer.pack(side=tk.BOTTOM, fill=tk.X, pady=(14, 0))

        PillButton(
            footer,
            text="Close",
            command=self.window.destroy,
            bg=CARD_BG,
            hover_bg=ROW_HOVER,
            fg=TEXT_PRIMARY,
            font=(self.font_family, 9, "bold"),
            padx=18,
            pady=5,
        ).pack(side=tk.RIGHT)

        self.window.bind("<Escape>", lambda _e: self.window.destroy())
        self.window.bind("<Return>", lambda _e: self.window.destroy())
        self.window.lift()
        self.window.focus_force()
        self.parent.wait_window(self.window)

    def _make_link_row(self, parent, platform: str, handle: str, url: str):
        row = tk.Frame(
            parent,
            bg=ROW_ALT_DARK,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
            padx=12,
            pady=8,
            cursor="hand2",
        )

        left_lbl = tk.Label(
            row,
            text=platform,
            font=(self.font_family, 9),
            bg=ROW_ALT_DARK,
            fg=TEXT_SECONDARY,
        )
        left_lbl.pack(side=tk.LEFT)

        arrow_lbl = tk.Label(
            row,
            text="↗",
            font=(self.font_family, 9, "bold"),
            bg=ROW_ALT_DARK,
            fg=ACCENT_BLUE_LIGHT,
        )
        arrow_lbl.pack(side=tk.RIGHT, padx=(6, 0))

        handle_lbl = tk.Label(
            row,
            text=handle,
            font=(self.font_family, 9, "bold"),
            bg=ROW_ALT_DARK,
            fg=TEXT_PRIMARY,
        )
        handle_lbl.pack(side=tk.RIGHT)

        widgets = (row, left_lbl, handle_lbl, arrow_lbl)

        def on_enter(_e):
            row.config(bg=ROW_HOVER, highlightbackground=ACCENT_BLUE)
            for w in (left_lbl, handle_lbl, arrow_lbl):
                w.config(bg=ROW_HOVER)

        def on_leave(_e):
            row.config(bg=ROW_ALT_DARK, highlightbackground=TERTIARY_DARK)
            for w in (left_lbl, handle_lbl, arrow_lbl):
                w.config(bg=ROW_ALT_DARK)

        for w in widgets:
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            w.bind("<Button-1>", lambda _e, u=url: self._open_url(u))

        return row

    def _open_url(self, url):
        try:
            webbrowser.open_new_tab(url)
        except Exception:
            pass
