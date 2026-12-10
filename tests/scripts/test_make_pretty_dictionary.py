# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from masterfile.scripts import pretty


class TestMakePrettyDictionary:
    def test_writes_output_on_success_file(self, good_path, tmp_path):
        outfile = tmp_path / "pretty.csv"
        pretty.write_pretty_dictionary(good_path, outfile)
        assert outfile.stat().st_size > 0
