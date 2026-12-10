#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from os import path

from masterfile import cli as mf


class TestMakeBlankDictionary:
    def test_prints_output_on_success_stdout(self, good_path, capsys, monkeypatch):
        monkeypatch.chdir(good_path)
        mf.main(["create"])
        out, err = capsys.readouterr()
        assert len(out) > 0

    def test_prints_output_on_success_outfile(self, good_path, tmpdir, monkeypatch):
        outfile = str(tmpdir.join("dict.csv"))
        monkeypatch.chdir(good_path)
        mf.main(["create", outfile])
        assert path.exists(str(outfile))
        assert path.getsize(str(outfile)) > 0
