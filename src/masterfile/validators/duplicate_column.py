# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from masterfile import errors

if TYPE_CHECKING:
    from masterfile.masterfile import Masterfile


def validate(mf: Masterfile) -> list[errors.Error]:
    return [
        errors.DuplicateColumnError(locations=locations, message=f"duplicate column {column}")
        for column, locations in _find_duplicate_columns(mf).items()
    ]


def _map_column_locations(mf: Masterfile) -> dict[str, list[errors.Location]]:
    """Map every column name to every place it appears, across all files."""
    column_locations: defaultdict[str, list[errors.Location]] = defaultdict(list)
    for data_file in mf.files:
        for i, column in enumerate(data_file.header):
            column_locations[column].append(
                errors.Location.smart_create(filename=data_file.path, column_index=i)
            )
    return column_locations


def _find_duplicate_columns(mf: Masterfile) -> dict[str, list[errors.Location]]:
    """Every column that occurs more than once, except the index column."""
    return {
        column: locations
        for column, locations in _map_column_locations(mf).items()
        if len(locations) > 1 and column != mf.index_column
    }
