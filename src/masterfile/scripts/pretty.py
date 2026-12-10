# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Re-format the masterfile dictionary to contain every masterfile column

This is useful for feeding into Excel and browsing or searching around.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any, TextIO

import pandas as pd

from masterfile.masterfile import Masterfile

logger = logging.getLogger(__name__)


def item_row_dict(mf: Masterfile, column: str, component: str, part: str) -> dict[str, Any]:
    row_dict: dict[str, Any] = {"item": column, "compoment": component, "value": part}
    if mf.dictionary is not None and (component, part) in mf.dictionary:
        row_dict.update(mf.dictionary[component, part].to_dict())
    else:
        logger.warning("%s not found in dictionary", (component, part))
    return row_dict


def make_pretty_df(mf: Masterfile, condense: bool = True) -> pd.DataFrame:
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
    rows: list[dict[str, Any]] = []
    for col in mf.dataframe.columns:
        col = str(col)
        col_parts = col.split("_")
        components: tuple[str, ...] = mf.components
        most_sig_parts = col_parts[:-1]
        if last_seen_most_sig == most_sig_parts and condense:
            col_parts = col_parts[-1:]
            components = components[-1:]
        for part, component in zip(col_parts, components):  # noqa: B905
            rows.append(item_row_dict(mf, col, component, part))
        last_seen_most_sig = most_sig_parts
    return pd.DataFrame(rows)


def write_pretty_dictionary(
    mf_path: str | Path, output: str | Path | TextIO, condense: bool = True
) -> int:
    mf = Masterfile.load(mf_path)
    pretty = make_pretty_df(mf, condense)
    pretty.to_csv(output, index=False)
    return 0


def main(args: argparse.Namespace) -> int:
    output: str | TextIO = args.out_file
    if output == "-":
        output = sys.stdout
    return write_pretty_dictionary(args.masterfile_path, output, args.condense)
