#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.


from masterfile import errors
from masterfile.masterfile import Masterfile
from masterfile.validators import io


class TestIO:
    def test_returns_no_errors_with_good_dir(self, good_mf):
        result = io.validate(good_mf)
        assert len(result) == 0

    def test_file_read_error_for_missing_file(self, good_path):
        mf = Masterfile.load(good_path, extra_files=["nope.csv"])
        result = io.validate(mf)
        assert len(result) == 1
        assert isinstance(result[0], errors.FileReadError)
