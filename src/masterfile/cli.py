# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""The `masterfile` command."""

from __future__ import annotations

import io
import logging
import sys
from typing import Annotated

from cyclopts import App, Parameter

from masterfile import __version__
from masterfile.errors import LoadError, Location, OutputError
from masterfile.scripts._common import print_problems

app = App(
    name="masterfile",
    help="Organize, document, and validate the variables of interest in scientific studies.",
    version=__version__,
    help_on_error=False,
)

MasterfilePath = Annotated[str, Parameter(help="Path to the masterfile directory.")]
OutFile = Annotated[str, Parameter(help="Output file, or - for stdout.", allow_leading_hyphen=True)]


@app.command
def create(masterfile_path: MasterfilePath, out_file: OutFile) -> int:
    """Create a blank dictionary with one row per component value."""
    from masterfile.scripts import create

    return create.run(masterfile_path, out_file)


@app.command
def pretty(
    masterfile_path: MasterfilePath,
    out_file: OutFile,
    *,
    condense: Annotated[
        bool, Parameter(help="Don't repeat leading components when only the last one changes.")
    ] = True,
) -> int:
    """
    Create a pretty dictionary with a row for every part of every column.

    Useful for browsing or searching in Excel.
    """
    from masterfile.scripts import pretty

    return pretty.run(masterfile_path, out_file, condense)


@app.command
def join(masterfile_path: MasterfilePath, out_file: OutFile) -> int:
    """Join all masterfile data into a single CSV."""
    from masterfile.scripts import join

    return join.run(masterfile_path, out_file)


@app.command
def extract(
    masterfile_path: MasterfilePath,
    files: Annotated[
        tuple[str, ...],
        Parameter(
            help=(
                "IN_FILE OUT_FILE, or with --out-dir, one or more input files. "
                "OUT_FILE can be - for stdout."
            ),
            allow_leading_hyphen=True,
            negative="",
        ),
    ],
    *,
    out_dir: Annotated[
        str | None,
        Parameter(
            name=["--out-dir", "-o"],
            help="Extract every input file into this directory, keeping file names.",
        ),
    ] = None,
    rename: Annotated[
        list[tuple[str, str]] | None,
        Parameter(
            name="--rename",
            help=(
                "PATTERN REPLACEMENT applied to each output name (without .csv) with "
                "Python re.sub; use \\1 for groups. Repeatable. Needs --out-dir. "
                "Example: --rename '_scored$' ''"
            ),
            negative="",
        ),
    ] = None,
    skip: Annotated[
        int, Parameter(name=["--skip", "-s"], help="Skip this many rows after the header.")
    ] = 0,
    index_column: Annotated[
        str | None,
        Parameter(
            name=["--index-column", "--index_column"],
            help="The input's ID column, if it isn't named like the masterfile's.",
        ),
    ] = None,
) -> int:
    """
    Extract masterfile-formatted columns from CSV files.

    Keeps the ID column and every column with one part per component, and
    drops rows with a blank ID.

    One file: masterfile extract MF in.csv out.csv

    Many files: masterfile extract MF scored/*.csv --out-dir MF --rename '_scored$' ''
    """
    from masterfile.scripts import extract

    if out_dir is not None:
        return extract.run_many(masterfile_path, files, out_dir, rename or [], index_column, skip)
    if rename:
        raise LoadError(
            [OutputError(locations=[Location("--rename")], message="--rename needs --out-dir")]
        )
    if len(files) != 2:
        raise LoadError(
            [
                OutputError(
                    locations=[Location(" ".join(files) or "(none)")],
                    message="give IN_FILE OUT_FILE, or use --out-dir for several input files",
                )
            ]
        )
    csv_file, out_file = files
    return extract.run(masterfile_path, csv_file, out_file, index_column, skip)


@app.command
def validate(
    masterfile_path: MasterfilePath,
    file: Annotated[
        tuple[str, ...], Parameter(help="Extra CSV files to check along with the masterfile.")
    ] = (),
) -> int:
    """Check data and dictionary files, and list every problem found."""
    from masterfile.scripts import validate

    return validate.run(masterfile_path, file)


@app.command
def dos() -> int:
    r"""
    Convert stdin to DOS line endings (\r\n) on stdout.

    Also strips a UTF-8 signature from the start.
    """
    from masterfile.scripts import text_to_dos

    return text_to_dos.run()


@app.meta.default
def _meta(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    verbose: Annotated[
        bool, Parameter(name=["--verbose", "-v"], negative="", help="Show debug output.")
    ] = False,
) -> int:
    configure_logging(verbose)
    if not tokens:
        app.help_print()
        return 0
    try:
        result = app(tokens, result_action="return_value")
    except LoadError as e:
        print_problems(e.problems, file=sys.stderr)
        print("masterfile: no output written; fix the problems above.", file=sys.stderr)
        return 1
    return result if isinstance(result, int) else 0


def configure_logging(verbose: bool) -> None:
    """Send masterfile's log messages to stderr. Leaves other loggers alone."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    package_logger = logging.getLogger("masterfile")
    package_logger.handlers[:] = [handler]
    package_logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    package_logger.propagate = False


def main(argv: list[str] | None = None) -> int:
    # Every command writes its own line endings (CRLF for CSV). Without
    # newline="", Windows translates each \n on stdout to \r\n, producing
    # \r\r\n. Output is UTF-8 everywhere, not the console code page.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(newline="", encoding="utf-8")
    result = app.meta(sys.argv[1:] if argv is None else argv, result_action="return_value")
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
