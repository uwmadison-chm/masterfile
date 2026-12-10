# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""
Runs every validator against a loaded masterfile. We check that:

* All data files can be read and have the index column
* There are no blanks or repeats in the index column within a file
* No column names are repeated
* All other columns have len(components) parts, separated by _
* All component parts are included in the dictionary
* Dictionary files have the component and short_name columns
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from masterfile.validators import (
    column_format,
    components_in_dictionary,
    dictionary_format,
    duplicate_column,
    index_column,
    io,
)

if TYPE_CHECKING:
    from masterfile.errors import Error
    from masterfile.masterfile import Masterfile

VALIDATOR_CHAIN = [
    io,
    index_column,
    duplicate_column,
    column_format,
    components_in_dictionary,
    dictionary_format,
]


def run_all_validators(masterfile: Masterfile) -> list[Error]:
    return [error for validator in VALIDATOR_CHAIN for error in validator.validate(masterfile)]
