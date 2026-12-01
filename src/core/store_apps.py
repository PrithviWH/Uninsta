# src/core/store_apps.py
import json
import logging
import subprocess

logger = logging.getLogger('uninsta.store')

_PS_QUERY_STORE_APPS = r"""
$apps = Get-AppxPackage | Where-Object {
    -not $_.IsFramework -and -not $_.NonRemovable -and $_.SignatureKind -eq 'Store'
} | ForEach-Object {
    $manifest = Get-AppxPackageManifest $_ -ErrorAction SilentlyContinue
    $displayName = $manifest.Package.Properties.DisplayName
    if (-not $displayName -or $displayName -like 'ms-resource:*') {
        $displayName = $_.Name
    }
    $pubDisplay = $manifest.Package.Properties.PublisherDisplayName
    if (-not $pubDisplay -or $pubDisplay -like 'ms-resource:*') {
        $pubDisplay = $_.Publisher
    }
    [PSCustomObject]@{
        Name            = [string]$displayName
        PackageName     = [string]$_.Name
        PackageFullName = [string]$_.PackageFullName
        Publisher       = [string]$pubDisplay
        Version         = [string]$_.Version
        InstallLocation = [string]$_.InstallLocation
    }
}
@($apps) | ConvertTo-Json -Compress
""".strip()


def parse_store_apps_json(raw_json: str) -> list[dict]:
    """Parse PowerShell ConvertTo-Json output into normalized app metadata dicts."""
    if not raw_json or not raw_json.strip():
        return []
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError:
        return []

    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []

    apps = []
    seen = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("Name") or item.get("PackageName") or "").strip()
        pkg_full = str(item.get("PackageFullName") or "").strip()
        if not name or not pkg_full:
            continue
        if pkg_full in seen:
            continue
        seen.add(pkg_full)

        apps.append({
            "name": name,
            "uninstall_cmd": (
                f'powershell -NoProfile -ExecutionPolicy Bypass -Command '
                f'"Remove-AppxPackage -Package \'{pkg_full}\'"'
            ),
            "version": str(item.get("Version") or "").strip(),
            "publisher": str(item.get("Publisher") or "").strip(),
            "install_date": "",
            "install_date_display": "",
            "estimated_size_kb": 0,
            "size_display": "Store App",
            "install_location": str(item.get("InstallLocation") or "").strip(),
            "website": "",
            "is_32bit": False,
            "registry_path": "",
            "source": "store",
            "package_full_name": pkg_full,
        })

    return sorted(apps, key=lambda a: a["name"].lower())


def get_microsoft_store_apps() -> list[dict]:
    """
    Query Microsoft Store (AppX/MSIX) applications installed for the current user.
    """
    try:
        output = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                _PS_QUERY_STORE_APPS,
            ],
            text=True,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=20,
        )
        return parse_store_apps_json(output)
    except Exception as e:
        logger.error(f"Failed to query Microsoft Store apps: {e}")
        return []
