# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Helpers shared by the command-line scripts."""

from __future__ import annotations

import sys
from collections.abc import Generator
from contextlib import contextmanager
from typing import TextIO

from masterfile.errors import Error


@contextmanager
def file_or_stdout(filename: str) -> Generator[TextIO]:
    """
    Open filename for writing, or yield stdout if filename is '-'.

    Files are UTF-8 with newline="" so the line endings we write are the
    line endings in the file.
    """
    if filename == "-":
        yield sys.stdout
    else:
        with open(filename, "w", encoding="utf-8", newline="") as f:
            yield f


def print_problems(problems: list[Error], file: TextIO | None = None) -> None:
    for problem in problems:
        print(problem.message, file=file)
        for loc in problem.locations:
            print(f"  {loc.format(True)}", file=file)
