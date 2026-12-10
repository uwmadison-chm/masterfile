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
    """Report component values in data column names that aren't in the dictionary."""
    if mf.dictionary is None:
        return []
    problems: list[errors.Error] = []
    for data_file in mf.files:
        for i, column in enumerate(data_file.header):
            # column_components is empty for the index column and for
            # misformatted columns, which column_format reports.
            for component, value in mf.column_components(column):
                if (component, value) not in mf.dictionary:
                    problems.append(
                        errors.ComponentNotInDictionaryError(
                            message=f"{component} {value} not found in dictionary",
                            locations=[
                                errors.Location.smart_create(
                                    filename=data_file.path, column_index=i
                                )
                            ],
                        )
                    )
    return problems
