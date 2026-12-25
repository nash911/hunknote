# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for building hunknote standalone binary.

Usage:
    pyinstaller hunknote.spec
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_submodules,
    copy_metadata,
)

# Get the project root
project_root = Path(SPECPATH)
sys.path.insert(0, str(project_root))  # so collect_submodules finds hunknote

# litellm reads JSON files (model info, headers) from its package directory.
# Its proxy server assets are not used by hunknote.
litellm_datas = collect_data_files(
    'litellm', includes=['**/*.json'], excludes=['proxy/**']
)

a = Analysis(
    ['hunknote/__main__.py'],
    pathex=[str(project_root)],
    binaries=[],
    datas=litellm_datas + copy_metadata('hunknote'),  # metadata: --version
    hiddenimports=[
        # Core hunknote modules
        *collect_submodules('hunknote'),
        # LLM calls (all providers go through litellm)
        'litellm',
        'tiktoken_ext.openai_public',  # found by tiktoken as a plugin
        # Dependencies
        'typer',
        'click',
        'pydantic',
        'pydantic_core',
        'dotenv',
        'yaml',
        'httpx',
        'httpcore',
        'anyio',
        'sniffio',
        'certifi',
        'idna',
        'charset_normalizer',
        'urllib3',
        'requests',
        # Keyring and backends
        'keyring',
        'keyring.backends',
        'keyring.backend',
        'secretstorage',
        'jeepney',
        'jaraco',
        'jaraco.classes',
        'jaraco.context',
        'jaraco.functools',
        # Encoding support
        'encodings',
        'codecs',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude test modules
        'pytest',
        'pytest_mock',
        '_pytest',
        # Exclude development tools
        'pip',
        'setuptools',
        'wheel',
        # Only used by eval/
        'sklearn',
        'scipy',
        'numpy',
        # Exclude unnecessary stdlib
        # (keep xml.etree: litellm imports it)
        'tkinter',
    ],
    noarchive=False,
    optimize=2,
)

pyz = PYZ(
    a.pure,
    a.zipped_data,
    cipher=None,
)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='hunknote',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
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

