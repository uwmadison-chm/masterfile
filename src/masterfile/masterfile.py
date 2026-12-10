# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .dictionary import Dictionary
from .errors import Error, FileReadError, IndexNotFoundError, LoadError, Location
from .settings import SETTINGS_FILENAME, Settings

logger = logging.getLogger(__name__)

LINE_ENDING = "\r\n"


def load(path: str | Path) -> Masterfile:
    """Load a masterfile directory, including its dictionary."""
    return Masterfile.load(path)


@dataclass
class DataFile:
    """One data CSV and everything learned while loading it."""

    path: str

    # The file as read: every value a string, header exactly as written
    # (including duplicate column names). None if the file couldn't be read.
    raw: pd.DataFrame | None = None

    # raw indexed by the index column. None if the file couldn't be read or
    # has no index column. May contain duplicate or blank IDs; Masterfile
    # checks for those before joining.
    data: pd.DataFrame | None = None

    errors: list[Error] = field(default_factory=list)

    @property
    def header(self) -> list[str]:
        return [] if self.raw is None else [str(c) for c in self.raw.columns]

    @classmethod
    def load(cls, path: str, settings: Settings) -> DataFile:
        data_file = cls(path=path)
        try:
            data_file.raw = read_csv_no_alterations(path)
        except (OSError, UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as e:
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

        df = data_file.raw.set_index(index_column)
        data_file.data = df
        return data_file


@dataclass
class Masterfile:
    root_path: Path
    settings: Settings
    files: list[DataFile] = field(default_factory=list)
    dictionary: Dictionary | None = field(default=None, repr=False)
    _joined: pd.DataFrame | None = field(default=None, init=False, repr=False)

    @classmethod
    def load(
        cls,
        root_path: str | Path,
        extra_files: Iterable[str | Path] = (),
        with_dictionary: bool = True,
    ) -> Masterfile:
        """
        Load settings, every *.csv in root_path, and any extra_files.

        Raises errors.LoadError if settings.yml is missing or invalid.
        Problems with individual files are recorded on each DataFile and
        reported by the validators.
        """
        root = Path(root_path)
        settings = Settings.from_file(root / SETTINGS_FILENAME)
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

    @property
    def dataframes(self) -> list[pd.DataFrame]:
        return [f.data for f in self.files if f.data is not None]

    @property
    def dataframe(self) -> pd.DataFrame:
        """
        All data files joined on the index column.

        Raises errors.LoadError if any file is unreadable or missing the
        index column, or if there are blank or duplicate IDs or duplicate
        columns. Joining anyway would silently lose or garble data.
        """
        if self._joined is None:
            problems = self.join_problems()
            if problems:
                raise LoadError(problems)
            self._joined = self._build_joined_data()
        return self._joined

    def join_problems(self) -> list[Error]:
        """Problems that make it unsafe to join the data files."""
        from .validators import duplicate_column, index_column, io

        return [
            problem
            for validator in (io, index_column, duplicate_column)
            for problem in validator.validate(self)
        ]

    @property
    def df(self) -> pd.DataFrame:
        return self.dataframe

    def _build_joined_data(self) -> pd.DataFrame:
        frames = self.dataframes
        if not frames:
            return pd.DataFrame(index=pd.Index([], name=self.index_column, dtype=str))
        joined = pd.concat(frames, axis="columns", join="outer", sort=False).sort_index()
        joined.index.name = self.index_column
        sort_key = make_column_sorter(self.settings.ordering_list)
        return joined[sorted(joined.columns, key=sort_key)]

    def column_components(self, column_name: str) -> list[tuple[str, str]]:
        """
        Pair each component with its part of column_name, or return [] if
        the column doesn't have one part per component.
        """
        parts = column_name.split("_")
        if len(parts) != len(self.components):
            return []
        return list(zip(self.components, parts, strict=True))


def read_csv_no_alterations(csv_file: str | Path) -> pd.DataFrame:
    """
    Read a CSV with every value as a string and the header exactly as written.

    pandas.read_csv renames duplicate column headers to make them unique,
    but we want to detect duplicates ourselves, so read without a header and
    apply the first row as column names. dtype=str and na_filter=False stop
    pandas from converting or blanking values that look like numbers or NaN.
    """
    df = pd.read_csv(csv_file, dtype=str, header=None, na_filter=False)
    header = [str(c) for c in df.iloc[0]]
    df = df.iloc[1:].reset_index(drop=True)
    df.columns = pd.Index(header)
    return df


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
