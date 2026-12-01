# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['installer\\setup.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('dist\\Uninsta.exe', '.'),
        ('icon.ico', '.'),
        ('assets\\logo_24.png', 'assets'),
        ('assets\\logo_40.png', 'assets'),
        ('assets\\logo_64.png', 'assets'),
    ],
    hiddenimports=[],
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
    name='Uninsta_Setup',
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
