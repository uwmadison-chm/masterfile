# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""
This package contains functions for pretty-printing data — for example,
converting column numbers into Excel-like column identifier strings.
"""

import numbers
import string


def column_number_to_column_id(number: int) -> str:
    """
    Takes a one-based column number and converts it to a column identifier
    string such as used in Excel. Examples:
    1 => A
    26 => Z
    27 => AA
    704 => AAB
    Note that this is similar to converting numbers to base-26, but not quite
    the same — this numbering scheme has no concept of 0. We go from
    "Z" to "AA" which is like going from 9 to 11 with no intervening 10.
    Only works for positive integers.
    """
    if not isinstance(number, numbers.Integral) or isinstance(number, bool):
        raise TypeError(f"column number must be an int, not {type(number).__name__}")
    if number <= 0:
        raise ValueError(f"column number must be positive, not {number}")
    number = int(number)
    digits = string.ascii_uppercase
    parts: list[str] = []
    while number > 0:
        number, mod = divmod(number - 1, len(digits))
        parts.insert(0, digits[mod])
    return "".join(parts)
