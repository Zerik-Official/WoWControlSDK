# ntdll symbol table

`tools/ntdll_symbol_table.py` builds the table of private ntdll routines used by the manual map loader. The injector registers a manually mapped image with `LdrpHandleTlsData` and `RtlInsertInvertedFunctionTable` so Windows initializes TLS for every thread and validates exception handlers. Their RVAs change with every Windows build, so the table is keyed by the PDB GUID and Age from the image's CodeView record.

## Layout

The implementation lives in `tools/ntdll_symbol_table/`:

| Module | Role |
| --- | --- |
| `config.py` | Paths, constants and fallback byte signatures |
| `model.py` | `Section`, `CodeView` and `NtdllBuild` data types |
| `pe.py` | Minimal PE32 parser and local or HTTP range readers |
| `symbols.py` | dbghelp wrapper and symbol resolution |
| `scan.py` | Fallback signature search and RVA dump |
| `winbindex.py` | Public index of x86 ntdll builds |
| `header.py` | C++ header renderer |
| `generate.py` | Build resolution and table generation |
| `cli.py` | Command line interface |

`tools/ntdll_symbol_table.py` is a thin launcher that keeps the existing command lines working.

## Requirements

- Python 3.10 or later.
- `dbghelp.dll` and `symsrv.dll` whose bitness matches the interpreter. The default folder is `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64`; pass `--dbghelp` to override it.
- Network access the first time a PDB or the Winbindex file is needed. Both are cached locally.

## Commands

```bash
python -I tools\ntdll_symbol_table.py --help
python -I tools\ntdll_symbol_table.py codeview C:\Windows\SysWOW64\ntdll.dll
python -I tools\ntdll_symbol_table.py lookup name LdrpHandleTlsData RtlInsertInvertedFunctionTable
python -I tools\ntdll_symbol_table.py lookup addr 51183 39cea
python -I tools\ntdll_symbol_table.py scan --file C:\Windows\SysWOW64\ntdll.dll --dump 51183 39cea
python -I tools\ntdll_symbol_table.py --work-dir C:\Users\Zerik\AppData\Local\Temp\opencode\pdb-work\gen generate --jobs 12
```

From `tools/` the package can also be run with `python -m ntdll_symbol_table` (without `-I`, because isolated mode does not add the working directory to `sys.path`).

`codeview` prints the PDB name, GUID, Age, timestamp and image size. `lookup` resolves symbol names or RVAs with the official PDB. `scan` reports the fallback signatures and optionally dumps the first 48 bytes at given RVAs. `generate` downloads the known x86 ntdll images, resolves both symbols with their PDBs and writes the header.

## Generated output

`generate` writes `src/injector/manualmap/NtdllSymbolTable.h`:

```cpp
struct NtdllSymbolEntry
{
    GUID guid;
    DWORD age;
    DWORD handleTlsDataRva;
    DWORD insertInvertedFunctionTableRva;
};
```

An entry is accepted only when the GUID and Age of the loaded PDB match the binary's CodeView record and both RVAs fall inside `.text`. Builds that fail either check are reported as skipped. The header has no comments, following the C++ style rules of the project.

## Regeneration

Run `generate` again when a new Windows build is released, or pass `--file` to add a local `ntdll.dll` and `--refresh` to redownload the Winbindex file. The output is deterministic: entries are sorted by Windows version, then by CodeView key.

## Current integration

The injector reads the CodeView record of the loaded ntdll, looks up its GUID and Age in the generated table and converts the stored RVAs to addresses. If no entry matches, it resolves the symbols with dbghelp when `_NT_SYMBOL_PATH` is set, then falls back to the byte signatures. If none of the three methods resolves both routines, mapping fails before changing the game and the injector retries with `LoadLibrary`.

The generated table currently contains 335 builds. Some entries from the public index were skipped because the symbol server returned 503 or 404; re-running `generate` with fewer parallel downloads recovers the ones that were rate limited, using the local PDB cache.
