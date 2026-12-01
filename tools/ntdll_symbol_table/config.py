"""Paths, constants and fallback signatures for the ntdll symbol tooling."""

# Standard library
from __future__ import annotations

import os
from pathlib import Path


SYMBOL_SERVER: str = "https://msdl.microsoft.com/download/symbols"
WINBINDEX_URL: str = "https://winbindex.m417z.com/data/by_filename_compressed/ntdll.dll.json.gz"
DEFAULT_DBGHELP_DIR: Path = Path(r"C:\Program Files (x86)\Windows Kits\10\Debuggers\x64")
REPO_ROOT: Path = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT: Path = REPO_ROOT / "src" / "injector" / "manualmap" / "NtdllSymbolTable.h"
DEFAULT_WORK_DIR: Path = Path(os.environ.get("TEMP", ".")) / "wowsdk-ntdll-symbols"
DEFAULT_NTDLL: Path = Path(r"C:\Windows\SysWOW64\ntdll.dll")

MACHINE_I386: int = 0x14C
DEBUG_TYPE_CODEVIEW: int = 2
DEBUG_DIRECTORY_INDEX: int = 6
SYMOPT_UNDNAME: int = 0x2
SYMOPT_DEFERRED_LOADS: int = 0x4
SYMOPT_EXACT_SYMBOLS: int = 0x400
SYMOPT_FAIL_CRITICAL_ERRORS: int = 0x200
MODULE_BASE: int = 0x10000000

TLS_SYMBOL: str = "LdrpHandleTlsData"
INVERTED_SYMBOL: str = "RtlInsertInvertedFunctionTable"

SIGNATURES: list[tuple[str, bytes]] = [
    ("inverted-modern", bytes([0x53, 0x56, 0x57, 0x8D, 0x45, 0xF8, 0x8B, 0xFA])),
    ("inverted-win81", bytes([0x53, 0x56, 0x57, 0x8B, 0xDA, 0x8B, 0xF9, 0x50])),
    ("inverted-legacy", bytes([0x8B, 0xFF, 0x55, 0x8B, 0xEC, 0x51, 0x51, 0x53, 0x57, 0x8B, 0x7D, 0x08, 0x8D])),
    ("tls", bytes([0x33, 0xF6, 0x85, 0xC0, 0x79, 0x03])),
    ("tls-rs4", bytes([0x8B, 0xC1, 0x8D, 0x4D, 0xAC, 0x51])),
    ("tls-rs3", bytes([0x8B, 0xC1, 0x8D, 0x4D, 0xBC, 0x51])),
]
