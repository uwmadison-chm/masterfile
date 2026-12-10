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

import sys
from pathlib import Path
from typing import TextIO

from masterfile.masterfile import Masterfile


def make_joined_data(masterfile_path: str | Path, output_file: str | Path | TextIO) -> int:
    mf = Masterfile.load(masterfile_path, with_dictionary=False)
    mf.write_csv(output_file)
    return 0


def run(masterfile_path: str, out_file: str) -> int:
    output: str | TextIO = sys.stdout if out_file == "-" else out_file
    return make_joined_data(masterfile_path, output)
