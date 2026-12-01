# tests/test_uninstaller_and_config.py
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.uninstaller import UninstallManager, parse_uninstall_command
from src.utils import config as config_module
from src.utils.logger import _cleanup_old_logs


class TestUninstallerAndConfig(unittest.TestCase):
    """Tests for uninstaller command parsing/execution, config, and log rotation."""

    def test_parse_uninstall_command_preserves_windows_backslashes(self):
        cmd = r'"C:\Program Files\My App\uninstall.exe" /S --quiet'
        parts = parse_uninstall_command(cmd)
        self.assertEqual(parts, [r'C:\Program Files\My App\uninstall.exe', '/S', '--quiet'])

    def test_parse_uninstall_command_unquoted_path(self):
        cmd = r'C:\Tools\app_uninst.exe /silent'
        parts = parse_uninstall_command(cmd)
        self.assertEqual(parts, [r'C:\Tools\app_uninst.exe', '/silent'])

    @patch('src.core.uninstaller.subprocess.Popen')
    def test_execute_uninstall_waits_for_process_before_callback(self, mock_popen):
        mock_root = MagicMock()
        callback = MagicMock()
        mock_proc = MagicMock()
        mock_proc.wait.return_value = 0
        mock_popen.return_value = mock_proc

        manager = UninstallManager(mock_root, update_callback=callback)
        manager._execute_uninstall('Demo App', 'msiexec.exe /X{1234}')

        mock_proc.wait.assert_called_once()
        after_delays = [call.args[0] for call in mock_root.after.call_args_list]
        self.assertTrue(all(delay == 0 for delay in after_delays))
        self.assertTrue(any(call.args[1] is callback for call in mock_root.after.call_args_list))

    @patch('src.core.uninstaller.subprocess.Popen')
    def test_execute_uninstall_skips_leftover_scan_when_cancelled(self, mock_popen):
        mock_root = MagicMock()
        update_cb = MagicMock()
        complete_cb = MagicMock()
        mock_proc = MagicMock()
        mock_proc.wait.return_value = 1
        mock_popen.return_value = mock_proc

        manager = UninstallManager(mock_root, update_callback=update_cb, on_complete_callback=complete_cb)
        with patch.object(manager, '_wait_for_registry_removal', return_value=False):
            manager._execute_uninstall('Demo App', 'msiexec.exe /X{1234}', app_info={'name': 'Demo App', 'registry_path': r'HKLM\SOFTWARE\Demo'})

        scheduled = [call.args[1] for call in mock_root.after.call_args_list]
        self.assertIn(update_cb, scheduled)
        self.assertNotIn(complete_cb, scheduled)

    def test_load_config_does_not_rewrite_complete_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            with patch.object(config_module, 'get_user_data_dir', return_value=tmp_path):
                config_module.create_default_config()
                cfg_path = config_module.get_config_path()
                with patch.object(config_module, 'save_config') as mock_save:
                    loaded = config_module.load_config()
                    mock_save.assert_not_called()
                self.assertEqual(loaded.get('UI', 'theme'), 'dark')
                self.assertTrue(cfg_path.exists())

    def test_cleanup_old_logs_enforces_max_log_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            logs_dir = Path(tmpdir)
            for i in range(5):
                p = logs_dir / f'uninsta_20250101_00000{i}.log'
                p.write_text('log', encoding='utf-8')
                os.utime(p, (time.time() + i, time.time() + i))

            _cleanup_old_logs(logs_dir, max_log_files=2)
            remaining = sorted(p.name for p in logs_dir.glob('uninsta_*.log'))
            self.assertEqual(remaining, ['uninsta_20250101_000003.log', 'uninsta_20250101_000004.log'])


if __name__ == '__main__':
    unittest.main()
