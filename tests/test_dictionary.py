# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from pathlib import Path

from masterfile import errors
from masterfile.dictionary import Dictionary


class TestDictionary:
    def test_load(self, good_path):
        d = Dictionary.load(Path(good_path) / "dictionary")
        assert d.loaded_files
        assert not d.error_list

    def test_missing_directory_is_empty(self, tmp_path):
        d = Dictionary.load(tmp_path / "nope")
        assert d.dataframe.empty
        assert ("measure", "foo") not in d

    def test_dict_dataframe(self, good_dict):
        assert "contact" in good_dict.df.columns

    def test_dict_getitem(self, good_dict):
        result = good_dict["measure", "foo"]
        assert result["contact"] == "Jordan"  # measure_contacts.csv

    def test_dict_contains(self, good_dict):
        assert ("measure", "foo") in good_dict
        assert ("measure", "missing") not in good_dict

    def test_load_records_missing_index(self, problems_path):
        d = Dictionary.load(Path(problems_path) / "dictionary")
        assert [type(e) for e in d.error_list] == [errors.DictionaryIndexNotFoundError]
        assert isinstance(d.error_list[0].locations[0], errors.Location)

    def test_empty_file_is_read_error(self, tmp_path):
        (tmp_path / "dictionary.csv").write_text("")
        d = Dictionary.load(tmp_path)
        assert [type(e) for e in d.error_list] == [errors.FileReadError]
