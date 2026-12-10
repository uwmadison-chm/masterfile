#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.


from masterfile.validators import components_in_dictionary


class TestColumnFormat:
    def test_no_problems_with_good_data(self, good_mf):
        errs = components_in_dictionary.validate(good_mf)
        assert not errs

    def test_problems_data(self, problems_mf):
        errs = components_in_dictionary.validate(problems_mf)
        assert errs
