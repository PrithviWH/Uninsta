# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],  # Updated to use main.py as the entry point
    pathex=[],
    binaries=[],
    datas=[
        ('icon.ico', '.'),
        ('logo.png', '.'),
        ('assets', 'assets'),
        ('config.ini', '.'),
        ('locale', 'locale'),  # Include localization files
    ],
    hiddenimports=[
        'src.core.registry',
        'src.core.uninstaller',
        'src.core.leftovers',
        'src.core.store_apps',
        'src.core.icon_extractor',
        'src.ui.components',
        'src.ui.main_window',
        'src.ui.about_dialog',
        'src.ui.leftover_dialog',
        'src.ui.keyboard_shortcuts',
        'src.utils.config',
        'src.utils.logger',
        'src.utils.version',
        'src.utils.localization',
        'src.utils.accessibility',
        'src.utils.paths',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Uninsta',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',
)
