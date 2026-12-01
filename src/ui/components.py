import tkinter as tk
from tkinter import ttk

# --- Aurora Violet & Deep Midnight Palette ---
PRIMARY_DARK = "#0D0B18"       # Deep midnight obsidian canvas
SIDEBAR_BG = "#121022"         # Elevated midnight sidebar
CARD_BG = "#171429"            # Card & table surface
ROW_ALT_DARK = "#1C1832"       # Subtle violet-tinted zebra row
SECONDARY_DARK = "#171429"     # Elevated surface
TERTIARY_DARK = "#2B2648"      # Soft violet-slate hairline borders
ROW_SELECTED = "#3B226E"       # High-contrast violet row selection
ROW_HOVER = "#262044"          # Subtle violet hover state

TEXT_PRIMARY = "#F3F4F6"       # Crisp off-white
TEXT_SECONDARY = "#B6BECB"     # Higher-contrast muted slate gray
SECONDARY_LIGHT = "#F3F4F6"
MUTED_LIGHT = "#B6BECB"

ACCENT_BLUE = "#7C3AED"        # Vibrant Aurora Violet primary accent
ACCENT_BLUE_HOVER = "#6D28D9"
ACCENT_BLUE_LIGHT = "#C4B5FD"  # Soft lavender text/badge
ACCENT_GREEN = "#10B981"       # Emerald status dot/check
ACCENT_GREEN_HOVER = "#059669"
ACCENT_RED = "#7C3AED"         # Primary action violet (matches reference Uninstall button)
ACCENT_RED_HOVER = "#6D28D9"
ACCENT_RED_TEXT = "#FFFFFF"
ACCENT_ORANGE = "#FBBF24"
ACCENT_PURPLE = "#8B5CF6"
ACCENT_PURPLE_LIGHT = "#C4B5FD"


class PillButton(tk.Label):
    """Lightweight flat pill button with hover and active states."""

    def __init__(self, parent, text, command, bg=SECONDARY_DARK, hover_bg=TERTIARY_DARK,
                 fg=TEXT_PRIMARY, hover_fg="#FFFFFF", active_bg=ACCENT_BLUE,
                 font=("Segoe UI", 9), padx=10, pady=4, **kwargs):
        super().__init__(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=font,
            padx=padx,
            pady=pady,
            cursor="hand2",
            bd=0,
            highlightthickness=1,
            highlightbackground=TERTIARY_DARK,
            **kwargs,
        )
        self.command = command
        self.default_bg = bg
        self.hover_bg = hover_bg
        self.default_fg = fg
        self.hover_fg = hover_fg
        self.active_bg = active_bg
        self.is_active = False

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def set_active(self, active: bool):
        self.is_active = active
        if active:
            self.config(bg=self.active_bg, fg="#FFFFFF", highlightbackground=self.active_bg)
        else:
            self.config(bg=self.default_bg, fg=self.default_fg, highlightbackground=TERTIARY_DARK)

    def _on_enter(self, _event):
        if not self.is_active:
            self.config(bg=self.hover_bg, fg=self.hover_fg, highlightbackground="#423A68")

    def _on_leave(self, _event):
        if not self.is_active:
            self.config(bg=self.default_bg, fg=self.default_fg, highlightbackground=TERTIARY_DARK)

    def _on_click(self, _event):
        if self.command:
            self.command()


class SearchEntry(tk.Frame):
    """Sleek search input with icon, placeholder, shortcut hint, and clear button."""

    def __init__(self, parent, placeholder="Search programs...", font_family="Segoe UI",
                 font_size=10, shortcut_hint="Ctrl+F", on_clear=None, **kwargs):
        super().__init__(
            parent,
            bg=PRIMARY_DARK,
            bd=0,
            highlightbackground=TERTIARY_DARK,
            highlightcolor=ACCENT_BLUE,
            highlightthickness=1,
        )

        self.placeholder = placeholder
        self.placeholder_color = TEXT_SECONDARY
        self.default_fg_color = TEXT_PRIMARY
        self.focus_highlight_color = ACCENT_BLUE
        self.normal_highlight_color = TERTIARY_DARK
        self.font_family = font_family
        self.font_size = font_size
        self.on_clear = on_clear

        self.entry_var = tk.StringVar()
        bg_color = kwargs.get('bg', PRIMARY_DARK)
        insert_bg = kwargs.get('insertbackground', TEXT_PRIMARY)

        self.icon_label = tk.Label(
            self,
            text="🔍",
            bg=bg_color,
            fg=TEXT_SECONDARY,
            font=(self.font_family, font_size - 1),
        )
        self.icon_label.pack(side=tk.LEFT, padx=(8, 4))

        self.entry = tk.Entry(
            self,
            textvariable=self.entry_var,
            relief=tk.FLAT,
            bd=0,
            bg=bg_color,
            fg=self.placeholder_color,
            insertbackground=insert_bg,
            font=(self.font_family, self.font_size),
            highlightthickness=0,
        )
        self.entry.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(2, 4), pady=5)

        self.hint_label = None
        if shortcut_hint:
            self.hint_label = tk.Label(
                self,
                text=shortcut_hint,
                bg=SECONDARY_DARK,
                fg=TEXT_SECONDARY,
                font=(self.font_family, 8),
                padx=6,
                pady=1,
            )
            self.hint_label.pack(side=tk.RIGHT, padx=(0, 6))

        self.clear_button = tk.Label(
            self,
            text="✕",
            bg=bg_color,
            fg=TEXT_SECONDARY,
            font=(self.font_family, font_size - 1),
            cursor="hand2",
        )
        self.clear_button.bind("<Button-1>", self._on_clear_click)
        self.clear_button.bind("<Enter>", lambda _e: self.clear_button.config(fg=TEXT_PRIMARY))
        self.clear_button.bind("<Leave>", lambda _e: self.clear_button.config(fg=TEXT_SECONDARY))

        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.entry_var.trace_add("write", self._on_text_change)

        for w in (self, self.icon_label):
            w.bind("<Button-1>", lambda _e: self.entry.focus_set())
            w.bind("<Enter>", self._on_hover_in)
            w.bind("<Leave>", self._on_hover_out)
        if self.hint_label:
            self.hint_label.bind("<Button-1>", lambda _e: self.entry.focus_set())

        self.entry.insert(0, self.placeholder)

    def _on_hover_in(self, _event):
        if self.entry.focus_get() != self.entry:
            self.config(highlightbackground="#3B4254", highlightcolor="#3B4254")

    def _on_hover_out(self, _event):
        if self.entry.focus_get() != self.entry:
            self.config(highlightbackground=self.normal_highlight_color, highlightcolor=self.normal_highlight_color)

    def _on_focus_in(self, _event):
        self.config(highlightbackground=self.focus_highlight_color, highlightcolor=self.focus_highlight_color)
        if self.entry.get() == self.placeholder:
            self.entry.delete(0, tk.END)
            self.entry.config(fg=self.default_fg_color)
        self._on_text_change()

    def _on_focus_out(self, _event):
        self.config(highlightbackground=self.normal_highlight_color, highlightcolor=self.normal_highlight_color)
        if not self.entry.get():
            self.entry.insert(0, self.placeholder)
            self.entry.config(fg=self.placeholder_color)
        self.clear_button.pack_forget()
        if self.hint_label:
            self.hint_label.pack(side=tk.RIGHT, padx=(0, 6))

    def _on_text_change(self, *_args):
        text = self.entry.get()
        if text and text != self.placeholder:
            if self.hint_label:
                self.hint_label.pack_forget()
            self.clear_button.pack(side=tk.RIGHT, padx=(0, 8))
        else:
            self.clear_button.pack_forget()
            if self.hint_label:
                self.hint_label.pack(side=tk.RIGHT, padx=(0, 6))

    def _on_clear_click(self, _event):
        self.clear()
        self.entry.focus_set()
        if self.on_clear:
            self.on_clear()

    def get_search_text(self):
        current_text = self.entry.get()
        if current_text == self.placeholder:
            return ""
        return current_text

    def clear(self):
        self.entry.delete(0, tk.END)
        if self.entry.focus_get() != self.entry:
            self.entry.insert(0, self.placeholder)
            self.entry.config(fg=self.placeholder_color)
        self.clear_button.pack_forget()

    def focus_set(self):
        self.entry.focus_set()

    def bind(self, sequence=None, func=None, add=None):
        return self.entry.bind(sequence, func, add)

    def delete(self, first, last=None):
        self.entry.delete(first, last)


def configure_dark_treeview_style(font_family="Segoe UI", font_size=10):
    """Configure ttk styles for the modern dark Treeview and scrollbar."""
    style = ttk.Style()
    style.theme_use('clam')

    style.layout(
        "Geek.Treeview",
        [("Geek.Treeview.treearea", {"sticky": "nswe"})],
    )
    style.configure(
        "Geek.Treeview",
        background=CARD_BG,
        foreground=TEXT_PRIMARY,
        fieldbackground=CARD_BG,
        borderwidth=0,
        relief="flat",
        rowheight=34,
        indent=8,
        font=(font_family, font_size),
    )
    style.map(
        "Geek.Treeview",
        background=[("selected", ROW_SELECTED)],
        foreground=[("selected", "#FFFFFF")],
    )

    style.configure(
        "Geek.Treeview.Heading",
        background=SECONDARY_DARK,
        foreground=TEXT_SECONDARY,
        borderwidth=1,
        relief="flat",
        font=(font_family, 9, "bold"),
        padding=(10, 6),
    )
    style.map(
        "Geek.Treeview.Heading",
        background=[("active", TERTIARY_DARK)],
        foreground=[("active", TEXT_PRIMARY)],
    )

    style.configure(
        "Geek.Vertical.TScrollbar",
        troughcolor=CARD_BG,
        background="#312B52",
        bordercolor=CARD_BG,
        darkcolor="#312B52",
        lightcolor="#312B52",
        arrowcolor=TEXT_SECONDARY,
        relief="flat",
        width=9,
    )
    style.map(
        "Geek.Vertical.TScrollbar",
        background=[("active", ACCENT_BLUE_LIGHT)],
        arrowcolor=[("active", TEXT_PRIMARY)],
    )
    style.layout(
        "Geek.Vertical.TScrollbar",
        [(
            "Vertical.Scrollbar.trough",
            {
                "children": [("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
                "sticky": "ns",
            },
        )],
    )


class DarkContextMenu:
    """Crisp, border-styled dark popup context menu replacing native GDI tk.Menu."""

    def __init__(self, root, font_family="Segoe UI", font_size=9):
        self.root = root
        self.font_family = font_family
        self.font_size = font_size
        self.items = []
        self._popup = None
        self._sub_popup = None

    def add_command(self, label, command, bold=False, icon=""):
        self.items.append({
            "type": "command",
            "label": label,
            "command": command,
            "bold": bold,
            "icon": icon,
            "state": tk.NORMAL,
        })

    def add_separator(self):
        self.items.append({"type": "separator"})

    def add_cascade(self, label, sub_items, icon=""):
        self.items.append({
            "type": "cascade",
            "label": label,
            "sub_items": sub_items,
            "icon": icon,
            "state": tk.NORMAL,
        })

    def set_item_state(self, label, state):
        for item in self.items:
            if item.get("label") == label:
                item["state"] = state
                return
            if item.get("type") == "cascade":
                for sub in item.get("sub_items", []):
                    if sub.get("label") == label:
                        sub["state"] = state
                        return

    def close(self):
        if self._sub_popup and self._sub_popup.winfo_exists():
            self._sub_popup.destroy()
        self._sub_popup = None
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None

    def show(self, x, y):
        self.close()
        self._popup = self._build_window(self.items, x, y, is_sub=False)
        self._popup.focus_force()

    def _build_window(self, items, x, y, is_sub=False):
        win = tk.Toplevel(self.root)
        win.wm_overrideredirect(True)
        win.configure(bg=TERTIARY_DARK)
        win.attributes("-topmost", True)

        inner = tk.Frame(win, bg=CARD_BG, padx=4, pady=4)
        inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        for item in items:
            if item["type"] == "separator":
                tk.Frame(inner, bg=TERTIARY_DARK, height=1).pack(fill=tk.X, padx=6, pady=4)
                continue

            enabled = item.get("state", tk.NORMAL) == tk.NORMAL
            fg_color = TEXT_PRIMARY if enabled else "#525866"
            weight = "bold" if item.get("bold") else "normal"

            row = tk.Frame(inner, bg=CARD_BG, cursor="hand2" if enabled else "arrow")
            row.pack(fill=tk.X)

            icon_text = f"{item['icon']}  " if item.get("icon") else ""
            lbl = tk.Label(
                row,
                text=f"{icon_text}{item['label']}",
                font=(self.font_family, self.font_size, weight),
                bg=CARD_BG,
                fg=fg_color,
                anchor=tk.W,
                padx=10,
                pady=5,
            )
            lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

            arrow_lbl = None
            if item["type"] == "cascade":
                arrow_lbl = tk.Label(
                    row,
                    text="›",
                    font=(self.font_family, self.font_size + 1),
                    bg=CARD_BG,
                    fg=TEXT_SECONDARY if enabled else "#525866",
                    padx=8,
                )
                arrow_lbl.pack(side=tk.RIGHT)

            if enabled:
                widgets = [row, lbl] + ([arrow_lbl] if arrow_lbl else [])

                def on_enter(_e, r=row, ws=widgets, it=item):
                    for w in ws:
                        w.config(bg=ROW_SELECTED)
                    if it["type"] == "cascade":
                        if self._sub_popup and self._sub_popup.winfo_exists():
                            self._sub_popup.destroy()
                        sx = r.winfo_rootx() + r.winfo_width() + 2
                        sy = r.winfo_rooty() - 4
                        self._sub_popup = self._build_window(it["sub_items"], sx, sy, is_sub=True)
                    elif not is_sub and self._sub_popup and self._sub_popup.winfo_exists():
                        self._sub_popup.destroy()
                        self._sub_popup = None

                def on_leave(_e, ws=widgets):
                    for w in ws:
                        w.config(bg=CARD_BG)

                def on_click(_e, it=item):
                    if it["type"] == "command":
                        self.close()
                        it["command"]()

                for w in widgets:
                    w.bind("<Enter>", on_enter)
                    w.bind("<Leave>", on_leave)
                    w.bind("<Button-1>", on_click)

        win.update_idletasks()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        px = min(x, max(0, sw - ww - 8))
        py = min(y, max(0, sh - wh - 8))
        win.geometry(f"+{px}+{py}")

        if not is_sub:
            win.bind("<Escape>", lambda _e: self.close())
            win.bind("<FocusOut>", self._on_focus_out)
        return win

    def _on_focus_out(self, _event):
        self.root.after(80, self._check_focus)

    def _check_focus(self):
        focused = self.root.focus_get()
        if focused is not None:
            top = focused.winfo_toplevel()
            if top in (self._popup, self._sub_popup):
                return
        self.close()
