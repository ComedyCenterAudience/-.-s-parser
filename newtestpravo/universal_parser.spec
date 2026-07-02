# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['universal_parser.py'],
    pathex=[],
    binaries=[],
    datas=[('msedgedriver.exe', '.')],
    hiddenimports=['selenium.webdriver.edge.options', 'selenium.webdriver.edge.service', 'selenium.webdriver.edge.webdriver'],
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
    name='universal_parser',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
