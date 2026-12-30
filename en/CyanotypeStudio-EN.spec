# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks.tcl_tk import tcltk_info

if not tcltk_info.available:
    raise SystemExit('Tcl/Tk unavailable. Check TCL_LIBRARY and TK_LIBRARY before building.')


a = Analysis(
    ['studio.py'],
    pathex=['..'],
    binaries=[],
    datas=[('../blue.ico', '.'), ('../reference.png', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy', 'pandas', 'IPython', 'pytest', 'setuptools', 'PIL.ImageQt', 'PyQt5', 'wx'],
    noarchive=False,
    optimize=0,
)
if 'tkinter' not in {entry[0] for entry in a.pure}:
    raise SystemExit('Missing tkinter in the application archive.')
resources={entry[0].replace('\\','/') for entry in a.datas}
if not {'_tcl_data/init.tcl','_tk_data/tk.tcl'} <= resources:
    raise SystemExit('Missing Tcl/Tk data files.')
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='CyanotypeStudio-EN',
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
    icon=['../blue.ico'],
)
