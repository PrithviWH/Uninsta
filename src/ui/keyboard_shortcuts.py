# src/ui/keyboard_shortcuts.py
"""
Keyboard shortcuts manager for Uninsta application.

This module provides functionality to register and handle keyboard shortcuts
throughout the application, improving accessibility and user experience.
"""

import logging
import tkinter as tk

from .components import (
    ACCENT_BLUE,
    CARD_BG,
    PRIMARY_DARK,
    TERTIARY_DARK,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    PillButton,
)

logger = logging.getLogger(__name__)

class KeyboardShortcutManager:
    """
    Manages keyboard shortcuts for the application.
    
    This class provides methods to register keyboard shortcuts and bind them
    to specific functions throughout the application.
    """
    
    def __init__(self, root):
        """
        Initialize the keyboard shortcut manager.
        
        Args:
            root (tk.Tk): The root Tkinter window
        """
        self.root = root
        self.shortcuts = {}
        logger.debug("Keyboard shortcut manager initialized")
    
    def register_shortcut(self, key_combination, callback, description=""):
        """
        Register a keyboard shortcut.
        
        Args:
            key_combination (str): The key combination (e.g., '<Control-f>')
            callback (callable): The function to call when the shortcut is triggered
            description (str, optional): Description of what the shortcut does
        """
        self.shortcuts[key_combination] = {
            'callback': callback,
            'description': description
        }
        self.root.bind(key_combination, lambda event: callback())
        logger.debug(f"Registered shortcut: {key_combination} - {description}")
    
    def unregister_shortcut(self, key_combination):
        """
        Unregister a keyboard shortcut.
        
        Args:
            key_combination (str): The key combination to unregister
        """
        if key_combination in self.shortcuts:
            self.root.unbind(key_combination)
            del self.shortcuts[key_combination]
            logger.debug(f"Unregistered shortcut: {key_combination}")
    
    def get_all_shortcuts(self):
        """
        Get all registered shortcuts.
        
        Returns:
            dict: Dictionary of all registered shortcuts with their descriptions
        """
        return {k: v['description'] for k, v in self.shortcuts.items()}
    
    def show_shortcuts_dialog(self):
        """Display a dark-themed dialog showing all available keyboard shortcuts."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Keyboard Shortcuts")
        dialog.geometry("420x340")
        dialog.resizable(False, False)
        dialog.configure(bg=PRIMARY_DARK)
        dialog.transient(self.root)
        dialog.grab_set()

        dialog.update_idletasks()
        try:
            from ctypes import byref, c_int, sizeof, windll
            hwnd = windll.user32.GetParent(dialog.winfo_id()) or dialog.winfo_id()
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), sizeof(c_int))
        except Exception:
            pass

        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 210
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 170
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

        frame = tk.Frame(dialog, bg=PRIMARY_DARK, padx=16, pady=14)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            frame,
            text="Keyboard Shortcuts",
            font=("Segoe UI", 12, "bold"),
            bg=PRIMARY_DARK,
            fg=TEXT_PRIMARY,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 10))

        card = tk.Frame(frame, bg=CARD_BG, highlightthickness=1, highlightbackground=TERTIARY_DARK)
        card.pack(fill=tk.BOTH, expand=True)

        shortcut_list = tk.Listbox(
            card,
            font=("Consolas", 9),
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
            selectbackground=ACCENT_BLUE,
            selectforeground="#FFFFFF",
            bd=0,
            highlightthickness=0,
            activestyle="none",
        )
        shortcut_list.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        for key, description in self.get_all_shortcuts().items():
            display_key = key.replace('<', '').replace('>', '').replace('Control', 'Ctrl').replace('-', ' + ')
            shortcut_list.insert(tk.END, f" {display_key.ljust(14)}  {description}")

        footer = tk.Frame(frame, bg=PRIMARY_DARK)
        footer.pack(fill=tk.X, pady=(12, 0))

        PillButton(
            footer,
            text="Close",
            command=dialog.destroy,
            bg=CARD_BG,
            hover_bg=TERTIARY_DARK,
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 9),
            padx=16,
            pady=4,
        ).pack(side=tk.RIGHT)

        dialog.bind("<Escape>", lambda _e: dialog.destroy())


def setup_default_shortcuts(shortcut_manager, main_window):
    """
    Set up default keyboard shortcuts for the application.
    
    Args:
        shortcut_manager (KeyboardShortcutManager): The shortcut manager instance
        main_window (MainWindow): The main window instance
    """
    # Search functionality
    shortcut_manager.register_shortcut('<Control-f>', 
                                      lambda: main_window.search_entry.focus_set(),
                                      "Focus search box")
    
    # Refresh application list
    shortcut_manager.register_shortcut('<F5>', 
                                      main_window.update_app_list,
                                      "Refresh application list")
    
    # Uninstall selected application
    shortcut_manager.register_shortcut('<Delete>', 
                                      main_window.start_uninstall,
                                      "Uninstall selected application")
    
    # Show About dialog
    shortcut_manager.register_shortcut('<F1>', 
                                      main_window.show_about_dialog,
                                      "Show About dialog")
    
    # Show keyboard shortcuts dialog
    shortcut_manager.register_shortcut('<Control-k>', 
                                      shortcut_manager.show_shortcuts_dialog,
                                      "Show keyboard shortcuts")
    
    # Exit application
    shortcut_manager.register_shortcut('<Alt-F4>', 
                                      main_window.root.destroy,
                                      "Exit application")
    
    # Select all items
    shortcut_manager.register_shortcut('<Control-a>', 
                                      lambda: main_window.select_all_apps(),
                                      "Select all applications")
    
    # Clear search
    shortcut_manager.register_shortcut('<Escape>', 
                                      lambda: main_window.clear_search(),
                                      "Clear search")
    
    logger.info("Default keyboard shortcuts have been set up")