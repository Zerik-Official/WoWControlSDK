"""Search fallback byte signatures in the .text section of a local ntdll."""

# Standard library
from __future__ import annotations

from pathlib import Path

# Project imports
from .config import SIGNATURES
from .pe import PeHeaders, local_reader


def find_signatures(path: Path) -> dict[str, list[int]]:
    """Return the RVAs of every fallback signature in ``path``."""
    data: bytes = path.read_bytes()
    headers: PeHeaders = PeHeaders(local_reader(path))
    text = headers.text()
    code: bytes = data[text.raw_offset:text.raw_offset + min(text.raw_size, text.virtual_size)]
    result: dict[str, list[int]] = {}
    for name, pattern in SIGNATURES:
        hits: list[int] = []
        start: int = code.find(pattern)
        while start != -1:
            hits.append(text.virtual_address + start)
            start = code.find(pattern, start + 1)
        result[name] = hits
    return result


def dump_rva(path: Path, rva: int, length: int = 48) -> bytes:
    """Return the first ``length`` bytes at ``rva``."""
    data: bytes = path.read_bytes()
    headers: PeHeaders = PeHeaders(local_reader(path))
    offset: int = headers.rva_to_offset(rva)
    return data[offset:offset + length]
