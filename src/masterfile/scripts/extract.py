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
parts of the settings file's "components" entry.

If there's a "comments" or "description" row in your data, you can skip it
with the --skip option. Additionally, rows with blank index_column will
always be skipped, since they don't make any sense in the masterfile data.
"""

from __future__ import annotations

import argparse
import logging
import re

import polars as pl

from masterfile.errors import DuplicateColumnError, IndexNotFoundError, LoadError, Location
from masterfile.masterfile import LINE_ENDING, read_csv_no_alterations
from masterfile.scripts._common import file_or_stdout
from masterfile.settings import Settings

logger = logging.getLogger(__name__)


def main(args: argparse.Namespace) -> int:
    settings = Settings.find(args.masterfile_path)
    extract_index_col = args.index_column
    if extract_index_col is None or extract_index_col.strip() == "":
        extract_index_col = settings.index_column

    header, rows = read_csv_no_alterations(args.csv_file)
    formatted = format_for_masterfile(
        args.csv_file, header, rows, settings, extract_index_col, args.skip
    )
    logger.info("Writing to %s", "stdout" if args.out_file == "-" else args.out_file)
    with file_or_stdout(args.out_file) as output:
        formatted.write_csv(output, line_terminator=LINE_ENDING)
    return 0


def format_for_masterfile(
    filename: str,
    header: list[str],
    rows: pl.DataFrame,
    settings: Settings,
    input_index_col: str,
    skip_rows: int,
) -> pl.DataFrame:
    """
    Return the masterfile-formatted part of a CSV:
    * input_index_col renamed to the masterfile's index column, first
    * only the columns that match the format (c1_c2_..._cN), in input order
    * the first skip_rows rows, and rows with a blank index, excluded

    Raises LoadError if the index column is missing or a kept column name
    appears more than once.
    """
    if input_index_col not in header:
        raise LoadError(
            [
                IndexNotFoundError(
                    locations=[Location(filename)],
                    message=f"index column {input_index_col} not found",
                )
            ]
        )
    col_rx = re.compile(component_col_regex(len(settings.components)))
    index_pos = header.index(input_index_col)
    keep = [index_pos] + [
        i for i, name in enumerate(header) if i != index_pos and col_rx.fullmatch(name)
    ]
    names = [settings.index_column] + [header[i] for i in keep[1:]]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        raise LoadError(
            [
                DuplicateColumnError(
                    locations=[
                        Location.smart_create(filename=filename, column_index=i)
                        for i in keep
                        if header[i] == name
                    ],
                    message=f"duplicate column {name}",
                )
                for name in duplicates
            ]
        )

    selected = rows.select([rows.columns[i] for i in keep])
    selected.columns = names
    index = pl.col(settings.index_column)
    kept = selected.slice(skip_rows).filter(index.is_not_null() & (index.str.strip_chars() != ""))
    logger.debug("Kept %d of %d rows", len(kept), len(rows))
    return kept


def component_col_regex(component_count: int) -> str:
    """
    Match things like 'foo_bar_baz_corge'
    """
    return "_".join([r"[^_\s]+"] * component_count)
