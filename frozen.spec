import glob
import os
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules, collect_data_files
from ansys.aedt.core import is_linux

block_cipher = None

# path where this file is located
try:
    THIS_PATH = os.path.dirname(__file__)
except NameError:
    THIS_PATH = os.getcwd()

OUT_PATH = 'ansys_pyetk'
APP_NAME = 'ansys_pyetk' if is_linux else 'Electronic Transformer Toolkit'
SRC_PATH = 'src/ansys/aedt/toolkits/electronic_transformer'

CODE_PATH = os.path.join(THIS_PATH, SRC_PATH)
INSTALLER_PATH = os.path.join(THIS_PATH, 'installer')
ASSETS_PATH = os.path.join(INSTALLER_PATH, 'assets')
ICON_FILE = os.path.join(ASSETS_PATH, 'splash_icon.ico')

# consider testing paths
main_py = os.path.join(CODE_PATH, 'run_toolkit.py')

if not os.path.isfile(main_py):
    raise FileNotFoundError(f'Unable to locate main entrypoint at {main_py}')

added_files = [
    (os.path.join(ASSETS_PATH, 'template.png'), 'assets'),
    (os.path.join(ASSETS_PATH, 'splash_icon.ico'), 'assets'),
    (os.path.join(INSTALLER_PATH, 'VERSION'), '.'),
]

if is_linux:
    added_files +=[(os.path.join(ASSETS_PATH, 'scripts'), 'assets')]

added_files += collect_data_files('rfc3987_syntax', includes=['**/*'])

# Package example json files with installation
example_dir = os.path.join("tests/backend/json_files")
added_files += [(os.path.join(example_dir, "*.json"), "examples")]

hidden = [
    'ansys.aedt.toolkits.electronic_transformer.backend.run_backend',
    'ansys.aedt.toolkits.electronic_transformer.ui.run_frontend',
]

# PyETK uses Maxwell 3D; PyAEDT's EDB and Siwave adapters are not used.
a = Analysis([main_py],
             pathex=[],
             binaries=[],
             datas=added_files,
             hiddenimports=hidden,
             hookspath=['installer/hooks'],
             runtime_hooks=[],
             excludes=['pyedb', 'ansys.api.edb', 'ansys.edb.core'],
             win_no_prefer_redirects=False,
             win_private_assemblies=False,
             cipher=block_cipher,
             noarchive=False)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(pyz,
          a.scripts,
          [],
          exclude_binaries=True,
          name=APP_NAME,
          debug=False,
          bootloader_ignore_signals=False,
          strip=False,
          upx=True,
          console=False,
          icon=ICON_FILE)

coll = COLLECT(exe,
               a.binaries,
               a.zipfiles,
               a.datas,
               strip=False,
               upx=True,
               name=OUT_PATH)