"""Launcher for the ntdll symbol tooling kept for existing command lines."""

# Standard library
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Project imports
from ntdll_symbol_table.cli import main

if __name__ == "__main__":
    sys.exit(main())
