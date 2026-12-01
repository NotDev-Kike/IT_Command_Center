# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/josep/Desktop/IT_Command_Center/servidores/main.py'],
    pathex=['C:/Users/josep/Desktop/IT_Command_Center'],
    binaries=[('C:/Python315/abi3t-compat/python3t.dll', 'cryptography/hazmat/bindings')],
    datas=[],
    hiddenimports=['database'],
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
    name='IT_Command_Center',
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
    version='C:/Users/josep/AppData/Local/Temp/0b628460-be86-4a53-b127-a38ba8ac6226',
)
