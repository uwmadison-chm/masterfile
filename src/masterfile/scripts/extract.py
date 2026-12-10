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

import logging
import re
from collections.abc import Sequence
from pathlib import Path

import polars as pl

from masterfile.errors import (
    DuplicateColumnError,
    Error,
    FileReadError,
    IndexNotFoundError,
    LoadError,
    Location,
    OutputError,
)
from masterfile.masterfile import LINE_ENDING, read_csv_no_alterations
from masterfile.scripts._common import file_or_stdout
from masterfile.settings import Settings

logger = logging.getLogger(__name__)


def run(
    masterfile_path: str,
    csv_file: str,
    out_file: str,
    index_column: str | None = None,
    skip: int = 0,
) -> int:
    settings = Settings.find(masterfile_path)
    if index_column is None or index_column.strip() == "":
        index_column = settings.index_column

    header, rows = read_csv_no_alterations(csv_file)
    formatted = format_for_masterfile(csv_file, header, rows, settings, index_column, skip)
    logger.info("Writing to %s", "stdout" if out_file == "-" else out_file)
    with file_or_stdout(out_file) as output:
        formatted.write_csv(output, line_terminator=LINE_ENDING)
    return 0


def run_many(
    masterfile_path: str,
    csv_files: Sequence[str],
    out_dir: str,
    renames: Sequence[tuple[str, str]] = (),
    index_column: str | None = None,
    skip: int = 0,
) -> int:
    """
    Extract each of csv_files into out_dir.

    Each output keeps its input's file name, after applying each
    (pattern, replacement) in renames to the stem with re.sub. Every input
    and output name is checked before anything is written, so a problem
    with one file means no files are written.
    """
    settings = Settings.find(masterfile_path)
    if index_column is None or index_column.strip() == "":
        index_column = settings.index_column

    outputs = output_paths(csv_files, out_dir, renames)
    problems: list[Error] = []
    formatted: list[tuple[Path, pl.DataFrame]] = []
    for csv_file, out_path in zip(csv_files, outputs, strict=True):
        try:
            header, rows = read_csv_no_alterations(csv_file)
            table = format_for_masterfile(csv_file, header, rows, settings, index_column, skip)
        except LoadError as e:
            problems.extend(e.problems)
            continue
        except (OSError, pl.exceptions.PolarsError) as e:
            problems.append(
                FileReadError(
                    locations=[Location(csv_file)],
                    message=f"can't read {csv_file}",
                    root_exception=e,
                )
            )
            continue
        formatted.append((out_path, table))
    if problems:
        raise LoadError(problems)

    for out_path, table in formatted:
        logger.info("Writing %s", out_path)
        with file_or_stdout(str(out_path)) as output:
            table.write_csv(output, line_terminator=LINE_ENDING)
    return 0


def output_paths(
    csv_files: Sequence[str], out_dir: str, renames: Sequence[tuple[str, str]]
) -> list[Path]:
    """
    Where each input goes. Raises LoadError if out_dir isn't a directory, a
    rename pattern is invalid or leaves an empty name, two inputs map to the
    same output, or an output would overwrite an input.
    """
    directory = Path(out_dir)
    if not directory.is_dir():
        raise _output_error(out_dir, f"output directory {out_dir} doesn't exist")
    compiled: list[tuple[re.Pattern[str], str]] = []
    for pattern, replacement in renames:
        try:
            compiled.append((re.compile(pattern), replacement))
        except re.error as e:
            raise _output_error(pattern, f"invalid --rename pattern {pattern!r}: {e}") from e

    outputs: list[Path] = []
    problems: list[Error] = []
    for csv_file in csv_files:
        source = Path(csv_file)
        stem = source.stem
        for pattern, replacement in compiled:
            try:
                stem = pattern.sub(replacement, stem)
            except (re.error, IndexError) as e:
                raise _output_error(
                    csv_file, f"invalid --rename replacement {replacement!r}: {e}"
                ) from e
        if not stem or "/" in stem:
            problems.extend(
                _output_error(csv_file, f"--rename turns {source.name} into {stem!r}").problems
            )
        outputs.append(directory / f"{stem}{source.suffix}")

    sources_by_output: dict[Path, list[str]] = {}
    for csv_file, out_path in zip(csv_files, outputs, strict=True):
        sources_by_output.setdefault(out_path.resolve(), []).append(csv_file)
    for out_path, sources in sources_by_output.items():
        if len(sources) > 1:
            problems.append(
                OutputError(
                    locations=[Location(s) for s in sources],
                    message=f"these inputs would all be written to {out_path.name}",
                )
            )
    inputs = {Path(f).resolve() for f in csv_files}
    for csv_file, out_path in zip(csv_files, outputs, strict=True):
        if out_path.resolve() in inputs:
            problems.append(
                OutputError(
                    locations=[Location(csv_file)],
                    message=f"output {out_path} would overwrite an input file",
                )
            )
    if problems:
        raise LoadError(problems)
    return outputs


def _output_error(location: str, message: str) -> LoadError:
    return LoadError([OutputError(locations=[Location(location)], message=message)])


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
