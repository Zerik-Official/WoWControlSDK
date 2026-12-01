"""Read the public Winbindex list of x86 ntdll images."""

# Standard library
from __future__ import annotations

import gzip
import json
import urllib.request
from pathlib import Path

# Project imports
from .config import MACHINE_I386, WINBINDEX_URL


def winbindex_images(work_dir: Path, refresh: bool) -> list[tuple[str, int, int]]:
    """Return ``(version, TimeDateStamp, SizeOfImage)`` for every x86 ntdll."""
    index: Path = work_dir / "ntdll.dll.json.gz"
    if refresh or not index.is_file():
        work_dir.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(WINBINDEX_URL, index)
    with gzip.open(index, "rt", encoding="utf-8") as handle:
        data: dict = json.load(handle)
    images: dict[tuple[int, int], str] = {}
    for entry in data.values():
        info: dict = entry.get("fileInfo", {})
        if info.get("machineType") != MACHINE_I386 or "timestamp" not in info or "virtualSize" not in info:
            continue
        version: str = str(info.get("version", "")).split(" ", 1)[0] or "/".join(entry.get("windowsVersions", {}))
        images[(info["timestamp"], info["virtualSize"])] = version
    return [(version, stamp, size) for (stamp, size), version in images.items()]
