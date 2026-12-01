# tests/test_registry.py
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.registry import (
    format_install_date,
    format_size,
    get_installed_apps,
    get_installed_apps_detailed,
)


def _make_query_value_side_effect(values_dict):
    def _query(_key, name):
        if name in values_dict:
            return (values_dict[name], 'REG_SZ')
        raise FileNotFoundError(name)
    return _query


class TestRegistry(unittest.TestCase):
    """Test cases for the registry module."""

    @patch('src.core.registry.winreg')
    def test_get_installed_apps_empty(self, mock_winreg):
        mock_reg_key = MagicMock()
        mock_winreg.OpenKey.return_value = mock_reg_key
        mock_winreg.QueryInfoKey.return_value = (0, 0, 0)

        result = get_installed_apps()

        self.assertEqual(result, [])
        mock_winreg.OpenKey.assert_called()

    @patch('src.core.registry.winreg')
    def test_get_installed_apps_with_data(self, mock_winreg):
        mock_reg_key = MagicMock()
        mock_app_key = MagicMock()
        mock_winreg.HKEY_LOCAL_MACHINE = 'HKLM'
        mock_winreg.HKEY_CURRENT_USER = 'HKCU'
        mock_winreg.KEY_READ = 1
        mock_winreg.KEY_WOW64_64KEY = 2

        mock_winreg.OpenKey.side_effect = [
            mock_reg_key,
            mock_app_key,
            mock_reg_key,
            mock_reg_key,
            mock_reg_key,
        ]
        mock_winreg.QueryInfoKey.side_effect = [(1, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)]
        mock_winreg.EnumKey.return_value = 'TestApp'
        mock_winreg.QueryValueEx.side_effect = _make_query_value_side_effect({
            'DisplayName': 'Test Application',
            'UninstallString': r'C:\Program Files\Test\uninstall.exe',
            'SystemComponent': 0,
            'DisplayVersion': '2.1.0',
            'Publisher': 'Test Corp',
        })

        result = get_installed_apps()
        self.assertEqual(result, [('Test Application', r'C:\Program Files\Test\uninstall.exe')])

    @patch('src.core.registry.winreg')
    def test_get_installed_apps_detailed_metadata(self, mock_winreg):
        mock_reg_key = MagicMock()
        mock_app_key = MagicMock()
        mock_winreg.HKEY_LOCAL_MACHINE = 'HKLM'
        mock_winreg.HKEY_CURRENT_USER = 'HKCU'
        mock_winreg.KEY_READ = 1
        mock_winreg.KEY_WOW64_64KEY = 2

        mock_winreg.OpenKey.side_effect = [
            mock_reg_key,
            mock_app_key,
            mock_reg_key,
            mock_reg_key,
            mock_reg_key,
        ]
        mock_winreg.QueryInfoKey.side_effect = [(1, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)]
        mock_winreg.EnumKey.return_value = 'TestApp'
        mock_winreg.QueryValueEx.side_effect = _make_query_value_side_effect({
            'DisplayName': 'Test Application',
            'UninstallString': 'uninstall.exe',
            'QuietUninstallString': 'uninstall.exe /S',
            'DisplayVersion': '1.2.3',
            'Publisher': 'Acme',
            'EstimatedSize': 2048,
        })

        result = get_installed_apps_detailed()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['version'], '1.2.3')
        self.assertEqual(result[0]['quiet_uninstall_cmd'], 'uninstall.exe /S')
        self.assertEqual(result[0]['estimated_size_kb'], 2048)

    @patch('src.core.registry.winreg')
    def test_get_installed_apps_with_system_component(self, mock_winreg):
        mock_reg_key = MagicMock()
        mock_app_key = MagicMock()
        mock_winreg.HKEY_LOCAL_MACHINE = 'HKLM'
        mock_winreg.HKEY_CURRENT_USER = 'HKCU'
        mock_winreg.KEY_READ = 1
        mock_winreg.KEY_WOW64_64KEY = 2

        mock_winreg.OpenKey.side_effect = [
            mock_reg_key,
            mock_app_key,
            mock_reg_key,
            mock_reg_key,
            mock_reg_key,
        ]
        mock_winreg.QueryInfoKey.side_effect = [(1, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)]
        mock_winreg.EnumKey.return_value = 'TestApp'
        mock_winreg.QueryValueEx.side_effect = _make_query_value_side_effect({
            'DisplayName': 'Test Application',
            'UninstallString': 'uninstall.exe',
            'SystemComponent': 1,
        })

        result = get_installed_apps()
        self.assertEqual(result, [])

    def test_format_size_and_install_date(self):
        self.assertEqual(format_size(0), '')
        self.assertEqual(format_size(512), '512 KB')
        self.assertEqual(format_size(816128), '797 MB')
        self.assertEqual(format_size(8902410), '8.49 GB')
        self.assertEqual(format_size(32505856), '31.0 GB')

        self.assertEqual(format_install_date('20261123'), 'Nov 23, 2026')
        self.assertEqual(format_install_date('invalid'), '')
        self.assertEqual(format_install_date(''), '')


if __name__ == '__main__':
    unittest.main()
