# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from __future__ import annotations

from typing import TYPE_CHECKING

from masterfile import errors

if TYPE_CHECKING:
    from masterfile.masterfile import Masterfile


def validate(mf: Masterfile) -> list[errors.Error]:
    return [e for e in mf.errors if isinstance(e, errors.FileError)]
