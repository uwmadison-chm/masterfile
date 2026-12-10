# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

from typing import TYPE_CHECKING

from masterfile import errors

if TYPE_CHECKING:
    from masterfile.masterfile import Masterfile


def validate(mf: Masterfile) -> list[errors.Error]:
    """Report data file columns that don't have one part per component."""
    expected = len(mf.components)
    problems: list[errors.Error] = []
    for data_file in mf.files:
        for i, column in enumerate(data_file.header):
            if column == mf.index_column:
                continue
            count = len(column.split("_"))
            if count != expected:
                problems.append(
                    errors.ColumnFormatError(
                        message=f"column {column} has {count} components",
                        locations=[
                            errors.Location.smart_create(filename=data_file.path, column_index=i)
                        ],
                    )
                )
    return problems
