# src/core/leftovers.py
import os
from pathlib import Path
import re
import shutil
import winreg

PROTECTED_NAMES = {
    "",
    "windows",
    "system32",
    "syswow64",
    "program files",
    "program files (x86)",
    "programdata",
    "common files",
    "users",
    "appdata",
    "local",
    "roaming",
    "programs",
    "microsoft",
    "temp",
    "tmp",
}

_STRIP_TAGS_RE = re.compile(r"\((32-bit|64-bit|x86|x64|user)\)", re.IGNORECASE)
_VERSION_RE = re.compile(r"\s+v?\d+(?:\.\d+){1,3}.*$", re.IGNORECASE)


def normalize_app_name(name: str) -> str:
    """Strip architecture tags and trailing version numbers to get the core app name."""
    if not name:
        return ""
    cleaned = _STRIP_TAGS_RE.sub("", name).strip()
    cleaned = _VERSION_RE.sub("", cleaned).strip(" -_")
    return cleaned


def is_safe_path(path: str) -> bool:
    """
    Return True only if path is a specific non-root, non-system directory/file
    safe to consider as a leftover trace.
    """
    if not path:
        return False
    try:
        resolved = Path(path).resolve()
    except OSError:
        return False

    if len(resolved.parts) <= 2:  # e.g. C:\ or C:\Program Files
        return False

    if resolved.name.lower() in PROTECTED_NAMES:
        return False

    system_roots = {
        os.environ.get("SystemRoot", r"C:\Windows").lower(),
        os.environ.get("ProgramFiles", r"C:\Program Files").lower(),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)").lower(),
        os.environ.get("ProgramData", r"C:\ProgramData").lower(),
        os.environ.get("LOCALAPPDATA", "").lower(),
        os.environ.get("APPDATA", "").lower(),
    }
    if str(resolved).lower() in system_roots:
        return False

    return True


def _name_matches(candidate_name: str, core_name: str) -> bool:
    """Check whether a folder or registry key name strongly matches core_name."""
    cand = candidate_name.strip().lower()
    core = core_name.strip().lower()
    if len(core) < 3 or cand in PROTECTED_NAMES:
        return False
    if cand == core:
        return True
    if len(core) >= 4 and (core in cand or (len(cand) >= 4 and cand in core)):
        return True
    return False


def _scan_base_dirs(core_name: str, publisher: str) -> list[str]:
    """Scan standard Windows install, AppData, and Start Menu directories for leftover folders."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    roaming_app_data = os.environ.get("APPDATA", "")
    program_data = os.environ.get("ProgramData", "")
    base_dirs = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        program_data,
        local_app_data,
        roaming_app_data,
        os.path.join(local_app_data, "Programs") if local_app_data else None,
        os.path.join(roaming_app_data, "Microsoft", "Windows", "Start Menu", "Programs") if roaming_app_data else None,
        os.path.join(program_data, "Microsoft", "Windows", "Start Menu", "Programs") if program_data else None,
    ]
    found = []
    seen = set()

    for base in base_dirs:
        if not base or not os.path.isdir(base):
            continue
        try:
            with os.scandir(base) as entries:
                for entry in entries:
                    if not entry.is_dir(follow_symlinks=False):
                        continue
                    if _name_matches(entry.name, core_name) and is_safe_path(entry.path):
                        norm = os.path.normcase(entry.path)
                        if norm not in seen:
                            seen.add(norm)
                            found.append(entry.path)
                    elif publisher and _name_matches(entry.name, publisher):
                        # Check 1 level inside Publisher folder (e.g. AppData\Local\Publisher\AppName)
                        try:
                            with os.scandir(entry.path) as sub_entries:
                                for sub in sub_entries:
                                    if sub.is_dir(follow_symlinks=False) and _name_matches(sub.name, core_name) and is_safe_path(sub.path):
                                        norm = os.path.normcase(sub.path)
                                        if norm not in seen:
                                            seen.add(norm)
                                            found.append(sub.path)
                        except OSError:
                            continue
        except OSError:
            continue

    return found


def _registry_key_exists(root_key, subkey_path: str) -> bool:
    try:
        key = winreg.OpenKey(root_key, subkey_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
        winreg.CloseKey(key)
        return True
    except OSError:
        return False


def _scan_registry_traces(core_name: str, publisher: str, uninstall_reg_path: str) -> list[str]:
    """Scan HKCU/HKLM Software keys and the uninstall key itself for leftovers."""
    found = []
    seen = set()

    if uninstall_reg_path and "\\" in uninstall_reg_path:
        root_name, sub_path = uninstall_reg_path.split("\\", 1)
        root_key = winreg.HKEY_LOCAL_MACHINE if root_name == "HKLM" else winreg.HKEY_CURRENT_USER
        if _registry_key_exists(root_key, sub_path):
            seen.add(uninstall_reg_path.lower())
            found.append(uninstall_reg_path)

    if len(core_name) < 3:
        return found

    roots = [
        ("HKCU", winreg.HKEY_CURRENT_USER, [r"Software"]),
        ("HKLM", winreg.HKEY_LOCAL_MACHINE, [r"SOFTWARE", r"SOFTWARE\WOW6432Node"]),
    ]

    for root_name, root_key, bases in roots:
        for base in bases:
            candidate_subkeys = [f"{base}\\{core_name}"]
            if publisher and publisher.lower() not in PROTECTED_NAMES:
                candidate_subkeys.append(f"{base}\\{publisher}\\{core_name}")

            for subkey in candidate_subkeys:
                full = f"{root_name}\\{subkey}"
                if full.lower() not in seen and _registry_key_exists(root_key, subkey):
                    seen.add(full.lower())
                    found.append(full)

    return found


def _extract_dir_from_uninstall_cmd(uninstall_cmd: str) -> str:
    """Extract parent folder from a quoted or unquoted uninstall executable path."""
    if not uninstall_cmd:
        return ""
    cmd = uninstall_cmd.strip()
    if cmd.startswith('"'):
        end = cmd.find('"', 1)
        exe_path = cmd[1:end] if end != -1 else cmd.strip('"')
    else:
        exe_path = cmd.split()[0]
    if os.path.sep in exe_path:
        parent = os.path.dirname(exe_path)
        if os.path.basename(parent).lower() not in ("system32", "syswow64", "windows"):
            return parent
    return ""


def find_leftover_traces(app_info: dict) -> dict:
    """
    Scan filesystem and Windows Registry for leftover traces of an uninstalled app.

    Returns:
        dict: {"paths": list[str], "registry_keys": list[str]}
    """
    app_name = app_info.get("name", "")
    core_name = normalize_app_name(app_name)
    publisher = normalize_app_name(app_info.get("publisher", ""))
    install_loc = app_info.get("install_location", "")
    cmd_dir = _extract_dir_from_uninstall_cmd(app_info.get("uninstall_cmd", ""))
    reg_path = app_info.get("registry_path", "")

    paths = []
    seen_paths = set()

    for candidate_dir in (install_loc, cmd_dir):
        if candidate_dir and os.path.exists(candidate_dir) and is_safe_path(candidate_dir):
            norm = os.path.normcase(candidate_dir)
            if norm not in seen_paths:
                seen_paths.add(norm)
                paths.append(candidate_dir)

    for p in _scan_base_dirs(core_name, publisher):
        norm = os.path.normcase(p)
        if norm not in seen_paths:
            seen_paths.add(norm)
            paths.append(p)

    registry_keys = _scan_registry_traces(core_name, publisher, reg_path)
    return {"paths": paths, "registry_keys": registry_keys}


def _delete_registry_tree(root_key, subkey_path: str):
    """Recursively delete a registry key and all its subkeys."""
    with winreg.OpenKey(
        root_key,
        subkey_path,
        0,
        winreg.KEY_READ | winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY,
    ) as key:
        while True:
            try:
                child = winreg.EnumKey(key, 0)
                _delete_registry_tree(root_key, f"{subkey_path}\\{child}")
            except OSError:
                break
    try:
        winreg.DeleteKeyEx(root_key, subkey_path, winreg.KEY_WOW64_64KEY, 0)
    except AttributeError:
        winreg.DeleteKey(root_key, subkey_path)


def delete_leftover_traces(paths: list[str], registry_keys: list[str]) -> dict:
    """
    Delete the specified filesystem paths and registry keys.

    Returns:
        dict: {"deleted_paths": int, "deleted_keys": int, "failed": list[str]}
    """
    deleted_paths = 0
    deleted_keys = 0
    failed = []

    for path in paths:
        if not is_safe_path(path):
            failed.append(path)
            continue
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
                deleted_paths += 1
            elif os.path.isfile(path):
                os.remove(path)
                deleted_paths += 1
        except OSError:
            failed.append(path)

    for full_key in registry_keys:
        if "\\" not in full_key:
            failed.append(full_key)
            continue
        root_name, sub_path = full_key.split("\\", 1)
        root_key = winreg.HKEY_LOCAL_MACHINE if root_name == "HKLM" else winreg.HKEY_CURRENT_USER
        try:
            _delete_registry_tree(root_key, sub_path)
            deleted_keys += 1
        except OSError:
            failed.append(full_key)

    return {
        "deleted_paths": deleted_paths,
        "deleted_keys": deleted_keys,
        "failed": failed,
    }
