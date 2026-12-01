# src/ui/main_window.py
import csv
import logging
import os
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import urllib.parse
import webbrowser

from .about_dialog import AboutDialog
from .components import (
    ACCENT_BLUE,
    ACCENT_BLUE_HOVER,
    ACCENT_BLUE_LIGHT,
    ACCENT_GREEN,
    ACCENT_RED,
    ACCENT_RED_HOVER,
    ACCENT_RED_TEXT,
    CARD_BG,
    PRIMARY_DARK,
    ROW_ALT_DARK,
    ROW_HOVER,
    ROW_SELECTED,
    SECONDARY_DARK,
    SIDEBAR_BG,
    TERTIARY_DARK,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    DarkContextMenu,
    PillButton,
    SearchEntry,
    configure_dark_treeview_style,
)
from .keyboard_shortcuts import KeyboardShortcutManager, setup_default_shortcuts
from .leftover_dialog import LeftoverTracesDialog
from ..core.icon_extractor import extract_icon_png, make_default_icon_png, parse_icon_location, resolve_app_icon_png
from ..core.leftovers import delete_leftover_traces, find_leftover_traces
from ..core.registry import format_size, get_installed_apps_detailed, remove_registry_entry
from ..core.store_apps import get_microsoft_store_apps
from ..core.uninstaller import UninstallManager
from ..utils.paths import get_resource_dir
from ..utils.version import get_version


class MainWindow:
    """Aurora Violet & Midnight Master-Detail program uninstaller."""

    def __init__(self, root, config=None, translator=None, icon_path=None):
        self.root = root
        self.icon_path = icon_path
        self.config = config
        self._ = translator if translator else lambda x: x

        self.desktop_apps = []
        self.store_apps = []
        self.apps_list = []
        self.app_by_iid = {}
        self.app_data = {}

        self.active_source = "desktop"  # "all" | "desktop" | "store"
        self.source_pills = {}
        self.nav_buttons = {}
        self.sort_column = "size"
        self.sort_reverse = True
        self.icon_cache = {}
        self.large_icon_cache = {}
        self._hovered_iid = None
        self._icon_generation = 0

        self.font_family = "Segoe UI"
        self.font_size = 10
        self.logger = logging.getLogger('uninsta.ui')

        self.uninstall_manager = UninstallManager(
            root,
            update_callback=self.update_app_list,
            on_complete_callback=self._on_uninstall_complete,
        )
        self.uninstall_manager._update_status = self.update_status

        self._setup_window()
        self._build_shell()
        self._create_context_menu()
        self._create_more_menu()

        self.shortcut_manager = KeyboardShortcutManager(self.root)
        setup_default_shortcuts(self.shortcut_manager, self)

        self.update_app_list()

    def _setup_window(self):
        window_title = self._("Uninsta - Program Uninstaller")
        if self.config and self.config.has_option('Text', 'title'):
            window_title = self.config.get('Text', 'title')
        self.root.title(window_title)

        window_size = "1180x760"
        if self.config and self.config.has_option('UI', 'window_size'):
            cfg_size = self.config.get('UI', 'window_size')
            if cfg_size and cfg_size not in ("800x600", "880x750"):
                window_size = cfg_size

        self.root.geometry(window_size)
        self.root.minsize(960, 620)
        self.root.resizable(True, True)
        self.root.configure(bg=PRIMARY_DARK)
        self.root.attributes("-alpha", 1.0)

        if self.config:
            if self.config.has_option('UI', 'font_family'):
                self.font_family = self.config.get('UI', 'font_family')
            if self.config.has_option('UI', 'font_size'):
                try:
                    self.font_size = int(self.config.get('UI', 'font_size'))
                except (ValueError, TypeError):
                    pass

        self.root.update_idletasks()
        try:
            from ctypes import byref, c_int, sizeof, windll
            hwnd = windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), sizeof(c_int))
        except Exception:
            pass

        if self.icon_path:
            try:
                self.root.iconbitmap(self.icon_path)
            except Exception as e:
                self.logger.error(f"Could not load icon: {e}")

        configure_dark_treeview_style(self.font_family, self.font_size)
        self.default_icon = tk.PhotoImage(data=make_default_icon_png(16))
        self.default_large_icon = tk.PhotoImage(data=make_default_icon_png(32))
        self.brand_logo_24 = None
        logo_24_path = get_resource_dir() / "assets" / "logo_24.png"
        if logo_24_path.exists():
            try:
                self.brand_logo_24 = tk.PhotoImage(file=str(logo_24_path))
            except tk.TclError:
                self.brand_logo_24 = None

    def _build_shell(self):
        # Main horizontal split: Left Sidebar + Right Content
        shell = tk.Frame(self.root, bg=PRIMARY_DARK)
        shell.pack(fill=tk.BOTH, expand=True)

        self._create_sidebar(shell)
        tk.Frame(shell, bg=TERTIARY_DARK, width=1).pack(side=tk.LEFT, fill=tk.Y)

        main_area = tk.Frame(shell, bg=PRIMARY_DARK)
        main_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._create_header(main_area)
        self._create_stat_cards(main_area)
        self._create_tabs_and_search(main_area)
        self._create_workspace(main_area)

        self._create_status_bar()

    def _create_sidebar(self, parent):
        sidebar = tk.Frame(parent, bg=SIDEBAR_BG, width=210)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        # Brand block
        brand = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=16, pady=18)
        brand.pack(fill=tk.X)

        if self.brand_logo_24:
            tk.Label(brand, image=self.brand_logo_24, bg=SIDEBAR_BG).pack(side=tk.LEFT, padx=(0, 10))
        else:
            tk.Label(
                brand,
                text="❖",
                font=(self.font_family, 18),
                bg=SIDEBAR_BG,
                fg=ACCENT_BLUE_LIGHT,
            ).pack(side=tk.LEFT, padx=(0, 10))

        brand_text = tk.Frame(brand, bg=SIDEBAR_BG)
        brand_text.pack(side=tk.LEFT)

        tk.Label(
            brand_text,
            text="Uninsta",
            font=(self.font_family, 13, "bold"),
            bg=SIDEBAR_BG,
            fg=TEXT_PRIMARY,
        ).pack(anchor=tk.W)

        tk.Label(
            brand_text,
            text=f"v{get_version()}",
            font=(self.font_family, 8, "bold"),
            bg=CARD_BG,
            fg=ACCENT_BLUE_LIGHT,
            padx=6,
            pady=1,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
        ).pack(anchor=tk.W, pady=(2, 0))

        # Primary navigation
        nav_frame = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=10)
        nav_frame.pack(fill=tk.X, pady=(6, 0))

        self.sidebar_badge = None
        for key, icon, label, cmd in [
            ("desktop", "◫", self._("Programs"), lambda: self._set_source("desktop")),
            ("store", "⊞", self._("Microsoft Apps"), lambda: self._set_source("store")),
            ("all", "☰", self._("All Programs"), lambda: self._set_source("all")),
            ("export", "↗", self._("Export CSV"), self._export_csv),
            ("shortcuts", "⌨", self._("Shortcuts"), lambda: self.shortcut_manager.show_shortcuts_dialog()),
        ]:
            row = tk.Frame(nav_frame, bg=SIDEBAR_BG, cursor="hand2")
            row.pack(fill=tk.X, pady=2)

            lbl = tk.Label(
                row,
                text=f"  {icon}   {label}",
                font=(self.font_family, 10),
                bg=SIDEBAR_BG,
                fg=TEXT_SECONDARY,
                anchor=tk.W,
                pady=8,
                padx=6,
            )
            lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

            badge = None
            if key == "desktop":
                badge = tk.Label(
                    row,
                    text="0",
                    font=(self.font_family, 8, "bold"),
                    bg=ACCENT_BLUE_HOVER,
                    fg="#FFFFFF",
                    padx=7,
                    pady=1,
                )
                badge.pack(side=tk.RIGHT, padx=(0, 8))
                self.sidebar_badge = badge

            widgets = [row, lbl] + ([badge] if badge else [])
            for w in widgets:
                w.bind("<Button-1>", lambda _e, c=cmd: c())
                w.bind("<Enter>", lambda _e, r=row, l=lbl, k=key: self._on_nav_hover(r, l, k, True))
                w.bind("<Leave>", lambda _e, r=row, l=lbl, k=key: self._on_nav_hover(r, l, k, False))

            if key in ("desktop", "store", "all"):
                self.nav_buttons[key] = (row, lbl)

        # Bottom links
        bottom = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=10, pady=12)
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Frame(bottom, bg=TERTIARY_DARK, height=1).pack(fill=tk.X, pady=(0, 8))

        for icon, label, cmd in [
            ("↻", self._("Refresh List"), self.update_app_list),
            ("ⓘ", self._("About"), self.show_about_dialog),
        ]:
            btn = tk.Label(
                bottom,
                text=f"  {icon}   {label}",
                font=(self.font_family, 9),
                bg=SIDEBAR_BG,
                fg=TEXT_SECONDARY,
                anchor=tk.W,
                pady=6,
                padx=6,
                cursor="hand2",
            )
            btn.pack(fill=tk.X, pady=1)
            btn.bind("<Button-1>", lambda _e, c=cmd: c())
            btn.bind("<Enter>", lambda _e, b=btn: b.config(bg=ROW_HOVER, fg=TEXT_PRIMARY))
            btn.bind("<Leave>", lambda _e, b=btn: b.config(bg=SIDEBAR_BG, fg=TEXT_SECONDARY))

        self._sync_nav_styles()

    def _on_nav_hover(self, row, lbl, key, entering):
        if key == self.active_source:
            return
        bg = ROW_HOVER if entering else SIDEBAR_BG
        fg = TEXT_PRIMARY if entering else TEXT_SECONDARY
        row.config(bg=bg)
        lbl.config(bg=bg, fg=fg)

    def _sync_nav_styles(self):
        for key, (row, lbl) in self.nav_buttons.items():
            active = key == self.active_source
            bg = ACCENT_BLUE if active else SIDEBAR_BG
            fg = "#FFFFFF" if active else TEXT_SECONDARY
            row.config(bg=bg)
            lbl.config(bg=bg, fg=fg, font=(self.font_family, 10, "bold" if active else "normal"))

    def _create_header(self, parent):
        header = tk.Frame(parent, bg=PRIMARY_DARK, padx=18, pady=12)
        header.pack(fill=tk.X)

        left = tk.Frame(header, bg=PRIMARY_DARK)
        left.pack(side=tk.LEFT)

        if self.brand_logo_24:
            tk.Label(left, image=self.brand_logo_24, bg=PRIMARY_DARK).pack(side=tk.LEFT, padx=(0, 10))
        else:
            tk.Label(
                left,
                text="❖",
                font=(self.font_family, 17),
                bg=PRIMARY_DARK,
                fg=ACCENT_BLUE_LIGHT,
            ).pack(side=tk.LEFT, padx=(0, 10))

        titles = tk.Frame(left, bg=PRIMARY_DARK)
        titles.pack(side=tk.LEFT)

        tk.Label(
            titles,
            text=self._("Program Uninstaller"),
            font=(self.font_family, 15, "bold"),
            bg=PRIMARY_DARK,
            fg=TEXT_PRIMARY,
        ).pack(anchor=tk.W)

        tk.Label(
            titles,
            text=self._("Completely uninstall unwanted programs, apps and leftover files"),
            font=(self.font_family, 9),
            bg=PRIMARY_DARK,
            fg=TEXT_SECONDARY,
        ).pack(anchor=tk.W)

        right = tk.Frame(header, bg=PRIMARY_DARK)
        right.pack(side=tk.RIGHT)

        self.more_btn = PillButton(
            right,
            text=self._("⋮ More"),
            command=self._show_more_menu,
            bg=CARD_BG,
            hover_bg=ROW_HOVER,
            fg=TEXT_PRIMARY,
            font=(self.font_family, 9),
            padx=12,
            pady=5,
        )
        self.more_btn.pack(side=tk.RIGHT, padx=(8, 0))

        self.refresh_btn = PillButton(
            right,
            text=self._("↻ Refresh"),
            command=self.update_app_list,
            bg=CARD_BG,
            hover_bg=ROW_HOVER,
            fg=TEXT_PRIMARY,
            font=(self.font_family, 9),
            padx=12,
            pady=5,
        )
        self.refresh_btn.pack(side=tk.RIGHT)

    def _create_stat_cards(self, parent):
        row = tk.Frame(parent, bg=PRIMARY_DARK, padx=18)
        row.pack(fill=tk.X, pady=(0, 10))

        for col in range(4):
            row.columnconfigure(col, weight=1, uniform="stat")

        self.stat_apps_val, self.stat_apps_sub = self._make_stat_card(
            row, 0, "◫", "0", self._("Installed Programs"), (0, 5)
        )
        self.stat_size_val, self.stat_size_sub = self._make_stat_card(
            row, 1, "⛃", "0 MB", self._("Total Size"), (5, 5)
        )
        self.stat_arch_val, self.stat_arch_sub = self._make_stat_card(
            row, 2, "⛭", "64-bit / 32-bit", self._("0 / 0 Programs"), (5, 5)
        )
        self.stat_large_val, self.stat_large_sub = self._make_stat_card(
            row, 3, "⊞", "0", self._("Large Apps (> 500 MB)"), (5, 0)
        )

    def _make_stat_card(self, parent, col, icon, value, subtitle, padx):
        card = tk.Frame(
            parent,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
            padx=12,
            pady=8,
        )
        card.grid(row=0, column=col, sticky="ew", padx=padx)

        tk.Label(
            card,
            text=icon,
            font=(self.font_family, 14),
            bg=CARD_BG,
            fg=ACCENT_BLUE_LIGHT,
        ).pack(side=tk.LEFT, padx=(0, 10))

        text_col = tk.Frame(card, bg=CARD_BG)
        text_col.pack(side=tk.LEFT, fill=tk.X, expand=True)

        val_lbl = tk.Label(
            text_col,
            text=value,
            font=(self.font_family, 12, "bold"),
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
            anchor=tk.W,
        )
        val_lbl.pack(anchor=tk.W)

        sub_lbl = tk.Label(
            text_col,
            text=subtitle,
            font=(self.font_family, 8),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
            anchor=tk.W,
        )
        sub_lbl.pack(anchor=tk.W)
        return val_lbl, sub_lbl

    def _create_tabs_and_search(self, parent):
        bar = tk.Frame(parent, bg=PRIMARY_DARK, padx=18, pady=4)
        bar.pack(fill=tk.X, pady=(0, 8))

        tabs = tk.Frame(bar, bg=PRIMARY_DARK)
        tabs.pack(side=tk.LEFT)

        for key, label in [
            ("all", self._("☰  All Programs (0)")),
            ("desktop", self._("◫  Installed Software")),
            ("store", self._("⊞  Microsoft Apps")),
        ]:
            pill = PillButton(
                tabs,
                text=label,
                command=lambda k=key: self._set_source(k),
                bg=CARD_BG,
                hover_bg=ROW_HOVER,
                fg=TEXT_SECONDARY,
                active_bg=ACCENT_BLUE,
                font=(self.font_family, 9, "bold" if key == "desktop" else "normal"),
                padx=12,
                pady=5,
            )
            pill.pack(side=tk.LEFT, padx=(0, 8))
            self.source_pills[key] = pill

        self.source_pills["desktop"].set_active(True)

        search_wrap = tk.Frame(bar, bg=PRIMARY_DARK, width=290, height=32)
        search_wrap.pack(side=tk.RIGHT)
        search_wrap.pack_propagate(False)

        self.search_entry = SearchEntry(
            search_wrap,
            placeholder=self._("Search programs or publishers..."),
            font_family=self.font_family,
            font_size=9,
            bg=CARD_BG,
            shortcut_hint="Ctrl+F",
            on_clear=self.filter_apps,
        )
        self.search_entry.pack(fill=tk.BOTH, expand=True)
        self.search_entry.bind("<KeyRelease>", self.filter_apps)
        self.search_entry.bind("<Down>", lambda _e: self.app_tree.focus_set())

    def _create_workspace(self, parent):
        workspace = tk.Frame(parent, bg=PRIMARY_DARK, padx=18)
        workspace.pack(fill=tk.BOTH, expand=True)

        # Left Table Card
        left_card = tk.Frame(
            workspace,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
        )
        left_card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        self.scrollbar = ttk.Scrollbar(
            left_card, orient=tk.VERTICAL, style="Geek.Vertical.TScrollbar"
        )
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.app_tree = ttk.Treeview(
            left_card,
            columns=("name", "publisher", "size", "installed_on"),
            show="tree headings",
            style="Geek.Treeview",
            yscrollcommand=self.scrollbar.set,
            selectmode="browse",
        )
        self.app_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.config(command=self.app_tree.yview)

        self.app_tree.tag_configure("even", background=CARD_BG)
        self.app_tree.tag_configure("odd", background=ROW_ALT_DARK)
        self.app_tree.tag_configure("hover", background=ROW_HOVER)

        self.app_tree.heading("#0", text="", anchor=tk.CENTER)
        self.app_tree.heading("name", text=self._("Program Name"), anchor=tk.W, command=lambda: self._sort_by("name"))
        self.app_tree.heading("publisher", text=self._("Publisher"), anchor=tk.W, command=lambda: self._sort_by("publisher"))
        self.app_tree.heading("size", text=self._("Size"), anchor=tk.E, command=lambda: self._sort_by("size"))
        self.app_tree.heading("installed_on", text=self._("Installed On"), anchor=tk.E, command=lambda: self._sort_by("installed_on"))

        self.app_tree.column("#0", width=38, minwidth=38, stretch=False, anchor=tk.CENTER)
        self.app_tree.column("name", anchor=tk.W, width=295, minwidth=170, stretch=True)
        self.app_tree.column("publisher", anchor=tk.W, width=175, minwidth=110, stretch=True)
        self.app_tree.column("size", anchor=tk.E, width=85, minwidth=70, stretch=False)
        self.app_tree.column("installed_on", anchor=tk.E, width=105, minwidth=90, stretch=False)

        self.app_tree.bind("<Double-Button-1>", lambda _e: self.start_uninstall())
        self.app_tree.bind("<<TreeviewSelect>>", self._on_app_select)
        self.app_tree.bind("<Motion>", self._on_tree_motion)
        self.app_tree.bind("<Leave>", self._on_tree_leave)
        self._update_heading_arrows()

        # Right Inspector Card
        self.inspector_card = tk.Frame(
            workspace,
            bg=CARD_BG,
            width=295,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
        )
        self.inspector_card.pack(side=tk.RIGHT, fill=tk.Y)
        self.inspector_card.pack_propagate(False)
        self._build_inspector()

    def _build_inspector(self):
        pad = tk.Frame(self.inspector_card, bg=CARD_BG, padx=14, pady=14)
        pad.pack(fill=tk.BOTH, expand=True)

        # Hero header
        hero = tk.Frame(pad, bg=ROW_ALT_DARK, padx=10, pady=10, highlightthickness=1, highlightbackground=TERTIARY_DARK)
        hero.pack(fill=tk.X, pady=(0, 12))

        icon_box = tk.Frame(hero, bg=ROW_ALT_DARK, width=42, height=42)
        icon_box.pack(side=tk.LEFT, padx=(0, 12))
        icon_box.pack_propagate(False)
        self.insp_monogram = tk.Label(
            icon_box,
            image=self.default_large_icon,
            bg=ROW_ALT_DARK,
        )
        self.insp_monogram.pack(expand=True)

        hero_text = tk.Frame(hero, bg=ROW_ALT_DARK)
        hero_text.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.insp_title = tk.Label(
            hero_text,
            text=self._("Select a program"),
            font=(self.font_family, 10, "bold"),
            bg=ROW_ALT_DARK,
            fg=TEXT_PRIMARY,
            wraplength=190,
            justify=tk.LEFT,
            anchor=tk.W,
        )
        self.insp_title.pack(anchor=tk.W)

        self.insp_arch_badge = tk.Label(
            hero_text,
            text="64-bit",
            font=(self.font_family, 8, "bold"),
            bg="#103B31",
            fg="#6EE7B7",
            padx=7,
            pady=1,
        )
        self.insp_arch_badge.pack(anchor=tk.W, pady=(4, 0))

        # Metadata rows
        self.insp_fields = {}
        for key, glyph, label in [
            ("publisher", "◫", self._("Publisher")),
            ("version", "◷", self._("Version")),
            ("size", "⛃", self._("Size")),
            ("installed_on", "▦", self._("Installed On")),
        ]:
            row = tk.Frame(pad, bg=CARD_BG)
            row.pack(fill=tk.X, pady=4)
            tk.Label(
                row,
                text=f"{glyph}  {label}",
                font=(self.font_family, 8),
                bg=CARD_BG,
                fg=TEXT_SECONDARY,
            ).pack(anchor=tk.W)
            val = tk.Label(
                row,
                text="—",
                font=(self.font_family, 9),
                bg=CARD_BG,
                fg=TEXT_PRIMARY,
                wraplength=250,
                justify=tk.LEFT,
                anchor=tk.W,
            )
            val.pack(anchor=tk.W, padx=(16, 0))
            self.insp_fields[key] = val

        # Location row with Copy Path pill
        loc_row = tk.Frame(pad, bg=CARD_BG)
        loc_row.pack(fill=tk.X, pady=4)
        loc_header = tk.Frame(loc_row, bg=CARD_BG)
        loc_header.pack(fill=tk.X)
        tk.Label(
            loc_header,
            text=f"▸  {self._('Location')}",
            font=(self.font_family, 8),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
        ).pack(side=tk.LEFT)
        PillButton(
            loc_header,
            text=self._("⎘ Copy"),
            command=self._copy_install_path,
            bg=PRIMARY_DARK,
            hover_bg=ROW_HOVER,
            fg=TEXT_SECONDARY,
            font=(self.font_family, 7),
            padx=5,
            pady=1,
        ).pack(side=tk.RIGHT)

        loc_val = tk.Label(
            loc_row,
            text="—",
            font=(self.font_family, 8),
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
            wraplength=250,
            justify=tk.LEFT,
            anchor=tk.W,
        )
        loc_val.pack(anchor=tk.W, padx=(16, 0), pady=(2, 0))
        self.insp_fields["location"] = loc_val

        # Bottom action stack
        actions = tk.Frame(pad, bg=CARD_BG)
        actions.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

        self.uninstall_btn = PillButton(
            actions,
            text=self._("✕  Uninstall"),
            command=self.start_uninstall,
            bg=ACCENT_RED,
            hover_bg=ACCENT_RED_HOVER,
            fg=ACCENT_RED_TEXT,
            hover_fg="#FFFFFF",
            font=(self.font_family, 10, "bold"),
            padx=12,
            pady=7,
        )
        self.uninstall_btn.config(highlightbackground=ACCENT_BLUE_HOVER)
        self.uninstall_btn.pack(fill=tk.X, pady=(0, 8))

        util_row = tk.Frame(actions, bg=CARD_BG)
        util_row.pack(fill=tk.X)
        for col in range(3):
            util_row.columnconfigure(col, weight=1)

        PillButton(
            util_row, text=self._("▸ Open Dir"), command=self._open_install_folder,
            bg=PRIMARY_DARK, hover_bg=ROW_HOVER, fg=TEXT_SECONDARY,
            font=(self.font_family, 8), padx=4, pady=4,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 3))

        PillButton(
            util_row, text=self._("⛭ Registry"), command=self._open_registry_key,
            bg=PRIMARY_DARK, hover_bg=ROW_HOVER, fg=TEXT_SECONDARY,
            font=(self.font_family, 8), padx=4, pady=4,
        ).grid(row=0, column=1, sticky="ew", padx=2)

        PillButton(
            util_row, text=self._("⌘ Cmd"), command=self._copy_uninstall_command,
            bg=PRIMARY_DARK, hover_bg=ROW_HOVER, fg=TEXT_SECONDARY,
            font=(self.font_family, 8), padx=4, pady=4,
        ).grid(row=0, column=2, sticky="ew", padx=(3, 0))

    def _create_status_bar(self):
        tk.Frame(self.root, bg=TERTIARY_DARK, height=1).pack(fill=tk.X)
        status_frame = tk.Frame(self.root, bg=SIDEBAR_BG, padx=14, pady=6)
        status_frame.pack(fill=tk.X)

        self.status_dot = tk.Label(
            status_frame,
            text="✓",
            font=(self.font_family, 9, "bold"),
            bg=SIDEBAR_BG,
            fg=ACCENT_GREEN,
        )
        self.status_dot.pack(side=tk.LEFT, padx=(0, 6))

        self.status_label = tk.Label(
            status_frame,
            text=self._("Loading programs..."),
            font=(self.font_family, 9),
            bg=SIDEBAR_BG,
            fg=TEXT_SECONDARY,
            anchor=tk.W,
        )
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        sizegrip = ttk.Sizegrip(status_frame)
        sizegrip.pack(side=tk.RIGHT, padx=(6, 0))

        right_label = tk.Label(
            status_frame,
            text=f"●  Uninsta v{get_version()}",
            font=(self.font_family, 9),
            bg=SIDEBAR_BG,
            fg=ACCENT_GREEN,
            cursor="hand2",
        )
        right_label.pack(side=tk.RIGHT)
        right_label.bind("<Button-1>", lambda _e: self.show_about_dialog())

    def _create_more_menu(self):
        self.more_menu = DarkContextMenu(self.root, font_family=self.font_family, font_size=9)
        self.more_menu.add_command(self._("Export to CSV..."), self._export_csv, icon="↗")
        self.more_menu.add_command(self._("Keyboard Shortcuts"), lambda: self.shortcut_manager.show_shortcuts_dialog(), icon="⌨")
        self.more_menu.add_command(self._("About Uninsta"), self.show_about_dialog, icon="ⓘ")
        self.more_menu.add_separator()
        self.more_menu.add_command(self._("Exit"), self.root.destroy, icon="✕")

    def _show_more_menu(self):
        x = self.more_btn.winfo_rootx()
        y = self.more_btn.winfo_rooty() + self.more_btn.winfo_height() + 4
        self.more_menu.show(x, y)

    def _create_context_menu(self):
        self.context_menu = DarkContextMenu(self.root, font_family=self.font_family, font_size=9)
        self.context_menu.add_command(self._("Uninstall..."), self.start_uninstall, bold=True, icon="✕")
        self.context_menu.add_separator()
        self.context_menu.add_command(self._("Force Removal"), self._force_removal, icon="❖")
        self.context_menu.add_command(self._("Remove Entry"), self._remove_entry, icon="−")
        self.context_menu.add_separator()
        self.context_menu.add_command(self._("Registry Entry"), self._open_registry_key, icon="⛭")
        self.context_menu.add_command(self._("Installation Folder"), self._open_install_folder, icon="▸")
        self.context_menu.add_command(self._("Program Website"), self._open_program_website, icon="↗")
        self.context_menu.add_separator()
        self.context_menu.add_cascade(
            self._("Google for"),
            [
                {"type": "command", "label": self._("Program Name"), "command": lambda: self._google_search("name"), "icon": "⌕"},
                {"type": "command", "label": self._("Publisher"), "command": lambda: self._google_search("publisher"), "icon": "◫"},
                {"type": "command", "label": self._("Uninstall Guide"), "command": lambda: self._google_search("uninstall"), "icon": "☰"},
            ],
            icon="⌕",
        )

        self.app_tree.bind("<Button-3>", self._show_context_menu)
        self.app_tree.bind("<Button-1>", lambda _e: self.context_menu.close(), add="+")

    def _show_context_menu(self, event):
        iid = self.app_tree.identify_row(event.y)
        if not iid or iid not in self.app_by_iid:
            return
        self.app_tree.selection_set(iid)
        app = self.app_by_iid[iid]

        install_loc = app.get("install_location", "")
        has_folder = bool(install_loc and os.path.isdir(install_loc))
        has_website = bool(app.get("website"))
        has_publisher = bool(app.get("publisher"))
        is_desktop = app.get("source", "desktop") == "desktop"

        self.context_menu.set_item_state(self._("Force Removal"), tk.NORMAL if is_desktop else tk.DISABLED)
        self.context_menu.set_item_state(self._("Remove Entry"), tk.NORMAL if is_desktop else tk.DISABLED)
        self.context_menu.set_item_state(self._("Registry Entry"), tk.NORMAL if is_desktop and app.get("registry_path") else tk.DISABLED)
        self.context_menu.set_item_state(self._("Installation Folder"), tk.NORMAL if has_folder else tk.DISABLED)
        self.context_menu.set_item_state(self._("Program Website"), tk.NORMAL if has_website else tk.DISABLED)
        self.context_menu.set_item_state(self._("Publisher"), tk.NORMAL if has_publisher else tk.DISABLED)

        self.context_menu.show(event.x_root, event.y_root)

    def _set_source(self, source_key: str):
        if source_key == self.active_source:
            return
        self.active_source = source_key
        for key, pill in self.source_pills.items():
            pill.set_active(key == source_key)
        self._sync_nav_styles()
        self._apply_active_source()

    def _get_selected_app(self):
        selection = self.app_tree.selection()
        if not selection:
            return None
        return self.app_by_iid.get(selection[0])

    def _on_tree_motion(self, event):
        iid = self.app_tree.identify_row(event.y)
        if iid == self._hovered_iid:
            return
        self._clear_hover_row()
        if iid and iid in self.app_by_iid and iid not in self.app_tree.selection():
            tags = [t for t in self.app_tree.item(iid, "tags") if t != "hover"]
            tags.append("hover")
            self.app_tree.item(iid, tags=tuple(tags))
            self._hovered_iid = iid

    def _on_tree_leave(self, _event=None):
        self._clear_hover_row()

    def _clear_hover_row(self):
        if self._hovered_iid and self.app_tree.exists(self._hovered_iid):
            tags = tuple(t for t in self.app_tree.item(self._hovered_iid, "tags") if t != "hover")
            self.app_tree.item(self._hovered_iid, tags=tags)
        self._hovered_iid = None

    def _get_app_icon_key(self, app):
        return (app.get("name", ""), app.get("display_icon", ""), app.get("registry_path", ""))

    def _on_app_select(self, _event=None):
        app = self._get_selected_app()
        if not app:
            return
        name = app["name"]
        icon_key = self._get_app_icon_key(app)
        photo = self.large_icon_cache.get(icon_key)
        if photo is None:
            png_large = resolve_app_icon_png(app, size=32)
            if png_large:
                try:
                    photo = tk.PhotoImage(data=png_large)
                    self.large_icon_cache[icon_key] = photo
                except tk.TclError:
                    photo = None
        self.insp_monogram.config(image=photo or self.default_large_icon)
        self.insp_title.config(text=name)
        if app.get("source") == "store":
            arch_text = "Microsoft Store"
        elif app.get("is_32bit"):
            arch_text = "32-bit (WOW64)"
        else:
            arch_text = "64-bit"
        self.insp_arch_badge.config(text=arch_text)
        self.insp_fields["publisher"].config(text=app.get("publisher") or "—")
        self.insp_fields["version"].config(text=app.get("version") or "—")
        self.insp_fields["size"].config(text=app.get("size_display") or "—")
        self.insp_fields["installed_on"].config(text=app.get("install_date_display") or "—")
        self.insp_fields["location"].config(text=app.get("install_location") or "—")

        parts = [name]
        if app.get("version"):
            parts.append(f"v{app['version']}")
        if app.get("publisher"):
            parts.append(app["publisher"])
        self.update_status(" • ".join(parts), "success")

    def _update_heading_arrows(self):
        labels = {
            "name": self._("Program Name"),
            "publisher": self._("Publisher"),
            "size": self._("Size"),
            "installed_on": self._("Installed On"),
        }
        for col, base_label in labels.items():
            if col == self.sort_column:
                arrow = " ▾" if self.sort_reverse else " ▴"
                self.app_tree.heading(col, text=f"{base_label}{arrow}")
            else:
                self.app_tree.heading(col, text=base_label)

    def _sort_by(self, column):
        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = column in ("size", "installed_on")
        self._update_heading_arrows()
        self.filter_apps()

    def _sorted_apps(self, apps):
        if self.sort_column == "size":
            return sorted(apps, key=lambda a: (a.get("estimated_size_kb", 0), a["name"].lower()), reverse=self.sort_reverse)
        if self.sort_column == "installed_on":
            return sorted(apps, key=lambda a: (a.get("install_date", ""), a["name"].lower()), reverse=self.sort_reverse)
        if self.sort_column == "publisher":
            return sorted(apps, key=lambda a: (a.get("publisher", "").lower(), a["name"].lower()), reverse=self.sort_reverse)
        return sorted(apps, key=lambda a: a["name"].lower(), reverse=self.sort_reverse)

    def update_app_list(self):
        """Refresh the list of installed applications in a background thread."""
        self.app_tree.delete(*self.app_tree.get_children())
        self.app_by_iid = {}
        self.apps_list = []
        self.app_data = {}
        self.update_status(self._("Scanning installed programs..."))
        self.root.update_idletasks()

        threading.Thread(target=self._load_apps_in_background, daemon=True).start()

    def _load_apps_in_background(self):
        try:
            desktop_apps = get_installed_apps_detailed()
            store_apps = get_microsoft_store_apps()
            self.root.after(0, lambda: self._on_apps_loaded(desktop_apps, store_apps))
        except Exception as e:
            self.logger.error(f"Error loading applications: {e}", exc_info=True)
            self.root.after(0, lambda err=str(e): self._handle_loading_error(err))

    def _handle_loading_error(self, error_msg):
        self.update_status(self._("Error loading applications."), "error")
        messagebox.showerror(self._("Error"), f"Failed to load applications: {error_msg}")

    def _on_apps_loaded(self, desktop_apps, store_apps=None):
        self.desktop_apps = desktop_apps
        self.store_apps = store_apps if store_apps is not None else []
        total_combined = len(self.desktop_apps) + len(self.store_apps)
        if "all" in self.source_pills:
            self.source_pills["all"].config(text=f"☰  All Programs ({total_combined})")
        if self.sidebar_badge:
            self.sidebar_badge.config(text=str(len(self.desktop_apps)))
        self._apply_active_source()

    def _apply_active_source(self):
        if self.active_source == "store":
            apps = self.store_apps
        elif self.active_source == "all":
            apps = self.desktop_apps + self.store_apps
        else:
            apps = self.desktop_apps

        self.apps_list = apps
        self.app_data = {app["name"]: app["uninstall_cmd"] for app in apps}

        if self.active_source == "store":
            self.stat_apps_val.config(text=str(len(apps)))
            self.stat_apps_sub.config(text="Microsoft Store Apps")
            self.stat_size_val.config(text="Store AppX")
            self.stat_size_sub.config(text="Managed by Windows")
            self.stat_arch_val.config(text="AppX / MSIX")
            self.stat_arch_sub.config(text="Per-user packages")
            self.stat_large_val.config(text="—")
            self.stat_large_sub.config(text="Store packages")
        else:
            count_32 = sum(1 for a in apps if a.get("is_32bit"))
            count_64 = len(apps) - count_32
            total_kb = sum(a.get("estimated_size_kb", 0) for a in apps)
            large_count = sum(1 for a in apps if a.get("estimated_size_kb", 0) >= 500 * 1024)

            self.stat_apps_val.config(text=str(len(apps)))
            self.stat_apps_sub.config(text=self._("Installed Programs"))
            self.stat_size_val.config(text=format_size(total_kb) or "0 MB")
            self.stat_size_sub.config(text=self._("Total Size"))
            self.stat_arch_val.config(text="64-bit / 32-bit")
            self.stat_arch_sub.config(text=f"{count_64} / {count_32} Programs")
            self.stat_large_val.config(text=str(large_count))
            self.stat_large_sub.config(text=self._("Large Apps (> 500 MB)"))

        self.filter_apps()

    def filter_apps(self, _event=None):
        """Filter and render applications into the Treeview."""
        search_term = self.search_entry.get_search_text().lower()
        self.app_tree.delete(*self.app_tree.get_children())
        self.app_by_iid = {}

        if not self.apps_list:
            self.update_status(self._("0 programs found"))
            return

        filtered = [
            app for app in self.apps_list
            if not search_term
            or search_term in app["name"].lower()
            or search_term in app.get("publisher", "").lower()
        ]
        ordered = self._sorted_apps(filtered)

        total_kb = 0
        self._hovered_iid = None
        self._icon_generation += 1
        gen = self._icon_generation
        pending_icons = []

        for idx, app in enumerate(ordered):
            display_name = f"{app['name']} (32-bit)" if app.get("is_32bit") else app["name"]
            publisher = app.get("publisher") or "—"
            size_text = app.get("size_display") or "—"
            date_text = app.get("install_date_display") or "—"
            total_kb += app.get("estimated_size_kb", 0)

            iid = f"app_{idx}"
            tag = "even" if idx % 2 == 0 else "odd"
            icon_key = self._get_app_icon_key(app)
            photo = self.icon_cache.get(icon_key, self.default_icon)
            if icon_key not in self.icon_cache:
                pending_icons.append((iid, icon_key, app))

            self.app_tree.insert(
                "", tk.END, iid=iid, image=photo, values=(display_name, publisher, size_text, date_text), tags=(tag,)
            )
            self.app_by_iid[iid] = app

        if pending_icons:
            threading.Thread(
                target=self._load_icons_in_background, args=(gen, pending_icons), daemon=True
            ).start()

        total_size_str = format_size(total_kb) or "0 MB"
        if search_term:
            self.update_status(f"Showing {len(ordered)} of {len(self.apps_list)} programs ({total_size_str})")
        else:
            self.update_status(f"Ready • {len(ordered)} programs ({total_size_str} total)")

        children = self.app_tree.get_children()
        if children:
            self.app_tree.selection_set(children[0])
            self._on_app_select()

    def _load_icons_in_background(self, gen, pending_icons):
        extracted = {}
        for _iid, icon_key, app in pending_icons:
            if gen != self._icon_generation:
                return
            if icon_key not in extracted:
                extracted[icon_key] = resolve_app_icon_png(app, size=16)
        self.root.after(0, lambda: self._apply_extracted_icons(gen, pending_icons, extracted))

    def _apply_extracted_icons(self, gen, pending_icons, extracted):
        if gen != self._icon_generation:
            return
        for icon_key, png_bytes in extracted.items():
            if png_bytes and icon_key not in self.icon_cache:
                try:
                    self.icon_cache[icon_key] = tk.PhotoImage(data=png_bytes)
                except tk.TclError:
                    pass
        for iid, icon_key, _app in pending_icons:
            photo = self.icon_cache.get(icon_key)
            if photo and self.app_tree.exists(iid):
                self.app_tree.item(iid, image=photo)
        self._on_app_select()

    def _copy_install_path(self):
        app = self._get_selected_app()
        if not app:
            return
        loc = app.get("install_location", "")
        if loc:
            self.root.clipboard_clear()
            self.root.clipboard_append(loc)
            self.update_status(f"Copied location for {app['name']}.", "success")

    def start_uninstall(self):
        """Start uninstallation for the selected program."""
        app = self._get_selected_app()
        if not app:
            messagebox.showinfo(self._("Notice"), self._("Please select a program to uninstall first."))
            return

        uninstall_cmd = app.get("uninstall_cmd")
        if not uninstall_cmd:
            messagebox.showerror(self._("Error"), f"Uninstall command not found for {app['name']}.")
            return

        confirm = messagebox.askyesno(
            self._("Confirm Uninstallation"),
            f"Are you sure you want to uninstall '{app['name']}'?\n\n"
            "This action cannot be undone and may require administrator privileges.",
        )
        if confirm:
            self.uninstall_manager.uninstall_app(app["name"], uninstall_cmd, app_info=app)

    def _on_uninstall_complete(self, app_info, _return_code):
        """Scan for leftover traces after official uninstallation finishes."""
        app_name = app_info.get("name", "Program")
        self.update_status(f"Scanning for leftover traces of {app_name}...", "info")

        def _scan():
            try:
                traces = find_leftover_traces(app_info)
            except Exception as e:
                self.logger.error(f"Error scanning leftover traces for {app_name}: {e}", exc_info=True)
                traces = {"paths": [], "registry_keys": []}
            self.root.after(0, lambda: self._prompt_leftover_cleanup(app_name, traces))

        threading.Thread(target=_scan, daemon=True).start()

    def _prompt_leftover_cleanup(self, app_name, traces):
        paths = traces.get("paths", [])
        reg_keys = traces.get("registry_keys", [])

        if not paths and not reg_keys:
            self.update_status(f"Finished uninstalling {app_name}. No leftover traces found.", "success")
            messagebox.showinfo(
                self._("Uninstallation Complete"),
                f"'{app_name}' was uninstalled cleanly.\n\nNo leftover traces were found.",
            )
            self.update_app_list()
            return

        dialog = LeftoverTracesDialog(
            self.root,
            app_name=app_name,
            traces=traces,
            font_family=self.font_family,
            icon_path=self.icon_path,
        )
        if not dialog.show():
            self.update_status(f"Skipped leftover cleanup for {app_name}.", "info")
            self.update_app_list()
            return

        self.update_status(f"Removing leftover traces for {app_name}...", "info")

        def _cleanup():
            result = delete_leftover_traces(paths, reg_keys)
            self.root.after(0, lambda: self._on_leftover_cleanup_done(app_name, result))

        threading.Thread(target=_cleanup, daemon=True).start()

    def _on_leftover_cleanup_done(self, app_name, result):
        deleted_total = result["deleted_paths"] + result["deleted_keys"]
        failed = result["failed"]
        if failed:
            self.update_status(
                f"Removed {deleted_total} trace(s) for {app_name}; {len(failed)} item(s) could not be removed.",
                "warning",
            )
        else:
            self.update_status(
                f"Completely removed {app_name} ({deleted_total} leftover trace(s) cleaned).",
                "success",
            )
        self.update_app_list()

    def _open_install_folder(self):
        app = self._get_selected_app()
        if not app:
            return
        install_loc = app.get("install_location", "")
        if install_loc and os.path.isdir(install_loc):
            os.startfile(install_loc)

    def _open_program_website(self):
        app = self._get_selected_app()
        if not app:
            return
        website = app.get("website", "")
        if website:
            webbrowser.open_new_tab(website)

    def _google_search(self, mode):
        app = self._get_selected_app()
        if not app:
            return
        if mode == "publisher" and app.get("publisher"):
            query = app["publisher"]
        elif mode == "uninstall":
            query = f"how to uninstall {app['name']}"
        else:
            query = app["name"]
        url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
        webbrowser.open_new_tab(url)

    def _remove_entry(self):
        app = self._get_selected_app()
        if not app:
            return
        confirm = messagebox.askyesno(
            self._("Remove Entry"),
            f"Remove '{app['name']}' from the installed programs list?\n\n"
            "This only deletes its Windows Registry uninstall entry and does not delete program files.",
        )
        if not confirm:
            return
        if remove_registry_entry(app.get("registry_path", "")):
            self.update_status(f"Removed registry entry for {app['name']}.", "success")
            self.update_app_list()
        else:
            messagebox.showerror(
                self._("Error"),
                f"Could not remove registry entry for '{app['name']}'. Administrator privileges may be required.",
            )

    def _force_removal(self):
        app = self._get_selected_app()
        if not app:
            return
        install_loc = app.get("install_location", "")
        folder_note = f"\n• Delete folder: {install_loc}" if install_loc and os.path.isdir(install_loc) else ""
        confirm = messagebox.askyesno(
            self._("Force Removal"),
            f"Force remove '{app['name']}'?\n\n"
            f"This will:{folder_note}\n• Delete its Windows Registry uninstall entry\n\n"
            "This action cannot be undone!",
        )
        if not confirm:
            return

        if install_loc and os.path.isdir(install_loc):
            shutil.rmtree(install_loc, ignore_errors=True)

        if remove_registry_entry(app.get("registry_path", "")):
            self.update_status(f"Force removed {app['name']}.", "success")
            self.update_app_list()
        else:
            messagebox.showerror(
                self._("Error"),
                f"Registry entry for '{app['name']}' could not be removed. Administrator privileges may be required.",
            )

    def _open_registry_key(self):
        app = self._get_selected_app()
        if not app or not app.get("registry_path"):
            return
        reg_path = app["registry_path"].replace("HKLM\\", "HKEY_LOCAL_MACHINE\\").replace("HKCU\\", "HKEY_CURRENT_USER\\")
        try:
            subprocess.run(
                ["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Applets\Regedit",
                 "/v", "LastKey", "/t", "REG_SZ", "/d", f"Computer\\{reg_path}", "/f"],
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            subprocess.Popen(["regedit.exe"])
        except Exception as e:
            self.logger.error(f"Failed to open Registry Editor: {e}")

    def _copy_uninstall_command(self):
        app = self._get_selected_app()
        if not app:
            return
        cmd = app.get("uninstall_cmd", "")
        if cmd:
            self.root.clipboard_clear()
            self.root.clipboard_append(cmd)
            self.update_status(f"Copied uninstall command for {app['name']}.", "success")

    def _export_csv(self):
        if not self.apps_list:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile="installed_programs.csv",
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Program Name", "Version", "Publisher", "Size", "Installed On", "32-bit", "Uninstall Command"])
            for app in self.apps_list:
                writer.writerow([
                    app["name"],
                    app.get("version", ""),
                    app.get("publisher", ""),
                    app.get("size_display", ""),
                    app.get("install_date_display", ""),
                    "Yes" if app.get("is_32bit") else "No",
                    app.get("uninstall_cmd", ""),
                ])
        self.update_status(f"Exported {len(self.apps_list)} programs to {os.path.basename(path)}.", "success")

    def show_about_dialog(self):
        AboutDialog(self.root, self.icon_path).show()

    def update_status(self, message, status_type="info"):
        colors = {
            "info": TEXT_SECONDARY,
            "success": TEXT_SECONDARY,
            "warning": "#FBBF24",
            "error": "#FCA5A5",
        }
        dot_colors = {
            "info": ACCENT_BLUE_LIGHT,
            "success": ACCENT_GREEN,
            "warning": "#FBBF24",
            "error": "#FCA5A5",
        }
        self.status_dot.config(fg=dot_colors.get(status_type, ACCENT_GREEN))
        self.status_label.config(text=message, fg=colors.get(status_type, TEXT_SECONDARY))

    def select_all_apps(self):
        children = self.app_tree.get_children()
        if children:
            self.app_tree.selection_set(children[0])
            self._on_app_select()

    def clear_search(self):
        self.search_entry.clear()
        self.filter_apps()
        self.search_entry.focus_set()
