# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Extract masterfile-formatted data from a CSV file.

Takes a CSV file with a mix of data destined for a masterfile and other data,
and extracts and formats the data to masterfile format.

Extraction is done based on column header format: we'll extract the index
column, as well as any columns with enough underscores to make up all the
parts of settings.yml's "components" entry.

If there's a "comments" or "description" row in your data, you can skip it
with the --skip option. Additionally, rows with blank index_column will
always be skipped, since they don't make any sense in the masterfile data.
"""

from __future__ import annotations

import argparse
import logging
import re
from pathlib import Path

import pandas as pd

from masterfile.masterfile import LINE_ENDING
from masterfile.scripts._common import file_or_stdout
from masterfile.settings import SETTINGS_FILENAME, Settings

logger = logging.getLogger(__name__)


def main(args: argparse.Namespace) -> int:
    df = pd.read_csv(args.csv_file, dtype=str, na_filter=False)
    settings = Settings.from_file(Path(args.masterfile_path) / SETTINGS_FILENAME)
    extract_index_col = args.index_column
    if extract_index_col is None or extract_index_col.strip() == "":
        extract_index_col = settings.index_column

    formatted = format_dataframe_for_masterfile(df, settings, extract_index_col, args.skip)
    logger.info("Writing to %s", "stdout" if args.out_file == "-" else args.out_file)
    with file_or_stdout(args.out_file) as output:
        formatted.to_csv(output, lineterminator=LINE_ENDING)
    return 0


def format_dataframe_for_masterfile(
    df: pd.DataFrame, settings: Settings, input_index_col: str, skip_rows: int
) -> pd.DataFrame:
    """
    Return a copy of df, with:
    * input_index_col renamed to the masterfile's index column
    * the index column as the index
    * only the columns that match the format (c1_c2_..._cN) included
    * rows with a blank index excluded
    """
    index_col = settings.index_column
    col_rx = col_match_regex(settings, input_index_col)
    logger.debug("Column regex: %s", col_rx)
    col_filtered = df.filter(regex=col_rx)
    row_filtered = _filter_rows(col_filtered, input_index_col, skip_rows)
    logger.debug("Kept %d of %d rows", len(row_filtered), len(df))
    renamed = row_filtered.rename(columns={input_index_col: index_col})
    return renamed.set_index(index_col)


def _filter_rows(df: pd.DataFrame, index_col: str, skip_rows: int) -> pd.DataFrame:
    skipped = df[skip_rows:]
    has_data = ~((skipped[index_col].str.strip() == "") | (skipped[index_col].isnull()))
    return skipped[has_data]


def col_match_regex(settings: Settings, input_index_col: str | None) -> str:
    index_col = input_index_col or settings.index_column
    return f"(^{re.escape(index_col)}$)|(^{component_col_regex(len(settings.components))}$)"


def component_col_regex(component_count: int) -> str:
    """
    Match things like 'foo_bar_baz_corge'
    """
    return "_".join([r"[^_\s]+"] * component_count)
