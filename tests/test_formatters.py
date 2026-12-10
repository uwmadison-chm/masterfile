#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

import pytest

from masterfile.formatters import column_number_to_column_id


class TestFormatters:
    def test_column_number_to_column_id_normal_inputs(self):
        assert column_number_to_column_id(1) == "A"
        assert column_number_to_column_id(26) == "Z"
        assert column_number_to_column_id(27) == "AA"
        assert column_number_to_column_id(28) == "AB"
        assert column_number_to_column_id(702) == "ZZ"
        assert column_number_to_column_id(703) == "AAA"
        assert column_number_to_column_id(704) == "AAB"

    def test_column_number_to_column_id_bad_inputs(self):
        with pytest.raises(TypeError):
            column_number_to_column_id("A")  # ty: ignore[invalid-argument-type]
        with pytest.raises(TypeError):
            column_number_to_column_id(1.1)  # ty: ignore[invalid-argument-type]
        with pytest.raises(ValueError):
            column_number_to_column_id(-1)
        with pytest.raises(ValueError):
            column_number_to_column_id(0)

    def test_column_number_to_column_id_accepts_numpy_ints(self):
        import numpy as np

        assert column_number_to_column_id(np.int64(27))  # ty: ignore[invalid-argument-type] == "AA"
