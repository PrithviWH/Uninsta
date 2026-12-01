#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Uninsta - A modern Windows application uninstaller

This is the main entry point for the Uninsta application.
It initializes the application components and starts the main window.
"""

import logging
import os
import sys
import tkinter as tk

# Add the parent directory to sys.path to allow imports from src
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ui.main_window import MainWindow
from src.utils.accessibility import setup_accessibility
from src.utils.config import load_config
from src.utils.localization import get_translator
from src.utils.logger import setup_logger
from src.utils.paths import get_resource_dir


def _resolve_log_level(config):
    """Determine logging level from configuration."""
    if config.getboolean('Advanced', 'debug', fallback=False):
        return logging.DEBUG
    level_name = config.get('Advanced', 'log_level', fallback='INFO').upper()
    return getattr(logging, level_name, logging.INFO)


def main():
    """
    Main entry point for the CleanPRO application.
    Initializes configuration, logging, and the main window.
    """
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    config = load_config()
    log_level = _resolve_log_level(config)
    max_log_files = config.getint('Advanced', 'max_log_files', fallback=5)
    logger = setup_logger(log_level=log_level, max_log_files=max_log_files)
    logger.info("Starting Uninsta application")
    logger.info(f"Loaded configuration, version: {config.get('Version', 'version', fallback='1.0.0')}")

    try:
        language = config.get('Text', 'language', fallback='en')
        translator = get_translator(language)
        logger.info(f"Using language: {language}")

        root = tk.Tk()

        icon_file = get_resource_dir() / 'icon.ico'
        icon_path = str(icon_file) if icon_file.exists() else None
        if not icon_path:
            logger.warning("Icon file not found")

        app = MainWindow(root, config, translator, icon_path)
        logger.info("Main window initialized")

        setup_accessibility(root, app)
        logger.info("Accessibility features initialized")

        def on_close():
            app.uninstall_manager.stop_worker()
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", on_close)
        root.mainloop()

    except Exception as e:
        logger.error(f"Error in main application: {e}", exc_info=True)
        try:
            import tkinter.messagebox as messagebox
            messagebox.showerror("Error", f"An error occurred: {e}\n\nCheck the log file for details.")
        except Exception:
            print(f"Critical error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
