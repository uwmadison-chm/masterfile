# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Validate masterfile data and dictionaries.

Looks through a masterfile directory and loads all data and dictionary
files. Prints a list of problems, with line and column identifiers where
appropriate.

If extra files following the masterfile path are given, this program will
check those files' formats in addition to the ones in the masterfile. This
lets you validate files before incorporating them into your data.
"""

from __future__ import annotations

import argparse

from masterfile import validator
from masterfile.errors import LoadError
from masterfile.masterfile import Masterfile
from masterfile.scripts._common import print_problems

CLEAN = 0
ERRORS = 1


def main(args: argparse.Namespace) -> int:
    try:
        mf = Masterfile.load(args.masterfile_path, extra_files=args.file)
    except LoadError as e:
        print_problems(e.problems)
        return ERRORS
    problems = validator.run_all_validators(mf)
    print_problems(problems)
    if problems:
        return ERRORS
    print("No problems found!")
    return CLEAN
