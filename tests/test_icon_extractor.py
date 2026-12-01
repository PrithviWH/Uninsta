# tests/test_icon_extractor.py
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.icon_extractor import extract_icon_png, make_default_icon_png, parse_icon_location


class TestIconExtractor(unittest.TestCase):
    """Tests for Windows icon location parsing and PNG extraction."""

    def test_make_default_icon_png_valid_header(self):
        png = make_default_icon_png(16)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_parse_icon_location_from_display_icon_and_fallback(self):
        regedit = r"C:\Windows\regedit.exe"
        path, idx = parse_icon_location(f'"{regedit}",2')
        self.assertEqual(path, regedit)
        self.assertEqual(idx, 2)

        path2, idx2 = parse_icon_location("", f'"{regedit}" /uninstall')
        self.assertEqual(path2, regedit)
        self.assertEqual(idx2, 0)

    def test_extract_icon_png_from_regedit(self):
        png = extract_icon_png(r"C:\Windows\regedit.exe", 0, size=16)
        self.assertIsNotNone(png)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == '__main__':
    unittest.main()
