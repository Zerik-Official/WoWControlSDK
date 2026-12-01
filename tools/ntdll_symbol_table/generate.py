"""Resolve private symbols for every known ntdll build and write the C++ table."""

# Standard library
from __future__ import annotations

import concurrent.futures
from pathlib import Path
from typing import Callable, Optional

# Project imports
from .config import INVERTED_SYMBOL, TLS_SYMBOL
from .header import render_header, version_key
from .model import NtdllBuild
from .pe import PeHeaders, image_url, is_i386, local_reader, remote_reader
from .symbols import SymbolResolver
from .winbindex import winbindex_images


def resolve_build(resolver: SymbolResolver, version: str, headers: PeHeaders) -> NtdllBuild:
    """Resolve both loader routines for one ntdll and validate them against ``.text``."""
    if not is_i386(headers):
        raise ValueError("not an x86 image")
    codeview = headers.codeview()
    pdb: Path = resolver.download_pdb(codeview)
    base: int = resolver.load(pdb, headers.size_of_image)
    try:
        tls: Optional[int] = resolver.rva_of(base, TLS_SYMBOL)
        inverted: Optional[int] = resolver.rva_of(base, INVERTED_SYMBOL)
        resolver.verify(base, codeview)
    finally:
        resolver.unload(base)
    if tls is None or inverted is None:
        raise ValueError(f"symbols missing in {codeview.pdb_name} {codeview.key}")
    text = headers.text()
    text_end: int = text.virtual_address + text.virtual_size
    for rva in (tls, inverted):
        if not text.virtual_address <= rva < text_end:
            raise ValueError(f"RVA 0x{rva:X} is outside .text")
    return NtdllBuild(
        version, codeview, headers.size_of_image, text.virtual_address, text_end, tls, inverted
    )


def generate_table(
    work_dir: Path,
    dbghelp_dir: Path,
    files: list[str],
    no_winbindex: bool,
    refresh: bool,
    jobs: int,
    output: Path,
    progress: Optional[Callable[[int, int], None]] = None,
) -> tuple[int, list[str]]:
    """Write the header and return the build count plus the list of skipped sources."""
    resolver: SymbolResolver = SymbolResolver(dbghelp_dir, work_dir / "sym")
    sources: list[tuple[str, Callable[[], PeHeaders]]] = []
    for path in files:
        sources.append((f"local:{path}", lambda path=path: PeHeaders(local_reader(Path(path)))))
    if not no_winbindex:
        for version, stamp, size in winbindex_images(work_dir, refresh):
            sources.append((version, lambda stamp=stamp, size=size: PeHeaders(remote_reader(image_url(stamp, size)))))

    def fetch(source: tuple[str, Callable[[], PeHeaders]]) -> tuple[str, Optional[PeHeaders], Optional[str]]:
        try:
            headers: PeHeaders = source[1]()
            resolver.download_pdb(headers.codeview())
            return source[0], headers, None
        except Exception as error:
            return source[0], None, str(error)

    builds: dict[str, NtdllBuild] = {}
    failures: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for done, (version, headers, error) in enumerate(pool.map(fetch, sources), 1):
            if progress is not None:
                progress(done, len(sources))
            if headers is None:
                failures.append(f"{version}: {error}")
                continue
            try:
                build: NtdllBuild = resolve_build(resolver, version, headers)
            except Exception as error:
                failures.append(f"{version}: {error}")
                continue
            builds.setdefault(build.codeview.key, build)

    ordered: list[NtdllBuild] = sorted(
        builds.values(), key=lambda item: (version_key(item.version), item.codeview.key)
    )
    output.write_text(render_header(ordered), encoding="utf-8", newline="\n")
    return len(ordered), failures
