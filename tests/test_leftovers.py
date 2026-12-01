# tests/test_leftovers.py
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.leftovers import (
    delete_leftover_traces,
    find_leftover_traces,
    is_safe_path,
    normalize_app_name,
)


class TestLeftovers(unittest.TestCase):
    """Tests for post-uninstall leftover trace detection and cleanup."""

    def test_normalize_app_name(self):
        self.assertEqual(normalize_app_name("Microsoft Edge (32-bit)"), "Microsoft Edge")
        self.assertEqual(normalize_app_name("Antigravity 2.36.0"), "Antigravity")
        self.assertEqual(normalize_app_name("Python 3.13.15 (64-bit)"), "Python")

    def test_is_safe_path_blocks_system_and_root_dirs(self):
        self.assertFalse(is_safe_path(r"C:\\"))
        self.assertFalse(is_safe_path(r"C:\Program Files"))
        self.assertFalse(is_safe_path(r"C:\Windows"))
        self.assertTrue(is_safe_path(r"C:\Program Files\MyCustomApp"))

    def test_find_and_delete_leftover_folder(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_local = Path(tmpdir) / "LocalAppData"
            fake_local.mkdir()
            leftover_dir = fake_local / "DemoApp"
            leftover_dir.mkdir()
            (leftover_dir / "cache.dat").write_text("leftover", encoding="utf-8")

            env_patch = {
                "ProgramFiles": str(Path(tmpdir) / "PF"),
                "ProgramFiles(x86)": str(Path(tmpdir) / "PF86"),
                "ProgramData": str(Path(tmpdir) / "PD"),
                "LOCALAPPDATA": str(fake_local),
                "APPDATA": str(Path(tmpdir) / "Roaming"),
            }
            with patch.dict(os.environ, env_patch, clear=False), \
                 patch('src.core.leftovers._scan_registry_traces', return_value=[]):
                traces = find_leftover_traces({
                    "name": "DemoApp 1.0.0",
                    "publisher": "DemoCorp",
                    "install_location": str(leftover_dir),
                    "registry_path": "",
                })
                self.assertEqual(traces["paths"], [str(leftover_dir)])

                result = delete_leftover_traces(traces["paths"], [])
                self.assertEqual(result["deleted_paths"], 1)
                self.assertEqual(result["failed"], [])
                self.assertFalse(leftover_dir.exists())


if __name__ == '__main__':
    unittest.main()
