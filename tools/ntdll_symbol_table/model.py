"""Data types shared by the ntdll symbol tooling."""

# Standard library
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Callable


ReadRange = Callable[[int, int], bytes]


@dataclass(frozen=True)
class Section:
    """A PE section header reduced to the fields the tooling needs."""

    name: str
    virtual_address: int
    virtual_size: int
    raw_offset: int
    raw_size: int


@dataclass(frozen=True)
class CodeView:
    """The RSDS CodeView record that identifies the PDB of an image."""

    pdb_name: str
    guid: uuid.UUID
    age: int

    @property
    def key(self) -> str:
        """Return the symbol server key: GUID without dashes plus hexadecimal Age."""
        return self.guid.hex.upper() + format(self.age, "X")


@dataclass(frozen=True)
class NtdllBuild:
    """An ntdll image identified by its CodeView record and resolved RVAs."""

    version: str
    codeview: CodeView
    size_of_image: int
    text_start: int
    text_end: int
    handle_tls_data: int
    insert_inverted_function_table: int
