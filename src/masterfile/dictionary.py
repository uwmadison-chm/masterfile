# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""
The masterfile dictionary.

Dictionaries are CSV files in the dictionary/ directory. There are two
required columns, 'component' and 'short_name', which together identify a
component value used in data column names (for example, measure 'panas').
Any other columns are free-form documentation:

    component,short_name,contact,long_name
    timepoint,t1,,Time 1
    measure,ourMeas,Jordan Smith,Our Measure
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import polars as pl

from . import errors

logger = logging.getLogger(__name__)

INDEX_COLS = ["component", "short_name"]

Key = tuple[str, str]


@dataclass
class Dictionary:
    # Documentation columns across all dictionary files, sorted by name.
    columns: list[str] = field(default_factory=list)

    # (component, short_name) -> {column: value} for every column in
    # columns; '' where a file doesn't have that column or the cell is empty.
    # If a key appears more than once, the first one wins.
    entries: dict[Key, dict[str, str]] = field(default_factory=dict)

    loaded_files: list[str] = field(default_factory=list)

    error_list: list[errors.Error] = field(default_factory=list)

    def __getitem__(self, key: Key) -> dict[str, str]:
        return self.entries[key]

    def __contains__(self, key: object) -> bool:
        return key in self.entries

    def __len__(self) -> int:
        return len(self.entries)

    @classmethod
    def load(cls, dictionary_path: str | Path) -> Dictionary:
        """Load every *.csv in dictionary_path. Problems go in error_list."""
        from .masterfile import read_csv_no_alterations

        tables: list[tuple[list[str], pl.DataFrame]] = []
        loaded: list[str] = []
        problems: list[errors.Error] = []
        for path in sorted(Path(dictionary_path).glob("*csv")):
            filename = str(path)
            try:
                header, rows = read_csv_no_alterations(path)
            except (OSError, pl.exceptions.PolarsError) as e:
                problems.append(
                    errors.FileReadError(
                        locations=[errors.Location(filename)],
                        message=f"unable to read dictionary file {filename}",
                        root_exception=e,
                    )
                )
                continue
            if not all(col in header for col in INDEX_COLS):
                logger.debug("can't find dictionary index in %s", filename)
                problems.append(
                    errors.DictionaryIndexNotFoundError(
                        locations=[errors.Location(filename)],
                        message=f"unable to find dictionary index {INDEX_COLS}",
                    )
                )
                continue
            tables.append((header, rows))
            loaded.append(filename)

        columns = sorted({c for header, _ in tables for c in header if c not in INDEX_COLS})
        entries: dict[Key, dict[str, str]] = {}
        for header, rows in tables:
            for row in rows.iter_rows():
                values = {}
                for name, value in zip(header, row, strict=True):
                    values.setdefault(name, value or "")
                key = (values["component"], values["short_name"])
                if key not in entries:
                    entries[key] = {c: values.get(c, "") for c in columns}
        logger.debug("loaded dictionary files: %s", loaded)
        return cls(columns=columns, entries=entries, loaded_files=loaded, error_list=problems)
