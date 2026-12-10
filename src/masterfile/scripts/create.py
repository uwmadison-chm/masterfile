# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Make a blank template dictionary.

Takes a set of masterfile-formatted data files and outputs a dictionary with
one row per component * label to <outfile>. Use '-' for <outfile> to write to
stdout.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
from typing import TextIO

from masterfile.masterfile import Masterfile
from masterfile.scripts._common import file_or_stdout


def main(args: argparse.Namespace) -> int:
    with file_or_stdout(args.out_file) as output:
        print_blank_dictionary(args.masterfile_path, output)
    return 0


def print_blank_dictionary(pathname: str | Path, output: TextIO) -> None:
    mf = Masterfile.load(pathname, with_dictionary=False)
    mapping = column_components(mf)
    for component in mf.components:
        for val in mapping[component]:
            output.write(f"{component},{val}\r\n")


def column_components(mf: Masterfile) -> dict[str, set[str]]:
    """
    Given a masterfile, break down all of the columns into {component: labels}
    mappings.
    """
    mapping: defaultdict[str, set[str]] = defaultdict(set)
    for col in mf.df.columns:
        parts = str(col).split("_")
        for index, component in enumerate(mf.components):
            mapping[component].add(parts[index])
    return mapping
