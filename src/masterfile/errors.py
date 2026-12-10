# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""
Problems found while loading or validating a masterfile.

`Error` and its subclasses are records, not exceptions: loading and
validation collect them so every problem can be reported at once. A
`LoadError` exception is raised only when loading can't continue at all,
such as when the settings file is missing or invalid.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import ClassVar

from . import formatters


@dataclass(frozen=True)
class Location:
    filename: str

    # One-based (no one talks about line number 0)
    line_number: int | None = None

    # One-based (to be consistent with line_number)
    column_number: int | None = None

    comment: str | None = None

    @classmethod
    def smart_create(
        cls,
        filename: str,
        line_number: int | None = None,
        column_number: int | None = None,
        row_index: int | None = None,
        column_index: int | None = None,
        comment: str | None = None,
    ) -> Location:
        """
        Build a Location from either one-based numbers or zero-based data
        indexes. row_index counts data rows, so row 0 is on line 2.
        """
        if line_number is not None and row_index is not None:
            raise ValueError("Can't specify both line_number and row_index")
        if column_number is not None and column_index is not None:
            raise ValueError("Can't specify both column_number and column_index")
        if row_index is not None:
            # One for the header row, one for one-based indexing
            line_number = row_index + 2
        if column_index is not None:
            column_number = column_index + 1
        return cls(
            filename=filename,
            line_number=line_number,
            column_number=column_number,
            comment=comment,
        )

    def format(self, col_as_letters: bool = True) -> str:
        parts = [self.filename]
        if self.line_number is not None:
            parts.append(f" line {self.line_number}")
        if self.column_number is not None:
            if col_as_letters:
                col = formatters.column_number_to_column_id(self.column_number)
            else:
                col = str(self.column_number)
            parts.append(f" column {col}")
        if self.comment is not None:
            parts.append(f" ({self.comment})")
        return "".join(parts)

    def sort_key(self) -> tuple[str, int, int]:
        return (self.filename, self.line_number or 0, self.column_number or 0)


@dataclass
class Error:
    locations: Sequence[Location]
    message: str
    root_exception: BaseException | None = field(default=None, compare=False)

    code: ClassVar[str] = "E0"

    @property
    def sorted_locations(self) -> list[Location]:
        return sorted(self.locations, key=Location.sort_key)


class ColumnError(Error):
    code = "E1"


class DuplicateColumnError(ColumnError):
    code = "E101"


class ColumnFormatError(ColumnError):
    code = "E102"


class ComponentNotInDictionaryError(ColumnError):
    code = "E103"


class IndexColumnError(Error):
    code = "E2"


class IndexNotFoundError(IndexColumnError):
    code = "E201"


class DuplicateIndexValueError(IndexColumnError):
    code = "E202"


class MissingIndexValueError(IndexColumnError):
    code = "E203"


class DictionaryError(Error):
    code = "E3"


class DictionaryIndexNotFoundError(DictionaryError):
    code = "E301"


class SettingsError(Error):
    code = "E8"


class JSONError(SettingsError):
    code = "E801"


class YAMLError(SettingsError):
    code = "E802"


class TOMLError(SettingsError):
    code = "E803"


class FileError(Error):
    code = "E9"


class FileReadError(FileError):
    code = "E901"


class OutputError(FileError):
    code = "E902"


class LoadError(Exception):
    """Raised when a masterfile can't be loaded at all."""

    def __init__(self, problems: Sequence[Error]) -> None:
        self.problems = list(problems)
        super().__init__("; ".join(p.message for p in self.problems))
