# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from masterfile.errors import Error
    from masterfile.masterfile import Masterfile


def validate(mf: Masterfile) -> list[Error]:
    if mf.dictionary is None:
        return []
    return list(mf.dictionary.error_list)
