# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Join all masterfile data into a single .csv file

Useful for processing in languages that don't have easy support for joining
a bunch of csv files into one.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TextIO

from masterfile.masterfile import LINE_ENDING, Masterfile


def make_joined_data(masterfile_path: str | Path, output_file: str | Path | TextIO) -> int:
    mf = Masterfile.load(masterfile_path, with_dictionary=False)
    mf.dataframe.to_csv(output_file, lineterminator=LINE_ENDING)
    return 0


def main(args: argparse.Namespace) -> int:
    output: str | TextIO = args.out_file
    if output == "-":
        output = sys.stdout
    return make_joined_data(args.masterfile_path, output)
