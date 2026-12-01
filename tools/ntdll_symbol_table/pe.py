"""Minimal PE32 parsing and range readers for local and remote ntdll images."""

# Standard library
from __future__ import annotations

import struct
import urllib.request
import uuid
from pathlib import Path

# Project imports
from .config import DEBUG_DIRECTORY_INDEX, DEBUG_TYPE_CODEVIEW, MACHINE_I386, SYMBOL_SERVER
from .model import CodeView, ReadRange, Section


class PeHeaders:
    """Parse the PE32 fields needed to locate CodeView and the .text section."""

    def __init__(self, read: ReadRange) -> None:
        """Parse the headers using ``read`` as a file-offset range reader."""
        self.read: ReadRange = read
        head: bytes = read(0, 0x1000)
        if head[:2] != b"MZ":
            raise ValueError("not a PE image")
        nt: int = struct.unpack_from("<I", head, 0x3C)[0]
        if head[nt:nt + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        self.machine: int
        section_count: int
        optional_size: int
        self.machine, section_count = struct.unpack_from("<HH", head, nt + 4)
        self.time_date_stamp: int = struct.unpack_from("<I", head, nt + 8)[0]
        optional_size = struct.unpack_from("<H", head, nt + 20)[0]
        optional: int = nt + 24
        if struct.unpack_from("<H", head, optional)[0] != 0x10B:
            raise ValueError("not a PE32 image")
        self.image_base: int = struct.unpack_from("<I", head, optional + 28)[0]
        self.size_of_image: int = struct.unpack_from("<I", head, optional + 56)[0]
        directories: int = optional + 96
        self.debug_rva: int
        self.debug_size: int
        self.debug_rva, self.debug_size = struct.unpack_from(
            "<II", head, directories + DEBUG_DIRECTORY_INDEX * 8
        )
        self.sections: list[Section] = []
        table: int = optional + optional_size
        for index in range(section_count):
            entry: int = table + index * 40
            name: str = head[entry:entry + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rsize, roffset = struct.unpack_from("<IIII", head, entry + 8)
            self.sections.append(Section(name, vaddr, vsize, roffset, rsize))

    def text(self) -> Section:
        """Return the first section whose name starts with ``.text``."""
        for section in self.sections:
            if section.name.startswith(".text"):
                return section
        raise ValueError("missing .text section")

    def rva_to_offset(self, rva: int) -> int:
        """Translate an RVA to a file offset using the section table."""
        for section in self.sections:
            size: int = max(section.virtual_size, section.raw_size)
            if section.virtual_address <= rva < section.virtual_address + size:
                return section.raw_offset + rva - section.virtual_address
        raise ValueError(f"RVA 0x{rva:X} is outside every section")

    def codeview(self) -> CodeView:
        """Read the RSDS record from the debug directory."""
        if self.debug_rva == 0 or self.debug_size == 0:
            raise ValueError("missing debug directory")
        directory: bytes = self.read(self.rva_to_offset(self.debug_rva), self.debug_size)
        for entry in range(0, len(directory) - 27, 28):
            debug_type, data_size, _, data_offset = struct.unpack_from("<IIII", directory, entry + 12)
            if debug_type != DEBUG_TYPE_CODEVIEW:
                continue
            record: bytes = self.read(data_offset, data_size)
            if record[:4] != b"RSDS":
                continue
            guid: uuid.UUID = uuid.UUID(bytes_le=record[4:20])
            age: int = struct.unpack_from("<I", record, 20)[0]
            name: str = record[24:].split(b"\0", 1)[0].decode("ascii", "replace")
            return CodeView(name, guid, age)
        raise ValueError("missing RSDS CodeView record")


def local_reader(path: Path) -> ReadRange:
    """Return a range reader over a local file."""
    data: bytes = path.read_bytes()
    return lambda offset, length: data[offset:offset + length]


def remote_reader(url: str) -> ReadRange:
    """Return a range reader that issues HTTP range requests against ``url``."""
    def read(offset: int, length: int) -> bytes:
        request: urllib.request.Request = urllib.request.Request(
            url, headers={"Range": f"bytes={offset}-{offset + length - 1}"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            body: bytes = response.read()
            if response.status == 200:
                return body[offset:offset + length]
            return body
    return read


def image_url(time_date_stamp: int, size_of_image: int) -> str:
    """Return the symbol server URL of an ntdll image by timestamp and size."""
    return f"{SYMBOL_SERVER}/ntdll.dll/{time_date_stamp:08X}{size_of_image:x}/ntdll.dll"


def is_i386(headers: PeHeaders) -> bool:
    """Return whether the parsed image targets x86."""
    return headers.machine == MACHINE_I386
