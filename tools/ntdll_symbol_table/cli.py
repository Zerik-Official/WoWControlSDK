"""Command line interface for the ntdll symbol tooling."""

# Standard library
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

# Project imports
from .config import (
    DEFAULT_DBGHELP_DIR,
    DEFAULT_NTDLL,
    DEFAULT_OUTPUT,
    DEFAULT_WORK_DIR,
)
from .generate import generate_table
from .pe import PeHeaders, local_reader
from .scan import dump_rva, find_signatures
from .symbols import SymbolResolver


def command_codeview(args: argparse.Namespace) -> int:
    """Print the CodeView identity of local ntdll images."""
    for path in args.files:
        headers: PeHeaders = PeHeaders(local_reader(Path(path)))
        codeview = headers.codeview()
        print(
            f"{path}: {codeview.pdb_name} guid={codeview.guid} age={codeview.age} "
            f"key={codeview.key} timestamp=0x{headers.time_date_stamp:08X} "
            f"size=0x{headers.size_of_image:X}"
        )
    return 0


def command_lookup(args: argparse.Namespace) -> int:
    """Resolve names or RVAs of a local ntdll with its official PDB."""
    resolver: SymbolResolver = SymbolResolver(Path(args.dbghelp), Path(args.work_dir) / "sym")
    headers: PeHeaders = PeHeaders(local_reader(Path(args.file)))
    codeview = headers.codeview()
    base: int = resolver.load(resolver.download_pdb(codeview), headers.size_of_image)
    print(f"pdb {codeview.pdb_name} {codeview.key} base 0x{base:X}")
    resolver.verify(base, codeview)
    for value in args.values:
        if args.mode == "name":
            rva: Optional[int] = resolver.rva_of(base, value)
            print(value, "not found" if rva is None else f"0x{rva:X}")
        else:
            found: Optional[tuple[str, int]] = resolver.name_of(base, int(value, 16))
            print(value, "not found" if found is None else f"{found[0]}+0x{found[1]:X}")
    resolver.unload(base)
    return 0


def command_scan(args: argparse.Namespace) -> int:
    """Search ``.text`` of a local ntdll for the injector's fallback signatures."""
    path: Path = Path(args.file)
    for name, hits in find_signatures(path).items():
        print(name, [f"0x{rva:X}" for rva in hits])
    for rva_text in args.dump:
        rva: int = int(rva_text, 16)
        print(f"0x{rva:X}", dump_rva(path, rva).hex(" "))
    return 0


def command_generate(args: argparse.Namespace) -> int:
    """Resolve every known x86 ntdll and write the C++ table."""
    def progress(done: int, total: int) -> None:
        if done % 25 == 0:
            print(f"{done}/{total} processed", file=sys.stderr)

    count, failures = generate_table(
        Path(args.work_dir),
        Path(args.dbghelp),
        args.files,
        args.no_winbindex,
        args.refresh,
        args.jobs,
        Path(args.output),
        progress,
    )
    print(f"{count} builds written to {args.output}")
    for failure in failures:
        print(f"skipped {failure}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Create the command line parser."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--dbghelp", default=str(DEFAULT_DBGHELP_DIR), help="folder with dbghelp.dll and symsrv.dll")
    parser.add_argument("--work-dir", default=str(DEFAULT_WORK_DIR), help="folder for the symbol cache and Winbindex index")
    commands = parser.add_subparsers(dest="command", required=True)

    codeview = commands.add_parser("codeview", help="print the PDB GUID and Age of ntdll images")
    codeview.add_argument("files", nargs="+")
    codeview.set_defaults(handler=command_codeview)

    lookup = commands.add_parser("lookup", help="resolve symbol names or RVAs with the official PDB")
    lookup.add_argument("mode", choices=["name", "addr"])
    lookup.add_argument("values", nargs="+")
    lookup.add_argument("--file", default=str(DEFAULT_NTDLL))
    lookup.set_defaults(handler=command_lookup)

    scan = commands.add_parser("scan", help="search the fallback byte signatures")
    scan.add_argument("--file", default=str(DEFAULT_NTDLL))
    scan.add_argument("--dump", nargs="*", default=[], help="RVAs whose first 48 bytes are printed")
    scan.set_defaults(handler=command_scan)

    generate = commands.add_parser("generate", help="write the embedded GUID and Age table")
    generate.add_argument("--file", dest="files", action="append", default=[], help="extra local ntdll.dll to include")
    generate.add_argument("--no-winbindex", action="store_true", help="only use the files given with --file")
    generate.add_argument("--refresh", action="store_true", help="download the Winbindex index again")
    generate.add_argument("--jobs", type=int, default=8)
    generate.add_argument("--output", default=str(DEFAULT_OUTPUT))
    generate.set_defaults(handler=command_generate)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """Run the command line interface."""
    args: argparse.Namespace = build_parser().parse_args(argv)
    handler = args.handler
    return handler(args)
