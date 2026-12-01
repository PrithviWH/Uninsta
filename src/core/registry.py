# src/core/registry.py
from datetime import datetime
import winreg

UNINSTALL_KEYS = [
    (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", False),
    (r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", True),
]


def _query_value(key, name, default=None):
    """Safely query a registry value, returning default if missing."""
    try:
        value, _ = winreg.QueryValueEx(key, name)
        return value
    except (FileNotFoundError, OSError):
        return default


def format_size(size_kb) -> str:
    """Format an EstimatedSize (in KB) into a human-readable string like '31.0 GB' or '797 MB'."""
    if not isinstance(size_kb, (int, float)) or size_kb <= 0:
        return ""
    if size_kb >= 1024 * 1024:
        gb = size_kb / (1024 * 1024)
        return f"{gb:.1f} GB" if gb >= 10 else f"{gb:.2f} GB"
    if size_kb >= 1024:
        return f"{round(size_kb / 1024)} MB"
    return f"{int(size_kb)} KB"


def format_install_date(raw_date: str) -> str:
    """Format a Windows YYYYMMDD InstallDate string into 'Nov 23, 2026'."""
    if not raw_date or not isinstance(raw_date, str):
        return ""
    cleaned = raw_date.strip()
    if len(cleaned) == 8 and cleaned.isdigit():
        try:
            dt = datetime.strptime(cleaned, "%Y%m%d")
            return dt.strftime("%b %d, %Y")
        except ValueError:
            return ""
    return ""


def get_installed_apps_detailed():
    """
    Retrieve installed applications with metadata from the Windows registry.

    Returns:
        list[dict]: Sorted, deduplicated list of application metadata dicts.
    """
    apps = []

    for root_key in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        root_name = "HKLM" if root_key == winreg.HKEY_LOCAL_MACHINE else "HKCU"
        for key_path, is_32bit in UNINSTALL_KEYS:
            reg_key = None
            try:
                reg_key = winreg.OpenKey(
                    root_key, key_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY
                )
                subkey_count = winreg.QueryInfoKey(reg_key)[0]

                for i in range(subkey_count):
                    app_key = None
                    try:
                        sub_key_name = winreg.EnumKey(reg_key, i)
                        sub_key_path = f"{key_path}\\{sub_key_name}"
                        app_key = winreg.OpenKey(
                            root_key,
                            sub_key_path,
                            0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
                        )

                        display_name = _query_value(app_key, "DisplayName")
                        if not isinstance(display_name, str) or not display_name.strip():
                            continue

                        uninstall_string = _query_value(app_key, "UninstallString")
                        if not isinstance(uninstall_string, str) or not uninstall_string.strip():
                            continue

                        system_component = _query_value(app_key, "SystemComponent", 0)
                        parent_key_name = _query_value(app_key, "ParentKeyName")
                        if system_component == 1 or parent_key_name:
                            continue

                        raw_size = _query_value(app_key, "EstimatedSize", 0)
                        size_kb = int(raw_size) if isinstance(raw_size, (int, float)) and raw_size > 0 else 0
                        raw_date = str(_query_value(app_key, "InstallDate", "") or "").strip()
                        website = (
                            _query_value(app_key, "URLInfoAbout")
                            or _query_value(app_key, "HelpLink")
                            or ""
                        )

                        apps.append({
                            "name": display_name.strip(),
                            "uninstall_cmd": uninstall_string.strip(),
                            "quiet_uninstall_cmd": (_query_value(app_key, "QuietUninstallString") or "").strip(),
                            "version": str(_query_value(app_key, "DisplayVersion", "") or "").strip(),
                            "publisher": str(_query_value(app_key, "Publisher", "") or "").strip(),
                            "install_date": raw_date,
                            "install_date_display": format_install_date(raw_date),
                            "estimated_size_kb": size_kb,
                            "size_display": format_size(size_kb),
                            "install_location": str(_query_value(app_key, "InstallLocation", "") or "").strip(),
                            "display_icon": str(_query_value(app_key, "DisplayIcon", "") or "").strip(),
                            "website": str(website).strip(),
                            "is_32bit": is_32bit,
                            "registry_path": f"{root_name}\\{sub_key_path}",
                        })
                    except OSError:
                        continue
                    finally:
                        if app_key is not None:
                            try:
                                winreg.CloseKey(app_key)
                            except OSError:
                                pass
            except OSError:
                continue
            finally:
                if reg_key is not None:
                    try:
                        winreg.CloseKey(reg_key)
                    except OSError:
                        pass

    unique_apps = []
    seen = set()
    for app in sorted(apps, key=lambda item: item["name"].lower()):
        dedup_key = (app["name"].lower(), app["version"].lower())
        if dedup_key not in seen:
            seen.add(dedup_key)
            unique_apps.append(app)

    return unique_apps


def remove_registry_entry(registry_path: str) -> bool:
    """
    Delete an application's uninstall registry subkey.

    Args:
        registry_path: Path prefixed with 'HKLM\\' or 'HKCU\\'.
    """
    if not registry_path or "\\" not in registry_path:
        return False
    root_name, subkey_path = registry_path.split("\\", 1)
    root_map = {
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKCU": winreg.HKEY_CURRENT_USER,
    }
    root_key = root_map.get(root_name)
    if root_key is None:
        return False

    try:
        winreg.DeleteKeyEx(root_key, subkey_path, winreg.KEY_WOW64_64KEY, 0)
        return True
    except AttributeError:
        winreg.DeleteKey(root_key, subkey_path)
        return True
    except OSError:
        return False


def get_installed_apps():
    """
    Retrieve a list of installed applications with their uninstall commands.

    Returns:
        list[tuple[str, str]]: Sorted list of (app_name, uninstall_command) tuples.
    """
    unique_apps = []
    seen_names = set()
    for app in get_installed_apps_detailed():
        if app["name"] not in seen_names:
            seen_names.add(app["name"])
            unique_apps.append((app["name"], app["uninstall_cmd"]))
    return unique_apps


def remove_registry_entry(registry_path: str) -> bool:
    """
    Delete an application's uninstall registry subkey.

    Args:
        registry_path: Path prefixed with 'HKLM\\' or 'HKCU\\'.
    """
    if not registry_path or "\\" not in registry_path:
        return False
    root_name, subkey_path = registry_path.split("\\", 1)
    root_map = {
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKCU": winreg.HKEY_CURRENT_USER,
    }
    root_key = root_map.get(root_name)
    if root_key is None:
        return False

    try:
        winreg.DeleteKeyEx(root_key, subkey_path, winreg.KEY_WOW64_64KEY, 0)
        return True
    except AttributeError:
        winreg.DeleteKey(root_key, subkey_path)
        return True
    except OSError:
        return False
