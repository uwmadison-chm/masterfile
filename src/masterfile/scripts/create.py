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

import csv
import logging
import math
from collections import defaultdict
from typing import TextIO

from masterfile.masterfile import LINE_ENDING, Masterfile, column_sort_dict
from masterfile.scripts._common import file_or_stdout

logger = logging.getLogger(__name__)


def run(masterfile_path: str, out_file: str) -> int:
    # Load before opening the output so a failed load doesn't leave an empty file.
    mf = Masterfile.load(masterfile_path, with_dictionary=False)
    mapping = column_components(mf)
    with file_or_stdout(out_file) as output:
        write_blank_dictionary(mf, mapping, output)
    return 0


def write_blank_dictionary(mf: Masterfile, mapping: dict[str, set[str]], output: TextIO) -> None:
    """
    Write component,short_name rows: components in settings order, values in
    the settings' ordering for that component, then alphabetically.
    """
    writer = csv.writer(output, lineterminator=LINE_ENDING)
    writer.writerow(["component", "short_name"])
    for component in mf.components:
        order = column_sort_dict(mf.settings.orderings.get(component, ()))
        values = sorted(mapping[component], key=lambda v: (order.get(v, math.inf), v))
        writer.writerows([component, value] for value in values)


def column_components(mf: Masterfile) -> dict[str, set[str]]:
    """
    Break every data column into its parts: {component: set of values}.
    Columns without one part per component are skipped with a warning.
    """
    mapping: defaultdict[str, set[str]] = defaultdict(set)
    for col in mf.data_columns:
        parts = col.split("_")
        if len(parts) != len(mf.components):
            logger.warning("skipping %s: it doesn't have one part per component", col)
            continue
        for component, part in zip(mf.components, parts, strict=True):
            mapping[component].add(part)
    return mapping
