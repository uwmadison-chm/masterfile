# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from pathlib import Path

import pytest

from masterfile import errors, masterfile
from masterfile.masterfile import DataFile, Masterfile
from masterfile.settings import Settings

SETTINGS = Settings(index_columns=("ppt_id",), components=("a", "b"))


def write(path: Path, text: str) -> str:
    path.write_text(text, encoding="utf-8")
    return str(path)


class TestDataFile:
    def test_loads_good_file(self, good_csvs):
        df = DataFile.load(good_csvs[0], SETTINGS)
        assert not df.errors
        assert df.rows is not None
        assert df.data is not None
        assert df.data.columns[0] == "ppt_id"
        assert df.header[0] == "ppt_id"

    def test_missing_file_is_read_error(self, tmp_path):
        df = DataFile.load(str(tmp_path / "bogus.csv"), SETTINGS)
        assert df.rows is None
        assert df.data is None
        assert [type(e) for e in df.errors] == [errors.FileReadError]

    def test_empty_file_is_read_error(self, tmp_path):
        df = DataFile.load(write(tmp_path / "empty.csv", ""), SETTINGS)
        assert [type(e) for e in df.errors] == [errors.FileReadError]

    def test_missing_index_column(self, tmp_path):
        df = DataFile.load(write(tmp_path / "f.csv", "id,a_b\n1,2\n"), SETTINGS)
        assert df.readable
        assert [type(e) for e in df.errors] == [errors.IndexNotFoundError]

    def test_keeps_duplicate_headers(self, tmp_path):
        df = DataFile.load(write(tmp_path / "f.csv", "ppt_id,a_b,a_b\n1,2,3\n"), SETTINGS)
        assert df.header == ["ppt_id", "a_b", "a_b"]
        assert df.data is None
        assert df.column_values("a_b") == ["2"]

    def test_values_stay_strings(self, tmp_path):
        df = DataFile.load(write(tmp_path / "f.csv", "ppt_id,a_b\n007,NA\n"), SETTINGS)
        assert df.data is not None
        assert df.data["ppt_id"].to_list() == ["007"]
        assert df.data["a_b"].to_list() == ["NA"]

    def test_blank_lines_skipped_and_empty_cells_null(self, tmp_path):
        df = DataFile.load(write(tmp_path / "f.csv", "ppt_id,a_b\r\n1,\r\n\r\n2,x\r\n"), SETTINGS)
        assert df.data is not None
        assert df.data.rows() == [("1", None), ("2", "x")]

    def test_cr_only_line_endings(self, tmp_path):
        df = DataFile.load(write(tmp_path / "f.csv", "ppt_id,a_b\r1,x\r"), SETTINGS)
        assert df.data is not None
        assert df.data.rows() == [("1", "x")]


class TestMasterfile:
    def test_loads_settings(self, good_mf):
        assert good_mf.index_column == "ppt_id"
        assert len(good_mf.components) == 4
        assert good_mf.settings.orderings["variable"] == ("var2", "sum", "var1")

    def test_loads_every_csv(self, good_mf, good_csvs):
        assert sorted(f.path for f in good_mf.files) == sorted(good_csvs)
        assert not good_mf.errors

    def test_loads_dictionary(self, good_mf):
        assert good_mf.dictionary is not None
        assert ("measure", "foo") in good_mf.dictionary

    def test_without_dictionary(self, good_path):
        assert Masterfile.load(good_path, with_dictionary=False).dictionary is None

    def test_extra_files(self, good_path, problems_path):
        extra = str(Path(problems_path) / "bar.csv")
        mf = Masterfile.load(good_path, extra_files=[extra])
        assert mf.files[-1].path == extra

    def test_missing_extra_file_is_recorded(self, good_path):
        mf = Masterfile.load(good_path, extra_files=["nope.csv"])
        assert [type(e) for e in mf.errors] == [errors.FileReadError]

    def test_dataframe_refuses_unsafe_data(self, good_path):
        mf = Masterfile.load(good_path, extra_files=["nope.csv"])
        with pytest.raises(errors.LoadError):
            _ = mf.dataframe

    def test_duplicates_are_kept_for_validation(self, example_path):
        mf = Masterfile.load(Path(example_path) / "duplicates")
        f1 = next(f for f in mf.files if f.path.endswith("f1.csv"))
        assert f1.column_values("ppt_id") == ["1", "2", "10", "2"]
        assert [type(p) for p in mf.join_problems()] == [
            errors.DuplicateIndexValueError,
            errors.DuplicateColumnError,
        ]

    def test_missing_settings_raises(self, example_path):
        with pytest.raises(errors.LoadError) as info:
            Masterfile.load(example_path)
        assert isinstance(info.value.problems[0], errors.FileReadError)

    def test_joined_dataframe_index(self, good_mf):
        assert good_mf.df.columns[0] == good_mf.index_column
        assert good_mf.df.columns[1:] == good_mf.data_columns

    def test_no_data_files_gives_empty_frame(self, tmp_path):
        write(tmp_path / "settings.yml", "index_column: ppt_id\ncomponents: [a, b]\n")
        mf = Masterfile.load(tmp_path)
        assert mf.dataframe.is_empty()
        assert mf.dataframe.columns == ["ppt_id"]

    def test_module_level_load(self, good_path):
        mf = masterfile.load(good_path)
        assert mf.dictionary is not None

    def test_column_components(self, good_mf):
        assert good_mf.column_components("sr_t1_foo_var1") == [
            ("modality", "sr"),
            ("timepoint", "t1"),
            ("measure", "foo"),
            ("variable", "var1"),
        ]
        assert good_mf.column_components("ppt_id") == []


class TestColumnSorter:
    def test_orderings_then_alphabetical(self):
        key = masterfile.make_column_sorter([["t2", "t1"], []])
        cols = ["t1_b", "t3_a", "t2_z", "t1_a"]
        assert sorted(cols, key=key) == ["t2_z", "t1_a", "t1_b", "t3_a"]
