# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

root = Path(SPECPATH)
a = Analysis(
    [str(root / 'main.py')],
    pathex=[str(root)],
    datas=[
        (str(root / 'LICENSE'), '.'),
        (str(root / 'THIRD_PARTY.md'), '.'),
        (str(root / 'scripts' / '*.py'), 'scripts'),
        (str(root / 'resources' / '*.svg'), 'resources'),
        (str(root / 'resources' / 'icon.ico'), 'resources'),
        (str(root / 'config' / 'device_profiles.json'), 'config'),
    ],
)

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='main',
    console=False,
    contents_directory='.',
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name='main', upx=False)

if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='SC IPMI Tool.app',
        bundle_identifier='io.github.yuxi1989.sc-ipmi-tool',
        info_plist={'CFBundleShortVersionString': '0.21', 'CFBundleVersion': '0.21'},
    )
