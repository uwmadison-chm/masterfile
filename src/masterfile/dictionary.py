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

import pandas as pd

from . import errors

logger = logging.getLogger(__name__)

INDEX_COLS = ["component", "short_name"]


@dataclass
class Dictionary:
    # All dictionary files concatenated, indexed by (component, short_name).
    dataframe: pd.DataFrame = field(default_factory=pd.DataFrame)

    loaded_files: list[str] = field(default_factory=list)

    error_list: list[errors.Error] = field(default_factory=list)

    _keys: frozenset[tuple[str, str]] = field(default=frozenset(), init=False, repr=False)

    def __post_init__(self) -> None:
        if isinstance(self.dataframe.index, pd.MultiIndex):
            self._keys = frozenset(self.dataframe.index)

    @property
    def df(self) -> pd.DataFrame:
        return self.dataframe

    @property
    def columns(self) -> pd.Index:
        return self.dataframe.columns

    def __getitem__(self, key: tuple[str, str]) -> pd.Series:
        return self.dataframe.loc[key]

    def __contains__(self, key: object) -> bool:
        return key in self._keys

    @classmethod
    def load(cls, dictionary_path: str | Path) -> Dictionary:
        """Load every *.csv in dictionary_path. Problems go in error_list."""
        from .masterfile import read_csv_no_alterations

        frames: list[pd.DataFrame] = []
        loaded: list[str] = []
        problems: list[errors.Error] = []
        for path in sorted(Path(dictionary_path).glob("*csv")):
            filename = str(path)
            try:
                raw = read_csv_no_alterations(path)
            except (
                OSError,
                UnicodeDecodeError,
                pd.errors.EmptyDataError,
                pd.errors.ParserError,
            ) as e:
                problems.append(
                    errors.FileReadError(
                        locations=[errors.Location(filename)],
                        message=f"unable to read dictionary file {filename}",
                        root_exception=e,
                    )
                )
                continue
            if not all(col in raw.columns for col in INDEX_COLS):
                logger.debug("can't find dictionary index in %s", filename)
                problems.append(
                    errors.DictionaryIndexNotFoundError(
                        locations=[errors.Location(filename)],
                        message=f"unable to find dictionary index {INDEX_COLS}",
                    )
                )
                continue
            frames.append(raw.set_index(INDEX_COLS).sort_index(level=INDEX_COLS))
            loaded.append(filename)
        logger.debug("loaded dictionary files: %s", loaded)
        dataframe = pd.concat(frames, sort=True) if frames else pd.DataFrame()
        return cls(dataframe=dataframe, loaded_files=loaded, error_list=problems)
