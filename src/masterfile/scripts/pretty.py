# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Re-format the masterfile dictionary to contain every masterfile column

This is useful for feeding into Excel and browsing or searching around.
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import TextIO

from masterfile.masterfile import LINE_ENDING, Masterfile
from masterfile.scripts._common import file_or_stdout

logger = logging.getLogger(__name__)

Row = dict[str, str]


def item_row_dict(mf: Masterfile, column: str, component: str, part: str) -> Row:
    row: Row = {"item": column, "component": component, "value": part}
    if mf.dictionary is not None and (component, part) in mf.dictionary:
        row.update(mf.dictionary[component, part])
    else:
        logger.warning("%s not found in dictionary", (component, part))
    return row


def make_pretty_rows(mf: Masterfile, condense: bool = True) -> list[Row]:
    """
    Make a dictionary-equivalent that lists every single column in the
    masterfile, along with any dictionary metadata that goes with it.
    The 'condense' option avoids printing overly-repetitive data.

    In this case, "overly-repetitive" means it won't repeat components if
    only the last component changes -- so, for example, if you have
    sr_panas_pa
    sr_panas_na
    sr_ffmq_observe
    sr_ffmq_actAware

    sr and panas will only be printed for sr_panas_pa and sr_ffmq_observe
    """
    last_seen_most_sig: list[str] | None = None
    rows: list[Row] = []
    for col in mf.data_columns:
        col_parts = col.split("_")
        components: tuple[str, ...] = mf.components
        most_sig_parts = col_parts[:-1]
        if last_seen_most_sig == most_sig_parts and condense:
            col_parts = col_parts[-1:]
            components = components[-1:]
        for part, component in zip(col_parts, components):  # noqa: B905
            rows.append(item_row_dict(mf, col, component, part))
        last_seen_most_sig = most_sig_parts
    return rows


def write_rows(rows: list[Row], output: TextIO) -> None:
    # Columns in order of first appearance; cells a row lacks are empty.
    fieldnames = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator=LINE_ENDING)
    writer.writeheader()
    writer.writerows(rows)


def write_pretty_dictionary(mf_path: str | Path, output: str, condense: bool = True) -> int:
    mf = Masterfile.load(mf_path)
    rows = make_pretty_rows(mf, condense)
    with file_or_stdout(output) as f:
        write_rows(rows, f)
    return 0


def run(masterfile_path: str, out_file: str, condense: bool = True) -> int:
    return write_pretty_dictionary(masterfile_path, out_file, condense)
