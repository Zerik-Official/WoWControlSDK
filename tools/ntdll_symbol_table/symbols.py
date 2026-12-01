"""dbghelp wrapper that resolves private ntdll symbols from official PDBs."""

# Standard library
from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import os
import urllib.request
import uuid
from pathlib import Path
from typing import Optional

# Project imports
from .config import (
    MODULE_BASE,
    SYMBOL_SERVER,
    SYMOPT_DEFERRED_LOADS,
    SYMOPT_EXACT_SYMBOLS,
    SYMOPT_FAIL_CRITICAL_ERRORS,
    SYMOPT_UNDNAME,
)
from .model import CodeView


class SYMBOL_INFO(ctypes.Structure):
    """ctypes mirror of the dbghelp SYMBOL_INFO structure."""

    _fields_ = [
        ("SizeOfStruct", wintypes.ULONG),
        ("TypeIndex", wintypes.ULONG),
        ("Reserved", ctypes.c_uint64 * 2),
        ("Index", wintypes.ULONG),
        ("Size", wintypes.ULONG),
        ("ModBase", ctypes.c_uint64),
        ("Flags", wintypes.ULONG),
        ("Value", ctypes.c_uint64),
        ("Address", ctypes.c_uint64),
        ("Register", wintypes.ULONG),
        ("Scope", wintypes.ULONG),
        ("Tag", wintypes.ULONG),
        ("NameLen", wintypes.ULONG),
        ("MaxNameLen", wintypes.ULONG),
        ("Name", ctypes.c_char * 512),
    ]


class GUID(ctypes.Structure):
    """ctypes mirror of the Win32 GUID structure."""

    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class IMAGEHLP_MODULEW64(ctypes.Structure):
    """ctypes mirror of the dbghelp IMAGEHLP_MODULEW64 structure."""

    _fields_ = [
        ("SizeOfStruct", wintypes.DWORD),
        ("BaseOfImage", ctypes.c_uint64),
        ("ImageSize", wintypes.DWORD),
        ("TimeDateStamp", wintypes.DWORD),
        ("CheckSum", wintypes.DWORD),
        ("NumSyms", wintypes.DWORD),
        ("SymType", wintypes.DWORD),
        ("ModuleName", ctypes.c_wchar * 32),
        ("ImageName", ctypes.c_wchar * 256),
        ("LoadedImageName", ctypes.c_wchar * 256),
        ("LoadedPdbName", ctypes.c_wchar * 256),
        ("CVSig", wintypes.DWORD),
        ("CVData", ctypes.c_wchar * (260 * 3)),
        ("PdbSig", wintypes.DWORD),
        ("PdbSig70", GUID),
        ("PdbAge", wintypes.DWORD),
        ("PdbUnmatched", wintypes.BOOL),
        ("DbgUnmatched", wintypes.BOOL),
        ("LineNumbers", wintypes.BOOL),
        ("GlobalSymbols", wintypes.BOOL),
        ("TypeInfo", wintypes.BOOL),
        ("SourceIndexed", wintypes.BOOL),
        ("Publics", wintypes.BOOL),
        ("MachineType", wintypes.DWORD),
        ("Reserved", wintypes.DWORD),
    ]


class SymbolResolver:
    """Resolve ntdll symbols with dbghelp and a local symbol server cache."""

    def __init__(self, dbghelp_dir: Path, cache_dir: Path, offline: bool = False) -> None:
        """Initialize dbghelp against ``cache_dir`` and optionally the symbol server."""
        os.add_dll_directory(str(dbghelp_dir))
        self.dbghelp: ctypes.WinDLL = ctypes.WinDLL(str(dbghelp_dir / "dbghelp.dll"))
        self.process: wintypes.HANDLE = wintypes.HANDLE(0x5157)
        self.cache_dir: Path = cache_dir
        cache_dir.mkdir(parents=True, exist_ok=True)
        search: str = f"srv*{cache_dir}" if offline else f"srv*{cache_dir}*{SYMBOL_SERVER}"
        options: int = (
            SYMOPT_UNDNAME
            | SYMOPT_DEFERRED_LOADS
            | SYMOPT_EXACT_SYMBOLS
            | SYMOPT_FAIL_CRITICAL_ERRORS
        )
        self.dbghelp.SymSetOptions(options)
        self.dbghelp.SymInitialize.argtypes = [wintypes.HANDLE, ctypes.c_char_p, wintypes.BOOL]
        self.dbghelp.SymLoadModuleEx.restype = ctypes.c_uint64
        self.dbghelp.SymLoadModuleEx.argtypes = [
            wintypes.HANDLE, wintypes.HANDLE, ctypes.c_char_p, ctypes.c_char_p,
            ctypes.c_uint64, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ]
        self.dbghelp.SymUnloadModule64.argtypes = [wintypes.HANDLE, ctypes.c_uint64]
        self.dbghelp.SymFromName.argtypes = [wintypes.HANDLE, ctypes.c_char_p, ctypes.POINTER(SYMBOL_INFO)]
        self.dbghelp.SymFromAddr.argtypes = [
            wintypes.HANDLE, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(SYMBOL_INFO),
        ]
        self.dbghelp.SymGetModuleInfoW64.argtypes = [
            wintypes.HANDLE, ctypes.c_uint64, ctypes.POINTER(IMAGEHLP_MODULEW64)
        ]
        if not self.dbghelp.SymInitialize(self.process, search.encode(), False):
            raise OSError(ctypes.get_last_error(), "SymInitialize failed")

    def pdb_path(self, codeview: CodeView) -> Path:
        """Return the cache path where symsrv stores the PDB for ``codeview``."""
        return self.cache_dir / codeview.pdb_name / codeview.key / codeview.pdb_name

    def download_pdb(self, codeview: CodeView) -> Path:
        """Download the PDB into the symbol cache layout unless it is already there."""
        target: Path = self.pdb_path(codeview)
        if target.is_file() and target.stat().st_size > 0:
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        url: str = f"{SYMBOL_SERVER}/{codeview.pdb_name}/{codeview.key}/{codeview.pdb_name}"
        partial: Path = target.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as response, open(partial, "wb") as output:
            while chunk := response.read(1 << 20):
                output.write(chunk)
        partial.replace(target)
        return target

    def load(self, image_or_pdb: Path, size: int = 0) -> int:
        """Load a PE or PDB file at ``MODULE_BASE`` and return the module base."""
        base: int = self.dbghelp.SymLoadModuleEx(
            self.process, None, str(image_or_pdb).encode(), None, MODULE_BASE, size, None, 0,
        )
        if base == 0:
            raise OSError(ctypes.get_last_error(), f"SymLoadModuleEx failed for {image_or_pdb}")
        return base

    def unload(self, base: int) -> None:
        """Unload a module previously returned by :meth:`load`."""
        self.dbghelp.SymUnloadModule64(self.process, base)

    def loaded_identity(self, base: int) -> tuple[uuid.UUID, int]:
        """Return the GUID and Age of the PDB that dbghelp loaded for ``base``."""
        info: IMAGEHLP_MODULEW64 = IMAGEHLP_MODULEW64()
        info.SizeOfStruct = ctypes.sizeof(IMAGEHLP_MODULEW64)
        if not self.dbghelp.SymGetModuleInfoW64(self.process, base, ctypes.byref(info)):
            raise OSError(ctypes.get_last_error(), "SymGetModuleInfoW64 failed")
        return uuid.UUID(bytes_le=bytes(info.PdbSig70)), info.PdbAge

    def verify(self, base: int, codeview: CodeView) -> None:
        """Raise if the loaded PDB does not have the GUID and Age of ``codeview``."""
        guid, age = self.loaded_identity(base)
        if guid != codeview.guid or age != codeview.age:
            raise ValueError(f"PDB mismatch: expected {codeview.key}, loaded {guid.hex.upper()}{age:X}")

    def rva_of(self, base: int, name: str) -> Optional[int]:
        """Return the RVA of ``name`` in the module at ``base`` or ``None``."""
        info: SYMBOL_INFO = SYMBOL_INFO()
        info.SizeOfStruct = 88
        info.MaxNameLen = 500
        if not self.dbghelp.SymFromName(self.process, name.encode(), ctypes.byref(info)):
            return None
        if info.ModBase != base:
            return None
        return info.Address - base

    def name_of(self, base: int, rva: int) -> Optional[tuple[str, int]]:
        """Return the symbol containing ``rva`` and the displacement into it."""
        info: SYMBOL_INFO = SYMBOL_INFO()
        info.SizeOfStruct = 88
        info.MaxNameLen = 500
        displacement: ctypes.c_uint64 = ctypes.c_uint64()
        if not self.dbghelp.SymFromAddr(self.process, base + rva, ctypes.byref(displacement), ctypes.byref(info)):
            return None
        return info.Name.decode(), displacement.value
