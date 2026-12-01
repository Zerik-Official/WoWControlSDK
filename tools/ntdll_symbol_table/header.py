"""Render the C++ header embedded by the injector."""

# Standard library
from __future__ import annotations

import struct
import uuid
from typing import Iterable

# Project imports
from .model import NtdllBuild


def version_key(version: str) -> tuple[int, ...]:
    """Return a sortable tuple for a dotted Windows file version."""
    parts: list[int] = []
    for part in version.split("."):
        parts.append(int(part) if part.isdigit() else 0)
    return tuple(parts)


def guid_initializer(guid: uuid.UUID) -> str:
    """Format a GUID as a C++ aggregate initializer."""
    data1, data2, data3 = struct.unpack_from("<IHH", guid.bytes_le, 0)
    tail: str = ", ".join(f"0x{byte:02X}" for byte in guid.bytes_le[8:])
    return f"{{ 0x{data1:08X}, 0x{data2:04X}, 0x{data3:04X}, {{ {tail} }} }}"


def render_header(builds: Iterable[NtdllBuild]) -> str:
    """Render the C++ header with the GUID, Age and RVAs of every build."""
    lines: list[str] = [
        "#pragma once",
        "#include <Windows.h>",
        "",
        "namespace manualmap {",
        "",
        "struct NtdllSymbolEntry",
        "{",
        "    GUID guid;",
        "    DWORD age;",
        "    DWORD handleTlsDataRva;",
        "    DWORD insertInvertedFunctionTableRva;",
        "};",
        "",
        "inline constexpr NtdllSymbolEntry ntdllSymbolTable[] = {",
    ]
    for build in builds:
        lines.append(
            f"    {{ {guid_initializer(build.codeview.guid)}, {build.codeview.age}, "
            f"0x{build.handle_tls_data:X}, 0x{build.insert_inverted_function_table:X} }},"
        )
    lines += ["};", "", "}", ""]
    return "\n".join(lines)
