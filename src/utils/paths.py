# src/utils/paths.py
import os
import sys
from pathlib import Path


def get_resource_dir() -> Path:
    """
    Return the base directory for read-only bundled resources (icon, locale).
    Uses sys._MEIPASS when running as a PyInstaller bundle.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]


def get_user_data_dir() -> Path:
    """
    Return the writable directory for user configuration and log files.
    Uses %LOCALAPPDATA%/Uninsta when frozen, or the project root in development.
    """
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        data_dir = base / "Uninsta"
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir
    return Path(__file__).resolve().parents[2]
