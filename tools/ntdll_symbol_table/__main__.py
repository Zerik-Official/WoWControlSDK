"""Run the tooling with ``python -m ntdll_symbol_table``."""

# Standard library
import sys

# Project imports
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
