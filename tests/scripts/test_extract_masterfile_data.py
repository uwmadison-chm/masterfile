#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from os import path

import pytest

from masterfile import cli as mf
from masterfile import errors
from masterfile.masterfile import LINE_ENDING, read_csv_no_alterations
from masterfile.scripts import extract


@pytest.fixture
def input_file(example_path):
    return path.join(example_path, "foo_input.csv")


@pytest.fixture
def table(input_file):
    return read_csv_no_alterations(input_file)


def extract_table(table, settings, index_col="id_number", skip=1):
    header, rows = table
    return extract.format_for_masterfile("input.csv", header, rows, settings, index_col, skip)


class TestExtractMasterfileData:
    def test_sets_index_column(self, table, good_mf):
        out = extract_table(table, good_mf.settings)
        assert out.columns[0] == good_mf.index_column

    def test_skips_rows(self, table, good_mf):
        # 9 participants plus a description row; the all-empty row is skipped on read.
        assert len(extract_table(table, good_mf.settings, skip=0)) == 10
        assert len(extract_table(table, good_mf.settings, skip=1)) == 9

    def test_drops_blank_ids(self, good_mf):
        header, rows = read_csv_no_alterations_from_text("id,a_b_c_d\n1,x\n  ,y\n,z\n2,w\n")
        out = extract.format_for_masterfile("x.csv", header, rows, good_mf.settings, "id", 0)
        assert out["ppt_id"].to_list() == ["1", "2"]

    def test_filters_columns(self, table, good_mf):
        header, _rows = table
        out = extract_table(table, good_mf.settings)
        assert len(out.columns) == len(header) - 2

    def test_missing_index_column(self, table, good_mf):
        with pytest.raises(errors.LoadError):
            extract_table(table, good_mf.settings, index_col="nope")

    def test_duplicate_output_columns(self, good_mf):
        header, rows = read_csv_no_alterations_from_text("id,a_b_c_d,a_b_c_d\n1,2,3\n")
        with pytest.raises(errors.LoadError):
            extract.format_for_masterfile("x.csv", header, rows, good_mf.settings, "id", 0)

    def test_roundtrip_file(self, input_file, good_path, tmp_path, monkeypatch):
        monkeypatch.chdir(good_path)
        args = ["extract", "--index_column=id_number", "--skip=1", input_file, "-o", str(tmp_path)]
        assert mf.main(args) == 0
        with open(tmp_path / "foo_input.csv", newline=LINE_ENDING) as f:
            out = f.read()
        lines = out.split(LINE_ENDING)
        assert len(lines) == 11
        assert lines[-1].strip() == ""
        columns = lines[0].split(",")
        assert columns[0] == "ppt_id"

    def test_roundtrip_stdout(self, input_file, good_path, capsys, monkeypatch):
        monkeypatch.chdir(good_path)
        mf.main(["extract", "--index_column=id_number", "--skip=1", input_file, "-o", "-"])
        out, _err = capsys.readouterr()
        lines = out.split("\r\n")
        assert len(lines) == 11
        assert lines[-1] == ""
        columns = lines[0].split(",")
        assert columns[0] == "ppt_id"


def read_csv_no_alterations_from_text(text):
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
        f.write(text)
    return read_csv_no_alterations(f.name)
