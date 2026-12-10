# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

from typing import TYPE_CHECKING

from masterfile import errors

if TYPE_CHECKING:
    from masterfile.masterfile import DataFile, Masterfile


def validate(mf: Masterfile) -> list[errors.Error]:
    return (
        _find_missing_index_columns(mf)
        + _find_masterfile_duplicate_indexes(mf)
        + _find_missing_index_values(mf)
    )


def _index_values(data_file: DataFile, index_column: str) -> list[str] | None:
    if data_file.raw is None or index_column not in data_file.header:
        return None
    return [str(v) for v in data_file.raw[index_column]]


def _find_missing_index_columns(mf: Masterfile) -> list[errors.Error]:
    return [e for e in mf.errors if isinstance(e, errors.IndexNotFoundError)]


def _find_masterfile_duplicate_indexes(mf: Masterfile) -> list[errors.Error]:
    problems: list[errors.Error] = []
    for data_file in mf.files:
        values = _index_values(data_file, mf.index_column)
        if values is None:
            continue
        rows_by_value: dict[str, list[int]] = {}
        for i, value in enumerate(values):
            rows_by_value.setdefault(value, []).append(i)
        for value, rows in rows_by_value.items():
            if len(rows) > 1:
                problems.append(
                    errors.DuplicateIndexValueError(
                        message=f"duplicate index value {value}",
                        locations=[
                            errors.Location.smart_create(filename=data_file.path, row_index=i)
                            for i in rows
                        ],
                    )
                )
    return problems


def _find_missing_index_values(mf: Masterfile) -> list[errors.Error]:
    problems: list[errors.Error] = []
    for data_file in mf.files:
        values = _index_values(data_file, mf.index_column)
        if values is None:
            continue
        blank_rows = [i for i, value in enumerate(values) if not value.strip()]
        if blank_rows:
            problems.append(
                errors.MissingIndexValueError(
                    message="blank index value",
                    locations=[
                        errors.Location.smart_create(filename=data_file.path, row_index=i)
                        for i in blank_rows
                    ],
                )
            )
    return problems
