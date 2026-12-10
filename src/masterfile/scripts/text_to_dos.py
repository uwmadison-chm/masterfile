# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

"""Changes line endings (\r, \n, \r\n) to DOS-style (\r\n). Writes to stdout.

Note: Also strips the UTF-8 signature (\xef\xbb\xbf) from the start of files.
"""

import re
import sys

UTF8_BOM = b"\xef\xbb\xbf"
LINE_ENDING_RE = re.compile(b"\r\n|\r|\n")


def to_dos(data: bytes) -> bytes:
    data = data.removeprefix(UTF8_BOM)
    converted = LINE_ENDING_RE.sub(b"\r\n", data)
    if not converted.endswith(b"\r\n"):
        converted += b"\r\n"
    return converted


def main() -> int:
    sys.stdout.buffer.write(to_dos(sys.stdin.buffer.read()))
    return 0
