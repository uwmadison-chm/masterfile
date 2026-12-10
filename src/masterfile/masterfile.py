# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

import io
import logging
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

import polars as pl

from .dictionary import Dictionary
from .errors import Error, FileReadError, IndexNotFoundError, LoadError, Location
from .settings import Settings

logger = logging.getLogger(__name__)

LINE_ENDING = "\r\n"


def load(path: str | Path) -> Masterfile:
    """Load a masterfile directory, including its dictionary."""
    return Masterfile.load(path)


@dataclass
class DataFile:
    """One data CSV and everything learned while loading it."""

    path: str

    # The header exactly as written, including duplicate column names.
    header: list[str] = field(default_factory=list)

    # The data rows, every value a string or null (for empty cells), with
    # positional column names. None if the file couldn't be read.
    rows: pl.DataFrame | None = None

    errors: list[Error] = field(default_factory=list)

    @property
    def readable(self) -> bool:
        return self.rows is not None

    def column(self, name: str) -> pl.Series | None:
        """The first column called name, or None."""
        if self.rows is None or name not in self.header:
            return None
        return self.rows.to_series(self.header.index(name))

    def column_values(self, name: str) -> list[str] | None:
        """Values of the first column called name, with empty cells as ''."""
        series = self.column(name)
        if series is None:
            return None
        return [v or "" for v in series.to_list()]

    @property
    def data(self) -> pl.DataFrame | None:
        """
        The rows with the header as column names. None if the file couldn't
        be read or has duplicate column names (which validation reports).
        """
        if self.rows is None or len(set(self.header)) != len(self.header):
            return None
        return self.rows.rename(dict(zip(self.rows.columns, self.header, strict=True)))

    @classmethod
    def load(cls, path: str, settings: Settings) -> DataFile:
        data_file = cls(path=path)
        try:
            data_file.header, data_file.rows = read_csv_no_alterations(path)
        except (OSError, pl.exceptions.PolarsError) as e:
            data_file.errors.append(
                FileReadError(
                    locations=[Location(path)],
                    message=f"can't read {path}",
                    root_exception=e,
                )
            )
            return data_file

        index_column = settings.index_column
        if index_column not in data_file.header:
            data_file.errors.append(
                IndexNotFoundError(
                    locations=[Location(path)],
                    message=f"index column {index_column} not found",
                )
            )
        return data_file


@dataclass
class Masterfile:
    root_path: Path
    settings: Settings
    files: list[DataFile] = field(default_factory=list)
    dictionary: Dictionary | None = field(default=None, repr=False)
    _joined: pl.DataFrame | None = field(default=None, init=False, repr=False)

    @classmethod
    def load(
        cls,
        root_path: str | Path,
        extra_files: Iterable[str | Path] = (),
        with_dictionary: bool = True,
    ) -> Masterfile:
        """
        Load settings, every *.csv in root_path, and any extra_files.

        Raises errors.LoadError if the settings file is missing or invalid.
        Problems with individual files are recorded on each DataFile and
        reported by the validators.
        """
        root = Path(root_path)
        settings = Settings.find(root)
        paths = [str(p) for p in sorted(root.glob("*csv"))]
        paths.extend(str(p) for p in extra_files)
        mf = cls(
            root_path=root,
            settings=settings,
            files=[DataFile.load(p, settings) for p in paths],
        )
        if with_dictionary:
            mf.dictionary = Dictionary.load(root / "dictionary")
        return mf

    @property
    def index_column(self) -> str:
        return self.settings.index_column

    @property
    def components(self) -> tuple[str, ...]:
        return self.settings.components

    @property
    def errors(self) -> list[Error]:
        """Problems found while loading data files."""
        return [e for f in self.files for e in f.errors]

    def join_problems(self) -> list[Error]:
        """Problems that make it unsafe to join the data files."""
        from .validators import duplicate_column, index_column, io

        return [
            problem
            for validator in (io, index_column, duplicate_column)
            for problem in validator.validate(self)
        ]

    def _check_joinable(self) -> None:
        problems = self.join_problems()
        if problems:
            raise LoadError(problems)

    @property
    def data_columns(self) -> list[str]:
        """
        Every data column (not the index), in output order.

        Raises errors.LoadError under the same conditions as dataframe.
        """
        self._check_joinable()
        # File order, then column order; the sort is stable, so this breaks ties.
        columns = dict.fromkeys(c for f in self.files for c in f.header if c != self.index_column)
        return sorted(columns, key=make_column_sorter(self.settings.ordering_list))

    @property
    def dataframe(self) -> pl.DataFrame:
        """
        All data files joined on the index column: the index column first,
        then data columns in output order, rows sorted by ID. Missing values
        are null.

        Raises errors.LoadError if any file is unreadable or missing the
        index column, or if there are blank or duplicate IDs or duplicate
        columns. Joining anyway would silently lose or garble data.
        """
        if self._joined is None:
            self._check_joinable()
            self._joined = self._build_joined_data()
        return self._joined

    @property
    def df(self) -> pl.DataFrame:
        return self.dataframe

    def _build_joined_data(self) -> pl.DataFrame:
        index = self.index_column
        columns = self.data_columns
        frames = [f.data for f in self.files if f.data is not None]
        if not frames:
            return pl.DataFrame(schema={index: pl.String})
        joined = frames[0]
        for frame in frames[1:]:
            joined = joined.join(frame, on=index, how="full", coalesce=True)
        return joined.select(index, *columns).sort(index)

    def write_csv(self, output: str | Path | IO[str]) -> None:
        """Write the joined data as CSV with CRLF line endings."""
        self.dataframe.write_csv(output, line_terminator=LINE_ENDING)

    def column_components(self, column_name: str) -> list[tuple[str, str]]:
        """
        Pair each component with its part of column_name, or return [] if
        the column doesn't have one part per component.
        """
        parts = column_name.split("_")
        if len(parts) != len(self.components):
            return []
        return list(zip(self.components, parts, strict=True))


def read_csv_no_alterations(csv_file: str | Path) -> tuple[list[str], pl.DataFrame]:
    """
    Read a CSV as (header, rows) with no type conversion.

    The header is exactly as written, including duplicate names, which we
    report ourselves rather than letting the reader rename them. Rows have
    positional column names, every value a string, and null for empty cells.
    Blank lines are skipped.
    Files with old-Mac CR-only line endings are read as if they used LF.
    """
    with open(csv_file, "rb") as f:
        content = f.read()
    if b"\r" in content and b"\n" not in content:
        content = content.replace(b"\r", b"\n")
    table = pl.read_csv(io.BytesIO(content), has_header=False, infer_schema=False)
    header = [v or "" for v in table.row(0)]
    # Skip blank lines; they parse as rows of all nulls.
    rows = table.slice(1).filter(~pl.all_horizontal(pl.all().is_null()))
    return header, rows


# Functions used to sort masterfile columns


def column_sort_dict(ordering: Sequence[str]) -> dict[str, int]:
    """Map each value in ordering to its position."""
    return {value: i for i, value in enumerate(ordering)}


def make_column_sorter(
    component_orderings: Sequence[Sequence[str]],
) -> Callable[[str], tuple[tuple[float, str], ...]]:
    """
    Returns a function that will sort masterfile columns.

    component_orderings should be a nested list. The outer list should be the
    same length as the masterfile's components, and the inner list should have
    the values in the order you want to see them in the masterfile. Values not
    listed sort after listed ones, alphabetically.
    """
    comp_sort_dicts = [column_sort_dict(ordering) for ordering in component_orderings]

    def sort_key(column_name: str) -> tuple[tuple[float, str], ...]:
        components = column_name.split("_")
        return tuple(
            (comp_dict.get(comp, math.inf), comp)
            for comp, comp_dict in zip(components, comp_sort_dicts)  # noqa: B905
        )

    return sort_key
