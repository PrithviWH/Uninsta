# src/core/uninstaller.py
import logging
import os
import queue
import shlex
import shutil
import subprocess
import threading
import time
from tkinter import messagebox
import winreg

logger = logging.getLogger('uninsta.uninstaller')

COMMON_WINDOWS_EXES = {
    'msiexec.exe',
    'msiexec',
    'rundll32.exe',
    'rundll32',
    'cmd.exe',
    'cmd',
    'powershell.exe',
    'powershell',
}


def parse_uninstall_command(uninstall_cmd: str) -> list[str]:
    """
    Parse a Windows uninstall command string without corrupting backslashes.
    """
    parts = shlex.split(uninstall_cmd, posix=False)
    cleaned = []
    for part in parts:
        if len(part) >= 2 and part[0] == part[-1] and part[0] in ('"', "'"):
            cleaned.append(part[1:-1])
        else:
            cleaned.append(part)
    return cleaned


class UninstallManager:
    """
    Manages application uninstallation in a background worker thread
    to keep the UI responsive.
    """

    def __init__(self, root, update_callback=None, on_complete_callback=None):
        self.root = root
        self.update_callback = update_callback
        self.on_complete_callback = on_complete_callback
        self.queue = queue.Queue()
        self.thread = None
        self.running = False

    def start_worker(self):
        """Start the worker thread if it's not already running."""
        if self.thread is None or not self.thread.is_alive():
            self.running = True
            self.thread = threading.Thread(target=self._worker_thread, daemon=True)
            self.thread.start()

    def _worker_thread(self):
        """Process uninstallation requests from the queue."""
        while self.running:
            try:
                task = self.queue.get(timeout=1.0)
                if task is None:
                    self.queue.task_done()
                    break

                if len(task) == 3:
                    app_name, uninstall_cmd, app_info = task
                else:
                    app_name, uninstall_cmd = task
                    app_info = None
                try:
                    self._execute_uninstall(app_name, uninstall_cmd, app_info)
                finally:
                    self.queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error in uninstall worker thread: {e}", exc_info=True)

    def stop_worker(self):
        """Stop the worker thread gracefully."""
        self.running = False
        if self.thread and self.thread.is_alive():
            self.queue.put(None)
            self.thread.join(2.0)

    def uninstall_app(self, app_name, uninstall_cmd, app_info=None):
        """Queue an application for uninstallation."""
        self.queue.put((app_name, uninstall_cmd, app_info))
        self.start_worker()

    def _notify_status(self, message, status_type="info"):
        """Schedule a status update on the Tk main thread."""
        self.root.after(0, lambda m=message, t=status_type: self._update_status(m, t))

    def _execute_uninstall(self, app_name, uninstall_cmd, app_info=None):
        """Execute the uninstallation command and wait for completion."""
        try:
            self._notify_status(
                f"Uninstalling {app_name}... Please wait for any prompts that may appear.",
                "info",
            )

            creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            use_shell = False
            command_parts = None

            try:
                command_parts = parse_uninstall_command(uninstall_cmd)
            except ValueError:
                use_shell = True

            if not use_shell and command_parts:
                exe_token = command_parts[0]
                exe_name = os.path.basename(exe_token).lower()

                if (
                    exe_name not in COMMON_WINDOWS_EXES
                    and not os.path.exists(exe_token)
                    and not shutil.which(exe_token)
                ):
                    logger.warning(f"Executable for '{app_name}' not found: {exe_token}")
                    self.root.after(
                        0,
                        lambda n=app_name, x=exe_token: messagebox.showerror(
                            "Error", f"Executable for '{n}' not found: {x}"
                        ),
                    )
                    self._notify_status(f"Uninstaller not found for {app_name}.", "error")
                    return

                if exe_name in COMMON_WINDOWS_EXES or any(arg.startswith('/') for arg in command_parts[1:]):
                    use_shell = True

            if use_shell:
                process = subprocess.Popen(uninstall_cmd, shell=True, creationflags=creation_flags)
            else:
                try:
                    process = subprocess.Popen(command_parts, creationflags=creation_flags)
                except OSError:
                    process = subprocess.Popen(uninstall_cmd, shell=True, creationflags=creation_flags)

            return_code = process.wait()
            uninstall_completed = return_code == 0

            if app_info and app_info.get("registry_path"):
                wait_limit = 120 if return_code == 0 else 3
                uninstall_completed = self._wait_for_registry_removal(
                    app_info["registry_path"], max_wait_seconds=wait_limit
                )

            if not uninstall_completed:
                logger.info(f"Uninstallation for '{app_name}' cancelled or incomplete (exit={return_code})")
                self._notify_status(
                    f"Uninstallation of {app_name} was cancelled or did not complete.",
                    "warning",
                )
                if self.update_callback:
                    self.root.after(0, self.update_callback)
                return

            self._notify_status(f"Finished uninstalling {app_name}.", "success")

            if self.on_complete_callback and app_info is not None:
                self.root.after(0, lambda info=app_info, rc=return_code: self.on_complete_callback(info, rc))
            elif self.update_callback:
                self.root.after(0, self.update_callback)

        except Exception as e:
            logger.error(f"Failed to launch uninstaller for {app_name}: {e}", exc_info=True)
            self.root.after(
                0,
                lambda n=app_name, err=e: messagebox.showerror(
                    "Error", f"Failed to launch uninstaller for {n}: {err}"
                ),
            )
            self._notify_status(f"Failed to uninstall {app_name}.", "error")

    def _wait_for_registry_removal(self, registry_path: str, max_wait_seconds: int = 120) -> bool:
        """
        Wait until the app's Uninstall registry key is removed by the uninstaller.
        Returns True if the key was removed, or False if it still exists on timeout.
        """
        if "\\" not in registry_path:
            return True
        root_name, subkey_path = registry_path.split("\\", 1)
        root_key = winreg.HKEY_LOCAL_MACHINE if root_name == "HKLM" else winreg.HKEY_CURRENT_USER
        deadline = time.monotonic() + max_wait_seconds

        while self.running and time.monotonic() < deadline:
            try:
                key = winreg.OpenKey(root_key, subkey_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
                winreg.CloseKey(key)
            except OSError:
                time.sleep(0.5)
                return True
            time.sleep(1.0)
        return False

    def _update_status(self, message, status_type="info"):
        """Update the status label (overridden by MainWindow)."""
        pass
