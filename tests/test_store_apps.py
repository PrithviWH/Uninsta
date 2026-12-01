# tests/test_store_apps.py
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.store_apps import parse_store_apps_json


class TestStoreApps(unittest.TestCase):
    """Tests for Microsoft Store AppX JSON parsing."""

    def test_parse_empty_and_invalid_json(self):
        self.assertEqual(parse_store_apps_json(""), [])
        self.assertEqual(parse_store_apps_json("not-json"), [])

    def test_parse_single_store_app_and_dedup(self):
        payload = json.dumps([
            {
                "Name": "ChatGPT",
                "PackageName": "OpenAI.ChatGPT-Desktop",
                "PackageFullName": "OpenAI.ChatGPT-Desktop_1.2.0_x64__abc",
                "Publisher": "OpenAI",
                "Version": "1.2.0.0",
                "InstallLocation": r"C:\Program Files\WindowsApps\OpenAI.ChatGPT",
            },
            {
                "Name": "ChatGPT",
                "PackageName": "OpenAI.ChatGPT-Desktop",
                "PackageFullName": "OpenAI.ChatGPT-Desktop_1.2.0_x64__abc",
                "Publisher": "OpenAI",
                "Version": "1.2.0.0",
                "InstallLocation": r"C:\Program Files\WindowsApps\OpenAI.ChatGPT",
            },
        ])
        apps = parse_store_apps_json(payload)
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["source"], "store")
        self.assertEqual(apps[0]["size_display"], "Store App")
        self.assertIn("Remove-AppxPackage", apps[0]["uninstall_cmd"])


if __name__ == '__main__':
    unittest.main()
