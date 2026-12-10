# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from masterfile import cli as mf
from masterfile.scripts import join


class TestMakeJoinedData:
    def test_prints_output_on_success_file(self, good_path, tmp_path):
        outfile = tmp_path / "joined.csv"
        join.make_joined_data(good_path, outfile)
        assert outfile.stat().st_size > 0

    def test_prints_output_on_success_stdout(self, good_path, capsys, monkeypatch):
        monkeypatch.chdir(good_path)
        mf.main(["join"])
        out, _err = capsys.readouterr()
        assert len(out) > 0
